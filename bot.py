import asyncio
import base64
import logging
import os
import signal
import sys
import time
from collections import OrderedDict
from pathlib import Path

import httpx
from dotenv import load_dotenv
from openai import AsyncOpenAI

from core import (
    ApiGuardBlocked,
    ApiSafetyGuard,
    SoulAgent,
    decode_audio_to_wav_sync,
    detect_asr_audio_format,
    detect_image_mime,
    is_safe_public_url,
    load_json,
    pilk,
    redact_secrets,
    register_secret,
    safe_stream_download_bytes,
    sanitize_for_qq,
    stream_download_bytes,
    strip_dsml,
    transcribe_audio_deepseek,
)
from memory_rag import MemoryRAGStore
from telegram_adapter import TelegramBotAdapter

logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

try:
    import botpy
    from botpy.message import C2CMessage
except ImportError:
    botpy = None
    C2CMessage = object  # type: ignore

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(line_buffering=True)
    sys.stderr.reconfigure(line_buffering=True)

load_dotenv()


def _env_int(name: str, default: int, minimum: int) -> int:
    raw = os.getenv(name, "").strip()
    try:
        return max(minimum, int(raw)) if raw else max(minimum, default)
    except ValueError:
        return max(minimum, default)


def _parse_int_opt(raw: str) -> int | None:
    s = (raw or "").strip()
    if not s or not s.isascii():
        return None
    if s[0] == "-":
        if len(s) == 1 or not s[1:].isdigit():
            return None
    elif not s.isdigit():
        return None
    try:
        return int(s)
    except ValueError:
        return None


def _parse_int_set(raw: str) -> set[int]:
    out: set[int] = set()
    for p in (raw or "").split(","):
        v = _parse_int_opt(p)
        if v is not None:
            out.add(v)
    return out


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name, "").strip().lower()
    if not raw:
        return default
    if raw in ("1", "true", "yes", "on"):
        return True
    if raw in ("0", "false", "no", "off"):
        return False
    return default


def _split_csv(raw: str, lower: bool = False) -> list[str]:
    out = [x.strip() for x in (raw or "").split(",") if x.strip()]
    return [x.lower() for x in out] if lower else out


# === 精简配置（完全兼容既有 .env） ===
QQ_APPID = os.getenv("QQ_APPID", "").strip()
QQ_SECRET = os.getenv("QQ_SECRET", "").strip()
QQ_ALLOWED_OPENIDS = set(_split_csv(os.getenv("QQ_ALLOWED_OPENIDS", "")))
QQ_OWNER_OPENID = os.getenv("QQ_OWNER_OPENID", "").strip() or (
    next(iter(QQ_ALLOWED_OPENIDS)) if len(QQ_ALLOWED_OPENIDS) == 1 else ""
)
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_ALLOWED_USER_IDS = _parse_int_set(os.getenv("TELEGRAM_ALLOWED_USER_IDS", ""))
TELEGRAM_PUSH_CHAT_ID = _parse_int_opt(os.getenv("TELEGRAM_PUSH_CHAT_ID", ""))
TG_OWNER_UID = (
    f"tg:{TELEGRAM_PUSH_CHAT_ID}"
    if TELEGRAM_PUSH_CHAT_ID is not None
    else (f"tg:{sorted(TELEGRAM_ALLOWED_USER_IDS)[0]}" if len(TELEGRAM_ALLOWED_USER_IDS) == 1 else "")
)

LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.deepseek.com").strip() or "https://api.deepseek.com"
LLM_API_KEY = os.getenv("LLM_API_KEY", "").strip()
LLM_MODEL = os.getenv("LLM_MODEL", "deepseek-flash").strip() or "deepseek-flash"
LLM_MAX_TOKENS = _env_int("LLM_MAX_TOKENS", 2400, 600)
ASR_API_URL = os.getenv("ASR_API_URL", "https://api.deepseek.com/v1/tools/asr").strip() or "https://api.deepseek.com/v1/tools/asr"
ASR_API_KEY = os.getenv("ASR_API_KEY", "").strip() or LLM_API_KEY
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY", "").strip()

for _sec in (QQ_SECRET, TELEGRAM_BOT_TOKEN, LLM_API_KEY, ASR_API_KEY, TAVILY_API_KEY):
    register_secret(_sec)

BOT_NAME = os.getenv("BOT_NAME", "Una").strip() or "Una"
USER_NICKNAME = os.getenv("USER_NICKNAME", "你").strip() or "你"
EXTRA_PERSONA = os.getenv("EXTRA_PERSONA", "").strip()

EVA_NAME = os.getenv("EVA_NAME", "Eva").strip() or "Eva"
EVA_USER_NICKNAME = os.getenv("EVA_USER_NICKNAME", "").strip() or USER_NICKNAME
EVA_EXTRA_PERSONA = os.getenv("EVA_EXTRA_PERSONA", "").strip()
EVA_NEWS_TIME = os.getenv("EVA_NEWS_TIME", "08:00").strip()
EVA_CAT_ENABLED = _env_bool("EVA_CAT_ENABLED", True)
EVA_DEBATE_AMBUSH = _env_bool("EVA_DEBATE_AMBUSH", True)

AI_NEWS_FEEDS = _split_csv(os.getenv("AI_NEWS_FEEDS", ""))
RSS_FEEDS = _split_csv(os.getenv("RSS_FEEDS", ""))
DEAL_KEYWORDS = _split_csv(os.getenv("DEAL_KEYWORDS", ""), lower=True)

def _resolve_data_dir(raw: str | None = None) -> Path:
    val = (os.getenv("DATA_DIR", "") if raw is None else raw).strip()
    return Path(val).expanduser() if val else (Path(__file__).resolve().parent / "data")


DATA_DIR = _resolve_data_dir()
DATA_DIR.mkdir(parents=True, exist_ok=True)
STARTED_AT = time.time()

MAX_IMAGES_PER_MSG = 3
MAX_IMAGE_BYTES = 8 * 1024 * 1024
MAX_VOICES_PER_MSG = 2
MAX_AUDIO_BYTES = 8 * 1024 * 1024

RAW_ATTACHMENTS_CACHE: OrderedDict[str, list] = OrderedDict()
SEEN_MSG_IDS: OrderedDict[str, float] = OrderedDict()

api_guard = ApiSafetyGuard(
    max_per_min=_env_int("API_MAX_CALLS_PER_MIN", 20, 5),
    max_per_day=_env_int("API_MAX_CALLS_PER_DAY", 300, 50),
)
llm_client = AsyncOpenAI(api_key=LLM_API_KEY, base_url=LLM_BASE_URL)


async def safe_chat_completion(**kwargs):
    ok, reason = api_guard.check_allowed("LLM")
    if not ok:
        raise ApiGuardBlocked(reason)
    kwargs.setdefault("max_tokens", LLM_MAX_TOKENS)
    kwargs.setdefault("timeout", 45)
    try:
        resp = await llm_client.chat.completions.create(**kwargs)
        choices = getattr(resp, "choices", None)
        if not choices or getattr(choices[0], "message", None) is None:
            raise RuntimeError("LLM returned empty choices")
        api_guard.record_success()
        return resp
    except Exception as e:
        api_guard.record_error(e)
        raise


async def transcribe_audio(client: httpx.AsyncClient, audio_bytes: bytes, filename: str, mime_type: str) -> str:
    return await transcribe_audio_deepseek(
        client, audio_bytes, filename, mime_type, asr_url=ASR_API_URL, asr_key=ASR_API_KEY, api_guard=api_guard
    )


# === 双独立记忆库（100% 沿用现有 memories.db & eva_memories.db） ===
una_rag = MemoryRAGStore(DATA_DIR / "memories.db", bot_name=BOT_NAME, user_nickname=USER_NICKNAME)
una_rag.migrate_from_legacy_json(load_json(DATA_DIR / "memory.json", {}))
eva_rag = MemoryRAGStore(DATA_DIR / "eva_memories.db", bot_name=EVA_NAME, user_nickname=EVA_USER_NICKNAME)

una_agent = SoulAgent(
    soul_kind="una",
    name=BOT_NAME,
    sister_name=EVA_NAME,
    user_nickname=USER_NICKNAME,
    extra_persona=EXTRA_PERSONA,
    rag=una_rag,
    sister_rag=eva_rag,
    state_file=DATA_DIR / "memory.json",
    llm_model=LLM_MODEL,
    safe_chat_completion=safe_chat_completion,
    api_guard=api_guard,
    tavily_key=TAVILY_API_KEY,
    ai_news_feeds=AI_NEWS_FEEDS,
    deal_rss_feeds=RSS_FEEDS,
    deal_keywords=DEAL_KEYWORDS,
    news_time_str="",
    started_at=STARTED_AT,
    owner_user_id=QQ_OWNER_OPENID,
    sister_owner_user_id=TG_OWNER_UID,
    allowed_user_ids=QQ_ALLOWED_OPENIDS,
)

eva_agent = SoulAgent(
    soul_kind="eva",
    name=EVA_NAME,
    sister_name=BOT_NAME,
    user_nickname=EVA_USER_NICKNAME,
    extra_persona=EVA_EXTRA_PERSONA,
    rag=eva_rag,
    sister_rag=una_rag,
    state_file=DATA_DIR / "eva_state.json",
    llm_model=LLM_MODEL,
    safe_chat_completion=safe_chat_completion,
    api_guard=api_guard,
    tavily_key=TAVILY_API_KEY,
    ai_news_feeds=AI_NEWS_FEEDS,
    deal_rss_feeds=RSS_FEEDS,
    deal_keywords=DEAL_KEYWORDS,
    news_time_str=EVA_NEWS_TIME,
    cat_enabled=EVA_CAT_ENABLED,
    debate_ambush_enabled=EVA_DEBATE_AMBUSH,
    started_at=STARTED_AT,
    owner_user_id=TG_OWNER_UID,
    sister_owner_user_id=QQ_OWNER_OPENID,
    allowed_user_ids={f"tg:{i}" for i in TELEGRAM_ALLOWED_USER_IDS},
)


# === QQ 原始附件缓存与多模态解析 ===
def patch_botpy_voice_attachments():
    if botpy is None or getattr(C2CMessage, "_una_msg_patched", False):
        return
    orig_init = C2CMessage.__init__

    def _patched_init(self, *args, **kwargs):
        orig_init(self, *args, **kwargs)
        try:
            payload = next((c for c in (*args, *kwargs.values()) if isinstance(c, dict) and "attachments" in c), None)
            if payload is not None:
                msg_id = str(getattr(self, "id", "") or payload.get("id") or "")
                raw_atts = payload.get("attachments")
                if msg_id and isinstance(raw_atts, list) and raw_atts:
                    RAW_ATTACHMENTS_CACHE[msg_id] = raw_atts
                    while len(RAW_ATTACHMENTS_CACHE) > 100:
                        RAW_ATTACHMENTS_CACHE.popitem(last=False)
        except Exception:
            pass

    C2CMessage.__init__ = _patched_init
    C2CMessage._una_msg_patched = True


patch_botpy_voice_attachments()


def _field(obj, key: str, default=""):
    val = obj.get(key, default) if isinstance(obj, dict) else getattr(obj, key, default)
    return default if val is None else val


def _norm_url(raw: str) -> str:
    raw = (raw or "").strip()
    if not raw:
        return ""
    url = ("https:" + raw) if raw.startswith("//") else (raw if raw.startswith(("http://", "https://")) else "https://" + raw.lstrip("/"))
    return url if is_safe_public_url(url) else ""


def _is_voice_att(att) -> bool:
    ctype = str(_field(att, "content_type")).strip().lower()
    fname = str(_field(att, "filename")).strip().lower()
    return (
        ctype == "voice"
        or ctype.startswith("audio/")
        or bool(str(_field(att, "voice_wav_url")).strip() or str(_field(att, "asr_refer_text")).strip())
        or fname.endswith((".silk", ".slk", ".amr", ".wav", ".ogg", ".opus", ".mp3", ".m4a"))
    )


async def extract_qq_media(message) -> tuple[list[str], int, list[str], int]:
    msg_id = str(getattr(message, "id", "") or "")
    atts = RAW_ATTACHMENTS_CACHE.get(msg_id) or getattr(message, "attachments", None) or []
    if not atts:
        return [], 0, [], 0

    images: list[str] = []
    voices: list[str] = []
    failed_img = failed_voice = 0
    ua = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) Chrome/126.0 Safari/537.36"}

    async with httpx.AsyncClient(timeout=30, follow_redirects=False, headers=ua) as client:
        for att in atts:
            if _is_voice_att(att):
                if len(voices) >= MAX_VOICES_PER_MSG:
                    continue
                wav_url = _norm_url(str(_field(att, "voice_wav_url")))
                raw_url = _norm_url(str(_field(att, "url")))
                qq_asr = str(_field(att, "asr_refer_text")).strip()
                fname = str(_field(att, "filename")).strip()
                payload = None
                for u in (x for x in (wav_url, raw_url) if x):
                    try:
                        data = await safe_stream_download_bytes(client, u, MAX_AUDIO_BYTES)
                        if not data:
                            continue
                        fmt = detect_asr_audio_format(data)
                        if fmt:
                            payload = (data, fmt[0], fmt[1])
                            break
                        wav = await asyncio.to_thread(decode_audio_to_wav_sync, data, Path(fname).suffix.lower() or ".silk")
                        if wav:
                            payload = (wav, "voice.wav", "audio/wav")
                            break
                    except Exception:
                        pass
                text = ""
                if payload is not None:
                    try:
                        text = await transcribe_audio(client, payload[0], payload[1], payload[2])
                    except Exception as e:
                        print(f"[VOICE ASR ERR] {redact_secrets(e)}")
                text = text or qq_asr
                if text:
                    voices.append(text)
                else:
                    failed_voice += 1
            else:
                if len(images) >= MAX_IMAGES_PER_MSG:
                    continue
                ctype = str(_field(att, "content_type")).strip().lower()
                fname = str(_field(att, "filename")).strip().lower()
                if ctype and not ctype.startswith("image/") and ctype != "application/octet-stream" and not fname.endswith((".png", ".jpg", ".jpeg", ".gif", ".webp")):
                    continue
                url = _norm_url(str(_field(att, "url")))
                if not url:
                    continue
                try:
                    data = await safe_stream_download_bytes(client, url, MAX_IMAGE_BYTES)
                    mime = detect_image_mime(data) if data else None
                    if data and mime:
                        images.append(f"data:{mime};base64,{base64.b64encode(data).decode('ascii')}")
                    else:
                        failed_img += 1
                except Exception:
                    failed_img += 1
    return images, failed_img, voices, failed_voice


def build_telegram_adapter() -> TelegramBotAdapter:
    return TelegramBotAdapter(
        bot_token=TELEGRAM_BOT_TOKEN,
        allowed_user_ids=TELEGRAM_ALLOWED_USER_IDS,
        push_chat_id=TELEGRAM_PUSH_CHAT_ID,
        agent=eva_agent,
        stream_download_bytes=stream_download_bytes,
        detect_image_mime=detect_image_mime,
        detect_asr_audio_format=detect_asr_audio_format,
        transcribe_audio_deepseek=transcribe_audio,
        strip_dsml=strip_dsml,
        decode_audio_to_wav_sync=decode_audio_to_wav_sync,
        max_image_bytes=MAX_IMAGE_BYTES,
        max_audio_bytes=MAX_AUDIO_BYTES,
    )


if botpy is not None:

    class CompanionBotClient(botpy.Client):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self._tg_task: asyncio.Task | None = None
            self._ingress_locks: OrderedDict[str, asyncio.Lock] = OrderedDict()

        def _get_ingress_lock(self, uid: str) -> asyncio.Lock:
            lock = self._ingress_locks.get(uid)
            if lock is None:
                lock = asyncio.Lock()
                self._ingress_locks[uid] = lock
                while len(self._ingress_locks) > 256:
                    oldest_k, oldest_v = next(iter(self._ingress_locks.items()))
                    if oldest_v.locked():
                        break
                    self._ingress_locks.pop(oldest_k, None)
            else:
                self._ingress_locks.move_to_end(uid)
            return lock

        async def on_ready(self):
            silk_mode = "pilk就绪" if pilk is not None else "仅WAV"
            print(f"[READY:QQ] {BOT_NAME} ({self.robot.name}) 已上线（模型：{LLM_MODEL} | 语音：{silk_mode}）")
            if TELEGRAM_BOT_TOKEN and self._tg_task is None:
                self._tg_task = asyncio.create_task(build_telegram_adapter().run_forever())

                def _on_tg_done(t: asyncio.Task):
                    if t.cancelled():
                        return
                    try:
                        exc = t.exception()
                    except Exception:
                        return
                    if exc is not None:
                        print(f"[TG TASK ERR] {type(exc).__name__}: {redact_secrets(exc)}")

                self._tg_task.add_done_callback(_on_tg_done)

        async def on_c2c_message_create(self, message: C2CMessage):
            uid = message.author.user_openid
            if QQ_ALLOWED_OPENIDS and uid not in QQ_ALLOWED_OPENIDS:
                print(f"[QQ SECURITY] 拦截未授权用户 openid={str(uid)[:8]}...")
                return
            msg_id = str(getattr(message, "id", "") or "")
            if msg_id:
                if msg_id in SEEN_MSG_IDS:
                    return
                SEEN_MSG_IDS[msg_id] = time.time()
                while len(SEEN_MSG_IDS) > 500:
                    SEEN_MSG_IDS.popitem(last=False)
            try:
                async with self._get_ingress_lock(uid):
                    imgs, f_img, voices, f_voice = await extract_qq_media(message)
                    reply = await una_agent.handle_message(
                        uid,
                        message.content or "",
                        image_data_urls=imgs,
                        failed_images=f_img,
                        voice_transcripts=voices,
                        failed_voices=f_voice,
                    )
            except ApiGuardBlocked as e:
                reply = f"{USER_NICKNAME}，{BOT_NAME}刚刚触发了防空转保护（{e}），稍等一会再聊好不好？"
            except Exception as e:
                print(f"[QQ CHAT ERR] {type(e).__name__}: {redact_secrets(e)}")
                reply = f"抱歉，{USER_NICKNAME}……{BOT_NAME}刚刚有点恍神了（{type(e).__name__}），再说一遍好吗？"
            finally:
                if msg_id:
                    RAW_ATTACHMENTS_CACHE.pop(msg_id, None)

            clean_content = sanitize_for_qq(reply) or f"{BOT_NAME}刚刚整理思路卡了一下，再发一次好吗？"
            try:
                await message._api.post_c2c_message(
                    openid=uid,
                    msg_type=0,
                    msg_id=message.id,
                    msg_seq=int(time.time() * 1000) % 100000000,
                    content=clean_content,
                )
            except Exception as e:
                print(f"[QQ SEND ERR] {type(e).__name__}: {redact_secrets(e)}")


async def _run_telegram_with_signals():
    """在 POSIX/Docker PID 1 下响应 SIGTERM/SIGINT，优雅排空在途任务并关闭 SQLite/httpx"""
    task = asyncio.create_task(build_telegram_adapter().run_forever())
    loop = asyncio.get_running_loop()
    for sig_name in ("SIGTERM", "SIGINT"):
        sig = getattr(signal, sig_name, None)
        if sig is not None:
            try:
                loop.add_signal_handler(sig, task.cancel)
            except (NotImplementedError, RuntimeError):
                pass
    try:
        await task
    except asyncio.CancelledError:
        print("[SHUTDOWN] 收到终止信号，已优雅收尾退出。")


def main():
    has_qq = bool(QQ_APPID and QQ_SECRET)
    has_tg = bool(TELEGRAM_BOT_TOKEN)
    if not has_qq and not has_tg:
        raise SystemExit("缺少 QQ_APPID/QQ_SECRET 或 TELEGRAM_BOT_TOKEN，请先配置 .env。")
    if not LLM_API_KEY or not LLM_API_KEY.isascii():
        raise SystemExit("缺少有效的 ASCII 格式 LLM_API_KEY（请检查 .env，勿保留中文占位符）。")

    if has_qq:
        if botpy is None:
            raise SystemExit("已配置 QQ 通道但未安装 qq-botpy，请执行 pip install qq-botpy。")
        client = CompanionBotClient(intents=botpy.Intents(public_messages=True))
        client.run(appid=QQ_APPID, secret=QQ_SECRET)
    else:
        asyncio.run(_run_telegram_with_signals())


if __name__ == "__main__":
    main()
