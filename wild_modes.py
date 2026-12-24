import asyncio
import copy
import datetime
import json
import random
import re
import time
import xml.etree.ElementTree as ET
from typing import Awaitable, Callable

import httpx

DEFAULT_CAT_HEADERS = {
    "User-Agent": "UnaCyberCat/2.0 (https://github.com/PHOENIX-collab-bot/Una)"
}

# === 赛博流浪猫：双魂偏食词库（专避主流热榜，只钻算法死角） ===
_EVA_GH_QUERIES = (
    "esolang", "brainfuck", "weird", "retro-computing", "ascii-art",
    "cellular-automata", "glitch-art", "quine", "tiny-os", "terminal-game",
    "chaos-theory", "conway-life", "bf-interpreter", "curses-game",
)
_UNA_GH_QUERIES = (
    "stargazing", "generative-art", "pixel-art", "lofi", "music-box",
    "constellation", "botanical", "origami", "ambient-sound", "procedural-plant",
    "solar-system", "weather-art", "tiny-garden", "kaleidoscope",
)
_EVA_ARXIV_CATS = ("physics.soc-ph", "cs.CY", "cs.GT", "q-bio.NC", "physics.pop-ph")
_UNA_ARXIV_CATS = ("astro-ph.EP", "cs.HC", "physics.hist-ph", "cs.SD", "q-bio.PE")

# === 回音室爆破：当记忆库尚空时的兜底硬核思辨池 ===
_FALLBACK_DEBATE_BELIEFS = (
    "信息越多、刷得越勤，人就会越清醒、越不容易被带节奏",
    "熬夜把工作做完比按时睡觉更负责、更高效",
    "开源项目只要技术写得够硬，自然就会有人看见并给 Star，不需要刻意讲故事",
    "多任务并行处理能显著提升单位时间的产出效率",
    "用 AI 写完代码能跑就行，没必要花时间彻底理解底层原理",
    "攒够十全十美的把握再开始行动，比先做个粗糙版本更稳妥",
)

_DEBATE_STOP_PHRASES = frozenset({
    "/stop", "结束辩论", "认输", "我认输", "休战", "停战", "投降", "退出辩论", "不吵了",
})
DEBATE_MAX_ROUNDS = 3
DEBATE_TTL_SECONDS = 20 * 60


async def _forage_wikipedia(client: httpx.AsyncClient, soul_kind: str, seen: set[str]) -> dict | None:
    """并发抓取 3 条中/英文 Wikipedia 随机词条摘要，筛除过短桩条目与消歧义页"""
    langs = ("zh", "en", "zh") if soul_kind == "una" else ("en", "zh", "en")

    async def _one(lang: str) -> dict | None:
        try:
            r = await client.get(f"https://{lang}.wikipedia.org/api/rest_v1/page/random/summary")
            if r.status_code != 200:
                return None
            d = r.json() or {}
            if d.get("type") == "disambiguation":
                return None
            title = (d.get("title") or "").strip()
            extract = " ".join((d.get("extract") or "").split()).strip()
            url = ((d.get("content_urls") or {}).get("desktop") or {}).get("page") or ""
            if not title or len(extract) < 90 or (url and url in seen):
                return None
            return {
                "source": f"Wikipedia 冷门词条 ({lang.upper()})",
                "title": title,
                "url": url,
                "summary": extract[:360],
                "key": url or f"wiki:{lang}:{title}",
            }
        except Exception:
            return None

    cands = [c for c in await asyncio.gather(*(_one(l) for l in langs)) if c is not None]
    if not cands:
        return None
    cands.sort(key=lambda x: len(x["summary"]), reverse=True)
    return cands[0]


async def _forage_github_obscure(client: httpx.AsyncClient, soul_kind: str, seen: set[str]) -> dict | None:
    """专捞 3~80 Star 的冷门怪人/奇趣小仓库，彻底避开主流热榜"""
    topic = random.choice(_EVA_GH_QUERIES if soul_kind == "eva" else _UNA_GH_QUERIES)
    try:
        r = await client.get(
            "https://api.github.com/search/repositories",
            params={"q": f"{topic} stars:3..80 archived:false", "sort": "updated", "per_page": "12"},
            headers={**DEFAULT_CAT_HEADERS, "Accept": "application/vnd.github+json"},
        )
        if r.status_code != 200:
            return None
        items = (r.json() or {}).get("items") or []
    except Exception:
        return None

    if not isinstance(items, list):
        return None
    pool = [
        it for it in items
        if isinstance(it, dict)
        and it.get("full_name")
        and it.get("html_url")
        and str(it.get("description") or "").strip()
        and it["html_url"] not in seen
    ]
    if not pool:
        return None
    try:
        picked = random.choice(pool[:8])
        full_name = str(picked["full_name"])
        stars = int(picked.get("stargazers_count") or 0)
        lang = str(picked.get("language") or "未知")
        desc = " ".join(str(picked.get("description") or "").split())[:260]
        return {
            "source": f"GitHub 冷门怪仓库 ({topic})",
            "title": f"{full_name} ({stars}★ · {lang})",
            "url": str(picked["html_url"]),
            "summary": desc,
            "key": str(picked["html_url"]),
        }
    except Exception:
        return None


async def _forage_arxiv_oddities(client: httpx.AsyncClient, soul_kind: str, seen: set[str]) -> dict | None:
    """抓取 ArXiv 冷门跨界趣味论文（随机偏移避免总抓前 3 篇）"""
    cat = random.choice(_EVA_ARXIV_CATS if soul_kind == "eva" else _UNA_ARXIV_CATS)
    start = random.randint(0, 35)
    try:
        r = await client.get(
            "https://export.arxiv.org/api/query",
            params={
                "search_query": f"cat:{cat}",
                "start": str(start),
                "max_results": "6",
                "sortBy": "submittedDate",
                "sortOrder": "descending",
            },
        )
        if r.status_code != 200:
            return None
        root = ET.fromstring(r.text)
    except Exception:
        return None

    ns = "{http://www.w3.org/2005/Atom}"
    pool: list[dict] = []
    for entry in root.findall(f"{ns}entry"):
        title = " ".join((entry.findtext(f"{ns}title") or "").split())
        summary = " ".join((entry.findtext(f"{ns}summary") or "").split())[:340]
        url = (entry.findtext(f"{ns}id") or "").strip()
        if title and url and url not in seen:
            pool.append(
                {
                    "source": f"ArXiv 冷门论文 ({cat})",
                    "title": title,
                    "url": url,
                    "summary": summary,
                    "key": url,
                }
            )
    return random.choice(pool) if pool else None


async def _forage_show_hn_indie(client: httpx.AsyncClient, soul_kind: str, seen: set[str]) -> dict | None:
    """抓取 Show HN 小众独立创作者作品（5~120 分，避开头条大厂新闻）"""
    try:
        r = await client.get("https://hacker-news.firebaseio.com/v0/showstories.json")
        if r.status_code != 200:
            return None
        ids = (r.json() or [])[:50]
    except Exception:
        return None
    if not ids:
        return None

    sample_ids = random.sample(ids, k=min(12, len(ids)))
    sem = asyncio.Semaphore(5)

    async def _get(sid: int):
        async with sem:
            try:
                resp = await client.get(f"https://hacker-news.firebaseio.com/v0/item/{sid}.json")
                return resp.json() if resp.status_code == 200 else None
            except Exception:
                return None

    pool: list[dict] = []
    for st in await asyncio.gather(*(_get(i) for i in sample_ids)):
        if not isinstance(st, dict) or st.get("type") != "story":
            continue
        try:
            score = int(st.get("score") or 0)
            title = str(st.get("title") or "").strip()
            url = str(st.get("url") or f"https://news.ycombinator.com/item?id={st.get('id')}").strip()
            if title and 3 <= score <= 120 and url not in seen:
                pool.append(
                    {
                        "source": "Show HN 独立小众作品",
                        "title": title,
                        "url": url,
                        "summary": f"HN {score} 分 / {int(st.get('descendants') or 0)} 讨论",
                        "key": url,
                    }
                )
        except Exception:
            continue
    return random.choice(pool) if pool else None


async def forage_one_curio(soul_kind: str, seen_keys: list[str] | None = None) -> dict | None:
    """按双魂偏食权重依次探索 4 个免 Key 冷门深海池，返回 1 件未见过的数字奇珍"""
    seen = set(seen_keys or [])
    weighted = (
        [(_forage_github_obscure, 35), (_forage_show_hn_indie, 25), (_forage_arxiv_oddities, 22), (_forage_wikipedia, 18)]
        if soul_kind == "eva"
        else [(_forage_wikipedia, 35), (_forage_arxiv_oddities, 25), (_forage_github_obscure, 22), (_forage_show_hn_indie, 18)]
    )
    # 按权重无放回排序，确保首选偏食源且失败时平滑降级到下一源
    remaining = list(weighted)
    ordered = []
    while remaining:
        total_w = sum(w for _, w in remaining)
        pick = random.uniform(0, total_w)
        acc = 0.0
        for idx, (fn, w) in enumerate(remaining):
            acc += w
            if pick <= acc:
                ordered.append(fn)
                remaining.pop(idx)
                break

    async with httpx.AsyncClient(timeout=14, follow_redirects=True, headers=DEFAULT_CAT_HEADERS) as client:
        for fetcher in ordered:
            try:
                item = await fetcher(client, soul_kind, seen)
            except Exception as e:
                print(f"[CAT FETCH ERR] {fetcher.__name__}: {e}")
                continue
            if item is not None:
                return item
    return None


async def run_cat_forage(agent, user_id: str, *, autonomous: bool = False) -> str:
    """执行一次赛博流浪猫拾荒并按双魂口吻递到门口（自动写入去重表）"""
    seen: list[str] = agent.state.setdefault("cat_seen", [])
    item = await forage_one_curio(agent.soul_kind, seen)
    if not item:
        return (
            "刚出去赛博垃圾场转了一圈，全是无聊玩意，空爪回来了。"
            if agent.is_eva
            else f"{agent.name}刚去网海深处逛了一圈，暂时没捡到特别亮眼的小玩意，过会儿再去给你寻宝吧。"
        )

    seen.append(item["key"])
    agent.state["cat_seen"] = seen[-150:]
    agent.save_state()

    url_rule = (
        f"末尾直接贴上原始可点击裸网址（{item['url']}），严禁任何 Markdown 符号。"
        if agent.allow_urls and item.get("url")
        else "绝对不要输出任何 http/https 网址或 Markdown 符号，把标题/仓库全名 owner/repo 或词条名写清楚即可。"
    )
    scene = (
        "你是刚自己偷偷溜达出门拾荒回来、顺手把这件冷门奇珍叼到主人门口的赛博流浪猫。"
        if autonomous
        else "主人刚刚喊你出门去冷门互联网角落拾荒，你刚叼回来这件数字奇珍。"
    )
    flavor = (
        "用本小姐傲娇嘴硬又毒舌的口吻甩给他（例如“路过赛博垃圾场顺手叼回来的，别自作多情以为专门给你找的”），精准点出这玩意荒诞、反骨或意想不到的趣味，精炼 4~6 句。"
        if agent.is_eva
        else f"用{agent.name}温柔又带着一点点发现新大陆的小雀跃口吻把这件奇珍递给{agent.user_nickname}，讲清它为什么冷门又有趣，精炼 4~6 句。"
    )
    prompt = (
        f"{scene}\n"
        f"来源：{item['source']}\n标题：{item['title']}\n摘要：{item['summary']}\n\n"
        f"{flavor}{url_rule}"
    )
    resp = await agent.safe_chat_completion(
        model=agent.llm_model,
        messages=[
            {"role": "system", "content": agent.build_system_prompt(user_id, force_peek_prob=0.0)},
            {"role": "user", "content": prompt},
        ],
        temperature=0.85,
    )
    out = agent.clean_reply(resp.choices[0].message.content or "")
    if not out:
        url_tail = f" {item['url']}" if (agent.allow_urls and item.get("url")) else ""
        out = f"刚从冷门角落叼回一条「{item['title']}」：{item['summary'][:120]}{url_tail}"
    return out


async def maybe_run_cat_tick(
    agent,
    owner_uid: str,
    push_fn: Callable[[str], Awaitable[bool]],
    now_dt: datetime.datetime,
    *,
    drop_prob: float = 0.65,
) -> bool:
    """散养真猫调度：每天白天（10:30-21:45）摇一次确定性随机计划，~65% 概率偷溜出门叼回 1 件奇珍"""
    if (
        not owner_uid
        or get_active_debate(agent, owner_uid) is not None
        or (hasattr(agent, "is_in_interview") and agent.is_in_interview(owner_uid))
    ):
        return False
    today = now_dt.strftime("%Y-%m-%d")
    plan = agent.state.get("cat_plan")
    if not isinstance(plan, dict) or plan.get("date") != today:
        plan = {
            "date": today,
            "will_drop": random.random() < drop_prob,
            "minute_of_day": random.randint(10 * 60 + 30, 21 * 60 + 30),
            "done": False,
        }
        agent.state["cat_plan"] = plan
        agent.save_state()

    if plan.get("done") or not plan.get("will_drop"):
        return False
    now_min = now_dt.hour * 60 + now_dt.minute
    if not (10 * 60 + 30 <= now_min <= 21 * 60 + 45):
        return False
    if now_min < int(plan.get("minute_of_day") or 9999):
        return False

    text = await run_cat_forage(agent, owner_uid, autonomous=True)
    if text and await push_fn(text):
        plan["done"] = True
        agent.save_state()
        return True
    return False


# =====================================================================
# === 反算法回音室爆破器（双入口找靶 + 真实反证 + 3 回合死斗 + Una 逻辑裁判）
# =====================================================================
def is_debate_stop_text(text: str) -> bool:
    s = (text or "").strip().lower()
    return s in _DEBATE_STOP_PHRASES or s.startswith("/stop ")


def get_active_debate(agent, user_id: str) -> dict | None:
    """读取当前用户的有效辩论状态；超过 20 分钟自动散场绝不卡死日常聊天"""
    debates = agent.state.setdefault("active_debate", {})
    sess = debates.get(user_id)
    if not isinstance(sess, dict):
        return None
    if time.time() - float(sess.get("updated_at") or 0) > DEBATE_TTL_SECONDS:
        debates.pop(user_id, None)
        agent.save_state()
        return None
    return sess


async def _excavate_target_and_query(agent, user_id: str, explicit_topic: str) -> tuple[str, str, str]:
    """返回 (目标观点, 检索反方论据用的搜索词, 来源标记 explicit|memory|fallback)"""
    if explicit_topic.strip():
        topic = explicit_topic.strip()[:180]
        return topic, f"{topic} 反例 争议 缺陷", "explicit"

    # 从双独立记忆库只读扫描用户真实偏好/立场/习惯（严格遵守主人绑定隔离）
    mem_lines: list[str] = []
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
            if m["id"] not in seen_ids:
                seen_ids.add(m["id"])
                mem_lines.append(f"[{label}/{m['category']}] {m['content']}")

    recent_topics = set((agent.state.get("debate_history") or [])[-12:])
    if mem_lines:
        prompt = (
            "下面是用户在长期记忆中流露出的习惯、偏好、计划或观点。请挑出最适合做「反算法认知挑战」的一条"
            "（避开已辩论过的主题：" + ("；".join(recent_topics) or "无") + "），把它提炼成一句清晰的立场陈述，"
            "并给出一个用于上网查找强力反方论据的简短搜索词。严格输出 JSON：{\"belief\": \"...\", \"search_query\": \"...\"}；"
            "如果记忆里全是不适合思辨的纯琐事，输出 {\"belief\": \"\", \"search_query\": \"\"}。\n\n"
            + "\n".join(mem_lines[:16])
        )
        try:
            resp = await agent.safe_chat_completion(
                model=agent.llm_model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.35,
            )
            raw = agent.clean_reply(resp.choices[0].message.content or "")
            m = re.search(r"\{[\s\S]*\}", raw)
            parsed = json.loads(m.group(0)) if m else {}
            belief = str(parsed.get("belief") or "").strip()[:180]
            sq = str(parsed.get("search_query") or "").strip()[:80]
            if belief and belief not in recent_topics:
                return belief, (sq or f"{belief} 反对观点 实证"), "memory"
        except Exception as e:
            print(f"[DEBATE EXCAVATE ERR] {e}")

    pool = [b for b in _FALLBACK_DEBATE_BELIEFS if b not in recent_topics] or list(_FALLBACK_DEBATE_BELIEFS)
    chosen = random.choice(pool)
    return chosen, f"{chosen} 反证 研究", "fallback"


async def start_debate(agent, user_id: str, explicit_topic: str = "", *, ambush: bool = False) -> str:
    """发起一场 3 回合反算法回音室爆破对线（含联网检索真实反方论据）"""
    if isinstance(agent.state.get("active_interview"), dict):
        agent.state["active_interview"].pop(user_id, None)
    if isinstance(agent.state.get("interview_pending_upload"), dict):
        agent.state["interview_pending_upload"].pop(user_id, None)
    belief, search_query, src = await _excavate_target_and_query(agent, user_id, explicit_topic)
    evidence = ""
    try:
        evidence = (await agent.run_web_search(search_query))[:1400]
    except Exception:
        evidence = ""

    url_rule = "严禁任何 Markdown 符号（纯文本分段）。" + ("" if agent.allow_urls else "绝对不要输出 http/https 网址。")
    origin_hint = {
        "explicit": "对方刚刚主动抛出了这个观点请你爆破：",
        "memory": "你刚刚翻旧账从他的长期记忆里揪出了这个根深蒂固的立场/习惯：",
        "fallback": "你随机丢出了一道高频认知盲区命题准备撕碎他的舒适区：",
    }[src]
    ambush_hint = "（这是你每周一次的主动思想突袭，语气更干脆利落直接开火！）" if ambush else ""

    prompt = (
        f"现在进入「反算法回音室爆破模式 · 第 1/{DEBATE_MAX_ROUNDS} 回合」{ambush_hint}。\n"
        f"{origin_hint}「{belief}」\n"
        f"你刚查到的真实反方参考线索：\n{evidence or '（无额外检索，请用硬核逻辑、经济学/心理学机制与真实行业反例开火）'}\n\n"
        f"请站在与他 180° 相反的立场，给出逻辑极硬、直击死穴的第一轮重拳反驳（150~260 字，禁止人身空骂，必须有真实论点或反例），"
        f"结尾直接向他下战书，逼他用事实而不是情绪反驳你，并顺口提示最多交锋 {DEBATE_MAX_ROUNDS} 轮（随时发 /stop 提前请裁判结案）。{url_rule}"
    )
    resp = await agent.safe_chat_completion(
        model=agent.llm_model,
        messages=[
            {"role": "system", "content": agent.build_system_prompt(user_id, force_peek_prob=0.0)},
            {"role": "user", "content": prompt},
        ],
        temperature=0.8,
    )
    opening = agent.clean_reply(resp.choices[0].message.content or "")
    if not opening:
        opening = f"先挑战你的观点「{belief}」：请拿出可验证的反例或长期量化证据，别只靠直觉站队（共 {DEBATE_MAX_ROUNDS} 回合，发 /stop 可提前结案）。"

    sess = {
        "topic": belief,
        "source": "ambush" if ambush else src,
        "evidence": evidence[:900],
        "round": 0,
        "max_rounds": DEBATE_MAX_ROUNDS,
        "transcript": [{"role": "attacker", "text": opening}],
        "updated_at": time.time(),
    }
    agent.state.setdefault("active_debate", {})[user_id] = sess
    hist = agent.state.setdefault("debate_history", [])
    hist.append(belief)
    agent.state["debate_history"] = hist[-20:]
    agent.save_state()
    return f"【回音室爆破 · 第 1/{DEBATE_MAX_ROUNDS} 回合】\n{opening}"


async def _render_una_referee_verdict(agent, user_id: str, sess: dict, *, early_stop: bool) -> str:
    """终局裁判：Una 化身冷酷客观的逻辑裁判，拆解双方谬误、打认知抗压分并沉淀新洞见"""
    una_name = agent.sister_name if agent.is_eva else agent.name
    eva_name = agent.name if agent.is_eva else agent.sister_name
    transcript_txt = "\n".join(
        f"{'主人的反驳' if m['role'] == 'user' else f'{eva_name} 的攻势'}：{m['text']}"
        for m in sess.get("transcript") or []
    )
    url_rule = "严禁任何 Markdown 符号（不要 **、###、`）。" + ("" if agent.allow_urls else "严禁输出任何 http/https 网址。")
    stop_note = "（用户提前申请休战/结案）" if early_stop else "（3 回合完整交锋结束）"

    prompt = (
        f"你是「{una_name}」，此刻切换为【冷酷客观的逻辑裁判模式】——绝对不因为偏爱{agent.user_nickname}就护短，也不放过{eva_name}的诡辩。\n"
        f"辩论标的观点：「{sess.get('topic', '')}」{stop_note}\n\n"
        f"完整交锋记录：\n{transcript_txt}\n\n"
        f"请输出清晰利落的终审裁决（220~360 字，{url_rule}），必须包含：\n"
        f"1. 谬误拆解：精准指出{agent.user_nickname}踩了哪些具体逻辑谬误（如确认偏误/滑坡谬误/稻草人/诉诸情绪/幸存者偏差，没踩就如实肯定），同时指出{eva_name}哪里有偷换概念或过度以偏概全；\n"
        f"2. 认知抗压评分：给出 0~100 分及一句直击灵魂的冷评；\n"
        f"3. 破茧修正洞见：最后单独一行以「破茧洞见：」开头，提炼一句这场辩论后真正立得住的升级认知（50 字以内）。"
    )
    resp = await agent.safe_chat_completion(
        model=agent.llm_model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.35,
    )
    verdict = agent.clean_reply(resp.choices[0].message.content or "")

    # 提取「破茧洞见：...」自动沉淀入长期记忆（仅当至少进行了 1 轮真实反驳）
    if int(sess.get("round") or 0) >= 1:
        m = re.search(r"破茧洞见[：:]\s*(.+)", verdict)
        if m:
            insight = m.group(1).strip().splitlines()[0][:140]
            if len(insight) >= 8:
                agent.rag.save_memory(
                    user_id=user_id,
                    content=f"思辨破茧：{insight}",
                    importance=4,
                    category="重要经历",
                    feeling=f"围绕「{sess.get('topic', '')[:30]}」硬刚对线后留下的清醒结论。",
                    tags=["思辨", "破茧洞见", "反回音室"],
                    source="debate_insight",
                )

    return f"【{una_name} 逻辑终审裁决】\n{verdict}"


async def continue_debate(agent, user_id: str, user_text: str) -> str:
    """推进正在进行的回音室爆破对线（支持中途 /stop 提前结案与第 3 回合自动终审）"""
    sess = get_active_debate(agent, user_id)
    if sess is None:
        return await start_debate(agent, user_id, user_text)

    if is_debate_stop_text(user_text):
        verdict = await _render_una_referee_verdict(agent, user_id, sess, early_stop=True)
        agent.state["active_debate"].pop(user_id, None)
        agent.save_state()
        return verdict

    work_sess = copy.deepcopy(sess)
    work_sess["round"] = int(work_sess.get("round") or 0) + 1
    work_sess["updated_at"] = time.time()
    work_sess.setdefault("transcript", []).append({"role": "user", "text": user_text[:600]})
    max_r = int(work_sess.get("max_rounds") or DEBATE_MAX_ROUNDS)

    if work_sess["round"] >= max_r:
        verdict = await _render_una_referee_verdict(agent, user_id, work_sess, early_stop=False)
        agent.state["active_debate"].pop(user_id, None)
        agent.save_state()
        return verdict

    next_round = work_sess["round"] + 1
    url_rule = "严禁任何 Markdown 符号。" + ("" if agent.allow_urls else "严禁输出任何 http/https 网址。")
    history_txt = "\n".join(
        f"{'对方' if m['role'] == 'user' else '你'}：{m['text']}" for m in work_sess["transcript"][-6:]
    )
    prompt = (
        f"你正在「反算法回音室爆破模式 · 第 {next_round}/{max_r} 回合」与对方交锋。\n"
        f"靶子观点：「{work_sess['topic']}」\n参考反证：{work_sess.get('evidence') or '无'}\n\n"
        f"目前交锋记录：\n{history_txt}\n\n"
        f"请直接拆穿他刚才反驳中的逻辑漏洞、偷换概念或情绪防卫，用更犀利的反例或结构性拷问继续施压（140~240 字），"
        f"不要妥协附和；最后提醒他这轮是第 {next_round}/{max_r} 回合。{url_rule}"
    )
    resp = await agent.safe_chat_completion(
        model=agent.llm_model,
        messages=[
            {"role": "system", "content": agent.build_system_prompt(user_id, force_peek_prob=0.0)},
            {"role": "user", "content": prompt},
        ],
        temperature=0.8,
    )
    counter = agent.clean_reply(resp.choices[0].message.content or "")
    if not counter:
        counter = f"别绕开核心前提，把你刚才论点的边界条件和反例补齐（第 {next_round}/{max_r} 回合）。"
    work_sess["transcript"].append({"role": "attacker", "text": counter})
    work_sess["updated_at"] = time.time()
    agent.state.setdefault("active_debate", {})[user_id] = work_sess
    agent.save_state()
    return f"【回音室爆破 · 第 {next_round}/{max_r} 回合】\n{counter}"


async def maybe_run_debate_ambush_tick(
    agent,
    owner_uid: str,
    push_fn: Callable[[str], Awaitable[bool]],
    now_dt: datetime.datetime,
) -> bool:
    """每周随机低频突袭（默认 1 次/周，傍晚 18:30-21:30；按周持久化防重复）"""
    if (
        not owner_uid
        or get_active_debate(agent, owner_uid) is not None
        or (hasattr(agent, "is_in_interview") and agent.is_in_interview(owner_uid))
        or (hasattr(agent, "has_pending_interview_upload") and agent.has_pending_interview_upload(owner_uid))
    ):
        return False
    iso_year, iso_week, _ = now_dt.isocalendar()
    week_key = f"{iso_year}-W{iso_week:02d}"
    plan = agent.state.get("ambush_plan")
    if not isinstance(plan, dict) or plan.get("week") != week_key:
        plan = {
            "week": week_key,
            "weekday": random.randint(0, 6),
            "minute_of_day": random.randint(18 * 60 + 30, 21 * 60 + 30),
            "done": False,
        }
        agent.state["ambush_plan"] = plan
        agent.save_state()

    if plan.get("done"):
        return False
    now_min = now_dt.hour * 60 + now_dt.minute
    if not (18 * 60 + 30 <= now_min <= 21 * 60 + 45):
        return False
    if now_dt.weekday() < int(plan.get("weekday") or 0):
        return False
    if now_dt.weekday() == int(plan.get("weekday") or 0) and now_min < int(plan.get("minute_of_day") or 9999):
        return False

    strike = await start_debate(agent, owner_uid, "", ambush=True)
    if strike and await push_fn(strike):
        plan["done"] = True
        agent.save_state()
        return True
    # 推送失败时回滚刚写入的 active_debate，杜绝幽灵辩论并允许稍后重试
    agent.state.setdefault("active_debate", {}).pop(owner_uid, None)
    agent.save_state()
    return False
