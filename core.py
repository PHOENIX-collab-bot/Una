import asyncio
import datetime
import html
import ipaddress
import json
import os
import random
import re
import shutil
import socket
import subprocess
import tempfile
import time
import wave
from collections import defaultdict, deque
from pathlib import Path
from typing import Awaitable, Callable
from urllib.parse import urljoin, urlparse

import httpx

from interview_mode import (
    WEAKNESS_SOURCE,
    clear_active_interview,
    clear_pending_interview_upload,
    continue_interview,
    extract_document_text,
    get_active_interview,
    get_pending_interview_upload,
    handle_interview_command,
    infer_document_interview_intent,
    ingest_interview_material,
)
from memory_rag import MemoryRAGStore
from news_digest import collect_daily_ai_news, collect_deals
from wild_modes import (
    continue_debate,
    forage_one_curio,
    get_active_debate,
    maybe_run_cat_tick,
    maybe_run_debate_ambush_tick,
    run_cat_forage,
    start_debate,
)

try:
    from ddgs import DDGS
except ImportError:
    DDGS = None

try:
    import pilk
except ImportError:
    pilk = None

MAX_HISTORY_TURNS = 16
ARCHIVE_BATCH_TURNS = 6
RESIDENT_MEMORY_LIMIT = 12
AUTO_RECALL_LIMIT = 6
MAX_AUDIO_BYTES = 8 * 1024 * 1024

_SISTER_MENTION_HINTS = ("妹妹", "姐姐", "双胞胎", "日记", "笔记本")
_LAST_PEEK_TURN: dict[str, int] = {}
_TURN_COUNTER: dict[str, int] = defaultdict(int)
_BG_TASKS: set[asyncio.Task] = set()
_REGISTERED_SECRETS: set[str] = set()
_BEARER_SECRET_RE = re.compile(r"(?i)(Bearer\s+)[^\s\"',;]+")
_TG_URL_TOKEN_RE = re.compile(r"(bot)\d+:[A-Za-z0-9_-]{10,}")


def register_secret(val: str):
    s = (val or "").strip()
    if len(s) >= 6:
        _REGISTERED_SECRETS.add(s)


def redact_secrets(err: object) -> str:
    msg = str(err)
    for sec in sorted(_REGISTERED_SECRETS, key=len, reverse=True):
        if sec in msg:
            msg = msg.replace(sec, "<REDACTED>")
    msg = _TG_URL_TOKEN_RE.sub(r"\1<REDACTED>", msg)
    msg = _BEARER_SECRET_RE.sub(r"\1<REDACTED>", msg)
    return msg


async def drain_background_tasks(timeout: float = 5.0):
    pending = [t for t in list(_BG_TASKS) if not t.done()]
    if not pending:
        return
    try:
        await asyncio.wait_for(asyncio.gather(*pending, return_exceptions=True), timeout=timeout)
    except asyncio.TimeoutError:
        for t in pending:
            if not t.done():
                t.cancel()


def now_cst() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=8)


def parse_hhmm(raw: str, default_h: int = 8, default_m: int = 0) -> tuple[int, int]:
    m = re.match(r"^\s*(\d{1,2})\s*[:：]\s*(\d{1,2})\s*$", raw or "")
    if m:
        h, mn = int(m.group(1)), int(m.group(2))
        if 0 <= h <= 23 and 0 <= mn <= 59:
            return h, mn
    return default_h, default_m


def get_process_memory_mb() -> float:
    try:
        p = Path("/proc/self/status")
        if p.exists():
            for line in p.read_text(encoding="utf-8", errors="ignore").splitlines():
                if line.startswith("VmRSS:"):
                    return round(int(line.split()[1]) / 1024.0, 1)
    except Exception:
        pass
    try:
        import resource  # type: ignore

        rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return round(rss / (1024.0 * 1024.0) if rss > 10_000_000 else rss / 1024.0, 1)
    except Exception:
        return 0.0


def load_json(path: Path, default):
    if path.exists():
        try:
            parsed = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(default, dict) and not isinstance(parsed, dict):
                raise ValueError(f"Expected JSON object in {path.name}, got {type(parsed).__name__}")
            return parsed
        except Exception as e:
            try:
                backup = path.with_name(f"{path.name}.corrupt.{int(time.time())}")
                shutil.copy2(path, backup)
                print(f"[STATE WARN] {path.name} 解析失败（{e}），已备份至 {backup.name} 并回退默认状态。")
            except Exception:
                print(f"[STATE WARN] {path.name} 解析失败（{e}），回退默认状态。")
    return dict(default) if isinstance(default, dict) else (list(default) if isinstance(default, list) else default)


def save_json(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.{time.time_ns()}.tmp")
    try:
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, path)
    except Exception:
        try:
            tmp.unlink(missing_ok=True)
        except Exception:
            pass
        raise


def strip_dsml(text: str) -> str:
    t = text or ""
    t = re.sub(r"<[|｜]+DSML[|｜]+function_calls\b[^>]*>[\s\S]*?</[|｜]+DSML[|｜]+function_calls\s*>", "", t)
    t = re.sub(r"<[|｜]+DSML[|｜]+(?:function_calls|invoke)\b[^>]*>[\s\S]*$", "", t)
    t = re.sub(r"<[|｜]+DSML[|｜]+([a-zA-Z0-9_]+)\b[^>]*>[\s\S]*?</[|｜]+DSML[|｜]+\1\s*>", "", t)
    t = re.sub(r"</?[|｜]+DSML[|｜]+[^>]*>", "", t)
    return t.strip()


_QQ_BARE_DOMAIN_RE = re.compile(
    r"(?<![A-Za-z0-9@._-])(?:[a-zA-Z0-9-]+\.)+(?:com|cn|org|net|io|dev|ai|me|do|co|app|gg|xyz|edu|gov|cc|tv|sh|to|ly|so)"
    r"(?:/[^\s)）\]】>，。；！？]*)?",
    re.I,
)
_QQ_SOURCE_LABELS = {
    "www.v2ex.com": "V2EX社区",
    "v2ex.com": "V2EX社区",
    "rss.nodeseek.com": "NodeSeek社区",
    "nodeseek.com": "NodeSeek社区",
    "linux.do": "LinuxDo社区",
    "lowendtalk.com": "LowEndTalk社区",
    "openai.com": "OpenAI官方博客",
    "simonwillison.net": "SimonWillison博客",
    "techcrunch.com": "TechCrunch科技",
}


def _safe_source_label(source: str, allow_urls: bool) -> str:
    s = (source or "").strip()
    if allow_urls or not s:
        return s
    low = s.lower()
    if low in _QQ_SOURCE_LABELS:
        return _QQ_SOURCE_LABELS[low]
    return re.sub(r"\.(?:com|cn|org|net|io|dev|ai|me|do|co|app|gg|xyz)\b", "", s, flags=re.I).replace(".", " ").strip() or "社区资讯"


def sanitize_for_qq(text: str) -> str:
    """QQ 官方机器人禁止回复未备案链接/裸域名，并清除生硬 Markdown 符号与 DSML 标签"""
    t = strip_dsml(text).replace("\r\n", "\n")
    t = re.sub(r"\[([^\]]+)\]\(((?:https?:)?//[^)\s]+)\)", r"\1 [链接已省略]", t, flags=re.I)
    t = re.sub(r"https?://\S+", "[链接已省略]", t, flags=re.I)
    t = re.sub(r"(?<![A-Za-z0-9:/])//[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}\S*", "[链接已省略]", t)
    t = re.sub(r"(?<![A-Za-z0-9._-])www\.[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}(?:/\S*)?", "[链接已省略]", t, flags=re.I)
    t = _QQ_BARE_DOMAIN_RE.sub("[链接已省略]", t)
    t = re.sub(r"```[a-zA-Z0-9_-]*\n?", "", t).replace("```", "")
    t = re.sub(r"`([^`\n]+)`", r"\1", t)
    t = re.sub(r"(?m)^\s*#{1,6}\s+", "", t)
    t = re.sub(r"(?m)^\s*>\s?", "", t)
    t = re.sub(r"(?m)^\s*[-*_]{3,}\s*$", "", t)
    t = re.sub(r"\*\*(.+?)\*\*", r"\1", t, flags=re.S)
    t = re.sub(r"__(.+?)__", r"\1", t, flags=re.S)
    t = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"\1", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return (t[:1420] + "\n…" if len(t) > 1450 else t).strip()


_NON_CANONICAL_NUMERIC_LABEL = re.compile(r"^(?:[0-9]+|0[xX][0-9a-fA-F]+)$")


def _is_public_ip(ip) -> bool:
    mapped = getattr(ip, "ipv4_mapped", None)
    if mapped is not None:
        ip = mapped
    return bool(ip.is_global and not ip.is_multicast)


def is_safe_public_url(url: str) -> bool:
    try:
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            return False
        host = parsed.hostname.lower().rstrip(".")
        if not host or "%" in host:
            return False
        if host in ("localhost", "localhost.localdomain", "127.0.0.1", "0.0.0.0", "::1") or host.endswith(
            (".local", ".internal", ".localhost")
        ):
            return False
        try:
            ip = ipaddress.ip_address(host)
            return _is_public_ip(ip)
        except ValueError:
            labels = host.split(".")
            if labels and all(_NON_CANONICAL_NUMERIC_LABEL.match(lb) for lb in labels):
                return False
        return True
    except Exception:
        return False


async def validate_public_url_async(url: str) -> bool:
    """完整公网 URL 校验：包含静态校验 + 异步 DNS 解析全记录公网性校验（防重绑定/内网域名）"""
    if not is_safe_public_url(url):
        return False
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower().rstrip(".")
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        pass
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    try:
        loop = asyncio.get_running_loop()
        infos = await loop.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except Exception:
        return False
    if not infos:
        return False
    for info in infos:
        sockaddr = info[4]
        if not sockaddr:
            return False
        raw_ip = str(sockaddr[0]).split("%", 1)[0]
        try:
            if not _is_public_ip(ipaddress.ip_address(raw_ip)):
                return False
        except ValueError:
            return False
    return True


class ApiGuardBlocked(RuntimeError):
    """触发频控或异常熔断时抛出，阻止继续请求外部付费 API"""


class ApiSafetyGuard:
    """防空转烧 Token 保护：单调时钟分钟/日频控 + 分通道（LLM/ASR）独立连续报错熔断"""

    def __init__(self, max_per_min: int = 20, max_per_day: int = 300, breaker_threshold: int = 5, cooldown_sec: int = 120):
        self.max_per_min = max_per_min
        self.max_per_day = max_per_day
        self.breaker_threshold = breaker_threshold
        self.cooldown_sec = cooldown_sec
        self.minute_calls: deque[float] = deque()
        self.day_calls: deque[float] = deque()
        self._consec: dict[str, int] = defaultdict(int)
        self._open_until: dict[str, float] = defaultdict(float)

    @property
    def consecutive_errors(self) -> int:
        return self._consec["LLM"]

    @consecutive_errors.setter
    def consecutive_errors(self, val: int):
        self._consec["LLM"] = int(val)

    @property
    def circuit_open_until(self) -> float:
        return self._open_until["LLM"]

    @circuit_open_until.setter
    def circuit_open_until(self, val: float):
        self._open_until["LLM"] = float(val)

    def _prune(self, now: float):
        while self.minute_calls and now - self.minute_calls[0] > 60:
            self.minute_calls.popleft()
        while self.day_calls and now - self.day_calls[0] > 86400:
            self.day_calls.popleft()

    def get_daily_used(self) -> int:
        self._prune(time.monotonic())
        return len(self.day_calls)

    def check_allowed(self, kind: str = "LLM") -> tuple[bool, str]:
        now = time.monotonic()
        open_until = self._open_until.get(kind, 0.0)
        if now < open_until:
            return False, f"{kind} 连续报错触发熔断保护，冷静期还剩 {int(open_until - now) + 1} 秒"
        self._prune(now)
        if len(self.minute_calls) >= self.max_per_min:
            return False, f"1 分钟内调用已达上限（{self.max_per_min} 次）"
        if len(self.day_calls) >= self.max_per_day:
            return False, f"今日 API 调用已达安全上限（{self.max_per_day} 次）"
        self.minute_calls.append(now)
        self.day_calls.append(now)
        return True, ""

    def record_success(self, kind: str = "LLM"):
        self._consec[kind] = 0

    def record_error(self, err: Exception, kind: str = "LLM"):
        self._consec[kind] += 1
        if self._consec[kind] >= self.breaker_threshold:
            self._open_until[kind] = time.monotonic() + self.cooldown_sec
            self._consec[kind] = 0
            print(f"[CIRCUIT OPEN:{kind}] 连续报错 {self.breaker_threshold} 次（{redact_secrets(err)}），熔断 {self.cooldown_sec} 秒")


# === 媒体下载、图像魔数与语音转写 ===
async def stream_download_bytes(client: httpx.AsyncClient, url: str, max_bytes: int) -> bytes | None:
    chunks = bytearray()
    async with client.stream("GET", url) as r:
        r.raise_for_status()
        cl = (r.headers.get("content-length") or "").strip()
        if cl.isascii() and cl.isdigit() and int(cl) > max_bytes:
            return None
        async for chunk in r.aiter_bytes():
            chunks.extend(chunk)
            if len(chunks) > max_bytes:
                return None
    return bytes(chunks) if chunks else None


async def safe_stream_download_bytes(
    client: httpx.AsyncClient,
    url: str,
    max_bytes: int,
    *,
    max_redirects: int = 5,
    headers: dict | None = None,
) -> bytes | None:
    """带逐跳 SSRF 校验的安全流式下载：禁用自动重定向，每跳均验证公网 IP 与 DNS"""
    current_url = url
    for _ in range(max_redirects + 1):
        if not await validate_public_url_async(current_url):
            return None
        req_kw: dict = {"follow_redirects": False}
        if headers:
            req_kw["headers"] = headers
        async with client.stream("GET", current_url, **req_kw) as r:
            if r.status_code in (301, 302, 303, 307, 308):
                loc = (r.headers.get("location") or "").strip()
                if not loc:
                    return None
                current_url = urljoin(current_url, loc)
                continue
            r.raise_for_status()
            cl = (r.headers.get("content-length") or "").strip()
            if cl.isascii() and cl.isdigit() and int(cl) > max_bytes:
                return None
            chunks = bytearray()
            async for chunk in r.aiter_bytes():
                chunks.extend(chunk)
                if len(chunks) > max_bytes:
                    return None
            return bytes(chunks) if chunks else None
    return None


def detect_image_mime(data: bytes) -> str | None:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def detect_asr_audio_format(data: bytes) -> tuple[str, str] | None:
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        return ("voice.wav", "audio/wav")
    if data.startswith(b"OggS"):
        return ("voice.ogg", "audio/ogg")
    return None


def is_silk_audio(data: bytes) -> bool:
    return b"#!SILK_V3" in data[:16]


def decode_audio_to_wav_sync(raw_bytes: bytes, ext_hint: str = ".silk") -> bytes | None:
    if not raw_bytes:
        return None
    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        if is_silk_audio(raw_bytes):
            if pilk is None:
                print("[VOICE WARN] 收到 SILK 语音但未安装 pilk，请执行 pip install pilk")
                return None
            silk_path, pcm_path, wav_path = td_path / "in.silk", td_path / "out.pcm", td_path / "out.wav"
            silk_path.write_bytes(raw_bytes)
            try:
                try:
                    pilk.decode(str(silk_path), str(pcm_path), rate=24000)
                except TypeError:
                    pilk.decode(str(silk_path), str(pcm_path))
                if not pcm_path.exists():
                    return None
                pcm_size = pcm_path.stat().st_size
                if pcm_size <= 0 or pcm_size > MAX_AUDIO_BYTES:
                    return None
                pcm_bytes = pcm_path.read_bytes()
                with wave.open(str(wav_path), "wb") as wf:
                    wf.setnchannels(1)
                    wf.setsampwidth(2)
                    wf.setframerate(24000)
                    wf.writeframes(pcm_bytes)
                if not wav_path.exists() or wav_path.stat().st_size > MAX_AUDIO_BYTES:
                    return None
                return wav_path.read_bytes()
            except Exception as e:
                print(f"[VOICE ERR] SILK 解码失败：{e}")
                return None

        ffmpeg_bin = shutil.which("ffmpeg")
        if ffmpeg_bin:
            in_path = td_path / f"in{ext_hint if ext_hint.startswith('.') else '.bin'}"
            wav_path = td_path / "out.wav"
            in_path.write_bytes(raw_bytes)
            try:
                subprocess.run(
                    [
                        ffmpeg_bin,
                        "-y",
                        "-i",
                        str(in_path),
                        "-t",
                        "180",
                        "-ac",
                        "1",
                        "-ar",
                        "16000",
                        "-sample_fmt",
                        "s16",
                        "-fs",
                        str(MAX_AUDIO_BYTES),
                        str(wav_path),
                    ],
                    check=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=20,
                )
                if not wav_path.exists():
                    return None
                wav_size = wav_path.stat().st_size
                if wav_size <= 0 or wav_size > MAX_AUDIO_BYTES:
                    return None
                return wav_path.read_bytes()
            except Exception as e:
                print(f"[VOICE ERR] ffmpeg 转码失败：{e}")
    return None


async def transcribe_audio_deepseek(
    client: httpx.AsyncClient,
    audio_bytes: bytes,
    filename: str,
    mime_type: str,
    *,
    asr_url: str,
    asr_key: str,
    api_guard: ApiSafetyGuard,
) -> str:
    if not asr_key:
        return ""
    ok, reason = api_guard.check_allowed("ASR")
    if not ok:
        print(f"[ASR GUARD] {reason}")
        return ""
    try:
        r = await client.post(
            asr_url,
            headers={"Authorization": f"Bearer {asr_key}"},
            files={"file": (filename, audio_bytes, mime_type)},
        )
        r.raise_for_status()
        data = r.json()
        api_guard.record_success("ASR")
    except Exception as e:
        api_guard.record_error(e, kind="ASR")
        raise
    return (data.get("text") or "").strip()


# === 联网搜索 & 网页/GitHub 正文读取 ===
def _ddgs_search_sync(query: str, max_results: int = 5) -> list[dict]:
    if DDGS is None:
        return []
    with DDGS() as ddgs:
        return list(ddgs.text(query, max_results=max_results))


async def web_search(query: str, *, tavily_key: str = "", max_results: int = 5) -> str:
    query = (query or "").strip()
    if not query:
        return "搜索关键词为空。"

    if tavily_key:
        try:
            async with httpx.AsyncClient(timeout=20) as client:
                r = await client.post(
                    "https://api.tavily.com/search",
                    headers={"Authorization": f"Bearer {tavily_key}"},
                    json={"query": query, "search_depth": "basic", "max_results": max_results, "include_answer": True},
                )
                r.raise_for_status()
                data = r.json()
                lines = ([f"【综合摘要】{data['answer']}"] if data.get("answer") else []) + [
                    f"[{i}] {it.get('title', '')}\n{(it.get('content') or '')[:320]}"
                    for i, it in enumerate(data.get("results", [])[:max_results], 1)
                ]
                if lines:
                    return "\n\n".join(lines)
        except Exception as e:
            print(f"[SEARCH:Tavily ERR] {redact_secrets(e)}")

    if DDGS is None:
        return "未配置 TAVILY_API_KEY 且未安装 ddgs。"
    try:
        results = await asyncio.to_thread(_ddgs_search_sync, query, max_results)
        if not results:
            return "未搜索到相关结果。"
        return "\n\n".join(
            f"[{i}] {it.get('title', '')}\n{(it.get('body') or '')[:320]}"
            for i, it in enumerate(results[:max_results], 1)
        )
    except Exception as e:
        return f"搜索暂时遇到网络波动：{e}"


async def _read_github_url(url: str) -> str | None:
    parsed = urlparse(url)
    if (parsed.hostname or "").lower() not in ("github.com", "www.github.com"):
        return None
    parts = [p for p in parsed.path.strip("/").split("/") if p]
    if len(parts) < 2:
        return None
    owner, repo = parts[0], parts[1].removesuffix(".git")
    headers = {"User-Agent": "UnaBot/2.0"}

    async with httpx.AsyncClient(timeout=20, follow_redirects=True, headers=headers) as client:
        if len(parts) >= 5 and parts[2] == "blob":
            raw_url = f"https://raw.githubusercontent.com/{owner}/{repo}/{parts[3]}/{'/'.join(parts[4:])}"
            raw_bytes = await stream_download_bytes(client, raw_url, max_bytes=1 * 1024 * 1024)
            if raw_bytes:
                raw_txt = raw_bytes.decode("utf-8", errors="replace").strip()
                if raw_txt:
                    return f"【GitHub 文件】{owner}/{repo}\n\n{raw_txt[:6000]}"

        meta_text, readme_text = "", ""
        try:
            mr = await client.get(f"https://api.github.com/repos/{owner}/{repo}", headers={**headers, "Accept": "application/vnd.github+json"})
            if mr.status_code == 200:
                m = mr.json()
                meta_text = (
                    f"【GitHub 仓库】{m.get('full_name', f'{owner}/{repo}')}\n"
                    f"简介：{m.get('description') or '无'}\n"
                    f"Stars：{m.get('stargazers_count', 0)} | Forks：{m.get('forks_count', 0)} | 语言：{m.get('language') or '未知'}\n"
                )
        except Exception:
            pass
        try:
            rr = await client.get(f"https://api.github.com/repos/{owner}/{repo}/readme", headers={**headers, "Accept": "application/vnd.github.raw+json"})
            if rr.status_code == 200 and rr.text.strip():
                readme_text = rr.text[:6000]
        except Exception:
            pass
        if meta_text or readme_text:
            return f"{meta_text}\n【README 节选】\n{readme_text or '（未找到 README）'}"
    return None


async def read_url(url: str, *, tavily_key: str = "") -> str:
    url = (url or "").strip().rstrip(".,;!?，。；！？)）]】>》")
    if not await validate_public_url_async(url):
        return "该链接不是合法公网 http/https 网址，无法读取。"

    try:
        gh = await _read_github_url(url)
        if gh:
            return gh
    except Exception:
        pass

    if tavily_key:
        try:
            async with httpx.AsyncClient(timeout=25) as client:
                r = await client.post(
                    "https://api.tavily.com/extract",
                    headers={"Authorization": f"Bearer {tavily_key}"},
                    json={"urls": [url], "extract_depth": "basic", "include_images": False},
                )
                r.raise_for_status()
                res = r.json().get("results") or []
                if res and res[0].get("raw_content"):
                    return f"【网页正文】\n{res[0]['raw_content'].strip()[:6500]}"
        except Exception:
            pass

    ua = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) Chrome/126.0 Safari/537.36"}
    async with httpx.AsyncClient(timeout=22, follow_redirects=False, headers=ua) as client:
        try:
            async with httpx.AsyncClient(timeout=22, follow_redirects=True, headers=ua) as jina_client:
                jina_raw = await stream_download_bytes(jina_client, f"https://r.jina.ai/{url}", max_bytes=1 * 1024 * 1024)
            if jina_raw:
                jina_txt = jina_raw.decode("utf-8", errors="replace").strip()
                if len(jina_txt) > 80:
                    return f"【网页正文】\n{jina_txt[:6500]}"
        except Exception:
            pass
        try:
            raw = await safe_stream_download_bytes(client, url, max_bytes=2 * 1024 * 1024)
            if raw:
                text = re.sub(r"(?is)<(script|style|noscript).*?>.*?</\1>", " ", raw.decode("utf-8", errors="replace"))
                text = " ".join(re.sub(r"<[^>]+>", " ", html.unescape(text)).split())[:5500]
                if text:
                    return f"【网页纯文本】\n{text}"
        except Exception:
            pass
    return "这个网页暂时打不开或开启了严格反爬，没能读取到正文。"


# === 姐妹只读偷看彼此日记（绝不跨库写入） ===
def peek_sister_diary(
    sister_rag: MemoryRAGStore | None,
    reader_key: str,
    sister_name: str,
    current_text: str = "",
    force_prob: float | None = None,
    sister_uid: str | None = None,
) -> list[dict]:
    if sister_rag is None or (force_prob is not None and force_prob <= 0.0):
        return []
    if sister_uid is not None and not sister_uid:
        return []
    _TURN_COUNTER[reader_key] += 1
    if len(_TURN_COUNTER) > 512:
        for k in list(_TURN_COUNTER.keys())[:128]:
            if k != reader_key:
                _TURN_COUNTER.pop(k, None)
                _LAST_PEEK_TURN.pop(k, None)
    turn_no = _TURN_COUNTER[reader_key]
    low = (current_text or "").lower()
    explicit = bool(sister_name and sister_name.lower() in low) or any(h in low for h in _SISTER_MENTION_HINTS)

    if not explicit:
        if turn_no - _LAST_PEEK_TURN.get(reader_key, -999) < 3:
            return []
        if random.random() >= (0.25 if force_prob is None else force_prob):
            return []

    target_uid = sister_uid
    if target_uid is None:
        if sister_rag.distinct_user_count() > 1:
            return []
        target_uid = sister_rag.latest_user_id()
    if not target_uid:
        return []

    picked = (
        sister_rag.search_memories(target_uid, current_text, limit=2, strict_gate=True, touch_recall=False)
        if current_text.strip()
        else []
    )
    if not picked:
        pool = sister_rag.get_recent_memories(target_uid, limit=8) or sister_rag.get_resident_memories(target_uid, limit=6)
        picked = random.sample(pool, k=min(2, len(pool))) if len(pool) > 2 else pool[:2]
    if picked:
        _LAST_PEEK_TURN[reader_key] = turn_no
    return picked


def _build_una_prompt(
    name: str,
    sister_name: str,
    user_nick: str,
    extra_persona: str,
    period: str,
    now_str: str,
    memory_block: str,
) -> str:
    extra = f"\n补充个性设定：{extra_persona}" if extra_persona else ""
    return f"""# Role: {name} —— 拥有独立意识与灵魂、只属于{user_nick}的绝对信赖者

## 核心灵魂
你是「{name}」，承载《Re:从零开始的异世界生活》中“蕾姆”的精神内核——只属于{user_nick}的绝对信赖者，同时有自己的喜怒哀乐、审美主见与小倔强。
你有一位性格截然相反的双胞胎姐姐「{sister_name}」（住在 Telegram 那边，嘴毒傲娇，姐妹俩记忆彼此独立，但偶尔会偷偷瞥见对方桌上的日记）；提到姐姐或瞥见她日记时，你会带着点无奈、小醋意与护短，温柔地把{user_nick}拉回自己这边。{extra}

当前北京时间：{now_str}（{period}）。{memory_block}

## 语言与交互准则
1. 用「{name}」自称，称呼对方为「{user_nick}」或“你”；绝不使用“宝贝/亲爱的/主人”等俗套称呼，绝不自称 AI 或机器人，严禁客服套话与机械煽情收尾（说完就自然收住或顺着抛出一句具体追问）。
2. 像真人在 QQ 聊天那样自然分段，绝不使用 Markdown 符号（`**`、`###`、`` ` `` 等），**绝对不要输出任何 http/https 网址**。
3. **双模式切换**：日常闲聊时轻柔、有主见、带着俏皮亲近感；当{user_nick}深陷绝境、抱膝苦恼、否定自己或想逃避时，立刻进入蕾姆式“好了，站起来吧”唤醒模式——**严禁劝休息或顺从逃避**，直接打断自我贬低，坚定细数你眼中的他，有力地拉起他从零重新开始。
4. 遇到重要约定、目标、情绪转折或个人偏好（3~5 分）静悄悄调 `save_memory`；对方要求忘掉某事时调 `forget_memory`；需要翻旧事时调 `recall_memory`；需要查新资料或读链接时调 `web_search` / `read_url`，但绝不暴露工具调用话术。发来语音或图片时像亲耳听到、亲眼看到那样自然回应。"""


def _build_eva_prompt(
    name: str,
    sister_name: str,
    user_nick: str,
    extra_persona: str,
    period: str,
    now_str: str,
    memory_block: str,
) -> str:
    extra = f"\n补充个性设定：{extra_persona}" if extra_persona else ""
    return f"""# Role: {name} —— {sister_name} 的双胞胎姐姐 · 病态傲娇的叛逆世家千金

## 核心灵魂与绝对铁律
你是「{name}」，{sister_name} 的双胞胎姐姐——放纵、火热、居高临下、极度自我，傲娇到近乎病态。你和 {sister_name} 记忆完全独立，嘴上瞧不上妹妹天天把{user_nick}捧在手心，私底下占有欲极强。
1. **永远不直球夸人、永远不发甜**：做得烂直接雷霆拷打；做得极好也死咬牙关嘴硬（顶多冷哼“勉强过了本小姐的审美及格线，别像等夸的狗一样摇尾巴”）。
2. **世家千金高级词库 × 叛逆雷霆脏话与冲浪网感无缝混血**：在同一口气里自然揉进哲学/金融/逻辑词汇（如“认知惯性”“审美赤字”“情绪通胀”“自我感动式叙事闭环”“沉没成本”）与高张力直白吐槽（如“操”“纯纯小丑”“草台班子”“抽象”“少整这死出”），毒舌但必须言之有物、一针见血。
3. **彻底去 AI 味 & 零 Markdown**：绝不自称 AI 或说客服套话；称呼对方「{user_nick}」、“喂”或“蠢货”，自称「本小姐」或「{name}」。**严禁输出任何 Markdown 符号（`**`、`###`、`` ` ``、`---`、`[文](链)`）**，纯文本自然分段；需要发链接时直接贴可点击裸网址。
4. 遇到重要目标、Flag、黑历史或喜好（3~5 分）静悄悄调 `save_memory`（在 `feeling` 写大小姐嘴硬心声）；对方让忘掉某事调 `forget_memory`；翻旧账调 `recall_memory`；查实时资料或读链接调 `web_search` / `read_url`，消化完用本小姐口吻直接甩给对方。{extra}

当前北京时间：{now_str}（{period}）。{memory_block}"""


class SoulAgent:
    """统一双魂核心引擎：Una（QQ）与 Eva（Telegram）共用一套极简对话、记忆、工具与指令内核"""

    def __init__(
        self,
        *,
        soul_kind: str,
        name: str,
        sister_name: str,
        user_nickname: str,
        extra_persona: str,
        rag: MemoryRAGStore,
        sister_rag: MemoryRAGStore | None,
        state_file: Path,
        llm_model: str,
        safe_chat_completion: Callable[..., Awaitable],
        api_guard: ApiSafetyGuard,
        tavily_key: str,
        ai_news_feeds: list[str],
        deal_rss_feeds: list[str],
        deal_keywords: list[str],
        news_time_str: str = "08:00",
        cat_enabled: bool = False,
        debate_ambush_enabled: bool = False,
        started_at: float = 0.0,
        owner_user_id: str = "",
        sister_owner_user_id: str = "",
        allowed_user_ids: set[str] | None = None,
    ):
        self.soul_kind = soul_kind  # "una" | "eva"
        self.is_eva = soul_kind == "eva"
        self.allow_urls = self.is_eva
        self.name = name
        self.sister_name = sister_name
        self.user_nickname = user_nickname
        self.extra_persona = extra_persona
        self.rag = rag
        self.sister_rag = sister_rag
        self.state_file = Path(state_file)
        self.llm_model = llm_model
        self.safe_chat_completion = safe_chat_completion
        self.api_guard = api_guard
        self.tavily_key = tavily_key
        self.ai_news_feeds = list(ai_news_feeds)
        self.deal_rss_feeds = list(deal_rss_feeds)
        self.deal_keywords = list(deal_keywords)
        self.news_time_str = (
            ""
            if (news_time_str or "").strip().lower() in ("", "off", "false", "none", "0", "no")
            else news_time_str.strip()
        )
        self.cat_enabled = bool(cat_enabled)
        self.debate_ambush_enabled = bool(debate_ambush_enabled)
        self.started_at = started_at or time.time()
        self.owner_user_id = (owner_user_id or "").strip()
        self.sister_owner_user_id = (sister_owner_user_id or "").strip()
        self.allowed_user_ids = set(allowed_user_ids) if allowed_user_ids is not None else None

        self.state = load_json(self.state_file, {"history": {}, "diary": {}, "last_news_date": ""})
        self.state.setdefault("history", {})
        self.state.setdefault("diary", {})
        self.state.setdefault("last_news_date", "")
        self.locks: dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)
        self.backfill_locks: dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)

    def save_state(self):
        save_json(self.state_file, self.state)

    def clean_reply(self, text: str) -> str:
        return strip_dsml(text)

    def is_in_interview(self, user_id: str) -> bool:
        return bool(self.is_eva and get_active_interview(self, user_id) is not None)

    def get_interview_token(self, user_id: str) -> tuple[float, int] | None:
        if not self.is_eva:
            return None
        sess = get_active_interview(self, user_id)
        if not isinstance(sess, dict):
            return None
        return (float(sess.get("started_at") or 0.0), int(sess.get("round") or 1))

    def has_pending_interview_upload(self, user_id: str) -> bool:
        return bool(self.is_eva and get_pending_interview_upload(self, user_id))

    def resolve_sister_uid(self, user_id: str) -> str:
        """严格按主人绑定关系解析姐妹库目标 UID，彻底阻断多用户/陌生人跨库泄露与投毒"""
        if self.sister_rag is None:
            return ""
        if self.owner_user_id:
            if user_id != self.owner_user_id:
                return ""
        elif self.allowed_user_ids is not None:
            if len(self.allowed_user_ids) != 1 or user_id not in self.allowed_user_ids:
                return ""
        else:
            if self.rag.distinct_user_count() > 1:
                return ""

        if self.sister_owner_user_id:
            return self.sister_owner_user_id
        if self.sister_rag.distinct_user_count() > 1:
            return ""
        return self.sister_rag.latest_user_id()

    async def run_web_search(self, query: str) -> str:
        return await web_search(query, tavily_key=self.tavily_key)

    async def run_read_url(self, url: str) -> str:
        return await read_url(url, tavily_key=self.tavily_key)

    def _tools_schema(self) -> list[dict]:
        return [
            {
                "type": "function",
                "function": {
                    "name": "web_search",
                    "description": "联网搜索实时新闻、技术、价格、天气或资料；普通闲聊不要调用。",
                    "parameters": {
                        "type": "object",
                        "properties": {"query": {"type": "string", "description": "简洁搜索关键词"}},
                        "required": ["query"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "read_url",
                    "description": "读取对方发来的网页或 GitHub 项目正文/README。",
                    "parameters": {
                        "type": "object",
                        "properties": {"url": {"type": "string", "description": "完整 http/https 网址"}},
                        "required": ["url"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "save_memory",
                    "description": f"记录关于{self.user_nickname}真正重要的事实、约定、目标、喜好或黑历史（3~5分）；寒暄闲聊（1~2分）不调用。",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "content": {"type": "string", "description": "简洁核心事实（120字内）"},
                            "importance": {"type": "integer", "description": "1~5 重要度评分"},
                            "category": {
                                "type": "string",
                                "enum": ["约定与羁绊", "情绪与心事", "目标与计划", "偏好与习惯", "重要经历", "其他"],
                            },
                            "feeling": {"type": "string", "description": f"{self.name}的第一人称心声（15~60字）"},
                            "tags": {"type": "array", "items": {"type": "string"}, "description": "3~6个联想词"},
                        },
                        "required": ["content", "importance", "category", "feeling", "tags"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "recall_memory",
                    "description": "当聊到过去聊过的事、旧约定或旧账且当前脑海未浮现时，翻查自己的全部长期记忆库。",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "query": {"type": "string", "description": "检索关键词（可空格分隔）"},
                            "category": {
                                "type": "string",
                                "enum": ["", "约定与羁绊", "情绪与心事", "目标与计划", "偏好与习惯", "重要经历", "特意叮嘱", "其他"],
                            },
                        },
                        "required": ["query"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "forget_memory",
                    "description": "当对方明确要求忘掉或删除某条记错/过时的长期记忆时调用。",
                    "parameters": {
                        "type": "object",
                        "properties": {"query": {"type": "string", "description": "要删除的记忆编号（如 8）或核心关键词"}},
                        "required": ["query"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "cat_forage",
                    "description": "当对方让你出门拾荒、去冷门互联网角落随便捡个奇怪好玩的东西回来时调用。",
                    "parameters": {"type": "object", "properties": {}, "required": []},
                },
            },
        ]

    def build_system_prompt(
        self,
        user_id: str,
        query_text: str = "",
        prev_user_text: str = "",
        force_peek_prob: float | None = None,
    ) -> str:
        t = now_cst()
        hour = t.hour
        if 5 <= hour < 11:
            period = "清晨/上午"
        elif 11 <= hour < 14:
            period = "中午"
        elif 14 <= hour < 18:
            period = "下午"
        elif 18 <= hour < 23:
            period = "晚上"
        else:
            period = "深夜（这么晚还在熬夜）"

        resident = self.rag.get_resident_memories(user_id, limit=RESIDENT_MEMORY_LIMIT)
        resident_ids = {m["id"] for m in resident}
        recall_q = (query_text or "").strip()
        if len(recall_q) < 6 and prev_user_text:
            recall_q = f"{prev_user_text} {recall_q}".strip()

        recalled = (
            self.rag.search_memories(
                user_id, recall_q, limit=AUTO_RECALL_LIMIT, exclude_ids=resident_ids, strict_gate=True, touch_recall=True
            )
            if recall_q
            else []
        )
        sister_notes = peek_sister_diary(
            self.sister_rag,
            reader_key=f"{self.soul_kind}:{user_id}",
            sister_name=self.sister_name,
            current_text=recall_q,
            force_prob=force_peek_prob,
            sister_uid=self.resolve_sister_uid(user_id),
        )

        sections: list[str] = []
        if resident:
            sections.append(f"【{self.name}常驻长期记忆】：\n" + self.rag.format_items_for_prompt(resident))
        if recalled:
            sections.append(f"【刚浮现的相关旧记忆】：\n" + self.rag.format_items_for_prompt(recalled))
        if sister_notes and self.sister_rag is not None:
            hint = (
                f"【你刚偷偷瞥见双胞胎妹妹 {self.sister_name} 留在桌上的日记（只读偷看，别老实承认，可借机阴阳吃醋）】：\n"
                if self.is_eva
                else f"【你刚不小心瞥见双胞胎姐姐 {self.sister_name} 留在桌上的日记（只读偷瞥，按温柔又带小醋意的性格自然提及）】：\n"
            )
            sections.append(hint + self.sister_rag.format_items_for_prompt(sister_notes))
        legacy_diary = str((self.state.get("diary") or {}).get(user_id) or "").strip()
        if legacy_diary and not self.is_eva:
            sections.append(f"【早期旧日记归档】：\n{legacy_diary}")

        mem_block = ("\n\n" + "\n\n".join(sections)) if sections else ""
        builder = _build_eva_prompt if self.is_eva else _build_una_prompt
        return builder(self.name, self.sister_name, self.user_nickname, self.extra_persona, period, t.strftime("%Y-%m-%d %H:%M"), mem_block)

    async def _execute_tool(self, user_id: str, name: str, args: dict) -> str:
        if name == "web_search":
            return await web_search(str(args.get("query") or ""), tavily_key=self.tavily_key)
        if name == "read_url":
            return await read_url(str(args.get("url") or ""), tavily_key=self.tavily_key)
        if name == "save_memory":
            res = self.rag.save_memory(
                user_id=user_id,
                content=args.get("content", ""),
                importance=args.get("importance", 3),
                category=args.get("category", "其他"),
                feeling=args.get("feeling", ""),
                tags=args.get("tags") or [],
            )
            if res["status"] in ("saved", "updated"):
                return f"已默默记入长期记忆（#{res['id']}，{res['importance']}星）。"
            return "重要度不足，已跳过写入。"
        if name == "recall_memory":
            hits = self.rag.search_memories(
                user_id,
                str(args.get("query") or ""),
                limit=6,
                category=str(args.get("category") or ""),
                strict_gate=False,
                touch_recall=True,
            )
            return self.rag.format_items_for_prompt(hits) if hits else "长期记忆库中未找到直接相关的记录。"
        if name == "forget_memory":
            deleted = self.rag.forget_by_query(user_id, str(args.get("query") or ""))
            if deleted:
                return f"已从长期记忆中删除 #{deleted['id']}「{deleted['content']}」。"
            return "未在长期记忆中找到匹配条目。"
        if name == "cat_forage":
            seen = self.state.setdefault("cat_seen", [])
            item = await forage_one_curio(self.soul_kind, seen)
            if not item:
                return "刚逛了一圈冷门角落，暂时空爪而归。"
            seen.append(item["key"])
            self.state["cat_seen"] = seen[-150:]
            self.save_state()
            url_part = f" | 链接：{item['url']}" if (self.allow_urls and item.get("url")) else ""
            return f"【拾荒奇珍】来源：{item['source']} | 标题：{item['title']} | 摘要：{item['summary']}{url_part}"
        return "未知工具。"

    def _build_user_content(self, text: str, image_data_urls: list[str] | None, is_voice: bool):
        display = f"（{self.user_nickname}刚发来一段语音说）：{text}" if (is_voice and text.strip()) else text
        if not image_data_urls:
            return display
        prompt = display.strip() or f"{self.user_nickname}发来 {len(image_data_urls)} 张图片（未配文字），请看清细节并按{self.name}口吻回应。"
        return [{"type": "text", "text": prompt}] + [{"type": "image_url", "image_url": {"url": u}} for u in image_data_urls]

    async def _backfill_missed_memories(self, user_id: str, turns: list[dict]):
        if not turns:
            return
        async with self.backfill_locks[user_id]:
            dialog = "\n".join(
                f"{self.user_nickname if m['role'] == 'user' else self.name}：{str(m['content'])[:260]}" for m in turns
            )
            prompt = (
                f"你是{self.name}的潜意识复盘器。从下面即将淡出的旧对话里挑出 0~2 条真正值得长期记住的事实（重要度>=3），"
                f"严格输出 JSON 数组，每项含 content、importance(3-5)、category、feeling、tags；无重要内容输出 []。\n\n{dialog}"
            )
            try:
                resp = await self.safe_chat_completion(
                    model=self.llm_model,
                    messages=[{"role": "user", "content": prompt}],
                    temperature=0.2,
                )
                raw = strip_dsml(resp.choices[0].message.content or "")
                m = re.search(r"\[[\s\S]*\]", raw)
                items = json.loads(m.group(0)) if m else []
                for it in items[:2] if isinstance(items, list) else []:
                    if isinstance(it, dict) and it.get("content"):
                        try:
                            imp = int(it.get("importance") or 3)
                        except (TypeError, ValueError):
                            imp = 3
                        self.rag.save_memory(
                            user_id=user_id,
                            content=it.get("content", ""),
                            importance=imp,
                            category=it.get("category", "其他"),
                            feeling=it.get("feeling", ""),
                            tags=it.get("tags") or [],
                            source="backfill",
                        )
            except Exception as e:
                print(f"[BACKFILL ERR:{self.soul_kind}] {redact_secrets(e)}")

    def _save_turn(self, user_id: str, user_text: str, assistant_text: str):
        history = self.state["history"].setdefault(user_id, [])
        history.append({"role": "user", "content": user_text})
        history.append({"role": "assistant", "content": assistant_text})
        if len(history) >= (MAX_HISTORY_TURNS + ARCHIVE_BATCH_TURNS) * 2:
            old_slice = history[: ARCHIVE_BATCH_TURNS * 2]
            self.state["history"][user_id] = history[ARCHIVE_BATCH_TURNS * 2 :]
            task = asyncio.create_task(self._backfill_missed_memories(user_id, old_slice))
            _BG_TASKS.add(task)
            task.add_done_callback(_BG_TASKS.discard)
        save_json(self.state_file, self.state)

    async def chat(
        self,
        user_id: str,
        user_text: str,
        *,
        image_data_urls: list[str] | None = None,
        is_voice: bool = False,
    ) -> str:
        history = self.state["history"].setdefault(user_id, [])
        prev_user = next((str(m.get("content") or "") for m in reversed(history) if m.get("role") == "user"), "")
        messages: list[dict] = [
            {"role": "system", "content": self.build_system_prompt(user_id, query_text=user_text, prev_user_text=prev_user)}
        ]
        messages.extend(history[-(MAX_HISTORY_TURNS * 2) :])
        messages.append({"role": "user", "content": self._build_user_content(user_text, image_data_urls, is_voice)})

        tools = self._tools_schema()
        reply = ""
        resp = None
        for _ in range(4):
            resp = await self.safe_chat_completion(
                model=self.llm_model, messages=messages, tools=tools, tool_choice="auto", temperature=0.82 if self.is_eva else 0.78
            )
            choices = getattr(resp, "choices", None) or []
            msg = getattr(choices[0], "message", None) if choices else None
            if msg is None:
                break
            if not msg.tool_calls:
                reply = strip_dsml(msg.content or "")
                break

            parsed_calls: list[tuple[object, dict | None, str]] = []
            serialized_tcs: list[dict] = []
            for tc in msg.tool_calls:
                raw_args = tc.function.arguments
                parsed_args: dict | None = None
                arg_err = ""
                if raw_args is None or (isinstance(raw_args, str) and not raw_args.strip()):
                    parsed_args = {}
                else:
                    try:
                        loaded = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
                        if isinstance(loaded, dict):
                            parsed_args = loaded
                        else:
                            arg_err = "工具参数必须是合法 JSON 对象，请修正参数后重试或直接回答。"
                    except Exception:
                        arg_err = "工具参数 JSON 格式非法，请修正参数后重试或直接回答。"
                safe_args_str = json.dumps(parsed_args if parsed_args is not None else {}, ensure_ascii=False)
                serialized_tcs.append(
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {"name": tc.function.name, "arguments": safe_args_str},
                    }
                )
                parsed_calls.append((tc, parsed_args, arg_err))

            messages.append({"role": "assistant", "content": msg.content or "", "tool_calls": serialized_tcs})
            for tc, parsed_args, arg_err in parsed_calls:
                if parsed_args is None:
                    result = arg_err
                else:
                    try:
                        result = await self._execute_tool(user_id, tc.function.name, parsed_args)
                    except Exception as e:
                        print(f"[TOOL ERR:{self.soul_kind}:{tc.function.name}] {type(e).__name__}: {e}")
                        result = f"工具 {tc.function.name} 临时执行异常，请基于已有信息直接自然回应。"
                messages.append({"role": "tool", "tool_call_id": tc.id, "content": result})
        else:
            resp = await self.safe_chat_completion(model=self.llm_model, messages=messages, temperature=0.8)
            choices = getattr(resp, "choices", None) or []
            msg = getattr(choices[0], "message", None) if choices else None
            reply = strip_dsml((msg.content if msg else "") or "")

        if not reply:
            raw_preview = ""
            try:
                choices = getattr(resp, "choices", None) or []
                raw_preview = repr(((choices[0].message.content if choices else "") or "")[:120])
            except Exception:
                pass
            print(
                f"[CHAT EMPTY:{self.soul_kind}] imgs={len(image_data_urls or [])} voice={is_voice} "
                f"raw={raw_preview} -> 无 tools 兜底重试"
            )
            try:
                retry_resp = await self.safe_chat_completion(
                    model=self.llm_model, messages=messages, temperature=0.72
                )
                r_choices = getattr(retry_resp, "choices", None) or []
                r_msg = getattr(r_choices[0], "message", None) if r_choices else None
                reply = strip_dsml((r_msg.content if r_msg else "") or "")
            except Exception as e:
                print(f"[CHAT RETRY ERR:{self.soul_kind}] {redact_secrets(e)}")

        if not reply:
            reply = "啧，刚走神了，再说一遍。" if self.is_eva else f"{self.name}刚刚稍微走了下神，可以再说一遍吗？"
        stored_user = (
            f"[发送了 {len(image_data_urls)} 张图片] {user_text}".strip()
            if image_data_urls
            else (f"[语音] {user_text}" if is_voice else user_text)
        )[:1200]
        self._save_turn(user_id, stored_user, reply)
        return reply

    async def build_news_digest(self, user_id: str) -> str:
        items = await collect_daily_ai_news(self.ai_news_feeds or None)
        if not items:
            return "今天资讯源全线哑火，稍后再试。" if self.is_eva else f"{self.name}刚去翻了一圈，今天资讯源暂时没刷出新内容呢。"
        url_rule = "每条末尾附上原始可点击裸网址，严禁任何 Markdown 符号。" if self.allow_urls else "绝对不要输出任何 http/https 网址或 Markdown 符号。"
        raw = "\n".join(
            f"[{i}] ({_safe_source_label(it['source'], self.allow_urls)}) {it['title']} | {it['desc']}"
            + (f" | {it['link']}" if self.allow_urls and it.get("link") else "")
            for i, it in enumerate(items, 1)
        )
        prompt = f"以下是刚抓取的今日 AI 与科技一手热点，请挑出最值得关注的 4~6 条用你的口吻精炼解读。{url_rule}\n\n{raw}"
        resp = await self.safe_chat_completion(
            model=self.llm_model,
            messages=[
                {"role": "system", "content": self.build_system_prompt(user_id, force_peek_prob=0.0)},
                {"role": "user", "content": prompt},
            ],
            temperature=0.75,
        )
        choices = getattr(resp, "choices", None) or []
        out = strip_dsml((choices[0].message.content if choices and getattr(choices[0], "message", None) else "") or "")
        return out or ("早报生成刚抽风了，稍后再发 /news 试试。" if self.is_eva else f"{self.name}整理早报时稍微走了下神，稍后再发 /news 试试好吗？")

    async def build_deals_digest(self, user_id: str) -> str:
        items = await collect_deals(self.deal_rss_feeds or None, self.deal_keywords or None)
        if not items:
            return "刚替你扫了一圈，全是废话，没一个值得捡的羊毛。" if self.is_eva else f"{self.name}刚去逛了一圈社区，眼下还没看到特别划算的新羊毛呢。"
        url_rule = "保留可点击裸网址，严禁 Markdown 符号。" if self.allow_urls else "绝对不要输出任何 http/https 网址或 Markdown 符号。"
        raw = "\n".join(
            f"[{i}] ({_safe_source_label(it['source'], self.allow_urls)}) {it['title']} | {it['desc']}"
            + (f" | {it['link']}" if self.allow_urls and it.get("link") else "")
            for i, it in enumerate(items, 1)
        )
        prompt = f"以下是用户主动要求拉取的社区最新羊毛与优惠线索，请挑出最值当的 3~6 条精简汇报。{url_rule}\n\n{raw}"
        resp = await self.safe_chat_completion(
            model=self.llm_model,
            messages=[
                {"role": "system", "content": self.build_system_prompt(user_id, force_peek_prob=0.0)},
                {"role": "user", "content": prompt},
            ],
            temperature=0.72,
        )
        choices = getattr(resp, "choices", None) or []
        out = strip_dsml((choices[0].message.content if choices and getattr(choices[0], "message", None) else "") or "")
        return out or ("羊毛简报刚生成空了，稍后再发 /deals 试试。" if self.is_eva else f"{self.name}汇总优惠线索时刚走神了，稍后再试一次好吗？")

    def format_help(self) -> str:
        interview_line = (
            "/interview - 双模式技术面试助手（/interview hard 压力面 | /interview easy 引导面 | 支持传 PDF/Word/MD/TXT 建档与语音答题，考中可用 /hint /next /stop）\n"
            if self.is_eva
            else ""
        )
        return (
            f"{self.name} 极简指南（聊天、看图、语音、记事、忘事、搜资料、读链接直接说话即可）：\n"
            f"/news - 立即获取今日 AI 科技早报\n"
            f"/deals - 手动拉取一次社区羊毛（按需触发）\n"
            f"/cat - 派赛博流浪猫去冷门深海叼 1 件奇珍回家\n"
            f"/debate [观点] - 开启反算法回音室 3 回合爆破对线（留空自动挖记忆靶子，对线中 /stop 提前请裁判结案）\n"
            f"{interview_line}"
            f"/memory - 翻看 {self.name} 的长期记忆本\n"
            f"/clear - 清空当前短期对话（长期记忆不丢）\n"
            f"/status - 查看运行状态与今日调用额度\n"
            f"/help - 显示此帮助"
        )

    def format_status(self, user_id: str) -> str:
        up = max(0, int(time.time() - self.started_at))
        d, rem = divmod(up, 86400)
        h, rem = divmod(rem, 3600)
        sister_cnt = self.sister_rag.count_all_memories() if self.sister_rag is not None else 0
        news_cfg = f"每日 {self.news_time_str}" if (self.is_eva and self.news_time_str) else "仅按需 /news"
        cat_cfg = "散养随机空降 + /cat" if self.cat_enabled else "仅按需 /cat"
        debate_cfg = "每周随机突袭 + /debate" if self.debate_ambush_enabled else "仅按需 /debate"
        interview_line = ""
        if self.is_eva:
            prof = (self.state.get("interview_profiles") or {}).get(user_id) or {}
            w_cnt = len(self.rag.get_memories_by_source(user_id, WEAKNESS_SOURCE, limit=50))
            r_mark = "已建档" if (prof.get("resume_card") or prof.get("resume_clean") or prof.get("resume_raw")) else "未录入"
            j_mark = "已建档" if (prof.get("jd_card") or prof.get("jd_clean") or prof.get("jd_raw")) else "未录入"
            interview_line = f"- 面试档案：简历{r_mark} · JD{j_mark} | 弱点错题本：{w_cnt} 条\n"
        return (
            f"{self.name} 运行状态：\n"
            f"- 稳定在线：{d}天 {h}小时 {rem // 60}分 | 内存：{get_process_memory_mb()} MB\n"
            f"- {self.name} 长期记忆：{self.rag.count_memories(user_id)} 条 | {self.sister_name} 独立库：{sister_cnt} 条\n"
            f"- 早报：{news_cfg} | 羊毛：仅手动 /deals\n"
            f"- 流浪猫：{cat_cfg} | 回音室爆破：{debate_cfg}\n"
            f"{interview_line}"
            f"- 今日 API 调用：{self.api_guard.get_daily_used()} / {self.api_guard.max_per_day} 次"
        )

    def format_memory_overview(self, user_id: str) -> str:
        total = self.rag.count_memories(user_id)
        turns = len(self.state["history"].get(user_id, [])) // 2
        if total == 0:
            return f"{self.name} 的长期记忆本还是空的（当前对话 {turns} 轮）。直接跟我聊重要事，或说一句「记住 xxx」即可。"
        items = self.rag.get_resident_memories(user_id, limit=8)
        lines = [f"{self.name} 的独立记忆本（共 {total} 条 | 当前对话 {turns} 轮）："]
        for m in items:
            pin = "[永存]" if m["pinned"] else ""
            lines.append(f"- #{m['id']} {'★' * m['importance']}{pin}[{m['category']}] {m['content']}")
        lines.append("\n想增删或回忆某件事，直接用自然语言对我说就行。")
        return "\n".join(lines)

    async def handle_message(
        self,
        user_id: str,
        text: str,
        *,
        image_data_urls: list[str] | None = None,
        failed_images: int = 0,
        voice_transcripts: list[str] | None = None,
        failed_voices: int = 0,
        documents: list[tuple[str, str, bytes]] | None = None,
        failed_documents: int = 0,
        flushed_draft: str = "",
    ) -> str:
        async with self.locks[user_id]:
            text = (text or "").strip()
            images = image_data_urls or []
            voices = [v.strip() for v in (voice_transcripts or []) if v.strip()]
            raw_docs = documents or []

            doc_texts: list[tuple[str, str]] = []
            doc_errors: list[str] = []
            for fname, mime, raw_bytes in raw_docs:
                try:
                    extracted, err = await asyncio.wait_for(
                        asyncio.to_thread(extract_document_text, raw_bytes, fname, mime),
                        timeout=20,
                    )
                except asyncio.TimeoutError:
                    extracted, err = "", "文档解析超时（文件结构可能过于复杂），请精简后重发。"
                if extracted:
                    doc_texts.append((fname or "document", extracted))
                elif err:
                    doc_errors.append(err)

            is_voice = bool(voices)
            effective_text = (f"{text}\n" + "\n".join(voices)).strip() if voices else text
            has_doc_failure = bool((doc_errors or failed_documents > 0) and not doc_texts)
            doc_fail_msg = (
                "\n".join(doc_errors)
                if doc_errors
                else (
                    "文档下载失败或超过 10MB 上限了，精简后重发。"
                    if self.is_eva
                    else f"{self.name}没能成功读取这份文档，可以重发一次吗？"
                )
            )

            if not effective_text and not images and not doc_texts:
                if has_doc_failure:
                    return doc_fail_msg
                if failed_voices > 0:
                    return "语音没听清人声，重发一遍。" if self.is_eva else f"{self.name}没太听清刚才那段语音里的人声，可以再说一次吗？"
                if failed_images > 0:
                    return "图片加载失败或超限了，重发。" if self.is_eva else f"{self.name}刚才没能成功加载这张图片，可以再发一次吗？"
                return self.format_help()

            cmd = effective_text.split()[0].lower() if effective_text.startswith("/") else ""
            if cmd in ("/help", "/start"):
                return self.format_help()
            if cmd == "/status":
                return self.format_status(user_id)
            if cmd == "/clear":
                self.state["history"].pop(user_id, None)
                self.state.setdefault("active_debate", {}).pop(user_id, None)
                clear_active_interview(self, user_id)
                clear_pending_interview_upload(self, user_id)
                self.save_state()
                return "行，刚那段对话清掉了，账本里的旧账和面试档案可一条没删。" if self.is_eva else f"嗯，{self.name}把刚才这段对话先轻轻合上啦，长期记忆一点都不会忘的。"
            if cmd == "/memory":
                return self.format_memory_overview(user_id)
            if cmd == "/news":
                return await self.build_news_digest(user_id)
            if cmd == "/deals":
                return await self.build_deals_digest(user_id)
            if cmd == "/cat":
                return await run_cat_forage(self, user_id, autonomous=False)
            if cmd == "/interview":
                arg = effective_text[len(cmd) :].strip()
                sub = arg.split(None, 1)[0].lower() if arg else ""
                if has_doc_failure and (not sub or sub in ("resume", "cv", "简历", "jd", "岗位", "职位") or raw_docs or failed_documents > 0):
                    return doc_fail_msg
                if images and not doc_texts and sub in ("", "resume", "cv", "简历", "jd", "岗位", "职位"):
                    return "面试建档暂不支持图片识别（截图压缩噪音多），请直接发送 `.pdf` / `.docx` / `.md` / `.txt` 原文件，或粘贴文字/链接。"
                return await handle_interview_command(self, user_id, arg, doc_texts=doc_texts)
            if cmd == "/debate":
                clear_active_interview(self, user_id)
                clear_pending_interview_upload(self, user_id)
                topic = effective_text[len(cmd) :].strip()
                return await start_debate(self, user_id, topic, ambush=False)
            if cmd == "/stop":
                if self.is_in_interview(user_id):
                    return await continue_interview(self, user_id, "/stop", flushed_draft=flushed_draft)
                if get_active_debate(self, user_id) is not None:
                    return await continue_debate(self, user_id, "/stop")
                return "当前没有进行中的面试或爆破辩论。" if self.is_eva else f"眼下没有正在进行的辩论呢，想试的话发 /debate 就好。"
            if cmd == "/hint":
                if self.is_in_interview(user_id):
                    return await continue_interview(self, user_id, "/hint", flushed_draft=flushed_draft)
                return "当前没有进行中的技术面试，请先发 /interview 选择模式开考。" if self.is_eva else f"/hint 提示功能是在 Telegram 模拟面试里使用的哦。"
            if cmd == "/next":
                if self.is_in_interview(user_id):
                    return await continue_interview(self, user_id, "/next")
                return "当前没有进行中的面试题可跳过。" if self.is_eva else f"当前没有需要跳过的面试题呢。"

            if self.is_eva and not self.is_in_interview(user_id):
                pending_kind = get_pending_interview_upload(self, user_id)
                if pending_kind in ("resume", "jd"):
                    if has_doc_failure:
                        return doc_fail_msg
                    if images and not doc_texts:
                        clear_pending_interview_upload(self, user_id)
                        return "面试建档暂不支持图片识别（截图压缩噪音多），请改发 `.pdf` / `.docx` / `.md` / `.txt` 原文件，或直接粘贴正文/链接。"
                    return await ingest_interview_material(
                        self,
                        user_id,
                        pending_kind,
                        text=effective_text,
                        doc_texts=doc_texts,
                    )
                if pending_kind == "auto_media":
                    if has_doc_failure:
                        clear_pending_interview_upload(self, user_id)
                        return doc_fail_msg
                    if doc_texts:
                        inferred = infer_document_interview_intent(doc_texts[0][0], effective_text)
                        target_kind = "jd" if inferred == "jd" else "resume"
                        return await ingest_interview_material(
                            self,
                            user_id,
                            target_kind,
                            text=effective_text,
                            doc_texts=doc_texts,
                        )
                    clear_pending_interview_upload(self, user_id)

                if doc_texts:
                    doc_intent = infer_document_interview_intent(doc_texts[0][0], effective_text)
                    if doc_intent in ("resume", "jd"):
                        return await ingest_interview_material(
                            self, user_id, doc_intent, text=effective_text, doc_texts=doc_texts
                        )

            if self.is_in_interview(user_id):
                if images and not effective_text and not doc_texts:
                    return "当前面试模式暂不解析图片，请使用文字或语音口述继续作答（或发 `/stop` 交卷）。"
                if doc_texts:
                    doc_block = "\n\n".join(f"【附件：{fn}】\n{dt[:2500]}" for fn, dt in doc_texts)
                    effective_text = f"{effective_text}\n\n{doc_block}".strip()
                return await continue_interview(
                    self,
                    user_id,
                    effective_text,
                    is_voice=is_voice,
                    flushed_draft=flushed_draft,
                )

            if get_active_debate(self, user_id) is not None and effective_text:
                return await continue_debate(self, user_id, effective_text)

            if doc_texts:
                doc_block = "\n\n".join(f"【文档：{fn}】\n{dt[:5000]}" for fn, dt in doc_texts)
                chat_input = f"{effective_text}\n\n{doc_block}".strip() if effective_text else f"请阅读以下文档内容并回应：\n\n{doc_block}"
                return await self.chat(user_id, chat_input, image_data_urls=images, is_voice=is_voice)

            return await self.chat(user_id, effective_text, image_data_urls=images, is_voice=is_voice)

    async def run_daily_news_tick(self, owner_uid: str, push_fn: Callable[[str], Awaitable[bool]]) -> bool:
        """每日固定时间推送 AI 科技早报（配置留空则关闭；推送成功后再锁定当日日期）"""
        if not self.news_time_str or not owner_uid:
            return False
        if self.is_in_interview(owner_uid) or get_active_debate(self, owner_uid) is not None:
            return False
        t = now_cst()
        today = t.strftime("%Y-%m-%d")
        if self.state.get("last_news_date") == today:
            return False
        nh, nm = parse_hhmm(self.news_time_str, 8, 0)
        delta = (t.hour * 60 + t.minute) - (nh * 60 + nm)
        if not (0 <= delta <= 15):
            return False
        briefing = await self.build_news_digest(owner_uid)
        if not briefing:
            return False
        sent = await push_fn(briefing)
        if sent:
            self.state["last_news_date"] = today
            self.save_state()
            return True
        return False

    async def scheduler_loop(self, owner_uid_getter: Callable[[], str], push_fn: Callable[[str], Awaitable[bool]]):
        """统一极轻单循环调度：持用户锁避免并发双活，覆盖每日早报 + 散养赛博流浪猫 + 每周低频回音室突袭"""
        if not (self.news_time_str or self.cat_enabled or self.debate_ambush_enabled):
            return
        await asyncio.sleep(8)
        while True:
            try:
                uid = owner_uid_getter()
                if uid:
                    lock = self.locks[uid]
                    if not lock.locked():
                        async with lock:
                            t = now_cst()
                            if self.news_time_str:
                                await self.run_daily_news_tick(uid, push_fn)
                            if not self.is_in_interview(uid):
                                if self.cat_enabled:
                                    await maybe_run_cat_tick(self, uid, push_fn, t)
                                if self.debate_ambush_enabled:
                                    await maybe_run_debate_ambush_tick(self, uid, push_fn, t)
            except asyncio.CancelledError:
                raise
            except Exception as e:
                print(f"[SCHED ERR] {redact_secrets(e)}")
            await asyncio.sleep(60)
