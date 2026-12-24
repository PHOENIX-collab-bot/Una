import asyncio
import base64
import datetime
import html
import logging
import re
from pathlib import Path
from typing import Awaitable, Callable

import httpx

logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

from interview_mode import (
    MAX_DOC_BYTES,
    is_interview_hint_text,
    is_interview_next_text,
    is_interview_stop_text,
    is_supported_document,
)

_URL_RE = re.compile(r"https?://[^\s<>)\]]+")
_BOT_TOKEN_IN_URL_RE = re.compile(r"(bot)\d+:[A-Za-z0-9_-]{20,}")
_TG_CMD_MENTION_RE = re.compile(r"^(/[^\s@]+)@([A-Za-z0-9_]{3,})(?=\s|$)")

INTERVIEW_DEBOUNCE_SECONDS = 3.5
LONG_REPORT_THRESHOLD = 3800

# 启动时自动注册到 Telegram 左下角 "/" 菜单（9 个精简可点击选项）
TELEGRAM_BOT_COMMANDS = [
    {"command": "news", "description": "立即生成今日 AI 科技早报"},
    {"command": "deals", "description": "按需拉取一次社区羊毛与优惠"},
    {"command": "cat", "description": "派赛博流浪猫去冷门角落拾荒"},
    {"command": "debate", "description": "反算法回音室 3 回合爆破对线"},
    {"command": "interview", "description": "双模式技术面试助手（压力面/引导面/传简历与语音）"},
    {"command": "memory", "description": "查看 Eva 的独立记忆本"},
    {"command": "clear", "description": "清空当前短期对话（记忆不丢）"},
    {"command": "status", "description": "查看运行状态与今日调用额度"},
    {"command": "help", "description": "查看极简使用说明"},
]


def normalize_telegram_command(text: str, bot_username: str = "") -> str:
    """剥离 Telegram 菜单自动附带的 @BotUsername 后缀（如 /deals@MyBot -> /deals）"""
    s = (text or "").strip()
    if not s.startswith("/"):
        return s
    m = _TG_CMD_MENTION_RE.match(s)
    if not m:
        return s
    if bot_username and m.group(2).lower() != bot_username.lower():
        return s
    return m.group(1) + s[m.end() :]


def sanitize_for_telegram(text: str, strip_dsml_fn: Callable[[str], str] | None = None) -> str:
    """清除 DSML 与生硬 Markdown 符号，同时完整保留可点击裸链接（供日常闲聊与降级兜底）"""
    cleaned = (strip_dsml_fn(text) if strip_dsml_fn else (text or "")).replace("\r\n", "\n")
    cleaned = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r"\1 \2", cleaned)

    urls: list[str] = []
    cleaned = _URL_RE.sub(lambda m: (urls.append(m.group(0)) or f"\x00URL{len(urls) - 1}\x00"), cleaned)

    cleaned = re.sub(r"```[a-zA-Z0-9_-]*\n?", "", cleaned).replace("```", "")
    cleaned = re.sub(r"`([^`\n]+)`", r"\1", cleaned)
    cleaned = re.sub(r"(?m)^\s*#{1,6}\s+", "", cleaned)
    cleaned = re.sub(r"(?m)^\s*>\s?", "", cleaned)
    cleaned = re.sub(r"(?m)^\s*[-*_]{3,}\s*$", "", cleaned)
    cleaned = re.sub(r"\*\*(.+?)\*\*", r"\1", cleaned, flags=re.S)
    cleaned = re.sub(r"__(.+?)__", r"\1", cleaned, flags=re.S)
    cleaned = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"\1", cleaned)
    cleaned = re.sub(r"(?m)^\s*[*+]\s+", "- ", cleaned)

    for idx, url in enumerate(urls):
        cleaned = cleaned.replace(f"\x00URL{idx}\x00", url)
    return re.sub(r"\n{3,}", "\n\n", cleaned).strip()


def _markdown_to_telegram_html(text: str, strip_dsml_fn: Callable[[str], str] | None = None) -> str:
    """将技术面试中的代码块、行内代码与加粗安全转换为 Telegram HTML（其余文本严格 html.escape）"""
    cleaned = (strip_dsml_fn(text) if strip_dsml_fn else (text or "")).replace("\r\n", "\n").replace("\x00", "")

    pre_blocks: list[str] = []

    def _hold_pre(m: re.Match) -> str:
        body = html.escape(m.group(2).strip("\n"))
        pre_blocks.append(f"<pre><code>{body}</code></pre>")
        return f"\x00PRE{len(pre_blocks) - 1}\x00"

    cleaned = re.sub(r"```([^\n]*)\n?([\s\S]*?)```", _hold_pre, cleaned)

    code_blocks: list[str] = []

    def _hold_code(m: re.Match) -> str:
        code_blocks.append(f"<code>{html.escape(m.group(1))}</code>")
        return f"\x00CODE{len(code_blocks) - 1}\x00"

    cleaned = re.sub(r"`([^`\n]+)`", _hold_code, cleaned)

    cleaned = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r"\1 \2", cleaned)
    cleaned = html.escape(cleaned, quote=False)

    cleaned = re.sub(r"(?m)^\s*#{1,6}\s+([^\x00\n]+)$", r"<b>\1</b>", cleaned)
    # 严禁 <b> 跨 <pre> 占位符产生非法嵌套 <b><pre>...</pre></b>
    cleaned = re.sub(r"\*\*((?:(?!\x00PRE\d+\x00)[\s\S])+?)\*\*", r"<b>\1</b>", cleaned)
    cleaned = re.sub(r"(?m)^\s*[*+]\s+", "- ", cleaned)

    def _restore(m: re.Match) -> str:
        kind, idx = m.group(1), int(m.group(2))
        return code_blocks[idx] if kind == "CODE" else pre_blocks[idx]

    cleaned = re.sub(r"\x00(CODE|PRE)(\d+)\x00", _restore, cleaned)
    return re.sub(r"\n{3,}", "\n\n", cleaned).strip()


def _open_fence_at(text: str) -> str | None:
    open_fence: str | None = None
    for line in (text or "").splitlines():
        s = line.strip()
        if s.startswith("```"):
            open_fence = None if open_fence is not None else s
    return open_fence


def split_telegram_chunks(text: str, limit: int = 4000, *, preserve_fences: bool = False) -> list[str]:
    text = (text or "").strip()
    if not text or len(text) <= limit:
        return [text] if text else []
    chunks: list[str] = []
    remaining = text
    while len(remaining) > limit:
        cut = remaining.rfind("\n\n", 0, limit)
        if cut < limit // 3:
            cut = remaining.rfind("\n", 0, limit)
        if cut < limit // 3:
            cut = limit
        head = remaining[:cut].rstrip()
        tail = remaining[cut:].lstrip()
        if preserve_fences:
            fence = _open_fence_at(head)
            if fence is not None:
                head = f"{head}\n```"
                tail = f"{fence}\n{tail}" if tail else ""
        chunks.append(head)
        remaining = tail
    if remaining:
        chunks.append(remaining)
    return chunks


def extract_forwarded_context(msg: dict) -> str:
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
    elif isinstance(msg.get("forward_from_chat"), dict):
        ch = msg["forward_from_chat"]
        source_label = ch.get("title") or ch.get("username") or "Telegram 频道"

    urls = [
        str(ent["url"])
        for key in ("entities", "caption_entities")
        for ent in (msg.get(key) or [])
        if isinstance(ent, dict) and ent.get("type") == "text_link" and ent.get("url")
    ]
    parts = ([f"[转发自：{source_label}]"] if source_label else []) + (
        ["[内嵌链接：" + " , ".join(urls[:3]) + "]"] if urls else []
    )
    return "\n".join(parts)


def _is_telegram_400_error(err: Exception) -> bool:
    resp = getattr(err, "response", None)
    if getattr(resp, "status_code", None) == 400:
        return True
    low = str(err).lower()
    return "400" in low or "bad request" in low or "can't parse entities" in low


class TelegramBotAdapter:
    """零重型依赖（纯 httpx）Telegram 私聊适配器：白名单私聊 + 防拉群自退 + HTML 代码块渲染 + 面试输入防抖"""

    def __init__(
        self,
        *,
        bot_token: str,
        allowed_user_ids: set[int],
        push_chat_id: int | None,
        agent,
        stream_download_bytes: Callable[..., Awaitable[bytes | None]],
        detect_image_mime: Callable[[bytes], str | None],
        detect_asr_audio_format: Callable[[bytes], tuple[str, str] | None],
        transcribe_audio_deepseek: Callable[..., Awaitable[str]],
        strip_dsml: Callable[[str], str],
        decode_audio_to_wav_sync: Callable[[bytes, str], bytes | None] | None = None,
        max_image_bytes: int = 8 * 1024 * 1024,
        max_audio_bytes: int = 8 * 1024 * 1024,
        max_doc_bytes: int = MAX_DOC_BYTES,
        debounce_seconds: float = INTERVIEW_DEBOUNCE_SECONDS,
    ):
        self.bot_token = bot_token.strip()
        self.api_base = f"https://api.telegram.org/bot{self.bot_token}"
        self.file_base = f"https://api.telegram.org/file/bot{self.bot_token}"
        self.allowed_user_ids = set(allowed_user_ids)
        self.push_chat_id = push_chat_id or (sorted(self.allowed_user_ids)[0] if self.allowed_user_ids else None)
        self.agent = agent

        self._stream_download_bytes = stream_download_bytes
        self._detect_image_mime = detect_image_mime
        self._detect_asr_audio_format = detect_asr_audio_format
        self._transcribe_audio_deepseek = transcribe_audio_deepseek
        self._strip_dsml = strip_dsml
        self._decode_audio_to_wav = decode_audio_to_wav_sync
        self.max_image_bytes = max_image_bytes
        self.max_audio_bytes = max_audio_bytes
        self.max_doc_bytes = max_doc_bytes
        self.debounce_seconds = max(0.0, float(debounce_seconds))

        self._offset = 0
        self._client: httpx.AsyncClient | None = None
        self._bot_username = ""
        self._inflight: set[asyncio.Task] = set()
        self._debounce_buf: dict[int, list[str]] = {}
        self._debounce_tasks: dict[int, asyncio.Task] = {}
        self._debounce_meta: dict[int, tuple[float, int] | None] = {}
        self._user_dispatch_locks: dict[int, asyncio.Lock] = {}

    def _redact(self, err: object) -> str:
        msg = str(err)
        if self.bot_token:
            msg = msg.replace(self.bot_token, "<BOT_TOKEN>")
        return _BOT_TOKEN_IN_URL_RE.sub(r"\1<REDACTED>", msg)

    def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=45)
        return self._client

    def _agent_in_interview(self, uid: str) -> bool:
        fn = getattr(self.agent, "is_in_interview", None)
        return bool(fn(uid)) if callable(fn) else False

    async def api_post(self, method: str, payload: dict) -> dict:
        r = await self._get_client().post(f"{self.api_base}/{method}", json=payload)
        r.raise_for_status()
        return r.json()

    async def api_post_multipart(self, method: str, data: dict, files: dict) -> dict:
        r = await self._get_client().post(f"{self.api_base}/{method}", data=data, files=files)
        r.raise_for_status()
        return r.json()

    async def register_bot_commands(self) -> bool:
        """向 Telegram 注册精简命令菜单（让高频功能变成左下角可点选项）"""
        try:
            await self.api_post("setMyCommands", {"commands": TELEGRAM_BOT_COMMANDS})
            return True
        except Exception as e:
            print(f"[TG INIT WARN] setMyCommands 失败：{self._redact(e)}")
            return False

    async def send_text(self, chat_id: int, text: str, *, use_html: bool = False) -> bool:
        if not use_html:
            chunks = split_telegram_chunks(sanitize_for_telegram(text, self._strip_dsml), limit=4000)
            for chunk in chunks:
                await self.api_post("sendMessage", {"chat_id": chat_id, "text": chunk, "disable_web_page_preview": False})
            return bool(chunks)

        raw_chunks = split_telegram_chunks((text or "").strip(), limit=LONG_REPORT_THRESHOLD, preserve_fences=True)
        if not raw_chunks:
            return False
        for raw_chunk in raw_chunks:
            html_chunk = _markdown_to_telegram_html(raw_chunk, self._strip_dsml)
            if not html_chunk:
                continue
            if len(html_chunk) > 4090 and len(raw_chunk) > 120:
                half_limit = max(120, len(raw_chunk) // 2)
                sub_chunks = split_telegram_chunks(raw_chunk, limit=half_limit, preserve_fences=True)
                if len(sub_chunks) > 1:
                    for sub in sub_chunks:
                        await self.send_text(chat_id, sub, use_html=True)
                    continue
            try:
                await self.api_post(
                    "sendMessage",
                    {
                        "chat_id": chat_id,
                        "text": html_chunk,
                        "parse_mode": "HTML",
                        "disable_web_page_preview": False,
                    },
                )
            except Exception as e:
                if not _is_telegram_400_error(e):
                    raise
                print(f"[TG HTML FALLBACK] HTML 解析被拒，已自动降级纯文本重发：{self._redact(e)}")
                plain_chunk = sanitize_for_telegram(raw_chunk, self._strip_dsml)
                if plain_chunk:
                    await self.api_post(
                        "sendMessage",
                        {"chat_id": chat_id, "text": plain_chunk, "disable_web_page_preview": False},
                    )
        return True

    async def send_document(self, chat_id: int, filename: str, content_bytes: bytes, caption: str = "") -> bool:
        if not content_bytes:
            return False
        data: dict[str, str] = {"chat_id": str(chat_id)}
        if caption:
            data["caption"] = caption[:900]
        files = {"document": (filename, content_bytes, "text/markdown; charset=utf-8")}
        try:
            await self.api_post_multipart("sendDocument", data=data, files=files)
            return True
        except Exception as e:
            print(f"[TG DOC SEND ERR] {self._redact(e)}")
            return False

    async def _send_reply_smart(self, chat_id: int, reply: str, *, use_html: bool) -> bool:
        text = (reply or "").strip()
        if not text:
            return False
        if use_html and len(text) > LONG_REPORT_THRESHOLD:
            cut = text.rfind("\n\n", 0, 1400)
            if cut < 400:
                cut = text.rfind("\n", 0, 1400)
            if cut < 400:
                cut = 1200
            head_part = text[:cut].rstrip()
            tail_part = text[cut:].lstrip()
            open_fence = _open_fence_at(head_part)
            if open_fence is not None:
                head_part = f"{head_part}\n```"
                tail_part = f"{open_fence}\n{tail_part}" if tail_part else ""
            preview = head_part + "\n\n…（完整逐题复盘与高分示范改写篇幅较长，已生成下方 `.md` 报告附件）"
            await self.send_text(chat_id, preview, use_html=True)
            date_tag = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=8)).strftime("%Y%m%d")
            fname = f"interview_report_{date_tag}.md"
            if await self.send_document(chat_id, fname, text.encode("utf-8"), caption="完整技术面试终审与改写报告"):
                return True
            return await self.send_text(chat_id, tail_part, use_html=True)
        return await self.send_text(chat_id, text, use_html=use_html)

    async def push_to_owner(self, text: str) -> bool:
        if self.push_chat_id is None:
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
            fpath = ((info.get("result") or {}).get("file_path") or "").strip()
            if not fpath:
                return None, ""
            data = await self._stream_download_bytes(self._get_client(), f"{self.file_base}/{fpath.lstrip('/')}", max_bytes)
            return data, Path(fpath).name
        except Exception as e:
            print(f"[TG FILE ERR] {self._redact(e)}")
            return None, ""

    @staticmethod
    def _has_any_media(msg: dict) -> bool:
        return bool(msg.get("photo") or msg.get("document") or msg.get("voice") or msg.get("audio"))

    async def _extract_media(self, msg: dict) -> tuple[list[str], int, list[str], int, list[tuple[str, str, bytes]], int]:
        image_urls: list[str] = []
        failed_images = 0
        voice_texts: list[str] = []
        failed_voices = 0
        documents: list[tuple[str, str, bytes]] = []
        failed_docs = 0

        img_file_id = ""
        photos = msg.get("photo")
        doc_obj = msg.get("document") if isinstance(msg.get("document"), dict) else None
        doc_mime = str((doc_obj or {}).get("mime_type") or "").lower()
        doc_name = str((doc_obj or {}).get("file_name") or "").strip()

        if isinstance(photos, list) and photos:
            img_file_id = str((photos[-1] or {}).get("file_id") or "")
        elif doc_obj is not None and doc_mime.startswith("image/"):
            img_file_id = str(doc_obj.get("file_id") or "")

        if img_file_id:
            img_bytes, _ = await self._download_tg_file(img_file_id, self.max_image_bytes)
            mime = self._detect_image_mime(img_bytes) if img_bytes else None
            if img_bytes and mime:
                image_urls.append(f"data:{mime};base64,{base64.b64encode(img_bytes).decode('ascii')}")
            else:
                failed_images += 1

        if doc_obj is not None and not doc_mime.startswith("image/") and doc_obj.get("file_id"):
            if is_supported_document(doc_name, doc_mime):
                raw_bytes, dl_name = await self._download_tg_file(str(doc_obj["file_id"]), self.max_doc_bytes)
                if raw_bytes:
                    documents.append((doc_name or dl_name or "document", doc_mime, raw_bytes))
                else:
                    failed_docs += 1
            else:
                documents.append((doc_name or "unknown", doc_mime, b"unsupported"))

        voice_obj = msg.get("voice") or msg.get("audio")
        if isinstance(voice_obj, dict) and voice_obj.get("file_id"):
            aud_bytes, dl_name = await self._download_tg_file(str(voice_obj["file_id"]), self.max_audio_bytes)
            native = self._detect_asr_audio_format(aud_bytes) if aud_bytes else None
            if aud_bytes and not native and self._decode_audio_to_wav is not None:
                ext_hint = Path(str(voice_obj.get("file_name") or dl_name or ".mp3")).suffix.lower() or ".mp3"
                wav_bytes = await asyncio.to_thread(self._decode_audio_to_wav, aud_bytes, ext_hint)
                if wav_bytes:
                    aud_bytes = wav_bytes
                    native = ("voice.wav", "audio/wav")
            if aud_bytes and native:
                try:
                    txt = await self._transcribe_audio_deepseek(self._get_client(), aud_bytes, native[0], native[1])
                    if txt:
                        voice_texts.append(txt)
                    else:
                        failed_voices += 1
                except Exception as e:
                    print(f"[TG ASR ERR] {self._redact(e)}")
                    failed_voices += 1
            else:
                failed_voices += 1

        return image_urls, failed_images, voice_texts, failed_voices, documents, failed_docs

    def _track_task(self, task: asyncio.Task) -> asyncio.Task:
        self._inflight.add(task)

        def _done(t: asyncio.Task):
            self._inflight.discard(t)
            if t.cancelled():
                return
            try:
                exc = t.exception()
            except Exception:
                return
            if exc is not None:
                print(f"[TG TASK ERR] {type(exc).__name__}: {self._redact(exc)}")

        task.add_done_callback(_done)
        return task

    def _get_dispatch_lock(self, sender_int: int) -> asyncio.Lock:
        lock = self._user_dispatch_locks.get(sender_int)
        if lock is None:
            lock = asyncio.Lock()
            self._user_dispatch_locks[sender_int] = lock
        return lock

    def _agent_interview_token(self, uid: str) -> tuple[float, int] | None:
        fn = getattr(self.agent, "get_interview_token", None)
        if not callable(fn):
            return None
        try:
            return fn(uid)
        except Exception:
            return None

    def _pop_pending_debounce(self, sender_int: int) -> str:
        task = self._debounce_tasks.pop(sender_int, None)
        if task is not None and not task.done():
            task.cancel()
        self._debounce_meta.pop(sender_int, None)
        parts = self._debounce_buf.pop(sender_int, [])
        return "\n".join(p for p in parts if p).strip()

    async def _flush_debounced_after(self, sender_int: int, chat_int: int):
        try:
            await asyncio.sleep(self.debounce_seconds)
        except asyncio.CancelledError:
            return
        self._debounce_tasks.pop(sender_int, None)
        expected_token = self._debounce_meta.pop(sender_int, None)
        parts = self._debounce_buf.pop(sender_int, [])
        merged = "\n".join(p for p in parts if p).strip()
        if not merged:
            return
        await self._dispatch_to_agent(
            sender_int,
            chat_int,
            merged,
            merged,
            msg=None,
            expected_interview_token=expected_token,
        )

    async def _dispatch_to_agent(
        self,
        sender_int: int,
        chat_int: int,
        raw_text: str,
        full_text: str,
        *,
        msg: dict | None,
        flushed_draft: str = "",
        expected_interview_token: tuple[float, int] | None = None,
    ):
        uid = f"tg:{sender_int}"
        async with self._get_dispatch_lock(sender_int):
            if expected_interview_token is not None:
                current_token = self._agent_interview_token(uid)
                if current_token != expected_interview_token:
                    if current_token is None:
                        notice = "（你刚才在上一轮收尾瞬间发出的补充已收到，但本场面试刚刚结束交卷，未把该补充误送进日常闲聊。如需继续聊请直接发新消息或重新 /interview。）"
                    else:
                        notice = (
                            f"（上一轮已推进到第 {current_token[1]} 轮，你刚才的补充未自动当成新题完整答案提交，"
                            "避免误判。请看过当前新题后再继续作答。）"
                        )
                    try:
                        await self._send_reply_smart(chat_int, notice, use_html=False)
                    except Exception as e:
                        print(f"[TG SEND ERR] {self._redact(e)}")
                    return

            was_interview = self._agent_in_interview(uid)
            use_html = bool(was_interview or (raw_text or "").strip().lower().startswith("/interview"))

            stop_typing = asyncio.Event()
            typing_task = asyncio.create_task(self._keep_typing(chat_int, stop_typing))
            try:
                if msg is not None:
                    img_urls, failed_imgs, voice_texts, failed_voices, docs, failed_docs = await self._extract_media(msg)
                else:
                    img_urls, failed_imgs, voice_texts, failed_voices, docs, failed_docs = [], 0, [], 0, [], 0

                extra_kw = {"flushed_draft": flushed_draft} if flushed_draft else {}
                reply = await self.agent.handle_message(
                    uid,
                    full_text,
                    image_data_urls=img_urls,
                    failed_images=failed_imgs,
                    voice_transcripts=voice_texts,
                    failed_voices=failed_voices,
                    documents=docs,
                    failed_documents=failed_docs,
                    **extra_kw,
                )
                if self._agent_in_interview(uid) or reply.startswith(
                    ("【简历已入档", "【目标 JD 已入档", "【技术面试助手", "【面试档案")
                ):
                    use_html = True
            except Exception as e:
                use_html = False
                if e.__class__.__name__ == "ApiGuardBlocked":
                    reply = f"啧，触发防空转安全阀了（{e}），歇两分钟再发。"
                else:
                    print(f"[TG CHAT ERR] {type(e).__name__}: {self._redact(e)}")
                    reply = f"接口刚遇到临时异常（{type(e).__name__}），稍后再试。"
            finally:
                stop_typing.set()
                typing_task.cancel()

        try:
            await self._send_reply_smart(chat_int, reply, use_html=use_html)
        except Exception as e:
            print(f"[TG SEND ERR] {self._redact(e)}")

    async def handle_update(self, update: dict):
        mcm = update.get("my_chat_member")
        if isinstance(mcm, dict):
            chat = mcm.get("chat") or {}
            status = str(((mcm.get("new_chat_member") or {}).get("status")) or "")
            if chat.get("type") != "private" and chat.get("id") is not None and status in ("member", "administrator"):
                try:
                    await self.api_post("leaveChat", {"chat_id": chat["id"]})
                except Exception as e:
                    print(f"[TG LEAVE ERR] {self._redact(e)}")
            return

        msg = update.get("message")
        if not isinstance(msg, dict):
            return
        chat = msg.get("chat") or {}
        sender = msg.get("from") or {}
        if chat.get("type") != "private" or chat.get("id") is None or sender.get("id") is None:
            if chat.get("type") in ("group", "supergroup") and chat.get("id") is not None:
                try:
                    await self.api_post("leaveChat", {"chat_id": chat["id"]})
                except Exception:
                    pass
            return

        sender_int, chat_int = int(sender["id"]), int(chat["id"])
        raw_text = normalize_telegram_command(msg.get("text") or msg.get("caption") or "", self._bot_username)

        if not self.allowed_user_ids:
            if raw_text and raw_text.split()[0] in ("/id", "/start"):
                try:
                    await self.send_text(
                        chat_int,
                        f"你的 Telegram 数字 ID 是：{sender_int}\n"
                        f"将其写入 .env 的 TELEGRAM_ALLOWED_USER_IDS={sender_int} 并重启即可。",
                    )
                except Exception as e:
                    print(f"[TG ID ERR] {self._redact(e)}")
            return

        if sender_int not in self.allowed_user_ids:
            print(f"[TG SECURITY] 拦截未授权用户 id={sender_int}")
            return

        if raw_text == "/id":
            try:
                await self.send_text(chat_int, f"你的已授权 Telegram ID：{sender_int}")
            except Exception as e:
                print(f"[TG ID ERR] {self._redact(e)}")
            return

        if self.push_chat_id is None:
            self.push_chat_id = chat_int

        uid = f"tg:{sender_int}"
        fwd_ctx = extract_forwarded_context(msg)
        if fwd_ctx:
            full_text = f"{raw_text}\n{fwd_ctx}".strip() if raw_text.startswith("/") else f"{fwd_ctx}\n{raw_text}".strip()
        else:
            full_text = raw_text
        has_media = self._has_any_media(msg)
        in_interview = self._agent_in_interview(uid)

        is_ctrl_phrase = (
            is_interview_stop_text(raw_text)
            or is_interview_next_text(raw_text)
            or is_interview_hint_text(raw_text)
        )

        # 面试活跃期纯文本非指令回答 -> 锁外 3.5 秒聚合防抖
        if (
            self.debounce_seconds > 0
            and in_interview
            and not has_media
            and bool(raw_text)
            and not raw_text.startswith("/")
            and not is_ctrl_phrase
        ):
            self._debounce_buf.setdefault(sender_int, []).append(full_text)
            self._debounce_meta.setdefault(sender_int, self._agent_interview_token(uid))
            prev_task = self._debounce_tasks.pop(sender_int, None)
            if prev_task is not None and not prev_task.done():
                prev_task.cancel()
            task = self._track_task(asyncio.create_task(self._flush_debounced_after(sender_int, chat_int)))
            self._debounce_tasks[sender_int] = task
            return

        # 收到指令或附件时，按智能冲刷规则处理防抖缓冲：
        # - /stop /hint 保留草稿到 flushed_draft
        # - 任意其他 /斜杠指令绝不把草稿拼在命令前，避免破坏命令识别
        # - 非命令（如语音/文档）可正常拼接草稿
        buffered = self._pop_pending_debounce(sender_int)
        flushed_draft = ""
        if buffered:
            low_raw = (raw_text or "").strip().lower()
            cmd_head = low_raw.split()[0] if low_raw.startswith("/") else ""
            if (
                cmd_head in ("/stop", "/hint")
                or is_interview_stop_text(raw_text)
                or is_interview_hint_text(raw_text)
            ):
                flushed_draft = buffered
            elif cmd_head or is_interview_next_text(raw_text):
                pass
            else:
                full_text = f"{buffered}\n{full_text}".strip() if full_text else buffered

        await self._dispatch_to_agent(
            sender_int,
            chat_int,
            raw_text,
            full_text,
            msg=msg,
            flushed_draft=flushed_draft,
        )

    async def run_forever(self):
        try:
            me = await self.api_post("getMe", {})
            self._bot_username = ((me.get("result") or {}).get("username")) or ""
        except Exception as e:
            print(f"[TG INIT WARN] getMe 异常：{self._redact(e)}")

        await self.register_bot_commands()
        label = f"{self.agent.name} (@{self._bot_username})" if self._bot_username else self.agent.name
        print(f"[READY:TG] {label} 已上线（白名单：{len(self.allowed_user_ids)} 人 | 菜单已注册）")

        owner_uid = lambda: f"tg:{self.push_chat_id}" if self.push_chat_id is not None else ""
        scheduler_task = asyncio.create_task(self.agent.scheduler_loop(owner_uid, self.push_to_owner))
        backoff = 2
        try:
            while True:
                try:
                    data = await self.api_post(
                        "getUpdates",
                        {"offset": self._offset, "timeout": 30, "allowed_updates": ["message", "my_chat_member"]},
                    )
                    backoff = 2
                    for upd in data.get("result") or []:
                        uid = int(upd.get("update_id") or 0)
                        if uid >= self._offset:
                            self._offset = uid + 1
                        self._track_task(asyncio.create_task(self.handle_update(upd)))
                except asyncio.CancelledError:
                    raise
                except Exception as e:
                    print(f"[TG POLL ERR] {self._redact(e)}，{backoff}s 后重试...")
                    await asyncio.sleep(backoff)
                    backoff = min(30, backoff * 2)
        finally:
            scheduler_task.cancel()
            for dtask in list(self._debounce_tasks.values()):
                dtask.cancel()
            self._debounce_tasks.clear()
            pending = [t for t in list(self._inflight) if not t.done()]
            if pending:
                try:
                    await asyncio.wait_for(asyncio.gather(*pending, return_exceptions=True), timeout=5.0)
                except asyncio.TimeoutError:
                    for t in pending:
                        if not t.done():
                            t.cancel()
            try:
                await asyncio.gather(scheduler_task, return_exceptions=True)
            except Exception:
                pass
            try:
                from core import drain_background_tasks

                await drain_background_tasks(timeout=3.0)
            except Exception:
                pass
            if self._client is not None:
                await self._client.aclose()
                self._client = None
