import asyncio
import datetime
import html
import re
import xml.etree.ElementTree as ET
from urllib.parse import urlparse

import httpx

DEFAULT_HTTP_HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
}

# 默认免费一手 AI / 科技 RSS 源（无需付费 Key）
DEFAULT_AI_NEWS_FEEDS = [
    "https://openai.com/news/rss.xml",
    "https://simonwillison.net/atom/everything/",
    "https://techcrunch.com/category/artificial-intelligence/feed/",
    "https://www.jiqizhixin.com/rss",
]

# 覆盖新模型、Agent、AI 创作、AI 风口与高热科技讨论的关键词集合
AI_TREND_KEYWORDS = (
    "ai",
    "llm",
    "agent",
    "agentic",
    "mcp",
    "deepseek",
    "claude",
    "anthropic",
    "openai",
    "gpt",
    "gemini",
    "qwen",
    "llama",
    "mistral",
    "grok",
    "sora",
    "veo",
    "midjourney",
    "flux",
    "diffusion",
    "multimodal",
    "reasoning",
    "benchmark",
    "cursor",
    "codex",
    "vibe coding",
    "rag",
    "inference",
    "open source",
    "open-source",
    "hugging face",
    "huggingface",
    "nvidia",
    "gpu",
    "模型",
    "大模型",
    "智能体",
    "开源",
    "多模态",
    "推理",
    "ai创作",
    "视频生成",
    "生图",
    "风口",
    "融资",
    "发布",
    "架构",
    "算力",
    "token",
    "api",
)


def parse_feed_xml(xml_text: str, source_name: str, limit: int = 20) -> list[dict]:
    """兼容 RSS 2.0 与 Atom 的轻量 XML 解析器"""
    items: list[dict] = []
    try:
        root = ET.fromstring(xml_text)
    except Exception:
        return items

    for elem in root.iter():
        tag = elem.tag.split("}")[-1].lower()
        if tag not in ("item", "entry"):
            continue
        title, link, desc = "", "", ""
        for child in elem:
            ctag = child.tag.split("}")[-1].lower()
            if ctag == "title" and child.text:
                title = " ".join(html.unescape(child.text).split())
            elif ctag == "link":
                if child.text and child.text.strip():
                    link = child.text.strip()
                elif child.attrib.get("href"):
                    href = child.attrib["href"].strip()
                    rel = (child.attrib.get("rel") or "alternate").lower()
                    if not link or rel == "alternate":
                        link = href
            elif ctag in ("description", "summary", "content") and child.text and not desc:
                clean = re.sub(r"<[^>]+>", " ", html.unescape(child.text))
                desc = " ".join(clean.split())[:280]
        if title:
            items.append(
                {
                    "source": source_name,
                    "title": title,
                    "link": link,
                    "desc": desc,
                    "kind": "rss",
                }
            )
        if len(items) >= limit:
            break
    return items


_SHORT_ASCII_KW_RE: dict[str, re.Pattern[str]] = {
    kw: re.compile(rf"(?<![a-z0-9]){re.escape(kw)}(?![a-z0-9])")
    for kw in AI_TREND_KEYWORDS
    if kw.isascii() and len(kw) <= 3
}


def _kw_matches(hay: str, kw: str) -> bool:
    if not kw:
        return False
    if kw.isascii() and len(kw) <= 3:
        pat = _SHORT_ASCII_KW_RE.get(kw)
        if pat is None:
            pat = re.compile(rf"(?<![a-z0-9]){re.escape(kw)}(?![a-z0-9])")
            _SHORT_ASCII_KW_RE[kw] = pat
        return bool(pat.search(hay))
    return kw in hay


def _is_ai_or_tech_hot(title: str, desc: str = "", extra_keywords: list[str] | None = None) -> bool:
    hay = f"{title} {desc}".lower()
    if any(_kw_matches(hay, kw) for kw in AI_TREND_KEYWORDS):
        return True
    if extra_keywords and any(_kw_matches(hay, kw.lower()) for kw in extra_keywords if kw):
        return True
    return False


def _dedup_items(items: list[dict]) -> list[dict]:
    seen: set[str] = set()
    out: list[dict] = []
    for it in items:
        link = (it.get("link") or "").strip()
        title = (it.get("title") or "").strip()
        if not title:
            continue
        norm_title = re.sub(r"\s+", " ", title.lower())
        key = link.lower() if link else norm_title
        if key in seen or norm_title in seen:
            continue
        seen.add(key)
        seen.add(norm_title)
        out.append(it)
    return out


async def fetch_hackernews_ai(client: httpx.AsyncClient, limit: int = 10) -> list[dict]:
    """拉取 Hacker News Top Stories 中高热度 AI / Agent / 新模型 / 科技讨论"""
    try:
        r = await client.get("https://hacker-news.firebaseio.com/v0/topstories.json")
        if r.status_code != 200:
            return []
        story_ids = (r.json() or [])[:32]
    except Exception as e:
        print(f"[NEWS:HN ERR] {e}")
        return []

    sem = asyncio.Semaphore(6)

    async def _get_one(sid: int):
        async with sem:
            try:
                resp = await client.get(f"https://hacker-news.firebaseio.com/v0/item/{sid}.json")
                if resp.status_code == 200:
                    return resp.json()
            except Exception:
                return None
        return None

    stories = await asyncio.gather(*(_get_one(sid) for sid in story_ids))
    results: list[dict] = []
    for st in stories:
        if not isinstance(st, dict) or st.get("type") != "story":
            continue
        title = (st.get("title") or "").strip()
        if not title:
            continue
        score = int(st.get("score") or 0)
        comments = int(st.get("descendants") or 0)
        url = (st.get("url") or f"https://news.ycombinator.com/item?id={st.get('id')}").strip()
        if score >= 120 or _is_ai_or_tech_hot(title):
            results.append(
                {
                    "source": "HackerNews",
                    "title": title,
                    "link": url,
                    "desc": f"HN 热度 {score} 分 / {comments} 讨论",
                    "kind": "ai_news",
                }
            )
        if len(results) >= limit:
            break
    return results


async def fetch_huggingface_papers(client: httpx.AsyncClient, limit: int = 6) -> list[dict]:
    """拉取 Hugging Face Daily Papers 热门 AI 论文与开源项目"""
    try:
        r = await client.get("https://huggingface.co/api/daily_papers")
        if r.status_code != 200:
            return []
        raw = r.json() or []
    except Exception as e:
        print(f"[NEWS:HF ERR] {e}")
        return []

    if not isinstance(raw, list):
        return []

    scored: list[tuple[int, dict]] = []
    for entry in raw[:24]:
        if not isinstance(entry, dict):
            continue
        paper = entry.get("paper") or {}
        pid = (paper.get("id") or "").strip()
        title = " ".join((entry.get("title") or paper.get("title") or "").split())
        summary = " ".join((entry.get("summary") or paper.get("summary") or "").split())[:240]
        upvotes = int(paper.get("upvotes") or entry.get("numComments") or 0)
        if not title or not pid:
            continue
        scored.append(
            (
                upvotes,
                {
                    "source": "HuggingFace Papers",
                    "title": title,
                    "link": f"https://huggingface.co/papers/{pid}",
                    "desc": f"赞数 {upvotes} | {summary}" if summary else f"赞数 {upvotes}",
                    "kind": "ai_paper",
                },
            )
        )
    scored.sort(key=lambda x: x[0], reverse=True)
    return [it for _, it in scored[:limit]]


async def fetch_github_hot_ai_repos(client: httpx.AsyncClient, limit: int = 6) -> list[dict]:
    """拉取近 7 天新创建或迅速蹿红的 AI / Agent / LLM 开源项目"""
    since_date = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=7)).strftime("%Y-%m-%d")
    params = {
        "q": f"(ai OR llm OR agent OR deepseek OR mcp) created:>{since_date}",
        "sort": "stars",
        "order": "desc",
        "per_page": str(max(6, limit)),
    }
    try:
        r = await client.get(
            "https://api.github.com/search/repositories",
            params=params,
            headers={**DEFAULT_HTTP_HEADERS, "Accept": "application/vnd.github+json"},
        )
        if r.status_code != 200:
            return []
        data = r.json() or {}
    except Exception as e:
        print(f"[NEWS:GH ERR] {e}")
        return []

    out: list[dict] = []
    for repo in (data.get("items") or [])[:limit]:
        if not isinstance(repo, dict):
            continue
        name = repo.get("full_name") or ""
        link = repo.get("html_url") or ""
        stars = int(repo.get("stargazers_count") or 0)
        lang = repo.get("language") or "未知"
        desc = " ".join((repo.get("description") or "无简介").split())[:200]
        if name and link:
            out.append(
                {
                    "source": "GitHub Trending AI",
                    "title": f"{name} ({stars}★ · {lang})",
                    "link": link,
                    "desc": desc,
                    "kind": "ai_repo",
                }
            )
    return out


async def fetch_rss_sources(
    client: httpx.AsyncClient,
    feed_urls: list[str],
    per_feed_limit: int = 12,
    kind: str = "rss",
) -> list[dict]:
    collected: list[dict] = []
    for url in feed_urls:
        url = (url or "").strip()
        if not url:
            continue
        source = urlparse(url).netloc or url
        try:
            r = await client.get(url)
            if r.status_code != 200:
                print(f"[NEWS RSS SKIP] {source} -> HTTP {r.status_code}")
                continue
            parsed = parse_feed_xml(r.text, source, limit=per_feed_limit)
            for item in parsed:
                item["kind"] = kind
            collected.extend(parsed)
        except Exception as e:
            print(f"[NEWS RSS ERR] {source} -> {e}")
    return collected


async def collect_daily_ai_news(extra_rss_feeds: list[str] | None = None) -> list[dict]:
    """每日 08:00 AI & 科技早报多源并发抓取"""
    feeds = extra_rss_feeds if extra_rss_feeds is not None else DEFAULT_AI_NEWS_FEEDS
    async with httpx.AsyncClient(timeout=16, follow_redirects=True, headers=DEFAULT_HTTP_HEADERS) as client:
        hn_task = fetch_hackernews_ai(client, limit=10)
        hf_task = fetch_huggingface_papers(client, limit=6)
        gh_task = fetch_github_hot_ai_repos(client, limit=6)
        rss_task = fetch_rss_sources(client, feeds, per_feed_limit=6, kind="ai_rss")
        hn, hf, gh, rss = await asyncio.gather(hn_task, hf_task, gh_task, rss_task)

    combined = _dedup_items(hn + hf + gh + rss)
    print(
        f"[NEWS COLLECT] HN={len(hn)} HF={len(hf)} GH={len(gh)} RSS={len(rss)} -> 去重后 {len(combined)} 条"
    )
    return combined[:26]


async def collect_patrol_items(
    deal_rss_feeds: list[str],
    ai_rss_feeds: list[str] | None = None,
    deal_keywords: list[str] | None = None,
) -> list[dict]:
    """每 4 小时综合巡逻：AI 新模型 / Agent / AI 创作 / 科技热议 + 羊毛优惠双轨抓取"""
    ai_feeds = ai_rss_feeds if ai_rss_feeds is not None else DEFAULT_AI_NEWS_FEEDS
    kw_list = [k.lower() for k in (deal_keywords or []) if k]

    async with httpx.AsyncClient(timeout=16, follow_redirects=True, headers=DEFAULT_HTTP_HEADERS) as client:
        hn_task = fetch_hackernews_ai(client, limit=8)
        gh_task = fetch_github_hot_ai_repos(client, limit=5)
        ai_rss_task = fetch_rss_sources(client, ai_feeds, per_feed_limit=6, kind="ai_rss")
        deal_rss_task = fetch_rss_sources(client, deal_rss_feeds, per_feed_limit=15, kind="deal_rss")
        hn, gh, ai_rss, deal_rss = await asyncio.gather(hn_task, gh_task, ai_rss_task, deal_rss_task)

    filtered_deals = [
        it
        for it in deal_rss
        if _is_ai_or_tech_hot(it.get("title", ""), it.get("desc", ""), extra_keywords=kw_list)
    ]
    combined = _dedup_items(hn + gh + ai_rss + filtered_deals)
    print(
        f"[EVA PATROL COLLECT] HN={len(hn)} GH={len(gh)} AI_RSS={len(ai_rss)} "
        f"COMMUNITY={len(filtered_deals)}/{len(deal_rss)} -> 合计 {len(combined)} 条"
    )
    return combined[:30]
