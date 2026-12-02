import asyncio
import base64
import datetime
import hashlib
import hmac
import json
import os
import re
import secrets
import time
from collections import defaultdict, deque
from pathlib import Path
from typing import Awaitable, Callable
from urllib.parse import parse_qs, urlparse

from eva_service import get_process_memory_mb, load_peek_events
from memory_rag import VALID_MEMORY_CATEGORIES, MemoryRAGStore

COOKIE_NAME = "una_admin_sess"
SESSION_TTL_SEC = 12 * 3600
MAX_HEADER_BYTES = 16 * 1024
MAX_BODY_BYTES = 256 * 1024
LOGIN_WINDOW_SEC = 300
LOGIN_MAX_FAILS = 8

PERSONA_PRESETS: list[dict[str, str]] = [
    {
        "id": "balanced",
        "name": "默认平衡态",
        "name_en": "Balanced Default",
        "desc": "清空补充设定，回归 Una 温柔陪伴与 Eva 病态傲娇原味人设。",
        "desc_en": "Clear extra overrides and return to pure default Una & Eva personas.",
        "una_extra_persona": "",
        "eva_extra_persona": "",
    },
    {
        "id": "sprint",
        "name": "高压冲刺模式",
        "name_en": "Deep Sprint Mode",
        "desc": "适合赶项目/写论文/发布周：Eva 紧盯交付死线，Una 在疲惫时给简短稳心鼓励。",
        "desc_en": "Ideal for launch weeks: Eva enforces strict milestones while Una keeps recovery calm and focused.",
        "una_extra_persona": "当前主人正处于高强度冲刺阶段：对话保持简短暖心、不过度拉长闲聊，重点帮他稳住心态、提醒喝水与早睡。",
        "eva_extra_persona": "当前进入高压交付冲刺期：对拖延和范围蔓延零容忍，每次对话追问核心交付物的可验证进度。",
    },
    {
        "id": "recovery",
        "name": "温柔休整模式",
        "name_en": "Gentle Recovery Mode",
        "desc": "适合低谷/休假调整期：Una 增加情绪倾听权重，Eva 降低催命频率但保留嘴硬关心。",
        "desc_en": "For burnout recovery: Una prioritizes emotional comfort while Eva eases deadline pressure.",
        "una_extra_persona": "当前处于休整恢复期：放慢节奏，优先接住情绪与生活小确幸，绝不催促效率或制造进度焦虑。",
        "eva_extra_persona": "当前允许适度休整：嘴上照样傲娇嫌弃，但把催进度改成督促他远离垃圾信息、保证睡眠质量与散步。",
    },
]


def _b64u_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _b64u_decode(text: str) -> bytes:
    pad = "=" * ((4 - len(text) % 4) % 4)
    return base64.urlsafe_b64decode((text + pad).encode("ascii"))


def _sha256_bytes(val: str) -> bytes:
    return hashlib.sha256((val or "").encode("utf-8")).digest()


def _parse_cookies(cookie_header: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for part in (cookie_header or "").split(";"):
        if "=" not in part:
            continue
        k, v = part.split("=", 1)
        out[k.strip()] = v.strip()
    return out


class AdminWebServer:
    """零第三方依赖的轻量级 Una × Eva 双生记忆与状态 Web 控制台（纯 stdlib asyncio）"""

    def __init__(
        self,
        *,
        host: str = "127.0.0.1",
        port: int = 8787,
        password: str,
        data_dir: Path,
        una_rag: MemoryRAGStore | None,
        eva_rag: MemoryRAGStore | None,
        eva_service=None,
        api_guard=None,
        get_runtime_settings: Callable[[], dict] | None = None,
        apply_runtime_settings: Callable[[dict], dict] | None = None,
        get_status_extra: Callable[[], dict] | None = None,
        una_name: str = "Una",
        eva_name: str = "Eva",
        started_at: float | None = None,
    ):
        self.host = (host or "127.0.0.1").strip() or "127.0.0.1"
        self.port = 8787 if port is None else max(0, min(65535, int(port)))
        self._password = (password or "").strip()
        self._signing_key = secrets.token_bytes(32)
        self.data_dir = Path(data_dir)
        self.una_rag = una_rag
        self.eva_rag = eva_rag
        self.eva_service = eva_service
        self.api_guard = api_guard
        self.get_runtime_settings = get_runtime_settings
        self.apply_runtime_settings = apply_runtime_settings
        self.get_status_extra = get_status_extra
        self.una_name = una_name or "Una"
        self.eva_name = eva_name or "Eva"
        self.started_at = started_at or time.time()

        self._login_fails: dict[str, deque[float]] = defaultdict(deque)
        self._server: asyncio.AbstractServer | None = None
        self.bound_port: int = self.port

    # === 鉴权与限频 ===
    def _verify_password(self, candidate: str) -> bool:
        if not self._password:
            return False
        return hmac.compare_digest(_sha256_bytes(candidate), _sha256_bytes(self._password))

    def _issue_session_token(self) -> str:
        payload = json.dumps(
            {"exp": int(time.time()) + SESSION_TTL_SEC, "n": secrets.token_hex(8)},
            separators=(",", ":"),
        ).encode("utf-8")
        p_b64 = _b64u_encode(payload)
        sig = hmac.new(self._signing_key, p_b64.encode("ascii"), hashlib.sha256).digest()
        return f"{p_b64}.{_b64u_encode(sig)}"

    def _verify_session_token(self, token: str) -> bool:
        if not token or "." not in token:
            return False
        parts = token.split(".", 1)
        if len(parts) != 2:
            return False
        p_b64, sig_b64 = parts
        expected_sig = hmac.new(self._signing_key, p_b64.encode("ascii"), hashlib.sha256).digest()
        try:
            got_sig = _b64u_decode(sig_b64)
            if not hmac.compare_digest(got_sig, expected_sig):
                return False
            data = json.loads(_b64u_decode(p_b64).decode("utf-8"))
            return int(data.get("exp") or 0) > int(time.time())
        except Exception:
            return False

    def _is_authenticated(self, headers: dict[str, str]) -> bool:
        cookies = _parse_cookies(headers.get("cookie", ""))
        return self._verify_session_token(cookies.get(COOKIE_NAME, ""))

    def _check_login_rate(self, client_ip: str) -> tuple[bool, int]:
        now = time.time()
        q = self._login_fails[client_ip]
        while q and now - q[0] > LOGIN_WINDOW_SEC:
            q.popleft()
        if len(q) >= LOGIN_MAX_FAILS:
            retry_after = max(1, int(LOGIN_WINDOW_SEC - (now - q[0])))
            return False, retry_after
        return True, 0

    def _record_login_fail(self, client_ip: str) -> None:
        self._login_fails[client_ip].append(time.time())

    def _clear_login_fails(self, client_ip: str) -> None:
        self._login_fails.pop(client_ip, None)

    def _get_vault(self, soul: str) -> MemoryRAGStore | None:
        s = (soul or "").strip().lower()
        if s == "una":
            return self.una_rag
        if s == "eva":
            if self.eva_rag is not None:
                return self.eva_rag
            if self.eva_service is not None:
                return getattr(self.eva_service, "eva_rag", None)
        return None

    # === 业务处理 ===
    def _build_status_payload(self) -> dict:
        uptime_sec = max(0, int(time.time() - self.started_at))
        una_vault = self._get_vault("una")
        eva_vault = self._get_vault("eva")
        una_count = una_vault.count_all_memories() if una_vault is not None else 0
        eva_count = eva_vault.count_all_memories() if eva_vault is not None else 0
        peeks = load_peek_events(self.data_dir, limit=120)

        now = time.time()
        min_used = 0
        day_used = 0
        consec_err = 0
        circuit_rem = 0
        if self.api_guard is not None:
            min_used = sum(1 for ts in getattr(self.api_guard, "minute_calls", []) if now - ts <= 60)
            day_used = sum(1 for ts in getattr(self.api_guard, "day_calls", []) if now - ts <= 86400)
            consec_err = int(getattr(self.api_guard, "consecutive_errors", 0))
            open_until = float(getattr(self.api_guard, "circuit_open_until", 0.0))
            if open_until > now:
                circuit_rem = int(open_until - now) + 1

        extra = {}
        if callable(self.get_status_extra):
            try:
                extra = dict(self.get_status_extra() or {})
            except Exception:
                extra = {}

        settings = self._get_settings_payload()
        active_whips = (
            len(getattr(self.eva_service, "active_whip_tasks", ()))
            if self.eva_service is not None
            else 0
        )

        return {
            "una_name": self.una_name,
            "eva_name": self.eva_name,
            "uptime_sec": uptime_sec,
            "memory_mb": get_process_memory_mb(),
            "una_memories": una_count,
            "eva_memories": eva_count,
            "peek_count": len(peeks),
            "active_whips": active_whips,
            "api_guard": {
                "minute_used": min_used,
                "minute_max": int(extra.get("api_max_per_min", 20)),
                "day_used": day_used,
                "day_max": int(extra.get("api_max_per_day", 300)),
                "consecutive_errors": consec_err,
                "circuit_cooldown_sec": circuit_rem,
            },
            "channels": {
                "qq_enabled": bool(extra.get("qq_enabled", False)),
                "tg_enabled": bool(extra.get("tg_enabled", self.eva_service is not None)),
                "tavily_configured": bool(extra.get("tavily_configured", False)),
                "github_token_configured": bool(extra.get("github_token_configured", False)),
                "llm_model": str(extra.get("llm_model", "")),
            },
            "settings": settings,
            "categories": list(VALID_MEMORY_CATEGORIES),
            "presets": PERSONA_PRESETS,
        }

    def _get_settings_payload(self) -> dict:
        if callable(self.get_runtime_settings):
            try:
                return dict(self.get_runtime_settings() or {})
            except Exception:
                pass
        if self.eva_service is not None and hasattr(self.eva_service, "get_runtime_settings"):
            return {
                "una_extra_persona": "",
                **self.eva_service.get_runtime_settings(),
            }
        return {
            "eva_news_time": "08:00",
            "eva_checkin_time": "23:30",
            "eva_github_trending_time": "",
            "patrol_interval_min": 240,
            "una_extra_persona": "",
            "eva_extra_persona": "",
        }

    async def handle_request(
        self,
        method: str,
        raw_target: str,
        headers: dict[str, str],
        body: bytes,
        client_ip: str = "127.0.0.1",
    ) -> tuple[int, dict[str, str], bytes]:
        """纯异步 HTTP 路由分发（可独立用于单元测试与真实 TCP 服务）"""
        parsed = urlparse(raw_target)
        path = parsed.path or "/"
        query = parse_qs(parsed.query)
        method_u = method.upper()
        is_https = headers.get("x-forwarded-proto", "").lower() == "https"

        # 静态单页控制台
        if method_u == "GET" and path in ("/", "/index.html"):
            return 200, {"Content-Type": "text/html; charset=utf-8"}, ADMIN_HTML.encode("utf-8")

        if method_u == "GET" and path == "/api/health":
            return 200, {"Content-Type": "application/json; charset=utf-8"}, json.dumps({"ok": True}).encode("utf-8")

        # 鉴权接口
        if method_u == "GET" and path == "/api/auth/me":
            authed = self._is_authenticated(headers)
            return self._json_resp(
                200,
                {
                    "authenticated": authed,
                    "una_name": self.una_name,
                    "eva_name": self.eva_name,
                },
            )

        # 所有写请求强制校验自定义防 CSRF Header
        if method_u in ("POST", "PUT", "DELETE"):
            if headers.get("x-requested-with", "").strip() != "UnaAdmin":
                return self._json_resp(403, {"error": "Missing X-Requested-With security header"})

        if method_u == "POST" and path == "/api/auth/login":
            allowed, retry_after = self._check_login_rate(client_ip)
            if not allowed:
                return self._json_resp(
                    429,
                    {"error": f"登录尝试过于频繁，请 {retry_after} 秒后再试"},
                    extra_headers={"Retry-After": str(retry_after)},
                )
            data = self._parse_json_body(body)
            pwd = str(data.get("password") or "")
            if not self._verify_password(pwd):
                self._record_login_fail(client_ip)
                return self._json_resp(401, {"error": "口令不正确"})
            self._clear_login_fails(client_ip)
            tok = self._issue_session_token()
            cookie_val = f"{COOKIE_NAME}={tok}; Path=/; HttpOnly; SameSite=Strict; Max-Age={SESSION_TTL_SEC}"
            if is_https:
                cookie_val += "; Secure"
            return self._json_resp(200, {"ok": True}, extra_headers={"Set-Cookie": cookie_val})

        if method_u == "POST" and path == "/api/auth/logout":
            cookie_val = f"{COOKIE_NAME}=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0"
            return self._json_resp(200, {"ok": True}, extra_headers={"Set-Cookie": cookie_val})

        # 以下所有 /api/* 接口必须先登录
        if path.startswith("/api/"):
            if not self._is_authenticated(headers):
                return self._json_resp(401, {"error": "Unauthorized"})

        if method_u == "GET" and path == "/api/status":
            return self._json_resp(200, self._build_status_payload())

        if method_u == "GET" and path == "/api/peeks":
            limit = int((query.get("limit") or ["60"])[0] or 60)
            return self._json_resp(200, {"events": load_peek_events(self.data_dir, limit=limit)})

        if method_u == "GET" and path == "/api/settings":
            return self._json_resp(
                200,
                {"settings": self._get_settings_payload(), "presets": PERSONA_PRESETS},
            )

        if method_u == "POST" and path == "/api/settings":
            data = self._parse_json_body(body)
            if callable(self.apply_runtime_settings):
                updated = self.apply_runtime_settings(data)
            elif self.eva_service is not None and hasattr(self.eva_service, "apply_runtime_settings"):
                updated = self.eva_service.apply_runtime_settings(data)
            else:
                updated = self._get_settings_payload()
            return self._json_resp(200, {"ok": True, "settings": updated})

        if method_u == "GET" and path == "/api/memories":
            soul = ((query.get("soul") or ["eva"])[0] or "eva").lower()
            vault = self._get_vault(soul)
            if vault is None:
                return self._json_resp(
                    200,
                    {
                        "soul": soul,
                        "available": False,
                        "total": 0,
                        "items": [],
                        "user_ids": [],
                        "categories": list(VALID_MEMORY_CATEGORIES),
                    },
                )
            q_str = (query.get("q") or [""])[0]
            cat = (query.get("category") or [""])[0]
            uid = (query.get("user_id") or [""])[0]
            min_imp = int((query.get("min_imp") or ["0"])[0] or 0)
            pinned_only = (query.get("pinned") or ["0"])[0] in ("1", "true", "yes")
            items = vault.list_memories(
                user_id=uid,
                query=q_str,
                category=cat,
                min_importance=min_imp,
                pinned_only=pinned_only,
                limit=150,
            )
            return self._json_resp(
                200,
                {
                    "soul": soul,
                    "available": True,
                    "total": vault.count_all_memories(),
                    "items": items,
                    "user_ids": vault.list_user_ids(),
                    "categories": list(VALID_MEMORY_CATEGORIES),
                },
            )

        if method_u == "POST" and path == "/api/memories":
            data = self._parse_json_body(body)
            soul = str(data.get("soul") or "eva").lower()
            vault = self._get_vault(soul)
            if vault is None:
                return self._json_resp(400, {"error": f"Vault '{soul}' is not initialized"})
            uids = vault.list_user_ids()
            target_uid = str(data.get("user_id") or "").strip() or (uids[0] if uids else f"{soul}_owner")
            content = str(data.get("content") or "").strip()
            if not content:
                return self._json_resp(400, {"error": "记忆内容不能为空"})
            res = vault.save_memory(
                user_id=target_uid,
                content=content,
                importance=int(data.get("importance") or 4),
                category=str(data.get("category") or "其他"),
                feeling=str(data.get("feeling") or ""),
                tags=data.get("tags"),
                source="admin_console",
                pinned=bool(data.get("pinned", False)),
            )
            item = vault.get_memory_by_id(res["id"]) if res.get("id") else None
            return self._json_resp(200, {"ok": True, "result": res, "item": item})

        # /api/memories/<soul>/export
        m_exp = re.match(r"^/api/memories/(eva|una)/export$", path)
        if method_u == "GET" and m_exp:
            soul = m_exp.group(1)
            vault = self._get_vault(soul)
            if vault is None:
                return self._json_resp(404, {"error": "Vault not found"})
            fmt = ((query.get("format") or ["json"])[0] or "json").lower()
            date_tag = datetime.datetime.now().strftime("%Y%m%d")
            if fmt == "md":
                md_text = vault.export_markdown()
                return (
                    200,
                    {
                        "Content-Type": "text/markdown; charset=utf-8",
                        "Content-Disposition": f'attachment; filename="{soul}-memories-{date_tag}.md"',
                    },
                    md_text.encode("utf-8"),
                )
            items = vault.list_memories(limit=500)
            payload = json.dumps(
                {"soul": soul, "exported_date": date_tag, "count": len(items), "items": items},
                ensure_ascii=False,
                indent=2,
            ).encode("utf-8")
            return (
                200,
                {
                    "Content-Type": "application/json; charset=utf-8",
                    "Content-Disposition": f'attachment; filename="{soul}-memories-{date_tag}.json"',
                },
                payload,
            )

        # /api/memories/<soul>/<id>/pin
        m_pin = re.match(r"^/api/memories/(eva|una)/(\d+)/pin$", path)
        if method_u == "POST" and m_pin:
            soul, mid = m_pin.group(1), int(m_pin.group(2))
            vault = self._get_vault(soul)
            if vault is None:
                return self._json_resp(404, {"error": "Vault not found"})
            item = vault.toggle_pin_by_id(mid)
            if not item:
                return self._json_resp(404, {"error": "Memory not found"})
            return self._json_resp(200, {"ok": True, "item": item})

        # /api/memories/<soul>/<id> (PUT / DELETE)
        m_item = re.match(r"^/api/memories/(eva|una)/(\d+)$", path)
        if m_item and method_u in ("PUT", "DELETE"):
            soul, mid = m_item.group(1), int(m_item.group(2))
            vault = self._get_vault(soul)
            if vault is None:
                return self._json_resp(404, {"error": "Vault not found"})
            if method_u == "DELETE":
                deleted = vault.delete_memory_by_id(mid)
                if not deleted:
                    return self._json_resp(404, {"error": "Memory not found"})
                return self._json_resp(200, {"ok": True, "deleted": deleted})
            data = self._parse_json_body(body)
            updated = vault.update_memory(
                mid,
                content=data.get("content") if "content" in data else None,
                importance=data.get("importance") if "importance" in data else None,
                category=data.get("category") if "category" in data else None,
                feeling=data.get("feeling") if "feeling" in data else None,
                tags=data.get("tags") if "tags" in data else None,
                pinned=data.get("pinned") if "pinned" in data else None,
            )
            if not updated:
                return self._json_resp(404, {"error": "Memory not found or empty content"})
            return self._json_resp(200, {"ok": True, "item": updated})

        # 手动测试触发（早报 / 巡逻 / GitHub 热榜 / 双人同屏小剧场）
        if method_u == "POST" and path == "/api/trigger":
            if self.eva_service is None:
                return self._json_resp(400, {"error": "Eva 服务未启用，无法执行触发任务"})
            data = self._parse_json_body(body)
            action = str(data.get("action") or "").strip().lower()
            push = bool(data.get("push", False))
            try:
                if action == "news":
                    output = await self.eva_service.build_daily_news_briefing()
                elif action == "patrol":
                    _, output, _ = await self.eva_service.run_four_hour_patrol(force_reply=True)
                elif action == "github":
                    output = await self.eva_service.build_github_trending_digest(
                        language=str(data.get("language") or ""),
                        since=str(data.get("since") or "daily"),
                        topic=str(data.get("topic") or ""),
                    )
                elif action == "council":
                    topic = str(data.get("topic") or "").strip()
                    if not topic:
                        return self._json_resp(400, {"error": "请填写双人小剧场的讨论议题"})
                    uids = self.eva_service.eva_rag.list_user_ids()
                    uid = uids[0] if uids else "admin_preview"
                    output = await self.eva_service.build_twin_council_theatre(uid, topic)
                else:
                    return self._json_resp(400, {"error": f"未知触发类型：{action}"})

                pushed = False
                if push and getattr(self.eva_service, "push_callback", None) is not None and output:
                    pushed = bool(await self.eva_service.push_callback(output))
                return self._json_resp(200, {"ok": True, "action": action, "pushed": pushed, "output": output})
            except Exception as e:
                return self._json_resp(500, {"error": f"触发失败：{type(e).__name__}"})

        return self._json_resp(404, {"error": "Not Found"})

    @staticmethod
    def _parse_json_body(body: bytes) -> dict:
        if not body:
            return {}
        try:
            obj = json.loads(body.decode("utf-8"))
            return obj if isinstance(obj, dict) else {}
        except Exception:
            return {}

    @staticmethod
    def _json_resp(
        status: int,
        payload: dict,
        *,
        extra_headers: dict[str, str] | None = None,
    ) -> tuple[int, dict[str, str], bytes]:
        headers = {"Content-Type": "application/json; charset=utf-8"}
        if extra_headers:
            headers.update(extra_headers)
        return status, headers, json.dumps(payload, ensure_ascii=False).encode("utf-8")

    # === 轻量 asyncio HTTP/1.1 连接处理 ===
    async def _handle_client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        peer = writer.get_extra_info("peername")
        peer_ip = str(peer[0]) if isinstance(peer, tuple) and peer else "127.0.0.1"
        try:
            raw_head = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), timeout=10.0)
            if len(raw_head) > MAX_HEADER_BYTES:
                await self._write_response(writer, 431, {"Content-Type": "text/plain"}, b"Header Too Large")
                return
        except (asyncio.IncompleteReadError, asyncio.TimeoutError, asyncio.LimitOverrunError):
            try:
                writer.close()
                await writer.wait_closed()
            except Exception:
                pass
            return

        try:
            head_text = raw_head.decode("iso-8859-1")
            lines = head_text.split("\r\n")
            req_line = lines[0].split(" ")
            if len(req_line) < 2:
                await self._write_response(writer, 400, {"Content-Type": "text/plain"}, b"Bad Request")
                return
            method, target = req_line[0], req_line[1]
            headers: dict[str, str] = {}
            for line in lines[1:]:
                if ":" in line:
                    k, v = line.split(":", 1)
                    headers[k.strip().lower()] = v.strip()

            content_len = 0
            if "content-length" in headers:
                try:
                    content_len = max(0, int(headers["content-length"]))
                except ValueError:
                    content_len = 0
            if content_len > MAX_BODY_BYTES:
                await self._write_response(writer, 413, {"Content-Type": "text/plain"}, b"Payload Too Large")
                return
            body = await asyncio.wait_for(reader.readexactly(content_len), timeout=10.0) if content_len > 0 else b""

            client_ip = peer_ip
            if peer_ip in ("127.0.0.1", "::1") and headers.get("x-forwarded-for"):
                client_ip = headers["x-forwarded-for"].split(",")[0].strip() or peer_ip

            status, resp_headers, resp_body = await self.handle_request(method, target, headers, body, client_ip)
            await self._write_response(writer, status, resp_headers, resp_body)
        except Exception as e:
            print(f"[ADMIN HTTP ERR] {type(e).__name__}")
            try:
                await self._write_response(
                    writer,
                    500,
                    {"Content-Type": "application/json; charset=utf-8"},
                    b'{"error":"Internal Server Error"}',
                )
            except Exception:
                pass
        finally:
            try:
                writer.close()
                await writer.wait_closed()
            except Exception:
                pass

    @staticmethod
    async def _write_response(
        writer: asyncio.StreamWriter,
        status: int,
        headers: dict[str, str],
        body: bytes,
    ) -> None:
        reasons = {
            200: "OK",
            400: "Bad Request",
            401: "Unauthorized",
            403: "Forbidden",
            404: "Not Found",
            413: "Payload Too Large",
            429: "Too Many Requests",
            431: "Request Header Fields Too Large",
            500: "Internal Server Error",
        }
        reason = reasons.get(status, "OK")
        base_headers = {
            "Content-Length": str(len(body)),
            "Connection": "close",
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "Referrer-Policy": "no-referrer",
        }
        base_headers.update(headers)
        head = f"HTTP/1.1 {status} {reason}\r\n" + "".join(f"{k}: {v}\r\n" for k, v in base_headers.items()) + "\r\n"
        writer.write(head.encode("iso-8859-1") + body)
        await writer.drain()

    async def start(self) -> None:
        if not self._password:
            return
        self._server = await asyncio.start_server(
            self._handle_client,
            host=self.host,
            port=self.port,
            limit=MAX_HEADER_BYTES + 4096,
        )
        sockets = self._server.sockets or []
        if sockets:
            self.bound_port = int(sockets[0].getsockname()[1])
        print(f"[ADMIN WEB] 轻量双生控制台已启动 -> http://{self.host}:{self.bound_port} （已启用口令鉴权）")

    async def stop(self) -> None:
        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()
            self._server = None


ADMIN_HTML = r"""<!DOCTYPE html>
<html lang="zh-CN" data-soul="eva">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Una × Eva — Twin-Soul Control Console</title>
<style>
:root {
  --font-display: "Cormorant Garamond", "Songti SC", "Noto Serif SC", Georgia, serif;
  --font-body: "Plus Jakarta Sans", "PingFang SC", "Microsoft YaHei", -apple-system, sans-serif;
  --font-mono: "JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  --eva: #f43f5e;
  --eva-soft: rgba(244, 63, 94, 0.16);
  --eva-gold: #f0c36d;
  --una: #38bdf8;
  --una-soft: rgba(56, 189, 248, 0.15);
  --sage: #5eead4;
  --sage-soft: rgba(94, 234, 212, 0.14);
  --bg: #0b0709;
  --surface: #140d11;
  --surface-alt: #1c1218;
  --border: #33202a;
  --border-strong: #4e2f3f;
  --ink: #f6f2ee;
  --ink-2: #cfc3ca;
  --ink-muted: #988992;
  --accent: var(--eva);
  --accent-soft: var(--eva-soft);
  --accent-ink: #ffffff;
}
html[data-soul="una"] {
  --bg: #060a14;
  --surface: #0c1324;
  --surface-alt: #121d36;
  --border: #1e3054;
  --border-strong: #2e4878;
  --ink: #f1f6fc;
  --ink-2: #c2d0e4;
  --ink-muted: #8a9fbe;
  --accent: var(--una);
  --accent-soft: var(--una-soft);
  --accent-ink: #04101f;
}
*, *::before, *::after { box-sizing: border-box; }
html, body { margin: 0; padding: 0; background: var(--bg); color: var(--ink); font-family: var(--font-body); font-size: 14px; line-height: 1.6; overflow-x: clip; transition: background-color 0.35s ease; }
body {
  min-height: 100svh;
  background-image:
    radial-gradient(640px 360px at 88% -8%, rgba(244, 63, 94, 0.14), transparent 65%),
    radial-gradient(640px 360px at 10% -8%, rgba(56, 189, 248, 0.12), transparent 65%),
    linear-gradient(to right, rgba(255,255,255,0.025) 1px, transparent 1px),
    linear-gradient(to bottom, rgba(255,255,255,0.025) 1px, transparent 1px);
  background-size: 100% 100%, 100% 100%, 40px 40px, 40px 40px;
}
button, input, textarea, select { font-family: inherit; color: inherit; }
button { cursor: pointer; }
[hidden] { display: none !important; }

/* Login Gate */
.login-wrap { min-height: 100svh; display: grid; place-items: center; padding: 24px; }
.login-card {
  width: min(420px, 100%);
  background: var(--surface);
  border: 1px solid var(--border-strong);
  border-radius: 18px;
  padding: 32px 28px;
  box-shadow: 0 24px 60px rgba(0,0,0,0.55);
}
.brand-row { display: flex; align-items: center; gap: 10px; margin-bottom: 14px; }
.brand-orb {
  width: 34px; height: 34px; border-radius: 10px;
  background: linear-gradient(135deg, var(--eva), var(--una));
  display: grid; place-items: center; font-weight: 700; color: #fff; font-size: 15px;
}
.brand-name { font-family: var(--font-display); font-size: 24px; font-weight: 700; letter-spacing: 0.01em; }
.login-sub { margin: 0 0 20px; color: var(--ink-2); font-size: 13.5px; }
.field-label { display: block; font-size: 12px; font-family: var(--font-mono); color: var(--ink-muted); margin-bottom: 6px; }
.input, .textarea, .select {
  width: 100%; background: var(--surface-alt); border: 1px solid var(--border);
  border-radius: 10px; padding: 10px 12px; font-size: 13.8px; outline: none;
  transition: border-color 0.2s ease;
}
.input:focus, .textarea:focus, .select:focus { border-color: var(--accent); }
.textarea { min-height: 92px; resize: vertical; line-height: 1.55; }
.btn {
  display: inline-flex; align-items: center; justify-content: center; gap: 6px;
  min-height: 36px; padding: 0 14px; border-radius: 10px; font-size: 13px; font-weight: 600;
  border: 1px solid var(--border-strong); background: var(--surface-alt); color: var(--ink);
  text-decoration: none; white-space: nowrap; transition: transform 0.15s ease, border-color 0.15s ease;
}
.btn:hover { border-color: var(--accent); transform: translateY(-1px); }
.btn-primary { background: var(--accent); border-color: var(--accent); color: var(--accent-ink); }
.btn-primary:hover { filter: brightness(1.07); }
.btn-danger { border-color: rgba(244,63,94,0.45); color: #fb7185; }
.btn-danger:hover { background: rgba(244,63,94,0.16); border-color: #f43f5e; }
.btn-sm { min-height: 30px; padding: 0 10px; font-size: 12px; border-radius: 8px; }
.err-msg { margin-top: 10px; font-size: 12.5px; color: #fb7185; min-height: 18px; }

/* App Shell */
.topbar {
  position: sticky; top: 0; z-index: 40;
  background: color-mix(in srgb, var(--bg) 88%, transparent);
  backdrop-filter: blur(14px);
  border-bottom: 1px solid var(--border);
}
.container { width: min(1220px, calc(100% - 32px)); margin: 0 auto; }
.topbar-inner { height: 62px; display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.nav-tabs { display: flex; align-items: center; gap: 6px; overflow-x: auto; scrollbar-width: none; }
.nav-tabs::-webkit-scrollbar { display: none; }
.nav-tab {
  min-height: 34px; padding: 0 13px; border-radius: 999px; border: 1px solid transparent;
  background: transparent; color: var(--ink-muted); font-size: 13px; font-weight: 600; white-space: nowrap;
}
.nav-tab:hover { color: var(--ink); }
.nav-tab.active { background: var(--accent-soft); border-color: var(--accent); color: var(--accent); }
.top-right { display: flex; align-items: center; gap: 8px; flex-shrink: 0; }
.pill-toggle {
  display: inline-flex; padding: 3px; border-radius: 999px;
  border: 1px solid var(--border-strong); background: var(--surface);
}
.pill-opt {
  border: none; background: transparent; height: 26px; padding: 0 9px; border-radius: 999px;
  font-size: 11.5px; font-weight: 600; color: var(--ink-muted);
}
.pill-opt.active { background: var(--accent-soft); color: var(--accent); }

.main { padding: 24px 0 56px; }
.grid-4 { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 14px; margin-bottom: 20px; }
.grid-2 { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 18px; }
.card {
  min-width: 0; background: var(--surface); border: 1px solid var(--border);
  border-radius: 16px; padding: 20px; box-shadow: 0 10px 30px rgba(0,0,0,0.32);
}
.card-eva { border-top: 2.5px solid var(--eva); }
.card-una { border-top: 2.5px solid var(--una); }
.kpi-label { font-family: var(--font-mono); font-size: 11px; color: var(--ink-muted); text-transform: uppercase; letter-spacing: 0.06em; }
.kpi-val { font-family: var(--font-display); font-size: 32px; font-weight: 700; line-height: 1.15; margin: 6px 0 4px; }
.kpi-sub { font-size: 12px; color: var(--ink-2); }
.meter-bar { height: 7px; border-radius: 999px; background: var(--surface-alt); overflow: hidden; margin-top: 8px; }
.meter-fill { height: 100%; border-radius: 999px; background: linear-gradient(90deg, var(--una), var(--eva)); transition: width 0.3s ease; }

.section-bar { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; margin-bottom: 16px; }
.section-h { margin: 0; font-family: var(--font-display); font-size: 24px; font-weight: 700; }
.badge {
  display: inline-flex; align-items: center; gap: 5px; padding: 3px 9px; border-radius: 999px;
  font-family: var(--font-mono); font-size: 11px; font-weight: 600;
  background: var(--accent-soft); color: var(--accent);
}
.badge-eva { background: var(--eva-soft); color: #fb7185; }
.badge-una { background: var(--una-soft); color: var(--una); }
.badge-gold { background: rgba(240, 195, 109, 0.16); color: var(--eva-gold); }
.badge-sage { background: var(--sage-soft); color: var(--sage); }

/* Vault Explorer */
.toolbar { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin-bottom: 16px; }
.toolbar .input { flex: 1 1 220px; }
.toolbar .select { width: auto; min-width: 132px; }
.mem-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; }
.mem-card {
  min-width: 0; background: var(--surface); border: 1px solid var(--border);
  border-radius: 14px; padding: 15px; display: flex; flex-direction: column; gap: 9px;
}
.mem-card.is-eva { border-top: 2.5px solid var(--eva); }
.mem-card.is-una { border-top: 2.5px solid var(--una); }
.mem-top { display: flex; align-items: center; justify-content: space-between; gap: 6px; flex-wrap: wrap; }
.mem-stars { font-family: var(--font-mono); font-size: 12px; color: var(--eva-gold); font-weight: 700; }
.mem-content { margin: 0; font-size: 13.6px; color: var(--ink); overflow-wrap: anywhere; }
.mem-feeling {
  margin: 0; padding: 8px 10px; border-radius: 8px; background: var(--surface-alt);
  border-left: 2.5px solid var(--accent); font-size: 12.4px; color: var(--ink-2);
}
.mem-card.is-eva .mem-feeling { border-left-color: var(--eva); }
.mem-card.is-una .mem-feeling { border-left-color: var(--una); }
.mem-tags { display: flex; flex-wrap: wrap; gap: 5px; }
.tag-chip { font-family: var(--font-mono); font-size: 10.8px; padding: 2px 7px; border-radius: 6px; border: 1px solid var(--border); color: var(--ink-muted); }
.mem-foot { margin-top: auto; padding-top: 8px; border-top: 1px dashed var(--border); display: flex; align-items: center; justify-content: space-between; gap: 6px; flex-wrap: wrap; }
.mem-actions { display: flex; gap: 6px; }

/* Peek Timeline */
.peek-list { display: flex; flex-direction: column; gap: 12px; }
.peek-item {
  background: var(--surface); border: 1px solid var(--border); border-radius: 14px; padding: 16px;
  display: grid; grid-template-columns: 180px 1fr; gap: 14px; align-items: start;
}
.peek-item.dir-eva { border-left: 3px solid var(--eva); }
.peek-item.dir-una { border-left: 3px solid var(--una); }
.peek-meta { display: flex; flex-direction: column; gap: 6px; font-family: var(--font-mono); font-size: 11.5px; color: var(--ink-muted); }

/* Trigger Output */
.output-box {
  margin-top: 14px; padding: 14px; border-radius: 12px; border: 1px solid var(--border);
  background: var(--surface-alt); font-size: 13px; white-space: pre-wrap; word-break: break-word;
  max-height: 360px; overflow-y: auto; color: var(--ink);
}
.preset-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; margin-bottom: 16px; }
.preset-card {
  text-align: left; padding: 12px 14px; border-radius: 12px; border: 1px solid var(--border);
  background: var(--surface-alt); transition: border-color 0.2s ease, transform 0.15s ease;
}
.preset-card:hover { border-color: var(--eva-gold); transform: translateY(-1px); }
.preset-card strong { display: block; font-size: 13.2px; margin-bottom: 4px; color: var(--ink); }
.preset-card span { display: block; font-size: 12px; color: var(--ink-muted); line-height: 1.45; }

/* Modal */
.modal-backdrop {
  position: fixed; inset: 0; z-index: 90; background: rgba(0,0,0,0.68);
  backdrop-filter: blur(6px); display: grid; place-items: center; padding: 16px;
}
.modal {
  width: min(520px, 100%); background: var(--surface); border: 1px solid var(--border-strong);
  border-radius: 16px; padding: 22px; box-shadow: 0 24px 60px rgba(0,0,0,0.65);
  display: flex; flex-direction: column; gap: 12px;
}
.modal-row { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
.toast {
  position: fixed; bottom: 20px; right: 20px; z-index: 120;
  padding: 10px 16px; border-radius: 999px;
  background: color-mix(in srgb, var(--surface-alt) 94%, transparent);
  border: 1px solid var(--accent); color: var(--ink); font-size: 12.5px; font-weight: 600;
  box-shadow: 0 12px 32px rgba(0,0,0,0.5); opacity: 0; transform: translateY(8px);
  pointer-events: none; transition: opacity 0.2s ease, transform 0.2s ease;
}
.toast.show { opacity: 1; transform: translateY(0); }

@media (max-width: 1024px) {
  .grid-4 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .mem-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .preset-grid { grid-template-columns: 1fr; }
}
@media (max-width: 720px) {
  .container { width: calc(100% - 20px); }
  .grid-4, .grid-2, .mem-grid, .modal-row, .peek-item { grid-template-columns: 1fr; }
  .brand-name { font-size: 19px; }
  .topbar-inner { height: auto; padding: 10px 0; flex-wrap: wrap; row-gap: 8px; }
  .topbar-inner > .brand-row { order: 1; }
  .topbar-inner > .top-right { order: 2; }
  .topbar-inner > .nav-tabs { order: 3; width: 100%; flex-wrap: wrap; overflow: visible; gap: 6px; }
  .nav-tab { min-height: 30px; padding: 0 10px; font-size: 12px; }
}
</style>
</head>
<body>

<section id="loginView" class="login-wrap" hidden>
  <form id="loginForm" class="login-card">
    <div class="brand-row">
      <div class="brand-orb">✦</div>
      <div class="brand-name">Una × Eva Console</div>
    </div>
    <p class="login-sub" data-i18n="loginSub">输入 ADMIN_PASSWORD 进入双生记忆与状态控制台（本地隔离，绝不回显 API 密钥）。</p>
    <label class="field-label" for="pwdInput" data-i18n="pwdLabel">管理口令 / ADMIN PASSWORD</label>
    <input id="pwdInput" class="input" type="password" autocomplete="current-password" required />
    <div style="margin-top:14px;display:flex;gap:8px;">
      <button type="submit" class="btn btn-primary" style="flex:1;" data-i18n="loginBtn">解锁控制台</button>
    </div>
    <div id="loginErr" class="err-msg"></div>
  </form>
</section>

<div id="appView" hidden>
  <header class="topbar">
    <div class="container topbar-inner">
      <div class="brand-row" style="margin:0;">
        <div class="brand-orb">✦</div>
        <span class="brand-name" id="topBrand">Una × Eva</span>
      </div>
      <nav class="nav-tabs" role="tablist">
        <button class="nav-tab active" data-tab="overview" data-i18n="tabOverview">总览与触发</button>
        <button class="nav-tab" data-tab="vaults" data-i18n="tabVaults">双生记忆库</button>
        <button class="nav-tab" data-tab="peeks" data-i18n="tabPeeks">偷看日记日志</button>
        <button class="nav-tab" data-tab="settings" data-i18n="tabSettings">日程与人设</button>
      </nav>
      <div class="top-right">
        <div class="pill-toggle">
          <button type="button" class="pill-opt active" data-lang="zh">中文</button>
          <button type="button" class="pill-opt" data-lang="en">EN</button>
        </div>
        <button type="button" id="logoutBtn" class="btn btn-sm" data-i18n="logout">退出</button>
      </div>
    </div>
  </header>

  <main class="container main">
    <!-- TAB 1: Overview & Triggers -->
    <section id="pane-overview" class="tab-pane">
      <div class="grid-4">
        <div class="card">
          <div class="kpi-label" data-i18n="kpiRam">常驻内存 / 运行时长</div>
          <div class="kpi-val" id="kpiRamVal">-- MB</div>
          <div class="kpi-sub" id="kpiUptime">--</div>
        </div>
        <div class="card card-eva">
          <div class="kpi-label" data-i18n="kpiEva">Eva 独立账本 (TG)</div>
          <div class="kpi-val" id="kpiEvaVal">0</div>
          <div class="kpi-sub" id="kpiEvaSub">eva_memories.db</div>
        </div>
        <div class="card card-una">
          <div class="kpi-label" data-i18n="kpiUna">Una 独立记忆 (QQ)</div>
          <div class="kpi-val" id="kpiUnaVal">0</div>
          <div class="kpi-sub" id="kpiUnaSub">memories.db</div>
        </div>
        <div class="card">
          <div class="kpi-label" data-i18n="kpiGuard">API 安全阀 (今日)</div>
          <div class="kpi-val" id="kpiGuardVal">0 / 300</div>
          <div class="kpi-sub" id="kpiGuardSub">--</div>
          <div class="meter-bar"><div class="meter-fill" id="kpiGuardBar" style="width:0%"></div></div>
        </div>
      </div>

      <div class="grid-2">
        <div class="card">
          <div class="section-bar">
            <h2 class="section-h" data-i18n="opsTitle">运行通道与定时状态</h2>
            <button type="button" id="refreshStatusBtn" class="btn btn-sm" data-i18n="refresh">刷新状态</button>
          </div>
          <div id="channelBadges" style="display:flex;flex-wrap:wrap;gap:8px;margin-bottom:14px;"></div>
          <div id="scheduleSummary" style="display:flex;flex-direction:column;gap:8px;color:var(--ink-2);font-size:13.2px;"></div>
        </div>

        <div class="card">
          <div class="section-bar">
            <h2 class="section-h" data-i18n="triggerTitle">即时测试与双人小剧场</h2>
            <label style="display:inline-flex;align-items:center;gap:6px;font-size:12px;color:var(--ink-muted);">
              <input type="checkbox" id="triggerPushChk" />
              <span data-i18n="pushToTg">同步推送到 Telegram</span>
            </label>
          </div>
          <div style="display:flex;flex-wrap:wrap;gap:8px;margin-bottom:12px;">
            <button type="button" class="btn btn-sm" data-trigger="news" data-i18n="trigNews">试跑 08:00 早报</button>
            <button type="button" class="btn btn-sm" data-trigger="patrol" data-i18n="trigPatrol">试跑 4h 巡逻</button>
            <button type="button" class="btn btn-sm" data-trigger="github" data-i18n="trigGithub">试跑 GitHub 热榜</button>
          </div>
          <form id="councilForm" style="display:flex;gap:8px;">
            <input id="councilTopicInput" class="input" data-i18n-ph="councilPh" placeholder="输入议题试跑 Una × Eva 双人同屏小剧场..." />
            <button type="submit" id="runCouncilBtn" class="btn btn-primary" data-i18n="runCouncil">开演</button>
          </form>
          <div id="triggerOutput" class="output-box" hidden></div>
        </div>
      </div>
    </section>

    <!-- TAB 2: Twin Vault Explorer -->
    <section id="pane-vaults" class="tab-pane" hidden>
      <div class="section-bar">
        <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;">
          <div class="pill-toggle">
            <button type="button" class="pill-opt active" data-vault-soul="eva" id="vaultBtnEva">Eva 账本 (TG)</button>
            <button type="button" class="pill-opt" data-vault-soul="una" id="vaultBtnUna">Una 记忆 (QQ)</button>
          </div>
          <span class="badge" id="vaultCountBadge">0 条</span>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          <button type="button" id="addMemBtn" class="btn btn-primary btn-sm" data-i18n="addMem">+ 新增记忆</button>
          <a id="exportJsonBtn" class="btn btn-sm" href="/api/memories/eva/export?format=json" data-i18n="expJson">导出 JSON</a>
          <a id="exportMdBtn" class="btn btn-sm" href="/api/memories/eva/export?format=md" data-i18n="expMd">导出 Markdown</a>
        </div>
      </div>

      <div class="toolbar">
        <input id="memSearchInput" class="input" data-i18n-ph="memSearchPh" placeholder="FTS5 关键词 / 标签检索..." />
        <select id="memCatFilter" class="select"></select>
        <select id="memStarFilter" class="select">
          <option value="0">★ 全部星级</option>
          <option value="5">★★★★★ 仅 5 星</option>
          <option value="4">★★★★+ 4 星以上</option>
          <option value="3">★★★+ 3 星以上</option>
        </select>
        <label style="display:inline-flex;align-items:center;gap:6px;font-size:12.5px;color:var(--ink-2);">
          <input type="checkbox" id="memPinOnlyChk" />
          <span data-i18n="pinnedOnly">仅看永存置顶</span>
        </label>
      </div>

      <div id="memGrid" class="mem-grid"></div>
    </section>

    <!-- TAB 3: Diary Peek Log -->
    <section id="pane-peeks" class="tab-pane" hidden>
      <div class="section-bar">
        <h2 class="section-h" data-i18n="peekTitle">姐妹「只读偷看日记」时间线</h2>
        <button type="button" id="refreshPeeksBtn" class="btn btn-sm" data-i18n="refresh">刷新</button>
      </div>
      <div id="peekList" class="peek-list"></div>
    </section>

    <!-- TAB 4: Schedules & Persona Studio -->
    <section id="pane-settings" class="tab-pane" hidden>
      <div class="section-bar">
        <h2 class="section-h" data-i18n="settingsTitle">定时任务与双生人设热更新</h2>
        <button type="button" id="saveSettingsBtn" class="btn btn-primary" data-i18n="saveSettings">热保存（免重启）</button>
      </div>

      <div class="card" style="margin-bottom:18px;">
        <div class="kpi-label" style="margin-bottom:10px;" data-i18n="presetsLabel">一键人设状态预设</div>
        <div id="presetGrid" class="preset-grid"></div>
        <div class="grid-4" style="margin-bottom:0;">
          <div>
            <label class="field-label" data-i18n="lblNewsTime">Eva 早报时间 (HH:MM)</label>
            <input id="setNewsTime" class="input" placeholder="08:00" />
          </div>
          <div>
            <label class="field-label" data-i18n="lblCheckinTime">Eva 深夜复盘 (HH:MM)</label>
            <input id="setCheckinTime" class="input" placeholder="23:30" />
          </div>
          <div>
            <label class="field-label" data-i18n="lblGhTime">GitHub 日榜定时 (留空关闭)</label>
            <input id="setGhTime" class="input" placeholder="20:00" />
          </div>
          <div>
            <label class="field-label" data-i18n="lblPatrolMin">巡逻间隔 (分钟)</label>
            <input id="setPatrolMin" class="input" type="number" min="10" max="1440" />
          </div>
        </div>
      </div>

      <div class="grid-2">
        <div class="card card-eva">
          <div class="section-bar" style="margin-bottom:10px;">
            <span class="badge badge-eva">EVA · TELEGRAM</span>
          </div>
          <label class="field-label" data-i18n="lblEvaPersona">Eva 补充设定 (EVA_EXTRA_PERSONA)</label>
          <textarea id="setEvaPersona" class="textarea" rows="5"></textarea>
        </div>
        <div class="card card-una">
          <div class="section-bar" style="margin-bottom:10px;">
            <span class="badge badge-una">UNA · QQ C2C</span>
          </div>
          <label class="field-label" data-i18n="lblUnaPersona">Una 补充设定 (EXTRA_PERSONA)</label>
          <textarea id="setUnaPersona" class="textarea" rows="5"></textarea>
        </div>
      </div>
    </section>
  </main>
</div>

<!-- Add / Edit Memory Modal -->
<div id="memModalBackdrop" class="modal-backdrop" hidden>
  <form id="memModalForm" class="modal">
    <div class="section-bar" style="margin:0;">
      <h3 id="memModalTitle" style="margin:0;font-family:var(--font-display);font-size:22px;">编辑记忆</h3>
      <button type="button" id="closeModalBtn" class="btn btn-sm">✕</button>
    </div>
    <input type="hidden" id="editMemId" />
    <div>
      <label class="field-label" data-i18n="mContent">核心事实（≤180字）</label>
      <textarea id="editMemContent" class="textarea" required maxlength="180"></textarea>
    </div>
    <div class="modal-row">
      <div>
        <label class="field-label" data-i18n="mCategory">分类</label>
        <select id="editMemCategory" class="select"></select>
      </div>
      <div>
        <label class="field-label" data-i18n="mImportance">重要度 (1~5)</label>
        <select id="editMemImportance" class="select">
          <option value="5">★★★★★ (5)</option>
          <option value="4">★★★★ (4)</option>
          <option value="3">★★★ (3)</option>
          <option value="2">★★ (2)</option>
          <option value="1">★ (1)</option>
        </select>
      </div>
    </div>
    <div>
      <label class="field-label" data-i18n="mFeeling">第一人称心声</label>
      <input id="editMemFeeling" class="input" maxlength="140" />
    </div>
    <div class="modal-row">
      <div>
        <label class="field-label" data-i18n="mTags">检索标签（逗号分隔）</label>
        <input id="editMemTags" class="input" placeholder="flag, 熬夜, 目标" />
      </div>
      <div style="display:flex;align-items:flex-end;padding-bottom:8px;">
        <label style="display:inline-flex;align-items:center;gap:8px;font-size:13px;">
          <input type="checkbox" id="editMemPinned" />
          <span data-i18n="mPinned">永久置顶（常驻脑海）</span>
        </label>
      </div>
    </div>
    <div style="display:flex;justify-content:flex-end;gap:8px;margin-top:4px;">
      <button type="button" id="cancelModalBtn" class="btn btn-sm" data-i18n="cancel">取消</button>
      <button type="submit" class="btn btn-primary btn-sm" data-i18n="save">保存并同步 FTS5</button>
    </div>
  </form>
</div>

<div id="toast" class="toast" role="status" aria-live="polite"></div>

<script>
(() => {
  const $ = (s) => document.querySelector(s);
  const $$ = (s) => Array.from(document.querySelectorAll(s));
  let lang = localStorage.getItem("una_admin_lang") || "zh";
  let currentSoul = "eva";
  let categories = ["约定与羁绊", "情绪与心事", "目标与计划", "偏好与习惯", "重要经历", "特意叮嘱", "其他"];
  let presets = [];
  let cachedMemories = [];

  const I18N = {
    zh: {
      loginSub: "输入 ADMIN_PASSWORD 进入双生记忆与状态控制台（本地隔离，绝不回显 API 密钥）。",
      pwdLabel: "管理口令 / ADMIN PASSWORD", loginBtn: "解锁控制台",
      tabOverview: "总览与触发", tabVaults: "双生记忆库", tabPeeks: "偷看日记日志", tabSettings: "日程与人设",
      logout: "退出", kpiRam: "常驻内存 / 运行时长", kpiEva: "Eva 独立账本 (TG)", kpiUna: "Una 独立记忆 (QQ)",
      kpiGuard: "API 安全阀 (今日)", opsTitle: "运行通道与定时状态", refresh: "刷新",
      triggerTitle: "即时测试与双人小剧场", pushToTg: "同步推送到 Telegram",
      trigNews: "试跑 08:00 早报", trigPatrol: "试跑 4h 巡逻", trigGithub: "试跑 GitHub 热榜",
      councilPh: "输入议题试跑 Una × Eva 双人同屏小剧场...", runCouncil: "开演",
      addMem: "+ 新增记忆", expJson: "导出 JSON", expMd: "导出 Markdown",
      memSearchPh: "FTS5 关键词 / 标签检索...", pinnedOnly: "仅看永存置顶",
      peekTitle: "姐妹「只读偷看日记」时间线", settingsTitle: "定时任务与双生人设热更新",
      saveSettings: "热保存（免重启）", presetsLabel: "一键人设状态预设",
      lblNewsTime: "Eva 早报时间 (HH:MM)", lblCheckinTime: "Eva 深夜复盘 (HH:MM)",
      lblGhTime: "GitHub 日榜定时 (留空关闭)", lblPatrolMin: "巡逻间隔 (分钟)",
      lblEvaPersona: "Eva 补充设定 (EVA_EXTRA_PERSONA)", lblUnaPersona: "Una 补充设定 (EXTRA_PERSONA)",
      mContent: "核心事实（≤180字）", mCategory: "分类", mImportance: "重要度 (1~5)",
      mFeeling: "第一人称心声", mTags: "检索标签（逗号分隔）", mPinned: "永久置顶（常驻脑海）",
      cancel: "取消", save: "保存并同步 FTS5", allCats: "全部分类",
      noMem: "当前筛选条件下没有记忆条目。", noPeeks: "暂无姐妹偷看日记记录——平时在 QQ 或 Telegram 聊起对方名字即可触发。"
    },
    en: {
      loginSub: "Enter ADMIN_PASSWORD to unlock the Twin-Soul Memory & Ops Console (zero raw API keys exposed).",
      pwdLabel: "ADMIN PASSWORD", loginBtn: "Unlock Console",
      tabOverview: "Overview & Ops", tabVaults: "Twin Vaults", tabPeeks: "Diary Peek Log", tabSettings: "Schedule & Persona",
      logout: "Sign Out", kpiRam: "RSS Memory / Uptime", kpiEva: "Eva Ledger (TG)", kpiUna: "Una Vault (QQ)",
      kpiGuard: "API Safety Guard (Day)", opsTitle: "Channels & Schedules", refresh: "Refresh",
      triggerTitle: "Live Test Triggers & Twin Council", pushToTg: "Also push to Telegram",
      trigNews: "Test 08:00 Briefing", trigPatrol: "Test 4h Patrol", trigGithub: "Test GitHub Trending",
      councilPh: "Enter a dilemma to run Una × Eva Twin Council...", runCouncil: "Run Theatre",
      addMem: "+ Add Memory", expJson: "Export JSON", expMd: "Export Markdown",
      memSearchPh: "Search FTS5 keywords or tags...", pinnedOnly: "Pinned only",
      peekTitle: "Sister Read-Only Diary Peek Timeline", settingsTitle: "Hot-Reloadable Schedules & Persona Studio",
      saveSettings: "Hot Save (No Restart)", presetsLabel: "One-Click Persona Presets",
      lblNewsTime: "Eva Briefing (HH:MM)", lblCheckinTime: "Nightly Roast (HH:MM)",
      lblGhTime: "GitHub Daily (blank = off)", lblPatrolMin: "Patrol Interval (min)",
      lblEvaPersona: "Eva Extra Persona", lblUnaPersona: "Una Extra Persona",
      mContent: "Core Fact (≤180 chars)", mCategory: "Category", mImportance: "Importance (1-5)",
      mFeeling: "Inner Note", mTags: "Recall Tags (comma-separated)", mPinned: "Pin Permanently",
      cancel: "Cancel", save: "Save & Sync FTS5", allCats: "All Categories",
      noMem: "No memories match the current filter.", noPeeks: "No diary peeks logged yet — mention Una or Eva in chat to spark one."
    }
  };

  function t(k) { return (I18N[lang] || I18N.zh)[k] || k; }
  function esc(s) { return String(s || "").replace(/[&<>"']/g, (c) => ({ "&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;" }[c])); }
  function toast(msg) {
    const el = $("#toast");
    el.textContent = msg;
    el.classList.add("show");
    clearTimeout(el._t);
    el._t = setTimeout(() => el.classList.remove("show"), 2600);
  }

  async function api(url, opts = {}) {
    const headers = Object.assign({ "X-Requested-With": "UnaAdmin" }, opts.headers || {});
    if (opts.body && typeof opts.body === "object") {
      headers["Content-Type"] = "application/json";
      opts.body = JSON.stringify(opts.body);
    }
    const r = await fetch(url, Object.assign({}, opts, { headers, credentials: "same-origin" }));
    const data = await r.json().catch(() => ({}));
    if (r.status === 401 && url !== "/api/auth/login") {
      showLogin();
      throw new Error("Unauthorized");
    }
    if (!r.ok) throw new Error(data.error || `HTTP ${r.status}`);
    return data;
  }

  function applyI18n() {
    document.documentElement.lang = lang === "en" ? "en" : "zh-CN";
    $$("[data-i18n]").forEach((el) => { el.textContent = t(el.dataset.i18n); });
    $$("[data-i18n-ph]").forEach((el) => { el.placeholder = t(el.dataset.i18nPh); });
    $$("[data-lang]").forEach((b) => b.classList.toggle("active", b.dataset.lang === lang));
    renderCategoryOptions();
    renderPresets();
  }

  function showLogin() { $("#appView").hidden = true; $("#loginView").hidden = false; }
  function showApp() { $("#loginView").hidden = true; $("#appView").hidden = false; }

  function renderCategoryOptions() {
    const cur = $("#memCatFilter").value;
    $("#memCatFilter").innerHTML = `<option value="">${esc(t("allCats"))}</option>` +
      categories.map((c) => `<option value="${esc(c)}">${esc(c)}</option>`).join("");
    $("#memCatFilter").value = cur;
    $("#editMemCategory").innerHTML = categories.map((c) => `<option value="${esc(c)}">${esc(c)}</option>`).join("");
  }

  function renderPresets() {
    $("#presetGrid").innerHTML = presets.map((p) => `
      <button type="button" class="preset-card" data-preset="${esc(p.id)}">
        <strong>${esc(lang === "en" ? p.name_en : p.name)}</strong>
        <span>${esc(lang === "en" ? p.desc_en : p.desc)}</span>
      </button>
    `).join("");
    $$("[data-preset]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const p = presets.find((x) => x.id === btn.dataset.preset);
        if (!p) return;
        $("#setUnaPersona").value = p.una_extra_persona;
        $("#setEvaPersona").value = p.eva_extra_persona;
        toast(lang === "en" ? `Loaded preset: ${p.name_en}` : `已载入预设：${p.name}（点击热保存生效）`);
      });
    });
  }

  function fmtUptime(sec) {
    const d = Math.floor(sec / 86400);
    const h = Math.floor((sec % 86400) / 3600);
    const m = Math.floor((sec % 3600) / 60);
    return lang === "en" ? `Uptime ${d}d ${h}h ${m}m` : `已运行 ${d}天 ${h}时 ${m}分`;
  }

  async function loadStatus() {
    const s = await api("/api/status");
    categories = s.categories || categories;
    presets = s.presets || presets;
    renderCategoryOptions();
    renderPresets();

    $("#topBrand").textContent = `${s.una_name} × ${s.eva_name}`;
    $("#kpiRamVal").textContent = `${s.memory_mb} MB`;
    $("#kpiUptime").textContent = fmtUptime(s.uptime_sec);
    $("#kpiEvaVal").textContent = s.eva_memories;
    $("#kpiUnaVal").textContent = s.una_memories;
    $("#kpiGuardVal").textContent = `${s.api_guard.day_used} / ${s.api_guard.day_max}`;
    const pct = Math.min(100, Math.round((s.api_guard.day_used / Math.max(1, s.api_guard.day_max)) * 100));
    $("#kpiGuardBar").style.width = `${pct}%`;
    $("#kpiGuardSub").textContent = s.api_guard.circuit_cooldown_sec > 0
      ? `Circuit Open (${s.api_guard.circuit_cooldown_sec}s)`
      : `${lang === "en" ? "This min" : "本分钟"} ${s.api_guard.minute_used}/${s.api_guard.minute_max} · ${lang === "en" ? "Peeks" : "偷看"} ${s.peek_count} · /whip ${s.active_whips}`;

    const ch = s.channels || {};
    $("#channelBadges").innerHTML = [
      `<span class="badge ${ch.tg_enabled ? "badge-eva" : ""}">Telegram Eva: ${ch.tg_enabled ? "ON" : "OFF"}</span>`,
      `<span class="badge ${ch.qq_enabled ? "badge-una" : ""}">QQ Una: ${ch.qq_enabled ? "ON" : "OFF"}</span>`,
      `<span class="badge badge-gold">Model: ${esc(ch.llm_model || "default")}</span>`,
      `<span class="badge ${ch.tavily_configured ? "badge-sage" : ""}">Tavily: ${ch.tavily_configured ? "OK" : "Fallback"}</span>`,
      `<span class="badge ${ch.github_token_configured ? "badge-sage" : ""}">GitHub Token: ${ch.github_token_configured ? "OK" : "Public"}</span>`
    ].join("");

    const st = s.settings || {};
    $("#scheduleSummary").innerHTML = `
      <div>• ${esc(t("lblNewsTime"))}: <strong>${esc(st.eva_news_time || "08:00")}</strong></div>
      <div>• ${esc(t("lblCheckinTime"))}: <strong>${esc(st.eva_checkin_time || "23:30")}</strong></div>
      <div>• ${esc(t("lblGhTime"))}: <strong>${esc(st.eva_github_trending_time || (lang === "en" ? "Off (on-demand)" : "关闭（按需 /开源）"))}</strong></div>
      <div>• ${esc(t("lblPatrolMin"))}: <strong>${esc(st.patrol_interval_min || 240)} min</strong></div>
    `;
    $("#setNewsTime").value = st.eva_news_time || "08:00";
    $("#setCheckinTime").value = st.eva_checkin_time || "23:30";
    $("#setGhTime").value = st.eva_github_trending_time || "";
    $("#setPatrolMin").value = st.patrol_interval_min || 240;
    $("#setEvaPersona").value = st.eva_extra_persona || "";
    $("#setUnaPersona").value = st.una_extra_persona || "";
  }

  async function loadMemories() {
    document.documentElement.dataset.soul = currentSoul;
    $$("[data-vault-soul]").forEach((b) => b.classList.toggle("active", b.dataset.vaultSoul === currentSoul));
    $("#exportJsonBtn").href = `/api/memories/${currentSoul}/export?format=json`;
    $("#exportMdBtn").href = `/api/memories/${currentSoul}/export?format=md`;

    const qs = new URLSearchParams({
      soul: currentSoul,
      q: $("#memSearchInput").value.trim(),
      category: $("#memCatFilter").value,
      min_imp: $("#memStarFilter").value,
      pinned: $("#memPinOnlyChk").checked ? "1" : "0"
    });
    const data = await api(`/api/memories?${qs.toString()}`);
    cachedMemories = data.items || [];
    $("#vaultCountBadge").textContent = `${cachedMemories.length} / ${data.total}`;

    if (!cachedMemories.length) {
      $("#memGrid").innerHTML = `<div class="card" style="grid-column:1/-1;color:var(--ink-muted);">${esc(t("noMem"))}</div>`;
      return;
    }

    $("#memGrid").innerHTML = cachedMemories.map((m) => `
      <article class="mem-card is-${currentSoul}">
        <div class="mem-top">
          <span class="mem-stars">#${m.id} ${"★".repeat(Math.max(1, Math.min(5, m.importance)))}</span>
          <div style="display:flex;gap:5px;flex-wrap:wrap;">
            ${m.pinned ? `<span class="badge badge-gold">PINNED</span>` : ""}
            <span class="badge ${currentSoul === "eva" ? "badge-eva" : "badge-una"}">${esc(m.category)}</span>
          </div>
        </div>
        <p class="mem-content">${esc(m.content)}</p>
        ${m.feeling ? `<p class="mem-feeling">${esc(m.feeling)}</p>` : ""}
        <div class="mem-tags">${(m.tags || []).map((tg) => `<span class="tag-chip">#${esc(tg)}</span>`).join("")}</div>
        <div class="mem-foot">
          <span style="font-family:var(--font-mono);font-size:11px;color:var(--ink-muted);">${esc(m.date)} · ${m.recall_count}×</span>
          <div class="mem-actions">
            <button type="button" class="btn btn-sm" data-pin="${m.id}">${m.pinned ? "Unpin" : "Pin"}</button>
            <button type="button" class="btn btn-sm" data-edit="${m.id}">${lang === "en" ? "Edit" : "编辑"}</button>
            <button type="button" class="btn btn-sm btn-danger" data-del="${m.id}">${lang === "en" ? "Del" : "删"}</button>
          </div>
        </div>
      </article>
    `).join("");

    $$("[data-pin]").forEach((b) => b.addEventListener("click", async () => {
      await api(`/api/memories/${currentSoul}/${b.dataset.pin}/pin`, { method: "POST" });
      toast(lang === "en" ? "Pin state updated" : "置顶状态已更新");
      await loadMemories();
    }));
    $$("[data-edit]").forEach((b) => b.addEventListener("click", () => {
      const m = cachedMemories.find((x) => String(x.id) === b.dataset.edit);
      if (m) openMemModal(m);
    }));
    $$("[data-del]").forEach((b) => b.addEventListener("click", async () => {
      if (!confirm(lang === "en" ? `Delete memory #${b.dataset.del}?` : `确定彻底删除记忆 #${b.dataset.del}？`)) return;
      await api(`/api/memories/${currentSoul}/${b.dataset.del}`, { method: "DELETE" });
      toast(lang === "en" ? "Memory deleted" : "已删除并同步清理 FTS5 索引");
      await loadMemories();
      await loadStatus();
    }));
  }

  function openMemModal(item = null) {
    $("#editMemId").value = item ? String(item.id) : "";
    $("#memModalTitle").textContent = item
      ? (lang === "en" ? `Edit #${item.id} (${currentSoul.toUpperCase()})` : `编辑 #${item.id}（${currentSoul.toUpperCase()}）`)
      : (lang === "en" ? `Add Memory (${currentSoul.toUpperCase()})` : `新增记忆（${currentSoul.toUpperCase()}）`);
    $("#editMemContent").value = item ? item.content : "";
    $("#editMemCategory").value = item ? item.category : categories[0];
    $("#editMemImportance").value = item ? String(item.importance) : "4";
    $("#editMemFeeling").value = item ? (item.feeling || "") : "";
    $("#editMemTags").value = item ? (item.tags || []).join(", ") : "";
    $("#editMemPinned").checked = item ? !!item.pinned : false;
    $("#memModalBackdrop").hidden = false;
  }
  function closeMemModal() { $("#memModalBackdrop").hidden = true; }

  async function loadPeeks() {
    const data = await api("/api/peeks?limit=60");
    const events = data.events || [];
    if (!events.length) {
      $("#peekList").innerHTML = `<div class="card" style="color:var(--ink-muted);">${esc(t("noPeeks"))}</div>`;
      return;
    }
    $("#peekList").innerHTML = events.map((ev) => {
      const isEva = ev.reader_soul === "eva";
      const dirBadge = isEva
        ? `<span class="badge badge-eva">EVA → UNA</span>`
        : `<span class="badge badge-una">UNA → EVA</span>`;
      const modeBadge = ev.explicit
        ? `<span class="badge badge-gold">${lang === "en" ? "Explicit Mention" : "显式提及"}</span>`
        : `<span class="badge badge-sage">${lang === "en" ? "Spontaneous" : "偶发偷瞄"}</span>`;
      const itemsHtml = (ev.items || []).map((it) => `
        <div style="padding:8px 10px;border-radius:10px;background:var(--surface-alt);margin-top:6px;">
          <div style="font-size:12px;color:var(--eva-gold);font-family:var(--font-mono);">#${it.id} ${"★".repeat(Math.max(1, Math.min(5, it.importance || 3)))} · ${esc(it.category)}</div>
          <div style="margin-top:3px;">${esc(it.content)}</div>
        </div>
      `).join("");
      return `
        <article class="peek-item ${isEva ? "dir-eva" : "dir-una"}">
          <div class="peek-meta">
            <div>${dirBadge}</div>
            <div>${modeBadge}</div>
            <div>${esc(ev.time)}</div>
          </div>
          <div>
            ${ev.trigger ? `<div style="font-size:12.5px;color:var(--ink-muted);">Trigger: “${esc(ev.trigger)}”</div>` : ""}
            ${itemsHtml}
          </div>
        </article>
      `;
    }).join("");
  }

  // Event Bindings
  $("#loginForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    $("#loginErr").textContent = "";
    try {
      await api("/api/auth/login", { method: "POST", body: { password: $("#pwdInput").value } });
      $("#pwdInput").value = "";
      showApp();
      await Promise.all([loadStatus(), loadMemories(), loadPeeks()]);
      toast(lang === "en" ? "Welcome back" : "控制台已解锁");
    } catch (err) {
      $("#loginErr").textContent = err.message;
    }
  });

  $("#logoutBtn").addEventListener("click", async () => {
    await api("/api/auth/logout", { method: "POST" }).catch(() => {});
    showLogin();
  });

  $$("[data-lang]").forEach((b) => b.addEventListener("click", () => {
    lang = b.dataset.lang;
    localStorage.setItem("una_admin_lang", lang);
    applyI18n();
    loadStatus().catch(() => {});
    loadMemories().catch(() => {});
    loadPeeks().catch(() => {});
  }));

  $$(".nav-tab").forEach((btn) => btn.addEventListener("click", () => {
    $$(".nav-tab").forEach((b) => b.classList.toggle("active", b === btn));
    $$(".tab-pane").forEach((p) => { p.hidden = p.id !== `pane-${btn.dataset.tab}`; });
    if (btn.dataset.tab === "vaults") loadMemories().catch(() => {});
    if (btn.dataset.tab === "peeks") loadPeeks().catch(() => {});
    if (btn.dataset.tab === "overview") loadStatus().catch(() => {});
  }));

  $$("[data-vault-soul]").forEach((b) => b.addEventListener("click", () => {
    currentSoul = b.dataset.vaultSoul;
    loadMemories().catch(() => {});
  }));

  let searchTimer = null;
  $("#memSearchInput").addEventListener("input", () => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => loadMemories().catch(() => {}), 200);
  });
  $("#memCatFilter").addEventListener("change", () => loadMemories().catch(() => {}));
  $("#memStarFilter").addEventListener("change", () => loadMemories().catch(() => {}));
  $("#memPinOnlyChk").addEventListener("change", () => loadMemories().catch(() => {}));
  $("#addMemBtn").addEventListener("click", () => openMemModal(null));
  $("#closeModalBtn").addEventListener("click", closeMemModal);
  $("#cancelModalBtn").addEventListener("click", closeMemModal);
  $("#refreshStatusBtn").addEventListener("click", () => loadStatus().then(() => toast(lang === "en" ? "Refreshed" : "状态已刷新")));
  $("#refreshPeeksBtn").addEventListener("click", () => loadPeeks().then(() => toast(lang === "en" ? "Timeline refreshed" : "时间线已刷新")));

  $("#memModalForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const mid = $("#editMemId").value;
    const payload = {
      soul: currentSoul,
      content: $("#editMemContent").value.trim(),
      category: $("#editMemCategory").value,
      importance: Number($("#editMemImportance").value),
      feeling: $("#editMemFeeling").value.trim(),
      tags: $("#editMemTags").value.split(/[,，\s]+/).map((x) => x.trim()).filter(Boolean),
      pinned: $("#editMemPinned").checked
    };
    try {
      if (mid) {
        await api(`/api/memories/${currentSoul}/${mid}`, { method: "PUT", body: payload });
      } else {
        await api("/api/memories", { method: "POST", body: payload });
      }
      closeMemModal();
      toast(lang === "en" ? "Saved & FTS5 synced" : "记忆已保存并同步 FTS5");
      await Promise.all([loadMemories(), loadStatus()]);
    } catch (err) {
      toast(err.message);
    }
  });

  $("#saveSettingsBtn").addEventListener("click", async () => {
    try {
      await api("/api/settings", {
        method: "POST",
        body: {
          eva_news_time: $("#setNewsTime").value.trim(),
          eva_checkin_time: $("#setCheckinTime").value.trim(),
          eva_github_trending_time: $("#setGhTime").value.trim(),
          patrol_interval_min: Number($("#setPatrolMin").value || 240),
          eva_extra_persona: $("#setEvaPersona").value.trim(),
          una_extra_persona: $("#setUnaPersona").value.trim()
        }
      });
      toast(lang === "en" ? "Settings hot-reloaded" : "已热保存生效（无需重启进程）");
      await loadStatus();
    } catch (err) {
      toast(err.message);
    }
  });

  async function runTrigger(action, extra = {}) {
    const out = $("#triggerOutput");
    out.hidden = false;
    out.textContent = lang === "en" ? "Running live request..." : "正在实时执行，请稍候...";
    try {
      const res = await api("/api/trigger", {
        method: "POST",
        body: Object.assign({ action, push: $("#triggerPushChk").checked }, extra)
      });
      out.textContent = (res.pushed ? "[✓ 已同步推送至 Telegram]\n\n" : "") + (res.output || "");
      toast(lang === "en" ? "Trigger completed" : "执行完成");
    } catch (err) {
      out.textContent = `Error: ${err.message}`;
    }
  }

  $$("[data-trigger]").forEach((b) => b.addEventListener("click", () => runTrigger(b.dataset.trigger)));
  $("#councilForm").addEventListener("submit", (e) => {
    e.preventDefault();
    const topic = $("#councilTopicInput").value.trim();
    if (!topic) { toast(lang === "en" ? "Enter a topic first" : "请先输入讨论议题"); return; }
    runTrigger("council", { topic });
  });

  // Boot
  applyI18n();
  api("/api/auth/me").then(async (me) => {
    if (me.authenticated) {
      showApp();
      await Promise.all([loadStatus(), loadMemories(), loadPeeks()]);
    } else {
      showLogin();
    }
  }).catch(() => showLogin());
})();
</script>
</body>
</html>
"""
