import copy
import io
import json
import random
import re
import time
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

INTERVIEW_DEFAULT_ROUNDS = 8
INTERVIEW_MIN_ROUNDS = 4
INTERVIEW_MAX_ROUNDS_CAP = 12
HARD_MAX_DRILL_STREAK = 3
EASY_MAX_DRILL_STREAK = 2
MAX_CLARIFY_PER_ROUND = 2
INTERVIEW_TTL_SECONDS = 45 * 60
PENDING_UPLOAD_TTL_SECONDS = 5 * 60

MAX_DOC_BYTES = 10 * 1024 * 1024
MAX_DOC_XML_UNCOMPRESSED = 5 * 1024 * 1024
MAX_DOC_TEXT_CHARS = 14000

WEAKNESS_SOURCE = "interview_weakness"
SUPPORTED_DOC_EXTS = (".pdf", ".docx", ".md", ".markdown", ".txt")
LEGACY_WORD_EXTS = (".doc",)

STAGE_PROJECT = "PROJECT_DEEP_DIVE"
STAGE_SCENARIO = "TECH_SCENARIO"
STAGE_REVERSE_QA = "REVERSE_QA"
STAGE_DEBRIEF = "DEBRIEF"

STAGE_LABELS = {
    STAGE_PROJECT: "简历项目深挖",
    STAGE_SCENARIO: "技术场景与架构排障",
    STAGE_REVERSE_QA: "候选人反问环节",
    STAGE_DEBRIEF: "终审复盘",
}

HARD_MODE_ALIASES = frozenset({"hard", "strict", "压力", "压力面", "严格"})
EASY_MODE_ALIASES = frozenset({"easy", "guide", "gentle", "宽松", "引导", "引导面"})

_URL_RE = re.compile(r"https?://[^\s<>)\]]+")
_ID_CARD_RE = re.compile(
    r"(?<![0-9A-Za-z])[1-9]\d{5}[\s-]?(?:19|20)\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])[\s-]?\d{3}[\dXx](?![0-9A-Za-z])"
)
_PHONE_RE = re.compile(r"(?<!\d)(?:\+?86[\s-]?)?1[3-9]\d[\s-]?\d{4}[\s-]?\d{4}(?!\d)")
_NON_PHONE_CTX_RE = re.compile(
    r"(?:订单号|流水号|运单号|工单号|单号|编号|trace_?id|order_?id|request_?id|span_?id|job_?id)\s*[:：=#]?\s*$",
    re.I,
)
_EMAIL_RE = re.compile(r"(?<![A-Za-z0-9._%+-])([A-Za-z0-9._%+-]+)@([A-Za-z0-9.-]+\.[A-Za-z]{2,})(?![A-Za-z0-9-])")
_EMAIL_SKIP_USERS = frozenset({"git", "ssh", "root", "deploy", "ci", "runner"})
_EMAIL_SKIP_TLDS = (".local", ".internal", ".lan", ".corp", ".svc", ".cluster")
_WECHAT_RE = re.compile(
    r"(?<![A-Za-z0-9_])(?:微信|wechat|wx)\s*(?:(?:账号|号|id)\s*[:：]?\s+|(?:账号|号|id)\s*[:：]\s*|[:：]\s*)"
    r"(?:[A-Za-z_][A-Za-z0-9_-]{4,24}|1[3-9]\d[\s-]?\d{4}[\s-]?\d{4})",
    re.I,
)

_INTERVIEW_STOP_PHRASES = frozenset({
    "/stop", "结束面试", "交卷", "提前交卷", "退出面试", "不面了", "投降",
})
_INTERVIEW_NEXT_PHRASES = frozenset({
    "/next", "跳过", "跳过这题", "下一题", "换一题",
})
_INTERVIEW_HINT_PHRASES = frozenset({
    "/hint", "提示", "递纸条", "小纸条", "求救",
})
_NO_REVERSE_QUESTION_PHRASES = frozenset({
    "没有", "没有了", "没问题", "没有问题", "没有问题了", "暂时没有", "无", "没什么想问的",
})

_LEAK_MARKERS = (
    '"spotted_flaw"',
    '"user_intent"',
    '"answer_quality"',
    '"conquered_weakness_id"',
    '"honest_unknown"',
    '"clarify_reply"',
    '"attack_vectors"',
    '"resume_card"',
    '"jd_card"',
    '"tech_stack"',
    '"dimension"',
    '"domain"',
    '"verdict_text"',
    '"new_weaknesses"',
)

_FALLBACK_INTERVIEW_SEEDS = (
    "核心读多写少接口突然 P99 飙升 10 倍，热点缓存击穿且下游 DB 连接池被打满，你会如何先止血、定位根因并做长期架构治理？",
    "生产环境中的 RAG / AI Agent 服务出现首字延迟超 4 秒且偶发事实幻觉，你会如何设计离线评测基线、检索重排链路与线上兜底策略？",
    "需要设计一个高吞吐异步任务与幂等回调调度模块，面对下游超时抖动与重复投递，你会怎样设计状态机、存储约束与压测验收指标？",
    "回顾你亲自负责过最棘手的一次线上故障排障或核心模块重构：当时的业务约束是什么、放弃了哪个备选方案、最终用什么指标验证效果？",
)

_INGEST_SYSTEM_PROMPT = (
    "你是一线互联网与 AI 工程团队的资深技术主考官兼简历评审专家。"
    "你的风格冷静、克制、客观、一针见血，只关注真实工程复杂度、技术选型权衡、量化验证基线与职责边界。"
    "严禁使用任何轻浮口语、粗俗词汇或客服套话，严格按用户要求的 JSON 结构输出。"
)


def _safe_strict_int(val) -> int | None:
    """严格整数提取（显式排除 bool，防止 True == 1 误删错题 #1）"""
    if isinstance(val, bool):
        return None
    if isinstance(val, int):
        return val
    return None


def _safe_strict_int_list(val) -> list[int]:
    if not isinstance(val, (list, tuple)):
        return []
    out: list[int] = []
    for item in val:
        iv = _safe_strict_int(item)
        if iv is not None:
            out.append(iv)
    return out


def _safe_hint_level(val, default: int) -> int:
    if isinstance(val, bool) or val is None:
        return max(1, min(3, default))
    if isinstance(val, int):
        return max(1, min(3, val))
    if isinstance(val, str):
        m = re.search(r"[1-3]", val)
        if m:
            return int(m.group(0))
    return max(1, min(3, default))


def is_interview_stop_text(text: str) -> bool:
    s = (text or "").strip().lower()
    return s in _INTERVIEW_STOP_PHRASES or s.startswith("/stop ")


def is_interview_next_text(text: str) -> bool:
    s = (text or "").strip().lower()
    return s in _INTERVIEW_NEXT_PHRASES or s.startswith("/next ")


def is_interview_hint_text(text: str) -> bool:
    s = (text or "").strip().lower()
    return s in _INTERVIEW_HINT_PHRASES or s.startswith("/hint ")


def is_supported_document(filename: str = "", mime_type: str = "") -> bool:
    ext = Path(filename or "").suffix.lower()
    mime = (mime_type or "").lower().split(";")[0].strip()
    if ext in SUPPORTED_DOC_EXTS or ext in LEGACY_WORD_EXTS:
        return True
    return mime in {
        "application/pdf",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/msword",
        "text/plain",
        "text/markdown",
        "text/x-markdown",
    }


def _scrub_pii(text: str) -> tuple[str, list[str]]:
    """在任何 LLM 调用和状态落盘之前脱敏手机号、邮箱、身份证号与微信号（放行技术框架名与 Git SSH）"""
    if not text:
        return "", []
    found: list[str] = []
    out = text

    if _ID_CARD_RE.search(out):
        out = _ID_CARD_RE.sub("[证件号已脱敏]", out)
        found.append("证件号")

    phone_hit = False

    def _sub_phone(m: re.Match) -> str:
        nonlocal phone_hit
        ctx = out[max(0, m.start() - 24) : m.start()]
        if _NON_PHONE_CTX_RE.search(ctx):
            return m.group(0)
        phone_hit = True
        return "[手机已脱敏]"

    out = _PHONE_RE.sub(_sub_phone, out)
    if phone_hit:
        found.append("手机号")

    email_hit = False

    def _sub_email(m: re.Match) -> str:
        nonlocal email_hit
        local_p = m.group(1).lower()
        domain_p = m.group(2).lower()
        after = out[m.end() : m.end() + 1]
        if domain_p.endswith(_EMAIL_SKIP_TLDS):
            return m.group(0)
        if local_p in _EMAIL_SKIP_USERS and (after == ":" or domain_p in ("github.com", "gitlab.com", "gitee.com", "bitbucket.org")):
            return m.group(0)
        email_hit = True
        return "[邮箱已脱敏]"

    out = _EMAIL_RE.sub(_sub_email, out)
    if email_hit:
        found.append("邮箱")

    if _WECHAT_RE.search(out):
        out = _WECHAT_RE.sub("微信: [已脱敏]", out)
        found.append("微信号")
    return out, found


def _clean_extracted_text(raw: str) -> str:
    text = (raw or "").replace("\x00", "").replace("\r\n", "\n").replace("\r", "\n")
    lines = [" ".join(ln.split()) for ln in text.splitlines()]
    compact: list[str] = []
    blank_run = 0
    for ln in lines:
        if not ln:
            blank_run += 1
            if blank_run <= 1 and compact:
                compact.append("")
        else:
            blank_run = 0
            compact.append(ln)
    return "\n".join(compact).strip()[:MAX_DOC_TEXT_CHARS]


def _extract_docx_text(data: bytes) -> tuple[str, str]:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            names = set(zf.namelist())
            if "word/document.xml" not in names:
                return "", "这个 .docx 文件缺少正文结构，无法解析。"
            info = zf.getinfo("word/document.xml")
            if info.file_size > MAX_DOC_XML_UNCOMPRESSED:
                return "", "这个 .docx 文档正文过大，请精简后再发。"
            # 流式限额读取，严防伪造 ZipInfo.file_size 头的解压炸弹绕过内存上限
            with zf.open("word/document.xml", "r") as xf:
                xml_bytes = xf.read(MAX_DOC_XML_UNCOMPRESSED + 1)
            if len(xml_bytes) > MAX_DOC_XML_UNCOMPRESSED:
                return "", "这个 .docx 文档正文过大，请精简后再发。"
            if b"<!DOCTYPE" in xml_bytes[:4096] or b"<!ENTITY" in xml_bytes[:4096]:
                return "", "这个 .docx 包含不安全的 XML 实体声明，已拒绝解析。"
    except zipfile.BadZipFile:
        return "", "无法读取这个 .docx 文件（可能已损坏或实为旧版 .doc）。"
    except Exception as e:
        return "", f"解析 .docx 失败：{e}"

    try:
        root = ET.fromstring(xml_bytes)
    except Exception as e:
        return "", f"解析 .docx XML 失败：{e}"

    def _local(tag: str) -> str:
        return tag.split("}")[-1] if "}" in tag else tag

    def _para_text(p_elem: ET.Element) -> str:
        parts: list[str] = []
        for elem in p_elem.iter():
            lt = _local(elem.tag)
            if lt == "t" and elem.text:
                parts.append(elem.text)
            elif lt == "tab":
                parts.append(" ")
            elif lt == "br":
                parts.append("\n")
        return "".join(parts).strip()

    body = next((e for e in root if _local(e.tag) == "body"), root)
    blocks: list[str] = []
    for child in body:
        lt = _local(child.tag)
        if lt == "p":
            txt = _para_text(child)
            if txt:
                blocks.append(txt)
        elif lt == "tbl":
            for tr in child:
                if _local(tr.tag) != "tr":
                    continue
                cells: list[str] = []
                for tc in tr:
                    if _local(tc.tag) != "tc":
                        continue
                    cell_lines = [_para_text(p) for p in tc if _local(p.tag) == "p"]
                    cell_txt = " / ".join(x for x in cell_lines if x)
                    if cell_txt:
                        cells.append(cell_txt)
                if cells:
                    blocks.append(" | ".join(cells))

    cleaned = _clean_extracted_text("\n".join(blocks))
    if not cleaned:
        return "", "这份 .docx 里没有提取到有效文字内容（可能是纯图片简历，请导出带文字层的 .docx / .pdf / .md / .txt，或直接粘贴简历正文）。"
    return cleaned, ""


def _extract_pdf_text(data: bytes) -> tuple[str, str]:
    try:
        from pypdf import PdfReader  # type: ignore
    except ImportError:
        return (
            "",
            "当前运行环境未安装 pypdf，暂无法直接解析 .pdf；请在服务器执行 pip install pypdf，或改发 .docx / .md / .txt 原文件。",
        )
    try:
        reader = PdfReader(io.BytesIO(data))
        pages: list[str] = []
        total_chars = 0
        for page in reader.pages[:20]:
            txt = (page.extract_text() or "").strip()
            if txt:
                pages.append(txt)
                total_chars += len(txt)
                if total_chars >= MAX_DOC_TEXT_CHARS * 2:
                    break
        cleaned = _clean_extracted_text("\n\n".join(pages))
    except Exception as e:
        return "", f"解析 .pdf 失败（可能加密或文件损坏）：{e}"

    if len(cleaned) < 25:
        return (
            "",
            "这份 PDF 像是纯图片扫描件，没有可提取的文字层；请导出带文字层的 PDF / .docx / .md / .txt，或直接粘贴简历正文给 /interview resume。",
        )
    return cleaned, ""


def extract_document_text(data: bytes, filename: str = "", mime_type: str = "") -> tuple[str, str]:
    """提取 .pdf / .docx / .md / .txt 文档纯文本；返回 (text, error_msg)"""
    if not data:
        return "", "文档内容为空。"
    if len(data) > MAX_DOC_BYTES:
        return "", f"文档超过 {MAX_DOC_BYTES // (1024 * 1024)} MB 上限，请压缩或精简后再发。"

    ext = Path(filename or "").suffix.lower()
    mime = (mime_type or "").lower().split(";")[0].strip()

    if ext in LEGACY_WORD_EXTS or (mime == "application/msword" and ext != ".docx"):
        return "", "暂不支持老旧二进制 .doc 格式，请在 Word/WPS 中另存为 .docx 或 .pdf 后发我。"

    if ext == ".docx" or mime == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
        return _extract_docx_text(data)

    if ext == ".pdf" or mime == "application/pdf":
        return _extract_pdf_text(data)

    if ext in (".md", ".markdown", ".txt") or mime in ("text/plain", "text/markdown", "text/x-markdown"):
        sample = data[: 256 * 1024]
        decoded = ""
        for enc in ("utf-8-sig", "utf-8", "gb18030"):
            try:
                decoded = sample.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        if not decoded:
            decoded = sample.decode("utf-8", errors="replace")
        cleaned = _clean_extracted_text(decoded)
        return (cleaned, "") if cleaned else ("", "这个文本文档是空的。")

    return "", f"暂不支持该文件格式（{ext or mime or '未知'}），目前支持 .pdf / .docx / .md / .txt 文档。"


_JSON_ESC_MAP = {
    '"': '"',
    "\\": "\\",
    "/": "/",
    "b": "\b",
    "f": "\f",
    "n": "\n",
    "r": "\r",
    "t": "\t",
}


def _unescape_json_string_fragment(frag: str) -> str:
    # 若被 max_tokens 截断在奇数个反斜杠上，先去掉末尾孤立反斜杠
    trailing_bs = len(frag) - len(frag.rstrip("\\"))
    cleaned = frag[:-1] if trailing_bs % 2 == 1 else frag
    try:
        return json.loads(f'"{cleaned}"')
    except Exception:
        # 单遍正则反转义，防止先替换 \n 再替换 \\ 破坏字面量 \\n
        return re.sub(r'\\(["\\/bfnrt])', lambda m: _JSON_ESC_MAP[m.group(1)], cleaned)


def _extract_safe_json_and_reply(
    raw: str,
    fallback_reply: str,
    *,
    reply_key: str = "reply",
) -> tuple[dict, str]:
    """三级安全 JSON 解析兜底：1) 完整 JSON -> 2) 正则提取目标字段 -> 3) 暗盒防泄露熔断"""
    s = (raw or "").strip()
    if not s:
        return {}, fallback_reply

    stripped = re.sub(r"^```(?:json)?\s*", "", s)
    stripped = re.sub(r"\s*```$", "", stripped).strip()

    # 一级解析：提取最外层 {...} 并 json.loads
    start_idx = stripped.find("{")
    end_idx = stripped.rfind("}")
    if start_idx != -1 and end_idx > start_idx:
        candidate_json = stripped[start_idx : end_idx + 1]
        try:
            parsed = json.loads(candidate_json)
            if isinstance(parsed, dict):
                val = str(parsed.get(reply_key) or "").strip()
                if val and not any(mk in val for mk in _LEAK_MARKERS):
                    return parsed, val
                if val == "":
                    return parsed, fallback_reply
        except Exception:
            pass

    # 二级容错：针对截断或转义微瑕 JSON，用正则提取指定文本字段及核心标量字段
    partial: dict = {}
    for scalar_key in ("user_intent", "answer_quality", "action", "dimension", "domain"):
        sm = re.search(rf'"{scalar_key}"\s*:\s*"((?:[^"\\]|\\.)*)"', stripped)
        if sm:
            partial[scalar_key] = _unescape_json_string_fragment(sm.group(1)).strip()
    for int_key in ("hint_level", "conquered_weakness_id", "next_weakness_id", "target_weakness_id"):
        im = re.search(rf'"{int_key}"\s*:\s*(\d+)', stripped)
        if im:
            partial[int_key] = int(im.group(1))

    exact_m = re.search(rf'"{re.escape(reply_key)}"\s*:\s*"((?:[^"\\]|\\.)*)"', stripped)
    if exact_m:
        extracted = _unescape_json_string_fragment(exact_m.group(1)).strip()
        if extracted and not any(mk in extracted for mk in _LEAK_MARKERS):
            return partial, extracted

    # 兼容末尾被 max_tokens 截断（含截断在孤立反斜杠上）、缺少闭合引号的 reply 字段
    trunc_m = re.search(rf'"{re.escape(reply_key)}"\s*:\s*"((?:[^"\\]|\\.)*\\?)$', stripped)
    if trunc_m:
        extracted = _unescape_json_string_fragment(trunc_m.group(1)).strip()
        extracted = re.sub(r'"\s*\}\s*$', "", extracted).strip()
        if extracted and not any(mk in extracted for mk in _LEAK_MARKERS):
            return partial, extracted

    # 三级熔断：凡包含任何暗盒字段名或疑似损坏 JSON，严禁裸露给候选人
    looks_like_broken_json = (
        any(mk in stripped for mk in _LEAK_MARKERS)
        or stripped.startswith("{")
        or '"action"' in stripped
        or f'"{reply_key}"' in stripped
    )
    if looks_like_broken_json:
        print(f"[INTERVIEW JSON WARN] 触发三级安全熔断，已拦截破损暗盒输出（key={reply_key}）")
        return partial, fallback_reply

    return {}, stripped or fallback_reply


def _get_profile(agent, user_id: str) -> dict:
    profiles = agent.state.setdefault("interview_profiles", {})
    prof = profiles.get(user_id)
    return prof if isinstance(prof, dict) else {}


def _read_profile_resume_full(prof: dict) -> str:
    """向下兼容 V1 老存档（优先 resume_clean -> resume_raw -> resume_card）"""
    raw = str(prof.get("resume_clean") or prof.get("resume_raw") or prof.get("resume_card") or "").strip()
    scrubbed, _ = _scrub_pii(raw)
    return scrubbed[:3500]


def _read_profile_jd_full(prof: dict) -> str:
    raw = str(prof.get("jd_clean") or prof.get("jd_raw") or prof.get("jd_card") or "").strip()
    scrubbed, _ = _scrub_pii(raw)
    return scrubbed[:1500]


def _read_profile_attack_lines(prof: dict) -> list[str]:
    """优先读取 V2 结构化 attack_vectors，为空则回退读取 V1 red_flags"""
    vectors = prof.get("attack_vectors")
    lines: list[str] = []
    if isinstance(vectors, list):
        for v in vectors[:6]:
            if isinstance(v, dict):
                proj = str(v.get("project") or "").strip()
                claim = str(v.get("claim") or "").strip()
                angle = str(v.get("probe_angle") or "").strip()
                head = f"[{proj}] " if proj else ""
                body = " -> 深挖：".join(x for x in (claim, angle) if x)
                if body:
                    lines.append(f"{head}{body}"[:200])
    if lines:
        return lines
    flags = prof.get("red_flags")
    if isinstance(flags, list):
        return [str(f).strip()[:180] for f in flags[:6] if str(f).strip()]
    return []


def _get_open_weaknesses(agent, user_id: str, limit: int = 8) -> list[dict]:
    if hasattr(agent.rag, "get_memories_by_source"):
        return agent.rag.get_memories_by_source(user_id, WEAKNESS_SOURCE, limit=limit)
    return []


def get_active_interview(agent, user_id: str) -> dict | None:
    """读取当前用户的有效面试会话；超过 45 分钟自动散场绝不卡死日常聊天"""
    sessions = agent.state.setdefault("active_interview", {})
    sess = sessions.get(user_id)
    if not isinstance(sess, dict):
        return None
    if time.time() - float(sess.get("updated_at") or 0) > INTERVIEW_TTL_SECONDS:
        sessions.pop(user_id, None)
        agent.save_state()
        return None
    return sess


def clear_active_interview(agent, user_id: str):
    if isinstance(agent.state.get("active_interview"), dict):
        agent.state["active_interview"].pop(user_id, None)


def set_pending_interview_upload(agent, user_id: str, kind: str):
    """记录短时待上传状态（5 分钟 TTL），支持先发 /interview 或 /interview resume 后紧跟发文件或贴文字"""
    pending = agent.state.setdefault("interview_pending_upload", {})
    pending[user_id] = {"kind": kind, "ts": time.time()}
    agent.save_state()


def get_pending_interview_upload(agent, user_id: str) -> str:
    pending = agent.state.get("interview_pending_upload")
    if not isinstance(pending, dict):
        return ""
    entry = pending.get(user_id)
    if not isinstance(entry, dict):
        return ""
    if time.time() - float(entry.get("ts") or 0) > PENDING_UPLOAD_TTL_SECONDS:
        pending.pop(user_id, None)
        agent.save_state()
        return ""
    return str(entry.get("kind") or "")


def clear_pending_interview_upload(agent, user_id: str):
    pending = agent.state.get("interview_pending_upload")
    if isinstance(pending, dict) and user_id in pending:
        pending.pop(user_id, None)
        agent.save_state()


def compute_stage_for_round(round_no: int, max_rounds: int) -> str:
    """动态计算轮次所属阶段：前 ~50% 项目深挖 -> 中段技术场景 -> 最后 1 轮候选人反问"""
    if round_no >= max_rounds:
        return STAGE_REVERSE_QA
    project_end = min(max_rounds - 2, max(2, round(max_rounds * 0.5)))
    if round_no <= project_end:
        return STAGE_PROJECT
    return STAGE_SCENARIO


def _mode_display_label(mode: str, agent=None) -> str:
    eva_name = (agent.name if getattr(agent, "is_eva", True) else getattr(agent, "sister_name", "Eva")) if agent else "Eva"
    una_name = (agent.sister_name if getattr(agent, "is_eva", True) else getattr(agent, "name", "Una")) if agent else "Una"
    return f"{eva_name} 压力面" if mode == "hard" else f"{una_name} 引导面"


def _collect_memory_background(agent, user_id: str) -> str:
    """当用户未上传简历时，只读扫描双魂日常记忆库挖掘真实项目/技术栈/背景（严格遵守主人隔离）"""
    lines: list[str] = []
    for rag_store, label in ((agent.rag, agent.name), (agent.sister_rag, agent.sister_name)):
        if rag_store is None:
            continue
        uid = user_id if rag_store is agent.rag else (
            agent.resolve_sister_uid(user_id) if hasattr(agent, "resolve_sister_uid") else ""
        )
        if not uid:
            continue
        items = rag_store.get_resident_memories(uid, limit=8) + rag_store.get_recent_memories(uid, limit=6)
        seen_ids: set[int] = set()
        for m in items:
            if m["id"] in seen_ids or m.get("source") == WEAKNESS_SOURCE:
                continue
            seen_ids.add(m["id"])
            clean_c, _ = _scrub_pii(str(m["content"]))
            lines.append(f"[{label}/{m['category']}] {clean_c}")
    return "\n".join(lines[:14])


async def _expand_embedded_url(agent, raw_text: str) -> tuple[str, list[str]]:
    """若输入包含公网链接（如 GitHub 仓库或 JD 网页），自动抓取正文并执行 PII 脱敏"""
    m = _URL_RE.search(raw_text or "")
    if not m:
        return "", []
    url = m.group(0).rstrip(".,;!?，。；！？)）]】>》")
    try:
        fetched = await agent.run_read_url(url)
    except Exception:
        return "", []
    if not fetched or fetched.startswith(("该链接不是合法公网", "这个网页暂时打不开")):
        return "", []
    return _scrub_pii(fetched[:6000])


async def ingest_interview_material(
    agent,
    user_id: str,
    kind: str,
    *,
    text: str = "",
    doc_texts: list[tuple[str, str]] | None = None,
) -> str:
    """前置 PII 脱敏后录入简历或目标 JD（支持 .pdf/.docx/.md/.txt 文档、正文与公网链接）"""
    is_resume = kind == "resume"
    docs = doc_texts or []

    pii_found: list[str] = []

    def _record_pii(items: list[str]):
        for it in items:
            if it not in pii_found:
                pii_found.append(it)

    chunks: list[str] = []
    for fname, dtxt in docs:
        clean_doc, kinds = _scrub_pii(dtxt)
        _record_pii(kinds)
        chunks.append(f"【文档：{fname}】\n{clean_doc}")

    url_body, url_pii = await _expand_embedded_url(agent, text)
    _record_pii(url_pii)
    if url_body:
        chunks.append(url_body)

    if text.strip():
        clean_txt, txt_pii = _scrub_pii(text.strip())
        _record_pii(txt_pii)
        chunks.append(clean_txt)

    combined_clean = "\n\n".join(chunks).strip()
    if isinstance(agent.state.get("active_debate"), dict):
        agent.state["active_debate"].pop(user_id, None)
    if not combined_clean:
        set_pending_interview_upload(agent, user_id, kind)
        if is_resume:
            return (
                "请直接发送你的简历材料（接下来 5 分钟内直接发 `.pdf` / `.docx` / `.md` / `.txt` 原文件、"
                "或粘贴经历文字/GitHub 链接即可，无需重复敲命令；暂不支持图片简历）。"
            )
        return (
            "请直接发送目标岗位 JD（接下来 5 分钟内直接发 `.pdf` / `.docx` / `.md` / `.txt` 文档、"
            "链接或粘贴正文即可，无需重复敲命令）。"
        )

    clear_pending_interview_upload(agent, user_id)
    profiles = agent.state.setdefault("interview_profiles", {})
    prof = dict(profiles.get(user_id) or {})
    pii_note = f"\n\n（隐私保护：已自动脱敏 {'、'.join(pii_found)}）" if pii_found else ""

    if is_resume:
        prompt = (
            "候选人刚提交了个人简历/项目材料。请以一线资深技术面试官视角完成结构化建档与风险预审：\n"
            "1. `resume_card`：精简档案卡（420 字以内，概括目标方向、核心项目架构与职责、关键指标）；\n"
            "2. `tech_stack`：提取核心技术栈关键词数组（最多 12 项）；\n"
            "3. `attack_vectors`：提取 3~5 个最值得深挖的项目攻击面，每项含 `project`、`claim`（简历宣称）、`probe_angle`（面试官深挖切入点，如一致性边界、压测基线、选型权衡、故障兜底）；\n"
            "4. `review`：给候选人的专业预审反馈（180~320 字，冷静克制、直指技术薄弱点与缺失证据，可适度使用行内代码 `code`，不要使用 ### 标题）。\n\n"
            "严格输出 JSON：\n"
            "{\n"
            '  "resume_card": "...",\n'
            '  "tech_stack": ["..."],\n'
            '  "attack_vectors": [{"project": "...", "claim": "...", "probe_angle": "..."}],\n'
            '  "review": "..."\n'
            "}\n\n"
            f"【已脱敏简历材料】\n{combined_clean[:8500]}"
        )
        resp = await agent.safe_chat_completion(
            model=agent.llm_model,
            messages=[
                {"role": "system", "content": _INGEST_SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            temperature=0.35,
        )
        raw = agent.clean_reply(resp.choices[0].message.content or "")
        parsed, review = _extract_safe_json_and_reply(
            raw,
            "简历已完成结构化入档。你可以发送 `/interview hard` 开启压力面，或 `/interview easy` 开启引导面。",
            reply_key="review",
        )

        resume_clean = combined_clean[:4000]
        resume_card = _scrub_pii(str(parsed.get("resume_card") or "").strip())[0][:450] or resume_clean[:450]

        raw_stack = parsed.get("tech_stack")
        tech_stack = [str(x).strip()[:32] for x in raw_stack[:12] if str(x).strip()] if isinstance(raw_stack, list) else []

        raw_vectors = parsed.get("attack_vectors")
        attack_vectors: list[dict] = []
        red_flags: list[str] = []
        if isinstance(raw_vectors, list):
            for item in raw_vectors[:5]:
                if isinstance(item, dict):
                    proj = str(item.get("project") or "").strip()[:50]
                    claim = str(item.get("claim") or "").strip()[:100]
                    angle = str(item.get("probe_angle") or "").strip()[:120]
                    if claim or angle:
                        attack_vectors.append({"project": proj, "claim": claim, "probe_angle": angle})
                        prefix = f"[{proj}] " if proj else ""
                        red_flags.append(f"{prefix}{claim} -> {angle}".strip(" ->")[:160])

        prof["resume_clean"] = resume_clean
        prof["resume_card"] = resume_card
        prof["tech_stack"] = tech_stack
        prof["attack_vectors"] = attack_vectors
        prof["red_flags"] = red_flags
        prof.pop("resume_raw", None)
        prof["updated_at"] = time.time()
        profiles[user_id] = prof
        agent.save_state()

        return (
            f"【简历已入档 · 技术深挖预审】\n{review}"
            f"{pii_note}\n\n"
            "下一步：发 `/interview hard` 开启 Eva 压力面，或发 `/interview easy` 开启 Una 引导面。"
        )

    existing_resume = _read_profile_resume_full(prof)[:1200]
    gap_hint = f"\n候选人现有简历节选（请顺带指出与该 JD 最大的 1~2 处能力缺口）：\n{existing_resume}" if existing_resume else ""
    prompt = (
        "候选人提交了目标岗位 JD。请提炼：\n"
        "1. `jd_card`：精简 JD 摘要（350 字以内，含岗位定位、硬性技术门槛、核心考察维度）；\n"
        "2. `review`：120~220 字冷静点评，指出该岗位真正筛人的核心技术点与准备重点。"
        f"{gap_hint}\n\n"
        '严格输出 JSON：{"jd_card": "...", "review": "..."}\n\n'
        f"【已脱敏 JD 材料】\n{combined_clean[:6500]}"
    )
    resp = await agent.safe_chat_completion(
        model=agent.llm_model,
        messages=[
            {"role": "system", "content": _INGEST_SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
        temperature=0.35,
    )
    raw = agent.clean_reply(resp.choices[0].message.content or "")
    parsed, review = _extract_safe_json_and_reply(
        raw,
        "目标 JD 已入档。发送 `/interview hard` 或 `/interview easy` 即可按该岗位要求开考。",
        reply_key="review",
    )

    jd_clean = combined_clean[:2500]
    jd_card = _scrub_pii(str(parsed.get("jd_card") or "").strip())[0][:350] or jd_clean[:350]

    prof["jd_clean"] = jd_clean
    prof["jd_card"] = jd_card
    prof.pop("jd_raw", None)
    prof["updated_at"] = time.time()
    profiles[user_id] = prof
    agent.save_state()
    return f"【目标 JD 已入档】\n{review}{pii_note}\n\n发 `/interview hard` 或 `/interview easy` 即可按该岗位开考。"


def format_interview_guide(agent, user_id: str, prefill_topic: str = "") -> str:
    """裸 /interview 或未指定模式时的双模式状态与引导面板"""
    set_pending_interview_upload(agent, user_id, "auto_media")
    prof = _get_profile(agent, user_id)
    weaknesses = _get_open_weaknesses(agent, user_id, limit=20)
    has_resume = bool(_read_profile_resume_full(prof))
    has_jd = bool(_read_profile_jd_full(prof))

    topic_clean = (prefill_topic or "").strip()
    hard_cmd = f"/interview hard {topic_clean}".strip() if topic_clean else "/interview hard [可选岗位] [可选4-12轮]"
    easy_cmd = f"/interview easy {topic_clean}".strip() if topic_clean else "/interview easy [可选岗位] [可选4-12轮]"
    head_tip = (
        f"检测到你指定了方向「{topic_clean}」，请先选择面试强度模式：\n"
        if topic_clean
        else "【技术面试助手 · 双模式引导】\n"
    )

    return (
        f"{head_tip}"
        f"当前档案：简历{'已建档' if has_resume else '未录入'} · 目标JD{'已建档' if has_jd else '未录入'} · 待攻克错题 {len(weaknesses)} 条\n\n"
        f"- `{hard_cmd}` — Eva 压力面（深挖架构漏洞与量化证据，无主动提示，对标大厂二面/终面）\n"
        f"- `{easy_cmd}` — Una 引导面（温和梳理结构，卡壳自动触发三级阶梯提示，适合热身与补盲）\n\n"
        "档案与错题管理：\n"
        "- 直接发送 `.pdf` / `.docx` / `.md` / `.txt` 简历文件（或配文 `/interview resume`）自动脱敏建档\n"
        "- `/interview jd [文本或链接]` 录入目标岗位 | `/interview profile` 查看档案与错题本\n"
        "- `/interview reset` 清空简历与JD | `/interview wipe` 彻底清空档案及全部面试错题"
    )


def format_active_session_guard(agent, sess: dict) -> str:
    mode = str(sess.get("mode") or "hard")
    stage = STAGE_LABELS.get(str(sess.get("stage") or ""), "技术面交锋")
    return (
        f"当前有一场正在进行的面试（{_mode_display_label(mode, agent)} · "
        f"第 {sess.get('round', 1)}/{sess.get('max_rounds', INTERVIEW_DEFAULT_ROUNDS)} 轮 · {stage}）。\n"
        "请直接发送消息（或语音）继续作答；如需提前结束并查看复盘报告请发 `/stop`，如需放弃本场并清空档案请发 `/interview reset`。"
    )


def format_interview_profile(agent, user_id: str) -> str:
    prof = _get_profile(agent, user_id)
    weaknesses = _get_open_weaknesses(agent, user_id, limit=10)

    lines = ["【面试档案与弱点错题本】"]
    resume_card = str(prof.get("resume_card") or "").strip() or _read_profile_resume_full(prof)[:450]
    if resume_card:
        lines.append(f"简历摘要：\n{resume_card}")
        stack = prof.get("tech_stack") or []
        if stack:
            lines.append("技术栈：" + " / ".join(str(s) for s in stack[:12]))
        attacks = _read_profile_attack_lines(prof)
        if attacks:
            lines.append("重点深挖切入面：\n" + "\n".join(f"- {a}" for a in attacks))
    else:
        lines.append("简历摘要：尚未录入（直接发 `.pdf` / `.docx` / `.md` / `.txt` 文档，或用 `/interview resume` 录入）")

    jd_card = str(prof.get("jd_card") or "").strip() or _read_profile_jd_full(prof)[:350]
    lines.append(f"\n目标 JD：\n{jd_card}" if jd_card else "\n目标 JD：尚未录入（用 `/interview jd` 录入）")

    if weaknesses:
        lines.append(
            "\n待攻克弱点错题本（开考优先复查，答透自动消号）：\n"
            + "\n".join(f"- #{w['id']} {w['content']}" for w in weaknesses)
        )
    else:
        lines.append("\n待攻克弱点错题本：当前为空")

    lines.append("\n快捷命令：`/interview hard` 压力面 | `/interview easy` 引导面 | `/interview reset` 清档案 | `/interview wipe` 全清")
    return "\n".join(lines)


def reset_interview_profile(agent, user_id: str) -> str:
    profiles = agent.state.setdefault("interview_profiles", {})
    had_prof = user_id in profiles
    had_sess = get_active_interview(agent, user_id) is not None
    profiles.pop(user_id, None)
    clear_active_interview(agent, user_id)
    clear_pending_interview_upload(agent, user_id)
    agent.save_state()
    if had_prof or had_sess:
        return "已清空简历、目标 JD 档案及当前未完结的面试会话（错题本记录已保留；如需连同错题本一并销毁请发 `/interview wipe`）。"
    return "当前没有已保存的简历/JD 档案。直接发送 `.pdf` / `.docx` / `.md` / `.txt` 文件或 `/interview resume` 即可建档。"


def wipe_interview_all(agent, user_id: str) -> str:
    profiles = agent.state.setdefault("interview_profiles", {})
    profiles.pop(user_id, None)
    clear_active_interview(agent, user_id)
    clear_pending_interview_upload(agent, user_id)
    agent.save_state()
    removed = 0
    if hasattr(agent.rag, "delete_memories_by_source"):
        removed = int(agent.rag.delete_memories_by_source(user_id, WEAKNESS_SOURCE) or 0)
    return f"已彻底清除简历、目标 JD、活跃面试会话，并销毁了 {removed} 条面试弱点错题本记录。"


def _summarize_older_transcript(older_turns: list[dict]) -> str:
    if not older_turns:
        return ""
    snippets: list[str] = []
    for m in older_turns:
        r = m.get("role")
        rnd = m.get("round", "?")
        txt = " ".join(str(m.get("text") or "").split())[:42]
        if r == "interviewer":
            snippets.append(f"R{rnd}问({m.get('dim', '')}):{txt}")
        elif r == "candidate":
            snippets.append(f"R{rnd}答:{txt}")
    return "；".join(snippets)[:200]


def build_interview_system_prompt(
    mode: str,
    sess: dict,
    profile: dict,
    *,
    older_summary: str = "",
    fallback_memory_bg: str = "",
) -> str:
    """彻底独立于日常伴侣的资深技术面试官 System Prompt（分 hard / easy 差异化策略）"""
    is_hard = mode == "hard"
    interviewer = str(sess.get("interviewer") or ("Eva" if is_hard else "Una"))

    if is_hard:
        persona_block = (
            f"# Role: {interviewer} —— 一线大厂二面/终面资深架构师（严格压力面主考官）\n"
            "## 风格与追问准则（HARD 模式）\n"
            "1. 冷峻、极简、直指工程本质与逻辑漏洞；严禁使用“你说得很有道理”“非常棒”等客套讨好词，也严禁使用任何粗俗脏话、人身贬低或日常傲娇戏谑台词。\n"
            "2. 答到点子上时仅做极简确认（如“这块说通了，那我加个约束条件”）并立刻上强度；最多可在同一核心点上连续深挖 3 层（`max_drill_streak = 3`）。\n"
            "3. **不主动提供答案提示**：候选人卡壳时，要求其从第一性原理与系统约束推导，不要替他拆题喂招。\n"
            "4. **抗压真伪校验**：当候选人给出看似正确的标准答案时，允许适时发起 1 次反向边界质疑（如“高并发或网络分区下你确定这步不会出现竞态或脏写？”），检验是真懂还是背题。"
        )
    else:
        persona_block = (
            f"# Role: {interviewer} —— 一线工程团队资深 Tech Lead（温和结构化引导面主考官）\n"
            "## 风格与引导准则（EASY 模式）\n"
            "1. 专业、温和、理性、有结构感；先简短肯定回答中成立的核心点，再清晰指出遗漏的边界条件，绝不居高临下施压，也绝不使用日常伴侣撒娇口吻。\n"
            "2. 单点追问最多连续 2 层（`max_drill_streak = 2`），点到即止，避免过度消耗候选人信心。\n"
            "3. **自动三级阶梯提示（Hint Ladder）**：当候选人卡壳（`user_intent=\"stuck\"`）或答偏/不会时，自动采用 `action=\"hint_and_guide\"` 并递增 `hint_level`：\n"
            "   - `hint_level=1`：点明题目真正考察的系统矛盾或思考方向；\n"
            "   - `hint_level=2`：给出关键机制名词、数据结构或排障抓手；\n"
            "   - `hint_level=3`：把原题拆成 1~2 个小步骤扶他答上来。\n"
            "4. 不做故意误导式反向施压，聚焦帮候选人理顺工程表达与架构脉络。"
        )

    resume_full = _read_profile_resume_full(profile)
    jd_full = _read_profile_jd_full(profile)
    attack_lines = _read_profile_attack_lines(profile)
    tech_stack = profile.get("tech_stack") or []
    extra_brief = str(sess.get("extra_brief") or "").strip()

    sp = sess.get("scratchpad") or {}
    conquered_set = set(sp.get("conquered_weakness_ids") or [])
    remaining_w = [w for w in (sess.get("open_weaknesses") or []) if w.get("id") not in conquered_set]

    ctx_sections: list[str] = [f"本场面试焦点：{sess.get('focus', '技术工程综合面')}（领域：{sess.get('domain', '技术/AI工程')}）"]
    if extra_brief:
        ctx_sections.append(f"【本场定向补充说明/材料】\n{extra_brief[:1500]}")
    if jd_full:
        ctx_sections.append(f"【目标岗位 JD】\n{jd_full}")
    if resume_full:
        ctx_sections.append(f"【候选人脱敏简历全文】\n{resume_full}")
    elif fallback_memory_bg:
        ctx_sections.append(f"【候选人过往真实项目背景】\n{fallback_memory_bg}")
    if tech_stack:
        ctx_sections.append("【技术栈】" + "、".join(str(x) for x in tech_stack[:12]))
    if attack_lines:
        ctx_sections.append("【重点深挖切入面】\n" + "\n".join(f"- {a}" for a in attack_lines))
    if remaining_w:
        ctx_sections.append(
            "【历史待复查弱点错题本（优先结合项目或场景自然复查，确认彻底答透时填 conquered_weakness_id）】\n"
            + "\n".join(f"- [ID={w['id']}] {w['content']}" for w in remaining_w)
        )
    if older_summary:
        ctx_sections.append(f"【前序轮次压缩摘要】{older_summary}")
    if sp.get("spotted_flaws"):
        ctx_sections.append("【本场已暴露漏洞】" + "；".join((sp.get("spotted_flaws") or [])[-5:]))

    context_text = "\n\n".join(ctx_sections)

    protocol_block = (
        "## 面试官通用专业铁律\n"
        "1. 默认按软件/AI 工程技术面高标准考察；若目标 JD 或本场焦点明确为其他专业岗位或英文面试，则自动切换至对应专业维度或全英文提问。\n"
        "2. **真实博弈区分**：\n"
        "   - 若候选人先反问合理的业务前提/QPS/数据规模/一致性 SLA，属于优秀工程习惯：判 `user_intent=\"clarify\"`、`action=\"clarify_reply\"`，直接给出具体参数并把原题抛回。\n"
        "   - 若候选人坦诚某块没实际落地过并尝试合理推导，判 `answer_quality=\"honest_unknown\"` 并记录知识点，绝不羞辱；若堆砌黑话回避细节，判 `answer_quality=\"vague\"` 并深挖拆穿。\n"
        "3. **表达格式**：涉及标识符、中间件参数、接口或简短伪代码时可使用行内代码 `code` 或短代码块 ``` ```，禁止使用 `###` 多级标题；每次 `reply` 控制在 **100~220 字**，聚焦 **1 个** 具体问题。\n\n"
        "## 严格输出 JSON 协议（单次调用仅输出一个合法 JSON 对象，严禁额外前后缀）\n"
        "{\n"
        '  "user_intent": "answer | clarify | stuck | meta",\n'
        '  "answer_quality": "strong | acceptable | vague | wrong | honest_unknown | na",\n'
        '  "action": "clarify_reply | drill | hint_and_guide | pivot | to_reverse_qa | wrap_up",\n'
        '  "hint_level": 0,\n'
        '  "dimension": "本轮考察维度(4~12字)",\n'
        '  "spotted_flaw": "刚才回答暴露的具体技术漏洞或表达硬伤（无则空串）",\n'
        '  "strong_point": "刚才回答真正过硬的亮点（无则空串）",\n'
        '  "honest_unknown": "候选人坦诚不会的知识点（无则空串）",\n'
        '  "voice_note": "若为语音口述，记录结论不前置/绕弯等表达诊断（非语音则空串）",\n'
        '  "conquered_weakness_id": null,\n'
        '  "next_weakness_id": null,\n'
        '  "reply": "直接发给候选人的面试官发言"\n'
        "}"
    )

    return f"{persona_block}\n\n## 面试上下文档案\n{context_text}\n\n{protocol_block}"


def _build_interview_messages(
    agent,
    user_id: str,
    sess: dict,
    profile: dict,
    control_directive: str,
) -> list[dict]:
    """构建真实多轮 messages 数组（system + 最近 10 条交锋 + 末尾考官控制块）"""
    transcript = list(sess.get("transcript") or [])
    older = transcript[:-10] if len(transcript) > 10 else []
    recent = transcript[-10:]
    older_summary = _summarize_older_transcript(older)
    fallback_bg = "" if _read_profile_resume_full(profile) else _collect_memory_background(agent, user_id)

    sys_content = build_interview_system_prompt(
        str(sess.get("mode") or "hard"),
        sess,
        profile,
        older_summary=older_summary,
        fallback_memory_bg=fallback_bg,
    )
    messages: list[dict] = [{"role": "system", "content": sys_content}]

    pending_notes: list[str] = []
    for idx, turn in enumerate(recent):
        t_role = turn.get("role")
        t_text = str(turn.get("text") or "").strip()
        is_last = idx == len(recent) - 1

        if t_role == "hint":
            pending_notes.append(f"[系统旁白：场边刚向候选人递过一条方向提示：{t_text}]")
            continue

        msg_role = "assistant" if t_role == "interviewer" else "user"
        if msg_role == "user":
            prefix = ""
            if pending_notes:
                prefix = "\n".join(pending_notes) + "\n"
                pending_notes.clear()
            tag = "[语音口述] " if turn.get("is_voice") else ""
            body = f"{prefix}{tag}{t_text}".strip()
            content = f"{body}\n\n{control_directive}".strip() if is_last else body
        else:
            content = t_text

        if messages[-1]["role"] == msg_role:
            messages[-1]["content"] = f"{messages[-1]['content']}\n\n{content}"
        else:
            messages.append({"role": msg_role, "content": content})

    if messages[-1]["role"] != "user":
        note_prefix = ("\n".join(pending_notes) + "\n\n") if pending_notes else ""
        messages.append({"role": "user", "content": f"{note_prefix}{control_directive}".strip()})

    return messages


def _parse_topic_and_rounds(rest: str, default_rounds: int = INTERVIEW_DEFAULT_ROUNDS) -> tuple[str, int]:
    """解析可选方向与尾部轮数（默认 8 轮，限制 4~12 轮）"""
    s = (rest or "").strip()
    if not s:
        return "", default_rounds
    if re.fullmatch(r"\d{1,2}\s*轮?", s):
        num = int(re.findall(r"\d+", s)[0])
        return "", max(INTERVIEW_MIN_ROUNDS, min(INTERVIEW_MAX_ROUNDS_CAP, num))

    m = re.search(r"^(.*?)\s+(\d{1,2})\s*(轮)?\s*$", s)
    if m:
        num = int(m.group(2))
        has_suffix = bool(m.group(3))
        if has_suffix or (INTERVIEW_MIN_ROUNDS <= num <= INTERVIEW_MAX_ROUNDS_CAP):
            clamped = max(INTERVIEW_MIN_ROUNDS, min(INTERVIEW_MAX_ROUNDS_CAP, num))
            return m.group(1).strip(), clamped
    return s, default_rounds


async def start_interview(
    agent,
    user_id: str,
    *,
    mode: str = "hard",
    explicit_topic: str = "",
    max_rounds: int = INTERVIEW_DEFAULT_ROUNDS,
    doc_texts: list[tuple[str, str]] | None = None,
) -> str:
    """开启一场双模式（hard/easy）4 阶段真实多轮技术面试"""
    if isinstance(agent.state.get("active_debate"), dict):
        agent.state["active_debate"].pop(user_id, None)
    clear_pending_interview_upload(agent, user_id)

    mode = "easy" if mode == "easy" else "hard"
    max_rounds = max(INTERVIEW_MIN_ROUNDS, min(INTERVIEW_MAX_ROUNDS_CAP, int(max_rounds or INTERVIEW_DEFAULT_ROUNDS)))
    max_drill = HARD_MAX_DRILL_STREAK if mode == "hard" else EASY_MAX_DRILL_STREAK
    eva_name = agent.name if agent.is_eva else agent.sister_name
    una_name = agent.sister_name if agent.is_eva else agent.name
    interviewer = eva_name if mode == "hard" else una_name

    prof = _get_profile(agent, user_id)
    open_weaknesses = _get_open_weaknesses(agent, user_id, limit=6)
    weakness_records = [{"id": int(w["id"]), "content": str(w["content"])} for w in open_weaknesses]

    topic_clean, _ = _scrub_pii((explicit_topic or "").strip()[:240])
    url_body, _ = await _expand_embedded_url(agent, topic_clean)

    extra_parts: list[str] = []
    if topic_clean:
        extra_parts.append(f"指定方向/岗位：{topic_clean}")
    if url_body:
        extra_parts.append(f"链接参考正文：\n{url_body[:1000]}")
    for fn, dtxt in doc_texts or []:
        cdoc, _ = _scrub_pii(dtxt)
        extra_parts.append(f"附加文档({fn})：\n{cdoc[:800]}")

    has_resume = bool(_read_profile_resume_full(prof))
    has_jd = bool(_read_profile_jd_full(prof))
    if not has_resume and not has_jd and not extra_parts and not _collect_memory_background(agent, user_id):
        extra_parts.append(f"默认实战场景：{random.choice(_FALLBACK_INTERVIEW_SEEDS)}")

    extra_brief = "\n\n".join(extra_parts)[:1500]
    focus_label = topic_clean or ("简历与目标岗位定向技术面" if (has_resume or has_jd) else "软件与AI工程实战技术面")

    sess = {
        "mode": mode,
        "interviewer": interviewer,
        "focus": focus_label[:120],
        "domain": "技术/AI工程",
        "stage": STAGE_PROJECT,
        "round": 1,
        "max_rounds": max_rounds,
        "drill_streak": 0,
        "max_drill_streak": max_drill,
        "clarify_count_in_round": 0,
        "current_hint_level": 0,
        "current_dimension": "简历项目深挖",
        "current_weakness_id": None,
        "covered_dimensions": [],
        "extra_brief": extra_brief,
        "open_weaknesses": weakness_records,
        "voice_rounds": 0,
        "scratchpad": {
            "spotted_flaws": [],
            "strong_points": [],
            "honest_unknowns": [],
            "voice_notes": [],
            "conquered_weakness_ids": [],
            "hints_used": 0,
            "auto_hints_given": 0,
            "skips_used": 0,
            "reverse_qa_note": "",
        },
        "transcript": [],
        "updated_at": time.time(),
    }

    open_directive = (
        f"[考官内部控制块] 现在正式开始第 1/{max_rounds} 轮，当前阶段：`{STAGE_PROJECT}`（简历项目深挖）。\n"
        "请跳过“请做自我介绍”等无效寒暄，直接切入第一道具体问题：\n"
        "- 若上下文中有【候选人脱敏简历全文】或【重点深挖切入面】，必须点名其中的具体项目、技术组件或量化宣称发问（核验 Ownership 与架构 Trade-off）；\n"
        "- 若存在高度相关的【历史待复查弱点错题本】，可结合项目直接复查并填好 `next_weakness_id`。\n"
        "仅输出 JSON（`action` 填 `\"pivot\"`，`reply` 写开场第一问，100~220 字）。"
    )
    messages = _build_interview_messages(agent, user_id, sess, prof, open_directive)
    resp = await agent.safe_chat_completion(
        model=agent.llm_model,
        messages=messages,
        temperature=0.55 if mode == "hard" else 0.5,
    )
    raw = agent.clean_reply(resp.choices[0].message.content or "")
    fallback_q = "我们先直接切入核心项目：挑一个你亲自负责到底的技术模块，讲清当时的核心瓶颈、你放弃了哪个备选方案，以及上线后的压测或监控指标。"
    parsed, question = _extract_safe_json_and_reply(raw, fallback_q, reply_key="reply")
    if question == fallback_q and parsed.get("question"):
        q_alt = str(parsed.get("question") or "").strip()
        if q_alt and not any(mk in q_alt for mk in _LEAK_MARKERS):
            question = q_alt

    dim = str(parsed.get("dimension") or "项目架构深挖").strip()[:20]
    domain = str(parsed.get("domain") or sess["domain"]).strip()[:30]
    nwid = _safe_strict_int(parsed.get("next_weakness_id"))
    if nwid is None:
        nwid = _safe_strict_int(parsed.get("target_weakness_id"))
    target_wid = nwid if (nwid is not None and any(w["id"] == nwid for w in weakness_records)) else None

    sess["domain"] = domain
    sess["current_dimension"] = dim
    sess["current_weakness_id"] = target_wid
    sess["covered_dimensions"] = [dim]
    sess["transcript"].append(
        {"role": "interviewer", "round": 1, "stage": STAGE_PROJECT, "action": "open", "dim": dim, "text": question}
    )
    sess["updated_at"] = time.time()

    agent.state.setdefault("active_interview", {})[user_id] = sess
    agent.save_state()

    mode_label = _mode_display_label(mode, agent)
    tip_tail = (
        "（支持语音口述或先反问澄清需求；卡壳发 `/hint` 由 Una 递纸条，`/next` 跳题，`/stop` 随时交卷）"
        if mode == "hard"
        else "（支持语音口述或先反问澄清需求；卡壳会自动分级引导，也可发 `/hint` 升级提示、`/next` 跳题、`/stop` 交卷）"
    )
    return f"【{mode_label} · 第 1/{max_rounds} 轮 · {STAGE_LABELS[STAGE_PROJECT]} · {dim}】\n{question}\n\n{tip_tail}"


async def _render_manual_hint(agent, user_id: str, sess: dict, *, pending_draft: str = "") -> str:
    """手动 /hint：hard 模式下 Una 场边递 2 句纸条；easy 模式下直接升级一级阶梯提示（均不扣轮次）"""
    mode = str(sess.get("mode") or "hard")
    una_name = agent.sister_name if agent.is_eva else agent.name
    eva_name = agent.name if agent.is_eva else agent.sister_name
    last_q = next((m["text"] for m in reversed(sess.get("transcript") or []) if m.get("role") == "interviewer"), "")
    recent_txt = "\n".join(
        f"{'主考官' if m['role'] == 'interviewer' else ('候选人' if m['role'] == 'candidate' else '提示')}：{str(m.get('text', ''))[:220]}"
        for m in (sess.get("transcript") or [])[-4:]
    )
    draft_ctx = f"\n候选人刚打了一半的草稿思路：{_scrub_pii(pending_draft)[0][:300]}" if pending_draft.strip() else ""

    sp = sess.setdefault("scratchpad", {})
    next_hints_used = int(sp.get("hints_used") or 0) + 1
    next_lvl = min(3, int(sess.get("current_hint_level") or 0) + 1)

    if mode == "easy":
        lvl_desc = {
            1: "Level 1（方向提示）：点明这道题考察的核心系统矛盾与切入方向",
            2: "Level 2（关键词提示）：给出 2~3 个关键机制、数据结构或排障指标抓手",
            3: "Level 3（拆步脚手架）：把原问题拆成 2 个循序渐进的小问题引导他逐个击破",
        }[next_lvl]
        prompt = (
            f"你是温和专业的引导面主考官 {una_name}。候选人在回答当前技术题时主动请求提示。\n"
            f"考察维度：{sess.get('current_dimension', '')}\n最近对话：\n{recent_txt}{draft_ctx}\n\n"
            f"当前问题：{last_q}\n\n"
            f"请按【{lvl_desc}】给出 70~140 字的精准引导（可含 `code` 行内代码，严禁直接写出完整标准答案）。"
        )
        header = f"【{una_name} 阶梯提示 · Level {next_lvl}/3】"
        footer = "（不消耗轮次，顺着这个台阶继续回答即可）"
    else:
        prompt = (
            f"你是技术复盘教练 {una_name}，此刻在 {eva_name} 主持的高压技术面场边，给卡壳的候选人悄悄递一张破题纸条。\n"
            f"考察维度：{sess.get('current_dimension', '')}\n最近对话：\n{recent_txt}{draft_ctx}\n\n"
            f"当前问题：{last_q}\n\n"
            "请用冷静简练的口吻给出 **2 句以内** 的破题提示（70~130 字）：\n"
            "1. 点破面试官这道题真正在验证的底层机制或边界坑点；\n"
            "2. 指出应从哪 2 个工程切入点组织答案（严禁直接替他写出答案正文）。"
        )
        header = f"【{una_name} 场边破题纸条 · 第 {next_hints_used} 次提示】"
        footer = f"（不消耗轮次，整理好思路后直接正面回答 {eva_name}）"

    resp = await agent.safe_chat_completion(
        model=agent.llm_model,
        messages=[
            {"role": "system", "content": "你是资深技术面试辅导教练，只提供精准克制的技术破题线索，绝不代答。"},
            {"role": "user", "content": prompt},
        ],
        temperature=0.35,
    )
    hint = agent.clean_reply(resp.choices[0].message.content or "").strip()
    sp["hints_used"] = next_hints_used
    if mode == "easy":
        sess["current_hint_level"] = next_lvl
    sess.setdefault("transcript", []).append({"role": "hint", "round": sess.get("round", 1), "text": hint})
    sess["updated_at"] = time.time()
    agent.save_state()
    return f"{header}\n{hint}\n\n{footer}"


async def _render_una_interview_verdict(
    agent,
    user_id: str,
    sess: dict,
    *,
    early_stop: bool,
    interviewer_wrap_up: str = "",
) -> str:
    """DEBRIEF 阶段：Una 冷静 Hiring Committee 终审 + 反问简评 + 高分示范改写 + 错题本闭环"""
    una_name = agent.sister_name if agent.is_eva else agent.name
    interviewer = str(sess.get("interviewer") or (agent.name if agent.is_eva else agent.sister_name))
    mode = str(sess.get("mode") or "hard")
    transcript = sess.get("transcript") or []
    candidate_turns = sum(1 for m in transcript if m.get("role") == "candidate" and not m.get("skipped"))

    if candidate_turns == 0:
        return (
            f"【{una_name} 面试复盘】\n"
            "本场尚未产生有效作答即提前结束，不计分、也不写入弱点错题本。准备好后随时发 `/interview hard` 或 `/interview easy` 重新开考。"
        )

    sp = sess.get("scratchpad") or {}
    open_weaknesses = sess.get("open_weaknesses") or []
    voice_rounds = int(sess.get("voice_rounds") or 0)

    def _fmt_turn(m: dict) -> str:
        role = m.get("role")
        st = m.get("stage", "")
        if role == "interviewer":
            return f"[R{m.get('round')} {interviewer}/{st}/{m.get('dim', '')}] {m.get('text', '')}"
        if role == "hint":
            return f"[R{m.get('round')} 提示] {m.get('text', '')}"
        tag = "语音口述" if m.get("is_voice") else ("跳过" if m.get("skipped") else "作答")
        return f"[R{m.get('round')} 候选人/{tag}] {m.get('text', '')}"

    transcript_txt = "\n".join(_fmt_turn(m) for m in transcript)
    open_w_txt = "\n".join(f"- [ID={w['id']}] {w['content']}" for w in open_weaknesses) or "无"
    easy_extra = (
        f"（本场为 EASY 引导面，共自动触发阶梯引导 {int(sp.get('auto_hints_given') or 0)} 次、手动提示 {int(sp.get('hints_used') or 0)} 次，必须在总评中明确区分标注「独立完成度」与「引导吸收度」）"
        if mode == "easy"
        else f"（本场为 HARD 压力面，手动求助提示 {int(sp.get('hints_used') or 0)} 次、跳题 {int(sp.get('skips_used') or 0)} 次）"
    )
    voice_req = (
        f"- 口述表达诊断（本场含 {voice_rounds} 轮语音口述，考官记录：{'；'.join(sp.get('voice_notes') or []) or '无特殊异常'}）：指出结论是否前置、逻辑层次与口语冗余；\n"
        if voice_rounds > 0
        else ""
    )
    stop_note = f"（第 {sess.get('round')}/{sess.get('max_rounds')} 轮提前交卷）" if early_stop else "（全流程完赛）"

    prompt = (
        f"你是「{una_name}」，现以客观严谨的一线大厂 Hiring Committee 终审官兼技术复盘教练身份输出本场 `DEBRIEF` 终审报告。\n"
        f"面试方向：{sess.get('focus', '')}（领域：{sess.get('domain', '')}）{stop_note}\n"
        f"模式与求助统计：{easy_extra}\n"
        f"考官暗盒记录：\n"
        f"- 技术漏洞：{'；'.join(sp.get('spotted_flaws') or []) or '无'}\n"
        f"- 过硬亮点：{'；'.join(sp.get('strong_points') or []) or '无'}\n"
        f"- 坦诚盲区(honest_unknown)：{'；'.join(sp.get('honest_unknowns') or []) or '无'}\n"
        f"- 反问环节记录：{sp.get('reverse_qa_note') or '未进入反问环节'}\n"
        f"- 考官初判已攻克旧弱点ID：{sp.get('conquered_weakness_ids') or []}\n\n"
        f"历史待复查错题本：\n{open_w_txt}\n\n"
        f"完整面试实录：\n{transcript_txt}\n\n"
        "请严格输出一个 JSON 对象：\n"
        "{\n"
        '  "verdict_text": "完整终审复盘正文（550~1200字，分段清晰，允许使用 **加粗**、行内 `code` 与简短代码块 ``` ```，不要使用 ### 标题）",\n'
        '  "new_weaknesses": ["本次暴露最需补齐的技术弱点（0~2条，每条<=75字，具体到技术点/机制边界）"],\n'
        '  "conquered_weakness_ids": [确认已彻底讲清可消号的旧弱点整数ID]\n'
        "}\n\n"
        "`verdict_text` 必须依次包含：\n"
        "1. **总评与 Hiring Bar**：明确给出 `[Strong Hire / Hire / Lean Hire / Lean No Hire / No Hire]` + 四维打分（技术深度/25、工程权衡与证据/25、沟通结构/25、真实度与抗压/25，总分 XX/100）；EASY 模式额外给出「独立完成度 vs 引导吸收度」评价；\n"
        f"{voice_req}"
        "2. **反问环节简评**：若完成了最后 1 轮反问，客观评价所提问题的工程视野（若提前交卷则简述略过）；\n"
        "3. **逐题关键信号与失分拆解**：挑出 2~3 个核心交锋点，按「候选人回答问题 -> 面试官扣分/加分原因」精准拆解（对坦诚不会的盲区给予真实度肯定但指明补课方向）；\n"
        "4. **高分示范改写**：挑答得最薄弱的 1~2 题，直接给出「结论先行 + 核心机制/量化权衡」的高分示范答法（可附简短关键代码或参数示例）。"
    )

    resp = await agent.safe_chat_completion(
        model=agent.llm_model,
        messages=[
            {"role": "system", "content": _INGEST_SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
        temperature=0.3,
    )
    raw = agent.clean_reply(resp.choices[0].message.content or "")
    fallback_verdict = (
        "总评与 Hiring Bar：Lean No Hire（本场终审结构化解析触发保护降级，建议重点复盘上述追问中未给出量化基线与异常兜底的环节）。"
    )
    parsed, verdict_text = _extract_safe_json_and_reply(raw, fallback_verdict, reply_key="verdict_text")

    # 1) 销号已确认攻克的历史弱点（严格整数列表，排除 bool 与非列表类型防止崩盘或误删 #1）
    valid_open_map = {int(w["id"]): str(w["content"]) for w in open_weaknesses}
    conquered_ids: list[int] = []
    for raw_id in _safe_strict_int_list(sp.get("conquered_weakness_ids")) + _safe_strict_int_list(parsed.get("conquered_weakness_ids")):
        if raw_id in valid_open_map and raw_id not in conquered_ids:
            conquered_ids.append(raw_id)

    cleared_notes: list[str] = []
    for wid in conquered_ids:
        deleted = agent.rag.delete_memory(user_id, wid, exclude_sources=None)
        if deleted:
            cleared_notes.append(f"#{wid} {deleted['content']}")

    # 2) 写入新暴露弱点（source="interview_weakness"，已被 memory_rag 严格隔离不污染日常聊天）
    raw_new = parsed.get("new_weaknesses")
    saved_notes: list[str] = []
    if isinstance(raw_new, list):
        for w in raw_new[:2]:
            w_clean, _ = _scrub_pii(" ".join(str(w or "").split()).strip()[:120])
            if len(w_clean) < 6:
                continue
            content_val = f"面试弱点：{w_clean}" if not w_clean.startswith("面试弱点") else w_clean
            res = agent.rag.save_memory(
                user_id=user_id,
                content=content_val,
                importance=4,
                category="目标与计划",
                feeling=f"在「{sess.get('focus', '')[:28]}」技术模拟面中暴露的待补短板。",
                tags=["面试弱点", "错题本"],
                source=WEAKNESS_SOURCE,
            )
            if res.get("status") in ("saved", "updated"):
                saved_notes.append(f"#{res['id']} {w_clean}")

    footer: list[str] = []
    if cleared_notes:
        footer.append("已攻克并从错题本消号：\n" + "\n".join(f"- {c}" for c in cleared_notes))
    if saved_notes:
        footer.append("已记入面试弱点错题本（仅在下次 `/interview` 中复查，绝不混入日常聊天）：\n" + "\n".join(f"- {s}" for s in saved_notes))
    tail = ("\n\n" + "\n".join(footer)) if footer else ""

    wrap_prefix = f"【{interviewer} 回应反问】\n{interviewer_wrap_up}\n\n" if interviewer_wrap_up.strip() else ""
    return f"{wrap_prefix}【{una_name} Hiring Bar 终审报告】\n{verdict_text}{tail}"


async def continue_interview(
    agent,
    user_id: str,
    user_text: str,
    *,
    is_voice: bool = False,
    flushed_draft: str = "",
) -> str:
    """推进双模式多轮技术面试（支持反问澄清免扣轮、阶梯提示、反问环节与安全 JSON 解析）"""
    sess = get_active_interview(agent, user_id)
    if sess is None:
        return format_interview_guide(agent, user_id)

    clean_input, _ = _scrub_pii(user_text or "")
    clean_draft, _ = _scrub_pii(flushed_draft or "")

    # 1. /stop 随时交卷（先基于快照成功产出终审报告，再原子清理会话，防止网络抖动永久丢失整场实录）
    if is_interview_stop_text(clean_input):
        work_sess = copy.deepcopy(sess)
        if clean_draft.strip():
            work_sess.setdefault("transcript", []).append(
                {
                    "role": "candidate",
                    "round": int(work_sess.get("round") or 1),
                    "stage": work_sess.get("stage", STAGE_PROJECT),
                    "is_voice": False,
                    "skipped": False,
                    "text": clean_draft.strip()[:1500],
                }
            )
        verdict = await _render_una_interview_verdict(agent, user_id, work_sess, early_stop=True)
        clear_active_interview(agent, user_id)
        agent.save_state()
        return verdict

    # 2. /hint 手动求助（若防抖缓冲里有半截思路，一并传给教练参考）
    if is_interview_hint_text(clean_input):
        return await _render_manual_hint(agent, user_id, sess, pending_draft=clean_draft)

    # 所有轮次变更均先在深拷贝快照 work_sess 上演进，LLM 成功返回后再原子提交到 active_interview
    work_sess = copy.deepcopy(sess)
    mode = str(work_sess.get("mode") or "hard")
    mode_label = _mode_display_label(mode, agent)
    cur_round = int(work_sess.get("round") or 1)
    max_rounds = int(work_sess.get("max_rounds") or INTERVIEW_DEFAULT_ROUNDS)
    cur_stage = str(work_sess.get("stage") or compute_stage_for_round(cur_round, max_rounds))
    sp = work_sess.setdefault("scratchpad", {})
    prof = _get_profile(agent, user_id)

    is_skip = is_interview_next_text(clean_input)
    if is_skip:
        sp["skips_used"] = int(sp.get("skips_used") or 0) + 1
        cur_dim = str(work_sess.get("current_dimension") or "未命名维度")
        sp.setdefault("honest_unknowns", []).append(f"第{cur_round}轮主动跳过：{cur_dim}")
        work_sess.setdefault("transcript", []).append(
            {
                "role": "candidate",
                "round": cur_round,
                "stage": cur_stage,
                "is_voice": False,
                "skipped": True,
                "text": "[候选人选择跳过此题]",
            }
        )
    else:
        if is_voice:
            work_sess["voice_rounds"] = int(work_sess.get("voice_rounds") or 0) + 1
        work_sess.setdefault("transcript", []).append(
            {
                "role": "candidate",
                "round": cur_round,
                "stage": cur_stage,
                "is_voice": bool(is_voice),
                "skipped": False,
                "text": clean_input[:1500],
            }
        )

    work_sess["updated_at"] = time.time()

    # 3. 若当前已是最后 1 轮（REVERSE_QA 候选人反问环节），先完整生成回应与终审报告，成功后再清理会话
    if cur_round >= max_rounds or cur_stage == STAGE_REVERSE_QA:
        raw_q = clean_input.strip().rstrip("。！？!?~ ")
        wrap_reply = ""
        if is_skip or raw_q in _NO_REVERSE_QUESTION_PHRASES:
            sp["reverse_qa_note"] = "候选人未提出反问（跳过或表示无问题）"
            wrap_reply = "好的，那我们今天的技术面试环节就到这里，接下来由复盘教练为你出具详细评估报告。"
        else:
            wrap_directive = (
                f"[考官内部控制块] 当前是最后 1 轮 `{STAGE_REVERSE_QA}`，候选人刚提出了他的反问。\n"
                "请以当前主考官身份真诚、专业、简练地回应他的问题（80~160 字，不要再向他提新考题），"
                "并在 `strong_point` 或 `spotted_flaw` 中简短记录该反问的质量（如是否关注工程痛点/业务核心指标）。"
                '输出 JSON，`action` 固定填 `"wrap_up"`。'
            )
            messages = _build_interview_messages(agent, user_id, work_sess, prof, wrap_directive)
            resp = await agent.safe_chat_completion(model=agent.llm_model, messages=messages, temperature=0.45)
            raw_wrap = agent.clean_reply(resp.choices[0].message.content or "")
            parsed_w, wrap_reply = _extract_safe_json_and_reply(
                raw_wrap,
                "这个问题很贴合实际工程落地。我们团队目前最看重核心链路的可观测性与演进稳定性。今天的技术交流就到这里，下面进入复盘环节。",
                reply_key="reply",
            )
            qa_eval = str(parsed_w.get("strong_point") or parsed_w.get("spotted_flaw") or "已完成反问交流").strip()
            sp["reverse_qa_note"] = f"候选人反问「{clean_input[:60]}」 -> 考官评价：{qa_eval[:100]}"

        verdict = await _render_una_interview_verdict(
            agent, user_id, work_sess, early_stop=False, interviewer_wrap_up=wrap_reply
        )
        clear_active_interview(agent, user_id)
        agent.save_state()
        return verdict

    # 4. 常规技术交锋轮次（第 1 .. max_rounds - 1 轮）
    clarify_used = int(work_sess.get("clarify_count_in_round") or 0)
    can_free_clarify = (not is_skip) and (clarify_used < MAX_CLARIFY_PER_ROUND)

    next_round = cur_round + 1
    next_stage = compute_stage_for_round(next_round, max_rounds)
    crossing_stage = next_stage != cur_stage

    drill_streak = int(work_sess.get("drill_streak") or 0)
    max_drill = int(work_sess.get("max_drill_streak") or (HARD_MAX_DRILL_STREAK if mode == "hard" else EASY_MAX_DRILL_STREAK))
    cur_hint_lvl = int(work_sess.get("current_hint_level") or 0)
    # EASY 模式下正常深挖仍限 2 层，但若处于阶梯提示中途（L1/L2）允许再给到终级 L3 脚手架后再强制切维
    hint_ladder_has_room = (mode == "easy") and (0 < cur_hint_lvl < 3) and (drill_streak < 3)
    force_pivot = is_skip or crossing_stage or (drill_streak >= max_drill and not hint_ladder_has_room)

    if next_stage == STAGE_REVERSE_QA:
        stage_instruction = (
            f"若候选人并非在反问澄清当前题的前提约束，则下一轮将进入最后第 {next_round}/{max_rounds} 轮 `{STAGE_REVERSE_QA}`（候选人反问环节）："
            '此时必须将 `action` 设为 `"to_reverse_qa"`，`dimension` 设为 `"候选人反问"`，在 `reply` 中先用 1 句话简短收束刚才的回答，'
            "然后明确说：“技术问题我们先聊到这里。最后几分钟，你对我们的业务场景、团队技术栈或者这个岗位有什么想问我的吗？”"
        )
    elif force_pivot:
        avoid = "、".join(work_sess.get("covered_dimensions") or []) or "无"
        stage_instruction = (
            f"【强制切维】若非免扣轮澄清，下一轮必须进入第 {next_round}/{max_rounds} 轮 `{next_stage}`（{STAGE_LABELS[next_stage]}），"
            f'`action` 必须设为 `"pivot"`，严禁继续停留在原题！请避开已考维度（{avoid}），切换至新的核心考察面。'
        )
    elif hint_ladder_has_room and drill_streak >= max_drill:
        avoid = "、".join(work_sess.get("covered_dimensions") or []) or "无"
        stage_instruction = (
            f"下一轮为第 {next_round}/{max_rounds} 轮（目标阶段 `{next_stage}`），当前已在阶梯提示 L{cur_hint_lvl}。"
            '若候选人仍卡壳，请给出最后一级 `action="hint_and_guide"`（`hint_level=3` 拆步脚手架）；'
            f'若候选人已答通，必须选 `action="pivot"` 切换新维度（避开：{avoid}），不再继续深挖原题。'
        )
    else:
        easy_guide_hint = (
            f'；若候选人卡壳或答偏，优先用 `action="hint_and_guide"` 并设置 `hint_level`（当前已给提示级别：{cur_hint_lvl}）做阶梯引导'
            if mode == "easy"
            else ""
        )
        stage_instruction = (
            f"下一轮编号为第 {next_round}/{max_rounds} 轮，目标阶段 `{next_stage}`（{STAGE_LABELS[next_stage]}），当前连续深挖 {drill_streak}/{max_drill}。"
            f'若刚才回答存在模糊宣称、缺量化依据或边界漏洞，选 `action="drill"` 原地追问一层{easy_guide_hint}；若已答透则选 `action="pivot"` 切换新维度。'
        )

    clarify_rule = (
        f"【澄清判定】本轮剩余免费澄清次数：{MAX_CLARIFY_PER_ROUND - clarify_used}。若候选人刚才是在反问合理的业务规模/QPS/SLA/题目边界（而非逃避作答），"
        '必须判 `user_intent="clarify"` 且 `action="clarify_reply"`，直接给出明确合理的工程约束参数并请他继续作答本轮问题。'
        if can_free_clarify
        else "【澄清已达上限】本题免费澄清次数已用完（2/2），请按正常轮次推进，勿再返回 `clarify_reply`。"
    )
    voice_rule = "候选人本轮为【语音口述】，请在 `voice_note` 中记录表达结构（如是否结论前置、有无口语绕弯）。" if is_voice else ""

    control_directive = (
        f"[考官内部控制块] 当前第 {cur_round}/{max_rounds} 轮（阶段：`{cur_stage}`，维度：{work_sess.get('current_dimension', '')}，关联旧弱点ID：{work_sess.get('current_weakness_id')}）。\n"
        f"{clarify_rule}\n{stage_instruction}\n{voice_rule}\n"
        "请严格输出 JSON。"
    )

    messages = _build_interview_messages(agent, user_id, work_sess, prof, control_directive)
    resp = await agent.safe_chat_completion(
        model=agent.llm_model,
        messages=messages,
        temperature=0.58 if mode == "hard" else 0.5,
    )
    raw = agent.clean_reply(resp.choices[0].message.content or "")

    fallback_next = (
        "技术问题我们先聊到这里。最后一点时间，你对我们的业务挑战、技术栈演进或团队工程文化有什么想问我的吗？"
        if next_stage == STAGE_REVERSE_QA
        else "我们换个切入点继续考察：在高并发或下游依赖抖动的极端场景下，你这套方案最脆弱的单点在哪里，你会怎么设计降级与兜底策略？"
    )
    parsed, reply = _extract_safe_json_and_reply(raw, fallback_next, reply_key="reply")

    user_intent = str(parsed.get("user_intent") or "answer").strip().lower()
    raw_action = str(parsed.get("action") or "").strip().lower()

    # 分支 A：合理反问澄清 -> 免扣轮次、免涨 drill_streak
    if can_free_clarify and (user_intent == "clarify" or raw_action == "clarify_reply"):
        work_sess["clarify_count_in_round"] = clarify_used + 1
        work_sess["transcript"].append(
            {
                "role": "interviewer",
                "round": cur_round,
                "stage": cur_stage,
                "action": "clarify_reply",
                "dim": work_sess.get("current_dimension", ""),
                "text": reply,
            }
        )
        work_sess["updated_at"] = time.time()
        agent.state.setdefault("active_interview", {})[user_id] = work_sess
        agent.save_state()
        return (
            f"【{mode_label} · 第 {cur_round}/{max_rounds} 轮 · 约束澄清 "
            f"({work_sess['clarify_count_in_round']}/{MAX_CLARIFY_PER_ROUND}，不扣轮次)】\n{reply}"
        )

    # 分支 B：正式推进到下一轮
    work_sess["clarify_count_in_round"] = 0

    flaw = str(parsed.get("spotted_flaw") or "").strip()[:150]
    if flaw:
        sp.setdefault("spotted_flaws", []).append(flaw)
    strong = str(parsed.get("strong_point") or "").strip()[:150]
    if strong:
        sp.setdefault("strong_points", []).append(strong)
    honest_u = str(parsed.get("honest_unknown") or "").strip()[:150]
    if honest_u or str(parsed.get("answer_quality") or "").lower() == "honest_unknown":
        note = honest_u or f"坦诚未涉猎：{work_sess.get('current_dimension', '')}"
        sp.setdefault("honest_unknowns", []).append(note)
    vnote = str(parsed.get("voice_note") or "").strip()[:150]
    if is_voice and vnote:
        sp.setdefault("voice_notes", []).append(vnote)

    open_w = work_sess.get("open_weaknesses") or []
    cwid = _safe_strict_int(parsed.get("conquered_weakness_id"))
    if cwid is not None and any(w["id"] == cwid for w in open_w):
        if cwid not in sp.setdefault("conquered_weakness_ids", []):
            sp["conquered_weakness_ids"].append(cwid)

    if next_stage == STAGE_REVERSE_QA:
        action = "to_reverse_qa"
        dim = "候选人反问"
        work_sess["drill_streak"] = 0
        work_sess["current_hint_level"] = 0
        work_sess["current_weakness_id"] = None
    elif force_pivot:
        action = "pivot"
        dim = str(parsed.get("dimension") or STAGE_LABELS[next_stage]).strip()[:20]
        work_sess["drill_streak"] = 0
        work_sess["current_hint_level"] = 0
        nwid = _safe_strict_int(parsed.get("next_weakness_id"))
        work_sess["current_weakness_id"] = nwid if (nwid is not None and any(w["id"] == nwid for w in open_w)) else None
    else:
        if mode == "easy" and raw_action == "hint_and_guide":
            action = "hint_and_guide"
            lvl = _safe_hint_level(parsed.get("hint_level"), int(work_sess.get("current_hint_level") or 0) + 1)
            work_sess["current_hint_level"] = lvl
            sp["auto_hints_given"] = int(sp.get("auto_hints_given") or 0) + 1
            work_sess["drill_streak"] = drill_streak + 1
            dim = str(parsed.get("dimension") or work_sess.get("current_dimension") or "引导拆解").strip()[:20]
        elif raw_action == "drill" and drill_streak < max_drill:
            action = "drill"
            work_sess["drill_streak"] = drill_streak + 1
            work_sess["current_hint_level"] = 0
            dim = str(parsed.get("dimension") or work_sess.get("current_dimension") or "细节深挖").strip()[:20]
        else:
            action = "pivot"
            work_sess["drill_streak"] = 0
            work_sess["current_hint_level"] = 0
            dim = str(parsed.get("dimension") or STAGE_LABELS[next_stage]).strip()[:20]
            nwid = _safe_strict_int(parsed.get("next_weakness_id"))
            work_sess["current_weakness_id"] = nwid if (nwid is not None and any(w["id"] == nwid for w in open_w)) else None

    work_sess["round"] = next_round
    work_sess["stage"] = next_stage
    work_sess["current_dimension"] = dim
    if dim and dim not in work_sess.setdefault("covered_dimensions", []):
        work_sess["covered_dimensions"].append(dim)
    work_sess["transcript"].append(
        {"role": "interviewer", "round": next_round, "stage": next_stage, "action": action, "dim": dim, "text": reply}
    )
    work_sess["updated_at"] = time.time()
    agent.state.setdefault("active_interview", {})[user_id] = work_sess
    agent.save_state()

    action_tag = {
        "drill": "连环追问",
        "hint_and_guide": f"阶梯引导 L{work_sess.get('current_hint_level', 1)}",
        "pivot": STAGE_LABELS.get(next_stage, "切维考察"),
        "to_reverse_qa": STAGE_LABELS[STAGE_REVERSE_QA],
    }.get(action, STAGE_LABELS.get(next_stage, "技术考察"))

    return f"【{mode_label} · 第 {next_round}/{max_rounds} 轮 · {action_tag} · {dim}】\n{reply}"


def infer_document_interview_intent(filename: str, caption: str) -> str:
    """当用户直接发送 PDF/Word/MD/TXT 文档时，智能判断是否指向简历或 JD 建档"""
    low_cap = (caption or "").strip().lower()
    low_name = (filename or "").strip().lower()
    if low_cap.startswith("/interview"):
        rest = low_cap[len("/interview") :].strip()
        if rest.startswith(("jd", "岗位", "职位")):
            return "jd"
        return "resume"
    if any(k in low_cap for k in ("jd", "岗位描述", "职位描述", "招聘要求", "目标岗位")):
        return "jd"
    if any(k in low_cap for k in ("简历", "resume", "cv", "拷打", "面试")):
        return "resume"
    if not low_cap and any(k in low_name for k in ("jd", "岗位", "职位", "job")):
        return "jd"
    if not low_cap and any(k in low_name for k in ("resume", "cv", "简历", "履历")):
        return "resume"
    return ""


async def handle_interview_command(
    agent,
    user_id: str,
    arg_text: str,
    *,
    doc_texts: list[tuple[str, str]] | None = None,
) -> str:
    """统一分发 /interview：双模式引导、防误触保护、hard/easy 开考、resume/jd/profile/reset/wipe"""
    if not agent.is_eva:
        return (
            f"技术简历建档与双模式模拟面试运行在 {agent.sister_name} 的 Telegram 端哦～"
            f"在 Telegram 给 {agent.sister_name} 发 `/interview`（可选 `{agent.sister_name}` 压力面或 `{agent.name}` 引导面，支持直接传 PDF/Word/MD/TXT 简历和语音答题）。"
        )

    raw = (arg_text or "").strip()
    parts = raw.split(None, 1)
    sub = parts[0].lower() if parts else ""
    rest = parts[1].strip() if len(parts) > 1 else ""

    # 档案查看与重置/销毁指令在任何状态下均可执行
    if sub in ("profile", "info", "档案", "错题本", "弱点"):
        return format_interview_profile(agent, user_id)
    if sub in ("reset", "clear", "清空"):
        return reset_interview_profile(agent, user_id)
    if sub in ("wipe", "彻底清空", "销毁"):
        return wipe_interview_all(agent, user_id)

    # 防误触保护：已有活跃面试时，拦截重开或建档，提示当前进度与 /stop / reset
    active_sess = get_active_interview(agent, user_id)
    if active_sess is not None:
        return format_active_session_guard(agent, active_sess)

    if sub in ("resume", "cv", "简历"):
        return await ingest_interview_material(agent, user_id, "resume", text=rest, doc_texts=doc_texts)
    if sub in ("jd", "岗位", "职位"):
        return await ingest_interview_material(agent, user_id, "jd", text=rest, doc_texts=doc_texts)

    # 附带了简历文档但未写子命令 -> 直接按简历脱敏建档
    if doc_texts and not raw:
        return await ingest_interview_material(agent, user_id, "resume", text="", doc_texts=doc_texts)

    if sub in HARD_MODE_ALIASES:
        topic, rounds = _parse_topic_and_rounds(rest)
        return await start_interview(
            agent,
            user_id,
            mode="hard",
            explicit_topic=topic,
            max_rounds=rounds,
            doc_texts=doc_texts,
        )

    if sub in EASY_MODE_ALIASES:
        topic, rounds = _parse_topic_and_rounds(rest)
        return await start_interview(
            agent,
            user_id,
            mode="easy",
            explicit_topic=topic,
            max_rounds=rounds,
            doc_texts=doc_texts,
        )

    # 裸 /interview 或带了方向但漏写 hard/easy -> 严格返回双模式引导（预填方向，绝不默认强开高压面）
    return format_interview_guide(agent, user_id, prefill_topic=raw)
