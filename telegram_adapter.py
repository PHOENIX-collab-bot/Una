import asyncio
import base64
import re
from pathlib import Path
from typing import Awaitable, Callable

import httpx

_URL_RE = re.compile(r"https?://[^\s<>)\]]+")
_BOT_TOKEN_IN_URL_RE = re.compile(r"(bot)\d+:[A-Za-z0-9_-]{20,}")
_TG_CMD_MENTION_RE = re.compile(r"^(/[^\s@]+)@([A-Za-z0-9_]{3,})(?=\s|$)")


def normalize_telegram_command(text: str, bot_username: str = "") -> str:
    """剥离 Telegram 菜单自动附带的 @BotUsername 后缀（如 /news@MyBot -> /news）"""
    s = (text or "").strip()
    if not s.startswith("/"):
        return s
    m = _TG_CMD_MENTION_RE.match(s)
    if not m:
        return s
    target_user = m.group(2)
    if bot_username and target_user.lower() != bot_username.lower():
        return s
    return m.group(1) + s[m.end() :]


def sanitize_for_telegram(text: str, strip_dsml_fn: Callable[[str], str] | None = None) -> str:
    """Telegram 纯文本防 Markdown 清洗：清除 DSML 与 ** / ### / ` / --- 等生硬符号，完整保留可点击裸链接"""
    cleaned = strip_dsml_fn(text) if strip_dsml_fn else (text or "")
    cleaned = cleaned.replace("\r\n", "\n")

    # 1. Markdown 链接 [文案](https://...) -> 文案 https://...
    cleaned = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r"\1 \2", cleaned)

    # 2. 先保护所有 URL（防止 URL 内的下划线 _ 或星号被误伤）
    url_placeholders: list[str] = []

    def _stash_url(m: re.Match) -> str:
        idx = len(url_placeholders)
        url_placeholders.append(m.group(0))
        return f"\x00URL{idx}\x00"

    cleaned = _URL_RE.sub(_stash_url, cleaned)

    # 3. 清理代码块、行内代码、标题、引用、分割线与强调星号/下划线
    cleaned = re.sub(r"```[a-zA-Z0-9_-]*\n?", "", cleaned)
    cleaned = cleaned.replace("```", "")
    cleaned = re.sub(r"`([^`\n]+)`", r"\1", cleaned)
    cleaned = re.sub(r"(?m)^\s*#{1,6}\s+", "", cleaned)
    cleaned = re.sub(r"(?m)^\s*>\s?", "", cleaned)
    cleaned = re.sub(r"(?m)^\s*[-*_]{3,}\s*$", "", cleaned)
    cleaned = re.sub(r"\*\*(.+?)\*\*", r"\1", cleaned, flags=re.S)
    cleaned = re.sub(r"__(.+?)__", r"\1", cleaned, flags=re.S)
    cleaned = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"\1", cleaned)
    cleaned = re.sub(r"(?m)^\s*[*+]\s+", "- ", cleaned)

    # 4. 还原所有 URL 并收敛多余空行
    for idx, url in enumerate(url_placeholders):
        cleaned = cleaned.replace(f"\x00URL{idx}\x00", url)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def split_telegram_chunks(text: str, limit: int = 4000) -> list[str]:
    """按段落安全切分超过 Telegram 4096 字符上限的长文本"""
    text = (text or "").strip()
    if not text:
        return []
    if len(text) <= limit:
        return [text]

    chunks: list[str] = []
    remaining = text
    while len(remaining) > limit:
        cut = remaining.rfind("\n\n", 0, limit)
        if cut < limit // 3:
            cut = remaining.rfind("\n", 0, limit)
        if cut < limit // 3:
            cut = limit
        chunks.append(remaining[:cut].rstrip())
        remaining = remaining[cut:].lstrip()
    if remaining:
        chunks.append(remaining)
    return chunks


def extract_forwarded_context(msg: dict) -> str:
    """提取转发频道/用户的来源标记与附带链接，方便 Eva 锐评转发的科技频道帖子"""
    origin = msg.get("forward_origin") or {}
    source_label = ""
    if isinstance(origin, dict) and origin:
        otype = origin.get("type")
        if otype == "channel":
            ch = origin.get("chat") or {}
            source_label = ch.get("title") or ch.get("username") or "Telegram 频道"
        elif otype == "user":
            su = origin.get("sender_user") or {}
            source_label = su.get("first_name") or su.get("username") or "用户"
        elif otype == "hidden_user":
            source_label = origin.get("sender_user_name") or "匿名来源"
    elif msg.get("forward_from_chat"):
        ch = msg["forward_from_chat"] or {}
        source_label = ch.get("title") or ch.get("username") or "Telegram 频道"

    urls: list[str] = []
    for ent_key in ("entities", "caption_entities"):
        for ent in msg.get(ent_key) or []:
            if isinstance(ent, dict) and ent.get("type") == "text_link" and ent.get("url"):
                urls.append(str(ent["url"]))

    parts: list[str] = []
    if source_label:
        parts.append(f"[转发自：{source_label}]")
    if urls:
        parts.append("[内嵌链接：" + " , ".join(urls[:3]) + "]")
    return "\n".join(parts)


class TelegramBotAdapter:
    """零重型依赖（纯 httpx）Telegram Long Polling 适配器：
    - 强制仅响应白名单私聊（Private Only）
    - 被拉入任何未授权群聊/频道自动调用 leaveChat 退群
    - 支持图片 Base64 看图、原生 Ogg Opus 语音直连 DeepSeek ASR、转发精读与 typing 状态
    """

    def __init__(
        self,
        *,
        bot_token: str,
        allowed_user_ids: set[int],
        push_chat_id: int | None,
        eva_service,
        stream_download_bytes: Callable[..., Awaitable[bytes | None]],
        detect_image_mime: Callable[[bytes], str | None],
        detect_asr_audio_format: Callable[[bytes], tuple[str, str] | None],
        transcribe_audio_deepseek: Callable[..., Awaitable[str]],
        strip_dsml: Callable[[str], str],
        max_image_bytes: int = 8 * 1024 * 1024,
        max_audio_bytes: int = 8 * 1024 * 1024,
    ):
        self.bot_token = bot_token.strip()
        self.api_base = f"https://api.telegram.org/bot{self.bot_token}"
        self.file_base = f"https://api.telegram.org/file/bot{self.bot_token}"
        self.allowed_user_ids = set(allowed_user_ids)
        self.push_chat_id = push_chat_id or (sorted(self.allowed_user_ids)[0] if self.allowed_user_ids else None)
        self.eva_service = eva_service

        self._stream_download_bytes = stream_download_bytes
        self._detect_image_mime = detect_image_mime
        self._detect_asr_audio_format = detect_asr_audio_format
        self._transcribe_audio_deepseek = transcribe_audio_deepseek
        self._strip_dsml = strip_dsml
        self.max_image_bytes = max_image_bytes
        self.max_audio_bytes = max_audio_bytes

        self._offset: int = 0
        self._client: httpx.AsyncClient | None = None
        self._bot_username: str = ""
        self._inflight_tasks: set[asyncio.Task] = set()
        self.eva_service.set_push_callback(self.push_to_owner)

    def _redact(self, err: object) -> str:
        """清除异常信息中 httpx 附带的 Telegram Bot Token，防止明文泄漏进 systemd 日志"""
        msg = str(err)
        if self.bot_token:
            msg = msg.replace(self.bot_token, "<BOT_TOKEN>")
        return _BOT_TOKEN_IN_URL_RE.sub(r"\1<REDACTED>", msg)

    def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=45)
        return self._client

    async def api_post(self, method: str, payload: dict) -> dict:
        client = self._get_client()
        r = await client.post(f"{self.api_base}/{method}", json=payload)
        r.raise_for_status()
        return r.json()

    async def send_text(self, chat_id: int, text: str) -> bool:
        cleaned = sanitize_for_telegram(text, self._strip_dsml)
        chunks = split_telegram_chunks(cleaned, limit=4000)
        if not chunks:
            return False
        for chunk in chunks:
            await self.api_post(
                "sendMessage",
                {
                    "chat_id": chat_id,
                    "text": chunk,
                    "disable_web_page_preview": False,
                },
            )
        return True

    async def push_to_owner(self, text: str) -> bool:
        if self.push_chat_id is None:
            print("[TG PUSH SKIP] 未配置 TELEGRAM_ALLOWED_USER_IDS / TELEGRAM_PUSH_CHAT_ID，无法主动推送")
            return False
        try:
            return await self.send_text(self.push_chat_id, text)
        except Exception as e:
            print(f"[TG PUSH ERR] {self._redact(e)}")
            return False

    async def _keep_typing(self, chat_id: int, stop_event: asyncio.Event):
        while not stop_event.is_set():
            try:
                await self.api_post("sendChatAction", {"chat_id": chat_id, "action": "typing"})
            except Exception:
                pass
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=4.0)
            except asyncio.TimeoutError:
                continue

    async def _download_tg_file(self, file_id: str, max_bytes: int) -> tuple[bytes | None, str]:
        try:
            info = await self.api_post("getFile", {"file_id": file_id})
            file_path = ((info.get("result") or {}).get("file_path") or "").strip()
            if not file_path:
                return None, ""
            url = f"{self.file_base}/{file_path.lstrip('/')}"
            data = await self._stream_download_bytes(self._get_client(), url, max_bytes)
            return data, Path(file_path).name
        except Exception as e:
            print(f"[TG FILE ERR] {self._redact(e)}")
            return None, ""

    async def _extract_media(self, msg: dict) -> tuple[list[str], int, list[str], int]:
        image_urls: list[str] = []
        failed_images = 0
        voice_texts: list[str] = []
        failed_voices = 0

        # 1. 图片（photo 取最高分辨率，或图片类型 document）
        img_file_id = ""
        photos = msg.get("photo")
        if isinstance(photos, list) and photos:
            img_file_id = str((photos[-1] or {}).get("file_id") or "")
        elif isinstance(msg.get("document"), dict):
            doc = msg["document"]
            dmime = str(doc.get("mime_type") or "").lower()
            if dmime.startswith("image/"):
                img_file_id = str(doc.get("file_id") or "")

        if img_file_id:
            img_bytes, _ = await self._download_tg_file(img_file_id, self.max_image_bytes)
            if img_bytes:
                mime = self._detect_image_mime(img_bytes)
                if mime:
                    b64 = base64.b64encode(img_bytes).decode("ascii")
                    image_urls.append(f"data:{mime};base64,{b64}")
                    print(f"[TG VISION] 已读取图片（{len(img_bytes) // 1024} KB）")
                else:
                    failed_images += 1
            else:
                failed_images += 1

        # 2. 语音（Telegram voice 原生为 Ogg Opus，直连 DeepSeek ASR 无需转码）
        voice_obj = msg.get("voice") or msg.get("audio")
        if isinstance(voice_obj, dict) and voice_obj.get("file_id"):
            aud_bytes, fname = await self._download_tg_file(str(voice_obj["file_id"]), self.max_audio_bytes)
            if aud_bytes:
                native = self._detect_asr_audio_format(aud_bytes)
                if native:
                    try:
                        recognized = await self._transcribe_audio_deepseek(
                            self._get_client(), aud_bytes, native[0], native[1]
                        )
                        if recognized:
                            voice_texts.append(recognized)
                        else:
                            failed_voices += 1
                    except Exception as e:
                        print(f"[TG ASR ERR] {e}")
                        failed_voices += 1
                else:
                    print(f"[TG VOICE SKIP] 暂不支持的非 Ogg/WAV 音频格式：{fname}")
                    failed_voices += 1
            else:
                failed_voices += 1

        return image_urls, failed_images, voice_texts, failed_voices

    async def handle_update(self, update: dict):
        # 1. 群聊防拉入守卫：一旦检测到被拉入非私聊群/频道，立即自动退群！
        mcm = update.get("my_chat_member")
        if isinstance(mcm, dict):
            chat = mcm.get("chat") or {}
            ctype = str(chat.get("type") or "")
            new_status = str(((mcm.get("new_chat_member") or {}).get("status")) or "")
            chat_id = chat.get("id")
            if ctype != "private" and chat_id is not None and new_status in ("member", "administrator"):
                print(
                    f"[TG SECURITY] 检测到被拉入非授权群聊 ({ctype} id={chat_id} title={chat.get('title')!r})，立即自动退群！"
                )
                try:
                    await self.api_post("leaveChat", {"chat_id": chat_id})
                except Exception as e:
                    print(f"[TG SECURITY ERR] 自动退群失败：{self._redact(e)}")
            return

        msg = update.get("message")
        if not isinstance(msg, dict):
            return

        chat = msg.get("chat") or {}
        ctype = str(chat.get("type") or "")
        chat_id = chat.get("id")
        sender = msg.get("from") or {}
        sender_id = sender.get("id")

        # 强制仅限私聊（非私聊直接丢弃并尝试退群）
        if ctype != "private" or chat_id is None or sender_id is None:
            if ctype in ("group", "supergroup") and chat_id is not None:
                try:
                    await self.api_post("leaveChat", {"chat_id": chat_id})
                except Exception:
                    pass
            return

        sender_int = int(sender_id)
        chat_int = int(chat_id)
        raw_text = normalize_telegram_command(msg.get("text") or msg.get("caption") or "", self._bot_username)

        # 首次部署引导：当白名单尚未配置时，仅允许 /id 查询数字 ID，绝对不调大模型
        if not self.allowed_user_ids:
            if raw_text.split()[0] in ("/id", "/start") if raw_text else False:
                try:
                    await self.send_text(
                        chat_int,
                        f"你的 Telegram 数字 ID 是：{sender_int}\n"
                        f"请将其填入 .env 的 TELEGRAM_ALLOWED_USER_IDS={sender_int} 并重启服务后，{self.eva_service.eva_name} 才会正式理你。",
                    )
                except Exception as e:
                    print(f"[TG SEND ERR] {self._redact(e)}")
            else:
                print(f"[TG SECURITY] 白名单未配置，已拦截来自 {sender_int} 的非 /id 消息")
            return

        # 严格数字白名单校验
        if sender_int not in self.allowed_user_ids:
            print(f"[TG SECURITY] 拦截未授权私聊用户 id={sender_int} (@{sender.get('username') or 'unknown'})")
            return

        if raw_text == "/id":
            try:
                await self.send_text(chat_int, f"你的已授权 Telegram ID：{sender_int}")
            except Exception as e:
                print(f"[TG SEND ERR] {self._redact(e)}")
            return

        # 若尚未显式指定主动推送目标，自动绑定当前已授权主人 chat_id
        if self.push_chat_id is None:
            self.push_chat_id = chat_int

        fwd_ctx = extract_forwarded_context(msg)
        full_text = f"{fwd_ctx}\n{raw_text}".strip() if fwd_ctx else raw_text
        uid_key = f"tg:{sender_int}"

        stop_typing = asyncio.Event()
        typing_task = asyncio.create_task(self._keep_typing(chat_int, stop_typing))
        try:
            img_urls, failed_imgs, voice_texts, failed_voices = await self._extract_media(msg)
            reply = await self.eva_service.handle_message(
                uid_key,
                full_text,
                image_data_urls=img_urls,
                failed_images=failed_imgs,
                voice_transcripts=voice_texts,
                failed_voices=failed_voices,
            )
        except Exception as e:
            if e.__class__.__name__ == "ApiGuardBlocked":
                print(f"[TG GUARD] {e}")
                reply = f"啧，触发防空转安全阀了（{e}），先歇两分钟别刷屏。"
            else:
                print(f"[TG CHAT ERR] {type(e).__name__}: {self._redact(e)}")
                reply = f"操，接口刚抽风报错了（{type(e).__name__}），稍后再试。"
        finally:
            stop_typing.set()
            typing_task.cancel()

        try:
            await self.send_text(chat_int, reply)
        except Exception as e:
            print(f"[TG SEND ERR] {self._redact(e)}")

    async def run_forever(self):
        me_label = self.eva_service.eva_name
        try:
            me = await self.api_post("getMe", {})
            uname = ((me.get("result") or {}).get("username")) or ""
            if uname:
                self._bot_username = uname
                me_label = f"{self.eva_service.eva_name} (@{uname})"
        except Exception as e:
            print(f"[TG INIT WARN] getMe 校验异常：{self._redact(e)}")

        print(
            f"[READY:TG] {me_label} 已上线（Telegram 专属私聊 | 白名单人数：{len(self.allowed_user_ids)} | "
            f"防拉群自动退群：已开启 | 记忆库：eva_memories.db 独立隔离）！"
        )

        get_owner_uid = lambda: f"tg:{self.push_chat_id}" if self.push_chat_id is not None else ""
        scheduler_task = asyncio.create_task(self.eva_service.scheduler_loop(get_owner_uid))
        backoff = 2

        try:
            while True:
                try:
                    data = await self.api_post(
                        "getUpdates",
                        {
                            "offset": self._offset,
                            "timeout": 30,
                            "allowed_updates": ["message", "my_chat_member"],
                        },
                    )
                    backoff = 2
                    for upd in data.get("result") or []:
                        uid = int(upd.get("update_id") or 0)
                        if uid >= self._offset:
                            self._offset = uid + 1
                        task = asyncio.create_task(self.handle_update(upd))
                        self._inflight_tasks.add(task)
                        task.add_done_callback(self._inflight_tasks.discard)
                except asyncio.CancelledError:
                    raise
                except Exception as e:
                    print(f"[TG POLL ERR] {self._redact(e)}，{backoff}s 后重试...")
                    await asyncio.sleep(backoff)
                    backoff = min(30, backoff * 2)
        finally:
            scheduler_task.cancel()
            if self._client is not None:
                await self._client.aclose()
                self._client = None
