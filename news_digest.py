import asyncio
import html
import re
import xml.etree.ElementTree as ET
from urllib.parse import urlparse

import httpx

DEFAULT_HTTP_HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
}

# 精简高信噪比免费一手 AI 资讯源（无需额外付费 Key）
DEFAULT_AI_NEWS_FEEDS = [
    "https://openai.com/news/rss.xml",
    "https://simonwillison.net/atom/everything/",
    "https://techcrunch.com/category/artificial-intelligence/feed/",
]

# 按需 /deals 默认社区羊毛源（仅在用户主动触发时抓取，绝不后台定时轮询）
DEFAULT_DEAL_FEEDS = [
    "https://rss.nodeseek.com",
    "https://lowendtalk.com/categories/offers/feed.rss",
    "https://www.v2ex.com/feed/tab/deals.xml",
    "https://linux.do/top.rss",
]

DEFAULT_DEAL_KEYWORDS = (
    "免费", "白嫖", "羊毛", "福利", "优惠", "折扣", "促销", "优惠码", "特价", "抽奖", "公益",
    "token", "额度", "api", "vps", "黑五", "black friday", "claude", "gemini", "openai", "deepseek",
)

AI_TREND_KEYWORDS = (
    "ai", "llm", "agent", "mcp", "deepseek", "claude", "anthropic", "openai", "gpt",
    "gemini", "qwen", "llama", "grok", "multimodal", "reasoning", "benchmark", "cursor",
    "codex", "rag", "open source", "open-source", "huggingface", "nvidia", "gpu",
    "模型", "大模型", "智能体", "开源", "多模态", "推理", "算力", "token", "api",
)

_SHORT_KW_CACHE: dict[str, re.Pattern[str]] = {}


def _kw_matches(hay: str, kw: str) -> bool:
    kw = (kw or "").strip().lower()
    if not kw:
        return False
    if kw.isascii() and len(kw) <= 3:
        pat = _SHORT_KW_CACHE.get(kw)
        if pat is None:
            pat = re.compile(rf"(?<![a-z0-9]){re.escape(kw)}(?![a-z0-9])")
            _SHORT_KW_CACHE[kw] = pat
        return bool(pat.search(hay))
    return kw in hay


def parse_feed_xml(xml_text: str, source_name: str, limit: int = 15) -> list[dict]:
    """兼容 RSS 2.0 与 Atom 的轻量 XML 解析器"""
    items: list[dict] = []
    try:
        root = ET.fromstring(xml_text)
    except Exception:
        return items

    for elem in root.iter():
        if elem.tag.split("}")[-1].lower() not in ("item", "entry"):
            continue
        title, link, desc = "", "", ""
        link_is_html = False
        for child in elem:
            ctag = child.tag.split("}")[-1].lower()
            if ctag == "title" and not title:
                raw_t = "".join(child.itertext())
                if raw_t.strip():
                    title = " ".join(html.unescape(raw_t).split())
            elif ctag == "link":
                if child.text and child.text.strip():
                    if not link:
                        link = child.text.strip()
                elif child.attrib.get("href"):
                    href = child.attrib["href"].strip()
                    rel = (child.attrib.get("rel") or "alternate").lower()
                    ltype = (child.attrib.get("type") or "").lower()
                    is_html_alt = rel == "alternate" and (not ltype or "html" in ltype)
                    if not link or (is_html_alt and not link_is_html):
                        link = href
                        if is_html_alt:
                            link_is_html = True
            elif ctag in ("description", "summary", "content", "encoded") and not desc:
                raw_d = "".join(child.itertext())
                if raw_d.strip():
                    clean = re.sub(r"<[^>]+>", " ", html.unescape(raw_d))
                    desc = " ".join(clean.split())[:240]
        if title:
            items.append({"source": source_name, "title": title, "link": link, "desc": desc})
        if len(items) >= limit:
            break
    return items


def _dedup_items(items: list[dict]) -> list[dict]:
    seen: set[str] = set()
    out: list[dict] = []
    for it in items:
        title = (it.get("title") or "").strip()
        if not title:
            continue
        norm_title = re.sub(r"\s+", " ", title.lower())
        key = (it.get("link") or "").strip().lower() or norm_title
        if key in seen or norm_title in seen:
            continue
        seen.add(key)
        seen.add(norm_title)
        out.append(it)
    return out


async def fetch_hackernews_ai(client: httpx.AsyncClient, limit: int = 8) -> list[dict]:
    try:
        r = await client.get("https://hacker-news.firebaseio.com/v0/topstories.json")
        if r.status_code != 200:
            return []
        story_ids = (r.json() or [])[:28]
    except Exception as e:
        print(f"[NEWS:HN ERR] {e}")
        return []

    sem = asyncio.Semaphore(6)

    async def _get_one(sid: int):
        async with sem:
            try:
                resp = await client.get(f"https://hacker-news.firebaseio.com/v0/item/{sid}.json")
                return resp.json() if resp.status_code == 200 else None
            except Exception:
                return None

    results: list[dict] = []
    for st in await asyncio.gather(*(_get_one(sid) for sid in story_ids)):
        if not isinstance(st, dict) or st.get("type") != "story":
            continue
        try:
            title = str(st.get("title") or "").strip()
            score = int(st.get("score") or 0)
            if not title:
                continue
            if score >= 120 or any(_kw_matches(title.lower(), kw) for kw in AI_TREND_KEYWORDS):
                url = str(st.get("url") or f"https://news.ycombinator.com/item?id={st.get('id')}").strip()
                comments = int(st.get("descendants") or 0)
                results.append(
                    {
                        "source": "HackerNews",
                        "title": title,
                        "link": url,
                        "desc": f"HN {score} 分 / {comments} 讨论",
                    }
                )
        except Exception:
            continue
        if len(results) >= limit:
            break
    return results


async def fetch_huggingface_papers(client: httpx.AsyncClient, limit: int = 5) -> list[dict]:
    try:
        r = await client.get("https://huggingface.co/api/daily_papers")
        raw = r.json() if r.status_code == 200 else []
    except Exception as e:
        print(f"[NEWS:HF ERR] {e}")
        return []
    if not isinstance(raw, list):
        return []

    scored: list[tuple[int, dict]] = []
    for entry in raw[:20]:
        if not isinstance(entry, dict):
            continue
        try:
            paper = entry.get("paper")
            if not isinstance(paper, dict):
                paper = {}
            pid = str(paper.get("id") or "").strip()
            title = " ".join(str(entry.get("title") or paper.get("title") or "").split())
            summary = " ".join(str(entry.get("summary") or paper.get("summary") or "").split())[:200]
            upvotes = int(paper.get("upvotes") or entry.get("numComments") or 0)
            if pid and title:
                scored.append(
                    (
                        upvotes,
                        {
                            "source": "HuggingFace Papers",
                            "title": title,
                            "link": f"https://huggingface.co/papers/{pid}",
                            "desc": f"赞数 {upvotes} | {summary}" if summary else f"赞数 {upvotes}",
                        },
                    )
                )
        except Exception:
            continue
    scored.sort(key=lambda x: x[0], reverse=True)
    return [it for _, it in scored[:limit]]


async def fetch_rss_sources(client: httpx.AsyncClient, feed_urls: list[str], per_feed_limit: int = 8) -> list[dict]:
    from core import safe_stream_download_bytes

    async def _one(url: str) -> list[dict]:
        u = (url or "").strip()
        if not u:
            return []
        source = urlparse(u).netloc or u
        try:
            raw = await safe_stream_download_bytes(client, u, max_bytes=2 * 1024 * 1024)
            return parse_feed_xml(raw.decode("utf-8", errors="replace"), source, limit=per_feed_limit) if raw else []
        except Exception as e:
            print(f"[RSS ERR] {source} -> {e}")
            return []

    chunks = await asyncio.gather(*(_one(u) for u in feed_urls))
    return [it for chunk in chunks for it in chunk]


async def collect_daily_ai_news(extra_rss_feeds: list[str] | None = None) -> list[dict]:
    """精简版每日 AI & 科技早报并发抓取（HN + HF Papers + 精简 RSS）"""
    feeds = extra_rss_feeds if extra_rss_feeds else DEFAULT_AI_NEWS_FEEDS
    async with httpx.AsyncClient(timeout=16, follow_redirects=True, headers=DEFAULT_HTTP_HEADERS) as client:
        raw_results = await asyncio.gather(
            fetch_hackernews_ai(client, limit=8),
            fetch_huggingface_papers(client, limit=5),
            fetch_rss_sources(client, feeds, per_feed_limit=5),
            return_exceptions=True,
        )
    hn = raw_results[0] if isinstance(raw_results[0], list) else []
    hf = raw_results[1] if isinstance(raw_results[1], list) else []
    rss = raw_results[2] if isinstance(raw_results[2], list) else []
    for label, res in zip(("HN", "HF", "RSS"), raw_results):
        if isinstance(res, Exception):
            print(f"[NEWS:{label} ERR] {res}")
    combined = _dedup_items(hn + hf + rss)
    print(f"[NEWS] HN={len(hn)} HF={len(hf)} RSS={len(rss)} -> {len(combined)} 条")
    return combined[:18]


async def collect_deals(
    rss_feeds: list[str] | None = None,
    keywords: list[str] | None = None,
    limit: int = 12,
) -> list[dict]:
    """纯按需社区羊毛抓取：仅在用户显式点击 /deals 时执行一次"""
    feeds = rss_feeds if rss_feeds else DEFAULT_DEAL_FEEDS
    kw_list = [k.lower() for k in (keywords or DEFAULT_DEAL_KEYWORDS) if k]
    async with httpx.AsyncClient(timeout=16, follow_redirects=True, headers=DEFAULT_HTTP_HEADERS) as client:
        raw = await fetch_rss_sources(client, feeds, per_feed_limit=15)
    matched = [
        it
        for it in _dedup_items(raw)
        if any(_kw_matches(f"{it.get('title', '')} {it.get('desc', '')}".lower(), kw) for kw in kw_list)
    ]
    print(f"[DEALS] 按需抓取命中 {len(matched)}/{len(raw)} 条")
    return matched[:limit]
