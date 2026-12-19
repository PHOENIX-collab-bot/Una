import io
import json
import random
import re
import time
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

INTERVIEW_MAX_ROUNDS = 6
INTERVIEW_MAX_DRILL_STREAK = 2
INTERVIEW_TTL_SECONDS = 35 * 60
MAX_DOC_BYTES = 10 * 1024 * 1024
MAX_DOC_XML_UNCOMPRESSED = 20 * 1024 * 1024
MAX_DOC_TEXT_CHARS = 14000

WEAKNESS_SOURCE = "interview_weakness"
SUPPORTED_DOC_EXTS = (".pdf", ".docx", ".md", ".markdown", ".txt")
LEGACY_WORD_EXTS = (".doc",)

_URL_RE = re.compile(r"https?://[^\s<>)\]]+")

_INTERVIEW_STOP_PHRASES = frozenset({
    "/stop", "结束面试", "交卷", "提前交卷", "退出面试", "不面了", "投降",
})
_INTERVIEW_NEXT_PHRASES = frozenset({
    "/next", "下一题", "跳过", "换一题", "过",
})
_INTERVIEW_HINT_PHRASES = frozenset({
    "/hint", "提示", "递纸条", "小纸条", "求救",
})

_FALLBACK_INTERVIEW_SEEDS = (
    "高并发核心接口突然 P99 飙升 10 倍，缓存大面积击穿且下游 DB 连接池被打满，你在 15 分钟内怎么止血、怎么根治？",
    "你做过一个 RAG / AI Agent 系统，上线后用户吐槽延迟高且偶尔一本正经胡说八道，请从检索、评估指标和工程兜底拆解你的排障与优化方案。",
    "让你主导从零设计一个支持高吞吐异步任务与幂等重试的分布式调度系统，你会怎么选型、容错并量化验证系统上限？",
    "回顾你做过最棘手的一次线上事故或架构重构：当时的业务约束、你放弃了哪个次优方案、最后拿什么可验证指标证明重构值了？",
)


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
            xml_bytes = zf.read("word/document.xml")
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
        return "", "这份 .docx 里没有提取到有效文字内容（可能是纯图片简历，可直接发截图给我）。"
    return cleaned, ""


def _extract_pdf_text(data: bytes) -> tuple[str, str]:
    try:
        from pypdf import PdfReader  # type: ignore
    except ImportError:
        return (
            "",
            "当前运行环境未安装 pypdf，暂无法直接解析 .pdf；请在服务器执行 pip install pypdf，或改发 .docx / .md / .txt / 简历截图。",
        )
    try:
        reader = PdfReader(io.BytesIO(data))
        pages: list[str] = []
        for page in reader.pages[:20]:
            txt = (page.extract_text() or "").strip()
            if txt:
                pages.append(txt)
        cleaned = _clean_extracted_text("\n\n".join(pages))
    except Exception as e:
        return "", f"解析 .pdf 失败（可能加密或文件损坏）：{e}"

    if len(cleaned) < 25:
        return (
            "",
            "这份 PDF 像是纯图片扫描件，没有可提取的文字层；直接把简历截图发我（支持看图），或导出带文字层的 PDF / .docx 即可。",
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
        decoded = ""
        for enc in ("utf-8-sig", "utf-8", "gb18030"):
            try:
                decoded = data.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        if not decoded:
            decoded = data.decode("utf-8", errors="replace")
        cleaned = _clean_extracted_text(decoded)
        return (cleaned, "") if cleaned else ("", "这个文本文档是空的。")

    return "", f"暂不支持该文件格式（{ext or mime or '未知'}），目前支持 .pdf / .docx / .md / .txt 及简历截图。"


def _parse_json_object(raw: str) -> dict:
    s = (raw or "").strip()
    if not s:
        return {}
    s = re.sub(r"^```(?:json)?\s*", "", s)
    s = re.sub(r"\s*```$", "", s)
    m = re.search(r"\{[\s\S]*\}", s)
    if not m:
        return {}
    try:
        parsed = json.loads(m.group(0))
        return parsed if isinstance(parsed, dict) else {}
    except Exception:
        return {}


def _get_profile(agent, user_id: str) -> dict:
    profiles = agent.state.setdefault("interview_profiles", {})
    prof = profiles.get(user_id)
    if not isinstance(prof, dict):
        return {}
    return prof


def _get_open_weaknesses(agent, user_id: str, limit: int = 8) -> list[dict]:
    if hasattr(agent.rag, "get_memories_by_source"):
        return agent.rag.get_memories_by_source(user_id, WEAKNESS_SOURCE, limit=limit)
    return []


def get_active_interview(agent, user_id: str) -> dict | None:
    """读取当前用户的有效面试会话；超过 35 分钟自动散场绝不卡死日常聊天"""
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


def _collect_memory_background(agent, user_id: str) -> str:
    """当用户未上传简历时，只读扫描双魂记忆库挖掘真实项目/技术栈/背景"""
    lines: list[str] = []
    for rag_store, label in ((agent.rag, agent.name), (agent.sister_rag, agent.sister_name)):
        if rag_store is None:
            continue
        uid = user_id if rag_store is agent.rag else rag_store.latest_user_id()
        if not uid:
            continue
        items = rag_store.get_resident_memories(uid, limit=8) + rag_store.get_recent_memories(uid, limit=6)
        seen_ids: set[int] = set()
        for m in items:
            if m["id"] in seen_ids or m.get("source") == WEAKNESS_SOURCE:
                continue
            seen_ids.add(m["id"])
            lines.append(f"[{label}/{m['category']}] {m['content']}")
    return "\n".join(lines[:14])


async def _expand_embedded_url(agent, raw_text: str) -> str:
    """若输入包含公网链接（如 GitHub 仓库或 JD 网页），自动抓取正文辅助建档或出题"""
    m = _URL_RE.search(raw_text or "")
    if not m:
        return ""
    url = m.group(0).rstrip(".,;!?，。；！？)）]】>》")
    try:
        fetched = await agent.run_read_url(url)
    except Exception:
        return ""
    if not fetched or fetched.startswith(("该链接不是合法公网", "这个网页暂时打不开")):
        return ""
    return fetched[:6000]


def _build_multimodal_user_msg(prompt_text: str, image_data_urls: list[str] | None):
    if not image_data_urls:
        return prompt_text
    return [{"type": "text", "text": prompt_text}] + [
        {"type": "image_url", "image_url": {"url": u}} for u in image_data_urls
    ]


async def ingest_interview_material(
    agent,
    user_id: str,
    kind: str,
    *,
    text: str = "",
    image_data_urls: list[str] | None = None,
    doc_texts: list[tuple[str, str]] | None = None,
) -> str:
    """录入并结构化持久化简历或目标 JD；录入简历时同步触发 Eva 红旗雷区预审"""
    is_resume = kind == "resume"
    images = image_data_urls or []
    docs = doc_texts or []

    chunks: list[str] = []
    for fname, dtxt in docs:
        chunks.append(f"【文档：{fname}】\n{dtxt}")
    url_body = await _expand_embedded_url(agent, text)
    if url_body:
        chunks.append(url_body)
    if text.strip():
        chunks.append(text.strip())

    combined_text = "\n\n".join(chunks).strip()
    if not combined_text and not images:
        if is_resume:
            return (
                "把简历给我啊，空手来让我凭空拷打？直接发 .pdf / .docx / .md / .txt 文件、"
                "简历截图，或发「/interview resume 你的经历或 GitHub 链接」就行。"
            )
        return (
            "把目标岗位 JD 甩过来——支持「/interview jd 粘贴JD或链接」，或直接发 JD 截图/文档并配文 /interview jd。"
        )

    profiles = agent.state.setdefault("interview_profiles", {})
    prof = dict(profiles.get(user_id) or {})

    if is_resume:
        prompt = (
            "用户刚提交了个人简历/项目材料（文字、文档或图片）。请你完成两件事：\n"
            "1. 提炼一份高密度结构化「简历档案卡」(resume_card，450 字内，覆盖目标方向、核心项目、技术栈、可验证数据、明显空白)；\n"
            "2. 以一线大厂毒舌主考官 Eva 的眼光，精准圈出 3~5 条最容易在面试中被一针见血问死的「红旗雷区」(red_flags，比如无基线量化、堆砌热词、缺架构权衡、职责模糊)；\n"
            "3. 写一段 Eva 口吻的当场红旗预审点评(eva_roast，200~340 字，纯文本绝不出现 ** / ### / ` 等 Markdown 符号)，逐条点出最致命的 3~5 处水分或隐患，结尾催促他发 /interview 立刻开烤。\n\n"
            "严格输出 JSON：{\"resume_card\": \"...\", \"red_flags\": [\"...\", \"...\"], \"eva_roast\": \"...\"}\n\n"
            f"【原始简历材料】\n{combined_text[:9000] or '（请仔细阅读附带的简历截图）'}"
        )
        resp = await agent.safe_chat_completion(
            model=agent.llm_model,
            messages=[
                {"role": "system", "content": agent.build_system_prompt(user_id, force_peek_prob=0.0)},
                {"role": "user", "content": _build_multimodal_user_msg(prompt, images)},
            ],
            temperature=0.45,
        )
        raw = agent.clean_reply(resp.choices[0].message.content or "")
        parsed = _parse_json_object(raw)
        resume_card = str(parsed.get("resume_card") or "").strip()[:1200] or combined_text[:900]
        raw_flags = parsed.get("red_flags")
        red_flags = [str(x).strip()[:160] for x in raw_flags[:5] if str(x).strip()] if isinstance(raw_flags, list) else []
        eva_roast = str(parsed.get("eva_roast") or "").strip() or raw

        prof["resume_raw"] = combined_text[:6000]
        prof["resume_card"] = resume_card
        prof["red_flags"] = red_flags
        prof["updated_at"] = time.time()
        profiles[user_id] = prof
        agent.save_state()
        return f"【简历已入档 · Eva 红旗雷区预审】\n{eva_roast}"

    existing_resume = str(prof.get("resume_card") or "").strip()
    gap_hint = (
        f"\n候选人已有简历摘要（请顺手点出简历与该 JD 最大 1~2 处匹配缺口）：\n{existing_resume[:900]}"
        if existing_resume
        else ""
    )
    prompt = (
        "用户刚提交了目标岗位 JD（文字、文档、网页或截图）。请提炼结构化「目标 JD 档案卡」(jd_card，350 字内，含岗位方向、核心硬门槛、真实高频考察维度)，"
        "并用 Eva 犀利毒舌的口吻写一段简评(eva_comment，130~240 字，纯文本严禁 Markdown 符号)，撕开 JD 里的客套话指出面试官真正会拿什么卡人，末尾提示发 /interview 开考。\n"
        f"{gap_hint}\n\n"
        "严格输出 JSON：{\"jd_card\": \"...\", \"eva_comment\": \"...\"}\n\n"
        f"【原始 JD 材料】\n{combined_text[:7000] or '（请仔细阅读附带的 JD 截图）'}"
    )
    resp = await agent.safe_chat_completion(
        model=agent.llm_model,
        messages=[
            {"role": "system", "content": agent.build_system_prompt(user_id, force_peek_prob=0.0)},
            {"role": "user", "content": _build_multimodal_user_msg(prompt, images)},
        ],
        temperature=0.45,
    )
    raw = agent.clean_reply(resp.choices[0].message.content or "")
    parsed = _parse_json_object(raw)
    jd_card = str(parsed.get("jd_card") or "").strip()[:1000] or combined_text[:800]
    eva_comment = str(parsed.get("eva_comment") or "").strip() or raw

    prof["jd_raw"] = combined_text[:4000]
    prof["jd_card"] = jd_card
    prof["updated_at"] = time.time()
    profiles[user_id] = prof
    agent.save_state()
    return f"【目标 JD 已入档】\n{eva_comment}"


def format_interview_profile(agent, user_id: str) -> str:
    prof = _get_profile(agent, user_id)
    weaknesses = _get_open_weaknesses(agent, user_id, limit=8)

    lines = ["【面试档案与弱点错题本】"]
    resume_card = str(prof.get("resume_card") or "").strip()
    if resume_card:
        lines.append(f"简历摘要：\n{resume_card}")
        flags = prof.get("red_flags") or []
        if flags:
            lines.append("Eva 红旗雷区：\n" + "\n".join(f"- {f}" for f in flags))
    else:
        lines.append("简历摘要：尚未录入（发 .pdf / .docx / .md / .txt / 截图，或用 /interview resume 录入）")

    jd_card = str(prof.get("jd_card") or "").strip()
    lines.append(f"\n目标 JD：\n{jd_card}" if jd_card else "\n目标 JD：尚未录入（用 /interview jd 录入）")

    if weaknesses:
        lines.append(
            "\n待攻克弱点错题本（下次 /interview 优先复查，答透自动消号）：\n"
            + "\n".join(f"- #{w['id']} {w['content']}" for w in weaknesses)
        )
    else:
        lines.append("\n待攻克弱点错题本：当前清空（还没在我手里栽过跟头，发 /interview 试试？）")

    lines.append("\n快捷指令：/interview [岗位或主题] 开烤 | /interview reset 清空档案")
    return "\n".join(lines)


def reset_interview_profile(agent, user_id: str) -> str:
    profiles = agent.state.setdefault("interview_profiles", {})
    existed = user_id in profiles
    profiles.pop(user_id, None)
    clear_active_interview(agent, user_id)
    agent.save_state()
    if existed:
        return "行，旧的简历和 JD 档案全给你撕干净了（错题本里的黑历史没删）。有新简历直接甩文件或截图过来。"
    return "你压根还没建过面试档案，清空个寂寞？直接发 PDF/Word/截图 或 /interview resume 建档。"


async def start_interview(
    agent,
    user_id: str,
    explicit_topic: str = "",
    *,
    image_data_urls: list[str] | None = None,
    doc_texts: list[tuple[str, str]] | None = None,
) -> str:
    """开启一场 6 轮弹性深挖压力面（Eva 毒舌主考 + 暗盒草稿纸 + Una 递纸条/终审）"""
    # 与辩论模式互斥，绝不撞车
    if isinstance(agent.state.get("active_debate"), dict):
        agent.state["active_debate"].pop(user_id, None)

    prof = _get_profile(agent, user_id)
    open_weaknesses = _get_open_weaknesses(agent, user_id, limit=6)
    weakness_records = [{"id": int(w["id"]), "content": str(w["content"])} for w in open_weaknesses]

    topic = (explicit_topic or "").strip()[:260]
    url_body = await _expand_embedded_url(agent, topic)
    extra_docs = "\n\n".join(f"【附件：{fn}】\n{txt[:2500]}" for fn, txt in (doc_texts or []))

    brief_parts: list[str] = []
    if topic:
        brief_parts.append(f"【本场指定方向/主题】{topic}")
    if url_body:
        brief_parts.append(f"【本场链接抓取正文】\n{url_body[:2600]}")
    if extra_docs:
        brief_parts.append(extra_docs[:2600])
    if prof.get("jd_card"):
        brief_parts.append(f"【目标 JD】\n{prof['jd_card']}")
    if prof.get("resume_card"):
        brief_parts.append(f"【候选人简历卡】\n{prof['resume_card']}")
    if prof.get("red_flags"):
        brief_parts.append("【简历红旗雷区（优先挑痛点深挖）】\n" + "\n".join(f"- {f}" for f in prof["red_flags"]))
    if not prof.get("resume_card") and not topic:
        mem_bg = _collect_memory_background(agent, user_id)
        if mem_bg:
            brief_parts.append(f"【从双魂长期记忆挖出的真实背景/项目】\n{mem_bg}")
    if not brief_parts:
        seed = random.choice(_FALLBACK_INTERVIEW_SEEDS)
        brief_parts.append(f"【默认高压工程场景】{seed}")

    profile_brief = "\n\n".join(brief_parts)[:5200]
    weakness_block = (
        "\n".join(f"- [ID={w['id']}] {w['content']}" for w in weakness_records)
        if weakness_records
        else "（无历史未攻克弱点）"
    )
    focus_label = topic or ("定向简历/JD 压力面" if (prof.get("resume_card") or prof.get("jd_card")) else "硬核综合压力面")

    prompt = (
        f"现在进入「Eva 高压面试拷打 · 第 1/{INTERVIEW_MAX_ROUNDS} 轮」。你是铁面无私、极度挑剔的一线高阶主考官 Eva。\n"
        "核心铁律：\n"
        "1. 默认按大厂技术/AI 工程高标准出题（项目深挖、量化基线、架构权衡、底层原理、系统设计、STAR 行为面）；若下方指定方向/JD 明确属于非技术岗位（如产品/科研复试/运营/商科）或指定英文面，则自动切换至该岗位专业标准与语言。\n"
        "2. 绝不寒暄“请先做个自我介绍”这种废话！开场第一刀直接切最痛的点：若存在【待复查弱点错题本】，优先挑一条冷血翻旧账复查，或直刺【简历红旗雷区】中最虚的一条。\n"
        "3. 每次只问 **1 个** 聚焦且尖锐的具体问题（120~240 字，纯文本严禁 Markdown 符号 **、###、`），不给答案提示，逼对方拿出真实数据、细节或权衡。\n\n"
        f"{profile_brief}\n\n"
        f"【待复查弱点错题本】\n{weakness_block}\n\n"
        "严格输出 JSON：{\"domain\": \"岗位领域简标\", \"dimension\": \"本轮考察维度(4~10字)\", "
        "\"target_weakness_id\": null或整数ID, \"question\": \"Eva 的开场第一问\"}"
    )

    resp = await agent.safe_chat_completion(
        model=agent.llm_model,
        messages=[
            {"role": "system", "content": agent.build_system_prompt(user_id, force_peek_prob=0.0)},
            {"role": "user", "content": _build_multimodal_user_msg(prompt, image_data_urls)},
        ],
        temperature=0.65,
    )
    raw = agent.clean_reply(resp.choices[0].message.content or "")
    parsed = _parse_json_object(raw)

    domain = str(parsed.get("domain") or "技术/AI工程").strip()[:30]
    dim = str(parsed.get("dimension") or "项目红旗深挖").strip()[:20]
    question = str(parsed.get("question") or "").strip() or raw
    twid = parsed.get("target_weakness_id")
    target_wid = int(twid) if isinstance(twid, int) and any(w["id"] == twid for w in weakness_records) else None

    sess = {
        "focus": focus_label[:120],
        "domain": domain,
        "profile_brief": profile_brief,
        "open_weaknesses": weakness_records,
        "round": 1,
        "max_rounds": INTERVIEW_MAX_ROUNDS,
        "drill_streak": 0,
        "current_dimension": dim,
        "current_weakness_id": target_wid,
        "covered_dimensions": [dim],
        "voice_rounds": 0,
        "scratchpad": {
            "spotted_flaws": [],
            "strong_points": [],
            "voice_notes": [],
            "conquered_weakness_ids": [],
            "hints_used": 0,
            "skips_used": 0,
        },
        "transcript": [{"role": "interviewer", "round": 1, "mode": "open", "dim": dim, "text": question}],
        "updated_at": time.time(),
    }
    agent.state.setdefault("active_interview", {})[user_id] = sess
    agent.save_state()
    return (
        f"【面试拷打 · 第 1/{INTERVIEW_MAX_ROUNDS} 轮 · {dim}】\n"
        f"{question}\n\n"
        "（可直接发语音口述作答；卡壳发 /hint 找 Una 递纸条，/next 跳过换题，/stop 随时交卷终审）"
    )


async def _render_una_whisper_hint(agent, user_id: str, sess: dict) -> str:
    """Una 场边悄悄递 2 句破题思路小纸条（不剧透完整答案，不消耗轮数，计入终审）"""
    una_name = agent.sister_name if agent.is_eva else agent.name
    eva_name = agent.name if agent.is_eva else agent.sister_name
    last_q = next((m["text"] for m in reversed(sess.get("transcript") or []) if m.get("role") == "interviewer"), "")
    recent_txt = "\n".join(
        f"{'主考官' if m['role'] == 'interviewer' else ('候选人' if m['role'] == 'candidate' else '纸条')}：{m['text'][:240]}"
        for m in (sess.get("transcript") or [])[-4:]
    )
    prompt = (
        f"你是「{una_name}」，现在正悄悄在考场侧边给{agent.user_nickname}递一张救场小纸条。"
        f"主考官 {eva_name} 刚抛出了一道难题（考察维度：{sess.get('current_dimension', '')}）。\n"
        f"最近交锋：\n{recent_txt}\n\n"
        f"当前必须回答的问题：{last_q}\n\n"
        f"请用{una_name}轻声护短又头脑极度清醒的口吻，给出 **2 句以内** 的破题方向提示（70~130 字，纯文本严禁 Markdown 符号）：\n"
        "1. 点破面试官这道题背后真正在考的核心维度或坑点；\n"
        "2. 提示应该从哪 2~3 个切入点组织回答（**严禁替他写出完整答案**，留给他自己组织语言硬刚）。"
    )
    resp = await agent.safe_chat_completion(
        model=agent.llm_model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.4,
    )
    hint = agent.clean_reply(resp.choices[0].message.content or "")

    sp = sess.setdefault("scratchpad", {})
    sp["hints_used"] = int(sp.get("hints_used") or 0) + 1
    sess.setdefault("transcript", []).append({"role": "hint", "round": sess.get("round", 1), "text": hint})
    sess["updated_at"] = time.time()
    agent.save_state()
    return f"【{una_name} 悄悄递来小纸条 · 第 {sp['hints_used']} 次提示】\n{hint}\n\n（不计入轮数，消化完继续正面回答 {eva_name} 吧）"


async def _render_una_interview_verdict(agent, user_id: str, sess: dict, *, early_stop: bool) -> str:
    """Una 冷血客观 Hiring Bar 终审 + 高分话术改写 + SQLite 弱点错题本闭环"""
    una_name = agent.sister_name if agent.is_eva else agent.name
    eva_name = agent.name if agent.is_eva else agent.sister_name
    transcript = sess.get("transcript") or []
    candidate_turns = sum(1 for m in transcript if m.get("role") == "candidate" and not m.get("skipped"))

    if candidate_turns == 0:
        return (
            f"【{una_name} Hiring Bar 终审】\n"
            f"一题还没正式作答就提前交卷了哦，本次不打分、也不记入弱点错题本。准备好随时再发 /interview，{una_name}在旁边陪你。"
        )

    sp = sess.get("scratchpad") or {}
    open_weaknesses = sess.get("open_weaknesses") or []
    voice_rounds = int(sess.get("voice_rounds") or 0)

    def _fmt_turn(m: dict) -> str:
        role = m.get("role")
        if role == "interviewer":
            return f"[第{m.get('round')}轮 {eva_name}提问/{m.get('dim', '')}] {m.get('text', '')}"
        if role == "hint":
            return f"[第{m.get('round')}轮 {una_name}递纸条] {m.get('text', '')}"
        tag = "口述语音" if m.get("is_voice") else ("跳过" if m.get("skipped") else "文字作答")
        return f"[第{m.get('round')}轮 候选人/{tag}] {m.get('text', '')}"

    transcript_txt = "\n".join(_fmt_turn(m) for m in transcript)
    open_w_txt = "\n".join(f"- [ID={w['id']}] {w['content']}" for w in open_weaknesses) or "无"
    voice_req = (
        f"2. 口述表达体检（本场有 {voice_rounds} 轮语音口述，结合考官笔记：{'; '.join(sp.get('voice_notes') or []) or '无特殊记录'}）：诊断是否结论前置、有无绕弯/逻辑跳步/冗余铺垫；\n"
        if voice_rounds > 0
        else ""
    )
    stop_note = f"（候选人在第 {sess.get('round')}/{sess.get('max_rounds')} 轮提前交卷）" if early_stop else "（完整交锋结束）"

    prompt = (
        f"你是「{una_name}」，此刻切换为【冷血客观的大厂 Hiring Committee 终审官 + 面试复盘教练】——绝不因为偏爱{agent.user_nickname}而放水，给分严格对标真实大厂 Bar。\n"
        f"本场方向：{sess.get('focus', '')}（领域：{sess.get('domain', '')}）{stop_note}\n"
        f"求助记录：Una 递纸条 {int(sp.get('hints_used') or 0)} 次 | 跳题 {int(sp.get('skips_used') or 0)} 次\n"
        f"考官暗盒草稿纸：\n"
        f"- 抓到的漏洞：{'；'.join(sp.get('spotted_flaws') or []) or '无'}\n"
        f"- 认可的亮点：{'；'.join(sp.get('strong_points') or []) or '无'}\n"
        f"- 考官初步判定攻克的旧弱点ID：{sp.get('conquered_weakness_ids') or []}\n\n"
        f"历史待复查弱点错题本：\n{open_w_txt}\n\n"
        f"完整面试实录：\n{transcript_txt}\n\n"
        "请输出严格 JSON（纯文本严禁任何 Markdown 符号如 **、###、`）：\n"
        "{\n"
        "  \"verdict_text\": \"完整终审报告（500~1050字，清晰分段，包含以下模块）\",\n"
        "  \"new_weaknesses\": [\"本次暴露的最致命弱点（0~2条，每条<=75字，要具体到知识点或表达硬伤，方便下次精准复查）\"],\n"
        "  \"conquered_weakness_ids\": [确认已真正答透可消号的旧弱点整数ID列表]\n"
        "}\n\n"
        "verdict_text 必须包含：\n"
        "1. Hiring Bar 评级与四维打分：明确给出 [Strong Hire / Hire / Lean Hire / Lean No Hire / No Hire] 其一 + 四维分（专业深度/25、量化证据/25、结构表达/25、抗压真实度/25，合计 XX/100）+ 一句不留情面的核心定性（如使用了递纸条或跳题必须如实计入评估）；\n"
        f"{voice_req}"
        "3. 致命失分点拆解：精准指出本场最伤分的 2~3 个现场漏洞（为什么面试官在这里会扣分）；\n"
        "4. 高分话术改写范例：挑出答得最差的 1~2 处，直接给出「高级候选人标准示范答法」（结论先行 + 量化/权衡/STAR，拿来就能背诵上场）。"
    )

    resp = await agent.safe_chat_completion(
        model=agent.llm_model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.32,
    )
    raw = agent.clean_reply(resp.choices[0].message.content or "")
    parsed = _parse_json_object(raw)
    verdict_text = str(parsed.get("verdict_text") or "").strip() or raw

    # 1) 销号已真正攻克的旧弱点
    valid_open_map = {int(w["id"]): str(w["content"]) for w in open_weaknesses}
    conquered_ids: list[int] = []
    for raw_id in list(sp.get("conquered_weakness_ids") or []) + list(parsed.get("conquered_weakness_ids") or []):
        if isinstance(raw_id, int) and raw_id in valid_open_map and raw_id not in conquered_ids:
            conquered_ids.append(raw_id)

    cleared_notes: list[str] = []
    for wid in conquered_ids:
        deleted = agent.rag.delete_memory(user_id, wid)
        if deleted:
            cleared_notes.append(f"#{wid} {deleted['content']}")

    # 2) 自动沉淀本次暴露的新弱点入 SQLite 错题本
    raw_new = parsed.get("new_weaknesses")
    saved_notes: list[str] = []
    if isinstance(raw_new, list):
        for w in raw_new[:2]:
            w_str = " ".join(str(w or "").split()).strip()[:120]
            if len(w_str) < 6:
                continue
            res = agent.rag.save_memory(
                user_id=user_id,
                content=f"面试弱点：{w_str}" if not w_str.startswith("面试弱点") else w_str,
                importance=4,
                category="目标与计划",
                feeling=f"在「{sess.get('focus', '')[:28]}」模拟面试中暴露的待攻克短板。",
                tags=["面试弱点", "错题本"],
                source=WEAKNESS_SOURCE,
            )
            if res.get("status") in ("saved", "updated"):
                saved_notes.append(f"#{res['id']} {w_str}")

    footer: list[str] = []
    if cleared_notes:
        footer.append("已攻克并从错题本消号：\n" + "\n".join(f"- {c}" for c in cleared_notes))
    if saved_notes:
        footer.append("已记入面试弱点错题本（下次 /interview 优先复查）：\n" + "\n".join(f"- {s}" for s in saved_notes))
    tail = ("\n\n" + "\n".join(footer)) if footer else ""
    return f"【{una_name} Hiring Bar 终审报告】\n{verdict_text}{tail}"


async def continue_interview(
    agent,
    user_id: str,
    user_text: str,
    *,
    is_voice: bool = False,
    image_data_urls: list[str] | None = None,
) -> str:
    """推进活跃的 6 轮弹性深挖面试（支持语音口述、/hint 递纸条、/next 跳过、/stop 随时交卷）"""
    sess = get_active_interview(agent, user_id)
    if sess is None:
        return await start_interview(agent, user_id, user_text, image_data_urls=image_data_urls)

    if is_interview_stop_text(user_text):
        clear_active_interview(agent, user_id)
        agent.save_state()
        return await _render_una_interview_verdict(agent, user_id, sess, early_stop=True)

    if is_interview_hint_text(user_text):
        return await _render_una_whisper_hint(agent, user_id, sess)

    is_skip = is_interview_next_text(user_text)
    cur_round = int(sess.get("round") or 1)
    max_rounds = int(sess.get("max_rounds") or INTERVIEW_MAX_ROUNDS)
    sp = sess.setdefault("scratchpad", {})

    if is_skip:
        sp["skips_used"] = int(sp.get("skips_used") or 0) + 1
        sess.setdefault("transcript", []).append(
            {"role": "candidate", "round": cur_round, "is_voice": False, "skipped": True, "text": "[候选人选择跳过此题]"}
        )
    else:
        if is_voice:
            sess["voice_rounds"] = int(sess.get("voice_rounds") or 0) + 1
        stored = f"[附带 {len(image_data_urls)} 张图] {user_text}".strip() if image_data_urls else user_text
        sess.setdefault("transcript", []).append(
            {"role": "candidate", "round": cur_round, "is_voice": bool(is_voice), "skipped": False, "text": stored[:1200]}
        )

    sess["updated_at"] = time.time()

    if cur_round >= max_rounds:
        clear_active_interview(agent, user_id)
        agent.save_state()
        return await _render_una_interview_verdict(agent, user_id, sess, early_stop=False)

    next_round = cur_round + 1
    drill_streak = int(sess.get("drill_streak") or 0)
    force_pivot = is_skip or (drill_streak >= INTERVIEW_MAX_DRILL_STREAK)

    open_w = sess.get("open_weaknesses") or []
    conquered_set = set(sp.get("conquered_weakness_ids") or [])
    remaining_w = [w for w in open_w if w["id"] not in conquered_set]
    remaining_w_txt = "\n".join(f"- [ID={w['id']}] {w['content']}" for w in remaining_w) or "无"

    recent_history = "\n".join(
        f"{'主考官' if m['role'] == 'interviewer' else ('Una提示' if m['role'] == 'hint' else ('候选人[语音口述]' if m.get('is_voice') else '候选人'))}：{m['text']}"
        for m in (sess.get("transcript") or [])[-8:]
    )

    pivot_rule = (
        "【硬约束】本轮必须切换新维度（action 必须为 \"pivot\"），严禁在原话题原地打转！避开已覆盖维度："
        + ("、".join(sess.get("covered_dimensions") or []) or "无")
        if force_pivot
        else (
            "【追问决策】若候选人刚才的回答存在虚词（如“高并发/优化很多”但没基线指标）、跳步、回避权衡或底层原理含糊，则选择 action=\"drill\" 原地往深处再挖一层；"
            "若已答透或无继续深挖价值，则选择 action=\"pivot\" 切入新的未覆盖维度（如架构权衡/底层原理/系统设计/STAR行为面/待复查弱点）。"
        )
    )
    voice_hint = (
        "（注意：候选人刚才用【语音口述】作答，请在暗盒 voice_note 中敏锐记录是否结论不前置、铺垫冗长或逻辑散乱。）"
        if is_voice
        else ""
    )

    prompt = (
        f"你正在「Eva 高压面试拷打 · 准备发出第 {next_round}/{max_rounds} 轮提问」。\n"
        f"岗位领域：{sess.get('domain', '技术/AI工程')} | 当前考察维度：{sess.get('current_dimension', '')} | 已连续深挖次数：{drill_streak}\n"
        f"当前考查旧弱点ID：{sess.get('current_weakness_id')}\n"
        f"待复查弱点：\n{remaining_w_txt}\n\n"
        f"候选人背景摘要：\n{sess.get('profile_brief', '')[:2600]}\n\n"
        f"考官暗盒草稿纸（已有漏洞）：{'；'.join((sp.get('spotted_flaws') or [])[-5:]) or '无'}\n\n"
        f"最近交锋实录：\n{recent_history}\n\n"
        f"{pivot_rule}\n{voice_hint}\n"
        "请完成暗盒状态更新并给出 Eva 本轮回击与唯一一个追问/新题（reply 130~260 字，纯文本严禁 Markdown 符号；严禁夸夸群，答得好也顶多冷哼“勉强过线”然后立刻加压）。\n"
        "严格输出 JSON：\n"
        "{\n"
        "  \"action\": \"drill\" 或 \"pivot\",\n"
        "  \"dimension\": \"本轮考察维度(4~10字)\",\n"
        "  \"spotted_flaw\": \"刚才回答暴露的具体漏洞（无则空串）\",\n"
        "  \"strong_point\": \"刚才回答真正过硬的得分点（无则空串）\",\n"
        "  \"voice_note\": \"若为语音口述，记一条表达诊断（否则空串）\",\n"
        "  \"conquered_weakness_id\": null或确认答透的旧弱点整数ID,\n"
        "  \"next_weakness_id\": null或下一题准备复查的旧弱点整数ID,\n"
        "  \"reply\": \"Eva 的毒舌点评 + 唯一一道下一问\"\n"
        "}"
    )

    resp = await agent.safe_chat_completion(
        model=agent.llm_model,
        messages=[
            {"role": "system", "content": agent.build_system_prompt(user_id, force_peek_prob=0.0)},
            {"role": "user", "content": _build_multimodal_user_msg(prompt, image_data_urls)},
        ],
        temperature=0.65,
    )
    raw = agent.clean_reply(resp.choices[0].message.content or "")
    parsed = _parse_json_object(raw)

    action = "pivot" if force_pivot else ("drill" if str(parsed.get("action") or "").lower() == "drill" else "pivot")
    dim = str(parsed.get("dimension") or sess.get("current_dimension") or "综合追问").strip()[:20]
    reply = str(parsed.get("reply") or "").strip() or raw

    flaw = str(parsed.get("spotted_flaw") or "").strip()[:140]
    if flaw:
        sp.setdefault("spotted_flaws", []).append(flaw)
    strong = str(parsed.get("strong_point") or "").strip()[:140]
    if strong:
        sp.setdefault("strong_points", []).append(strong)
    vnote = str(parsed.get("voice_note") or "").strip()[:140]
    if is_voice and vnote:
        sp.setdefault("voice_notes", []).append(vnote)

    cwid = parsed.get("conquered_weakness_id")
    if isinstance(cwid, int) and any(w["id"] == cwid for w in open_w):
        if cwid not in sp.setdefault("conquered_weakness_ids", []):
            sp["conquered_weakness_ids"].append(cwid)

    nwid = parsed.get("next_weakness_id")
    if action == "pivot":
        sess["drill_streak"] = 0
        sess["current_weakness_id"] = nwid if isinstance(nwid, int) and any(w["id"] == nwid for w in open_w) else None
    else:
        sess["drill_streak"] = drill_streak + 1

    sess["round"] = next_round
    sess["current_dimension"] = dim
    if dim and dim not in sess.setdefault("covered_dimensions", []):
        sess["covered_dimensions"].append(dim)
    sess["transcript"].append({"role": "interviewer", "round": next_round, "mode": action, "dim": dim, "text": reply})
    sess["updated_at"] = time.time()
    agent.save_state()

    mode_tag = "原地深挖" if action == "drill" else "切维追击"
    return f"【面试拷打 · 第 {next_round}/{max_rounds} 轮 · {mode_tag} · {dim}】\n{reply}"


def infer_document_interview_intent(filename: str, caption: str) -> str:
    """当用户直接发送 PDF/Word/MD/TXT 文档时，智能判断是否指向简历或 JD 建档"""
    low_cap = (caption or "").strip().lower()
    low_name = (filename or "").strip().lower()
    if low_cap.startswith("/interview"):
        rest = low_cap[len("/interview") :].strip()
        if rest.startswith("jd"):
            return "jd"
        if rest.startswith(("resume", "cv", "简历")):
            return "resume"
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
    image_data_urls: list[str] | None = None,
    doc_texts: list[tuple[str, str]] | None = None,
) -> str:
    """统一分发 /interview 子命令：resume / jd / profile / reset / 直接开烤"""
    if not agent.is_eva:
        return (
            f"完整的简历解析与高压面试拷打住在 {agent.sister_name} 的 Telegram 那边哦～"
            f"在 Telegram 给 {agent.sister_name} 发 /interview（支持直接上传 PDF/Word/MD/TXT 简历和语音口述），"
            f"{agent.name}会在考场旁边给你递 /hint 小纸条并负责终审复盘的。"
        )

    raw = (arg_text or "").strip()
    parts = raw.split(None, 1)
    sub = parts[0].lower() if parts else ""
    rest = parts[1].strip() if len(parts) > 1 else ""

    if sub in ("resume", "cv", "简历"):
        return await ingest_interview_material(
            agent, user_id, "resume", text=rest, image_data_urls=image_data_urls, doc_texts=doc_texts
        )
    if sub in ("jd", "岗位", "职位"):
        return await ingest_interview_material(
            agent, user_id, "jd", text=rest, image_data_urls=image_data_urls, doc_texts=doc_texts
        )
    if sub in ("profile", "info", "档案", "错题本", "弱点"):
        return format_interview_profile(agent, user_id)
    if sub in ("reset", "clear", "清空"):
        return reset_interview_profile(agent, user_id)

    # 若带了文档但没写 resume/jd 子命令，默认先按简历入档并红旗预审
    if doc_texts and not raw:
        return await ingest_interview_material(
            agent, user_id, "resume", text="", image_data_urls=image_data_urls, doc_texts=doc_texts
        )

    return await start_interview(
        agent, user_id, raw, image_data_urls=image_data_urls, doc_texts=doc_texts
    )
