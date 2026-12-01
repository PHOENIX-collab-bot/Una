import asyncio
import datetime
import html
import os
import re
import time
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from urllib.parse import quote, urlparse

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


GITHUB_TRENDING_CACHE_TTL_SEC = 15 * 60
_GITHUB_TRENDING_CACHE: dict[tuple[str, str, str], tuple[float, dict]] = {}

_GITHUB_PERIOD_ALIASES: dict[str, str] = {
    "daily": "daily",
    "day": "daily",
    "today": "daily",
    "日": "daily",
    "日榜": "daily",
    "今日": "daily",
    "今天": "daily",
    "每天": "daily",
    "weekly": "weekly",
    "week": "weekly",
    "周": "weekly",
    "周榜": "weekly",
    "本周": "weekly",
    "这周": "weekly",
    "一周": "weekly",
    "7天": "weekly",
    "monthly": "monthly",
    "month": "monthly",
    "月": "monthly",
    "月榜": "monthly",
    "本月": "monthly",
    "这月": "monthly",
    "一月": "monthly",
    "30天": "monthly",
}

_GITHUB_LANGUAGE_ALIASES: dict[str, str] = {
    "py": "python",
    "python": "python",
    "python3": "python",
    "js": "javascript",
    "javascript": "javascript",
    "node": "javascript",
    "nodejs": "javascript",
    "ts": "typescript",
    "typescript": "typescript",
    "rs": "rust",
    "rust": "rust",
    "go": "go",
    "golang": "go",
    "c": "c",
    "cpp": "c++",
    "c++": "c++",
    "cxx": "c++",
    "cs": "c#",
    "csharp": "c#",
    "c#": "c#",
    "java": "java",
    "kt": "kotlin",
    "kotlin": "kotlin",
    "swift": "swift",
    "rb": "ruby",
    "ruby": "ruby",
    "php": "php",
    "sh": "shell",
    "bash": "shell",
    "shell": "shell",
    "vue": "vue",
    "svelte": "svelte",
    "html": "html",
    "css": "css",
    "dart": "dart",
    "zig": "zig",
    "elixir": "elixir",
    "scala": "scala",
    "lua": "lua",
    "r": "r",
    "jupyter": "jupyter-notebook",
    "notebook": "jupyter-notebook",
    "dockerfile": "dockerfile",
    "solidity": "solidity",
}

_GITHUB_ARG_FILLERS = {
    "github",
    "trending",
    "hot",
    "top",
    "repo",
    "repos",
    "开源",
    "热榜",
    "热门",
    "热门开源",
    "项目",
    "仓库",
    "榜",
    "榜单",
    "全语言",
    "全部",
    "all",
}

_GITHUB_PERIOD_LABELS = {
    "daily": "今日",
    "weekly": "本周",
    "monthly": "本月",
}


def clear_github_trending_cache() -> None:
    """清空 GitHub Trending 进程内 TTL 缓存（主要用于单元测试或强制刷新）"""
    _GITHUB_TRENDING_CACHE.clear()


def _github_api_headers(github_token: str = "") -> dict[str, str]:
    headers = {
        **DEFAULT_HTTP_HEADERS,
        "Accept": "application/vnd.github+json",
    }
    tok = (github_token or os.getenv("GITHUB_TOKEN", "")).strip()
    if tok:
        headers["Authorization"] = f"Bearer {tok}"
    return headers


def _parse_int_metric(raw: str) -> int:
    m = re.search(r"([\d,]+)", raw or "")
    if not m:
        return 0
    try:
        return int(m.group(1).replace(",", ""))
    except ValueError:
        return 0


def parse_github_trending_args(raw: str) -> dict[str, str]:
    """解析 /开源 /github 指令或自然语言参数 -> {since, language, topic}"""
    since = "daily"
    language = ""
    topic_tokens: list[str] = []

    cleaned = (raw or "").strip()
    cleaned = re.sub(r"^/(?:开源|热门开源|热榜|github|trending)\b\s*", "", cleaned, flags=re.I)
    for tok in re.split(r"[\s,，/]+", cleaned):
        t = tok.strip()
        if not t:
            continue
        low = t.lower()
        if low in _GITHUB_ARG_FILLERS:
            continue
        if low in _GITHUB_PERIOD_ALIASES:
            since = _GITHUB_PERIOD_ALIASES[low]
            continue
        if not language and low in _GITHUB_LANGUAGE_ALIASES:
            language = _GITHUB_LANGUAGE_ALIASES[low]
            continue
        topic_tokens.append(t)

    return {
        "since": since,
        "language": language,
        "topic": " ".join(topic_tokens).strip(),
    }


_VOID_HTML_TAGS = frozenset(
    {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
)


class _GitHubTrendingHTMLParser(HTMLParser):
    """零第三方依赖的 GitHub Trending 页面解析器（解析 <article class="Box-row">）"""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.repos: list[dict] = []
        self._in_article = False
        self._article_depth = 0
        self._current: dict | None = None

        self._in_h2 = False
        self._in_desc = False
        self._desc_depth = 0
        self._in_lang = False
        self._lang_depth = 0
        self._in_stars = False
        self._stars_depth = 0
        self._in_forks = False
        self._forks_depth = 0
        self._in_period = False
        self._period_depth = 0

        self._desc_parts: list[str] = []
        self._lang_parts: list[str] = []
        self._stars_parts: list[str] = []
        self._forks_parts: list[str] = []
        self._period_parts: list[str] = []
        self._all_text_parts: list[str] = []

    def _reset_article(self) -> None:
        self._current = {
            "full_name": "",
            "link": "",
            "desc": "",
            "language": "",
            "stars": 0,
            "forks": 0,
            "period_stars": 0,
        }
        self._in_h2 = False
        self._in_desc = False
        self._desc_depth = 0
        self._in_lang = False
        self._lang_depth = 0
        self._in_stars = False
        self._stars_depth = 0
        self._in_forks = False
        self._forks_depth = 0
        self._in_period = False
        self._period_depth = 0
        self._desc_parts = []
        self._lang_parts = []
        self._stars_parts = []
        self._forks_parts = []
        self._period_parts = []
        self._all_text_parts = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        cls = attr_map.get("class", "")

        if not self._in_article:
            if tag == "article" and "box-row" in cls.lower():
                self._in_article = True
                self._article_depth = 1
                self._reset_article()
            return

        if tag in _VOID_HTML_TAGS:
            return

        self._article_depth += 1

        if self._in_desc:
            self._desc_depth += 1
        if self._in_lang:
            self._lang_depth += 1
        if self._in_stars:
            self._stars_depth += 1
        if self._in_forks:
            self._forks_depth += 1
        if self._in_period:
            self._period_depth += 1

        if tag == "h2":
            self._in_h2 = True
        elif tag == "a":
            href = attr_map.get("href", "").strip()
            if self._in_h2 and self._current and not self._current["full_name"] and href.startswith("/"):
                path = href.split("?", 1)[0].strip("/")
                parts = [p for p in path.split("/") if p]
                if len(parts) == 2 and parts[0].lower() not in ("sponsors", "apps", "topics", "login"):
                    full_name = f"{parts[0]}/{parts[1]}"
                    self._current["full_name"] = full_name
                    self._current["link"] = f"https://github.com/{full_name}"
            elif href.endswith("/stargazers") and not self._in_stars:
                self._in_stars = True
                self._stars_depth = 1
            elif href.endswith("/forks") and not self._in_forks:
                self._in_forks = True
                self._forks_depth = 1
        elif tag == "p":
            if self._current and not self._current["desc"] and not self._in_desc and not self._desc_parts:
                self._in_desc = True
                self._desc_depth = 1
        elif tag == "span":
            if attr_map.get("itemprop", "").lower() == "programminglanguage" and not self._in_lang:
                self._in_lang = True
                self._lang_depth = 1
            elif "float-sm-right" in cls.lower() and not self._in_period:
                self._in_period = True
                self._period_depth = 1

    def handle_endtag(self, tag: str) -> None:
        if not self._in_article or tag in _VOID_HTML_TAGS:
            return

        if tag == "h2":
            self._in_h2 = False

        if self._in_desc:
            self._desc_depth -= 1
            if self._desc_depth <= 0:
                self._in_desc = False
                if self._current is not None:
                    self._current["desc"] = " ".join("".join(self._desc_parts).split())[:220]
        if self._in_lang:
            self._lang_depth -= 1
            if self._lang_depth <= 0:
                self._in_lang = False
                if self._current is not None:
                    self._current["language"] = " ".join("".join(self._lang_parts).split())[:40]
        if self._in_stars:
            self._stars_depth -= 1
            if self._stars_depth <= 0:
                self._in_stars = False
                if self._current is not None:
                    self._current["stars"] = _parse_int_metric("".join(self._stars_parts))
        if self._in_forks:
            self._forks_depth -= 1
            if self._forks_depth <= 0:
                self._in_forks = False
                if self._current is not None:
                    self._current["forks"] = _parse_int_metric("".join(self._forks_parts))
        if self._in_period:
            self._period_depth -= 1
            if self._period_depth <= 0:
                self._in_period = False
                if self._current is not None:
                    self._current["period_stars"] = _parse_int_metric("".join(self._period_parts))

        self._article_depth -= 1
        if self._article_depth <= 0:
            self._in_article = False
            if self._current and self._current["full_name"] and self._current["link"]:
                if not self._current["period_stars"]:
                    article_txt = " ".join(self._all_text_parts)
                    m_ps = re.search(
                        r"([\d,]+)\s+stars?\s+(?:today|this\s+week|this\s+month)",
                        article_txt,
                        flags=re.I,
                    )
                    if m_ps:
                        self._current["period_stars"] = _parse_int_metric(m_ps.group(1))
                self.repos.append(self._current)
            self._current = None

    def handle_data(self, data: str) -> None:
        if not self._in_article or not data:
            return
        self._all_text_parts.append(data)
        if self._in_desc:
            self._desc_parts.append(data)
        if self._in_lang:
            self._lang_parts.append(data)
        if self._in_stars:
            self._stars_parts.append(data)
        if self._in_forks:
            self._forks_parts.append(data)
        if self._in_period:
            self._period_parts.append(data)


def parse_github_trending_html(html_text: str, since: str = "daily", limit: int = 10) -> list[dict]:
    """将 github.com/trending HTML 解析为标准热榜条目列表"""
    if not (html_text or "").strip():
        return []
    parser = _GitHubTrendingHTMLParser()
    try:
        parser.feed(html_text)
        parser.close()
    except Exception as e:
        print(f"[GITHUB TRENDING PARSE ERR] {e}")
        return []

    period_label = _GITHUB_PERIOD_LABELS.get(since, "今日")
    out: list[dict] = []
    for r in parser.repos[: max(1, limit)]:
        full_name = r["full_name"]
        stars = int(r.get("stars") or 0)
        forks = int(r.get("forks") or 0)
        period_stars = int(r.get("period_stars") or 0)
        lang = r.get("language") or "未知"
        desc = r.get("desc") or "无简介"
        delta_txt = f" · {period_label}+{period_stars:,}★" if period_stars > 0 else ""
        out.append(
            {
                "source": f"GitHub Trending ({period_label})",
                "full_name": full_name,
                "title": f"{full_name} ({stars:,}★{delta_txt} · {lang})",
                "link": r["link"],
                "desc": desc,
                "language": lang,
                "stars": stars,
                "forks": forks,
                "period_stars": period_stars,
                "since": since,
                "kind": "github_trending",
            }
        )
    return out


async def fetch_github_trending_page(
    client: httpx.AsyncClient,
    *,
    language: str = "",
    since: str = "daily",
    limit: int = 10,
) -> list[dict]:
    """抓取 github.com/trending 真实日/周/月飙升榜"""
    norm_since = since if since in ("daily", "weekly", "monthly") else "daily"
    lang_slug = quote(language.strip().lower(), safe="") if language.strip() else ""
    url = f"https://github.com/trending/{lang_slug}" if lang_slug else "https://github.com/trending"
    try:
        r = await client.get(
            url,
            params={"since": norm_since},
            headers={
                **DEFAULT_HTTP_HEADERS,
                "Accept": "text/html,application/xhtml+xml",
                "Accept-Language": "en-US,en;q=0.9",
            },
        )
        if r.status_code != 200:
            print(f"[GITHUB TRENDING HTTP] {url}?since={norm_since} -> {r.status_code}")
            return []
        return parse_github_trending_html(r.text, since=norm_since, limit=limit)
    except Exception as e:
        print(f"[GITHUB TRENDING ERR] {e}")
        return []


async def fetch_github_search_hot(
    client: httpx.AsyncClient,
    *,
    language: str = "",
    since: str = "daily",
    topic: str = "",
    limit: int = 10,
    github_token: str = "",
) -> list[dict]:
    """使用 GitHub Search API 按周期/语言/主题检索热门仓库（作为主题通道与 Trending 兜底）"""
    norm_since = since if since in ("daily", "weekly", "monthly") else "daily"
    lookback_days = {"daily": 7, "weekly": 14, "monthly": 30}[norm_since]
    since_date = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=lookback_days)).strftime(
        "%Y-%m-%d"
    )
    q_parts: list[str] = []
    if topic.strip():
        q_parts.append(topic.strip())
        q_parts.append(f"pushed:>{since_date}")
    else:
        q_parts.append(f"created:>{since_date}")
    if language.strip():
        q_parts.append(f"language:{language.strip()}")
    q_parts.append("stars:>=20")
    query_str = " ".join(q_parts)

    try:
        r = await client.get(
            "https://api.github.com/search/repositories",
            params={
                "q": query_str,
                "sort": "stars",
                "order": "desc",
                "per_page": str(max(6, min(20, limit))),
            },
            headers=_github_api_headers(github_token),
        )
        if r.status_code != 200:
            print(f"[GITHUB SEARCH HTTP] {query_str} -> {r.status_code}")
            return []
        data = r.json() or {}
    except Exception as e:
        print(f"[GITHUB SEARCH ERR] {e}")
        return []

    period_label = _GITHUB_PERIOD_LABELS.get(norm_since, "今日")
    out: list[dict] = []
    for repo in (data.get("items") or [])[: max(1, limit)]:
        if not isinstance(repo, dict):
            continue
        name = repo.get("full_name") or ""
        link = repo.get("html_url") or ""
        stars = int(repo.get("stargazers_count") or 0)
        forks = int(repo.get("forks_count") or 0)
        lang = repo.get("language") or "未知"
        desc = " ".join((repo.get("description") or "无简介").split())[:220]
        if name and link:
            out.append(
                {
                    "source": f"GitHub 热门检索 ({period_label})",
                    "full_name": name,
                    "title": f"{name} ({stars:,}★ · {lang})",
                    "link": link,
                    "desc": desc,
                    "language": lang,
                    "stars": stars,
                    "forks": forks,
                    "period_stars": 0,
                    "since": norm_since,
                    "kind": "github_search",
                }
            )
    return out


async def collect_github_trending(
    *,
    language: str = "",
    since: str = "daily",
    topic: str = "",
    limit: int = 8,
    use_cache: bool = True,
    github_token: str = "",
    client: httpx.AsyncClient | None = None,
) -> dict:
    """统一入口：双源抓取 GitHub 热门项目（15 分钟 TTL 缓存 + 自动降级）"""
    norm_since = _GITHUB_PERIOD_ALIASES.get((since or "daily").strip().lower(), "daily")
    raw_lang = (language or "").strip().lower()
    norm_lang = _GITHUB_LANGUAGE_ALIASES.get(raw_lang, raw_lang)
    norm_topic = " ".join((topic or "").split()).strip()
    capped_limit = max(1, min(12, int(limit or 8)))

    cache_key = (norm_since, norm_lang, norm_topic.lower())
    now_ts = time.time()
    if use_cache and cache_key in _GITHUB_TRENDING_CACHE:
        cached_ts, cached_res = _GITHUB_TRENDING_CACHE[cache_key]
        if now_ts - cached_ts <= GITHUB_TRENDING_CACHE_TTL_SEC:
            return {
                **cached_res,
                "items": list(cached_res.get("items") or [])[:capped_limit],
                "cached": True,
            }

    async def _run(http_client: httpx.AsyncClient) -> tuple[list[dict], str]:
        if norm_topic:
            items = await fetch_github_search_hot(
                http_client,
                language=norm_lang,
                since=norm_since,
                topic=norm_topic,
                limit=max(10, capped_limit),
                github_token=github_token,
            )
            return items, "search"

        items = await fetch_github_trending_page(
            http_client,
            language=norm_lang,
            since=norm_since,
            limit=max(10, capped_limit),
        )
        if items:
            return items, "trending"

        fallback_items = await fetch_github_search_hot(
            http_client,
            language=norm_lang,
            since=norm_since,
            topic="",
            limit=max(10, capped_limit),
            github_token=github_token,
        )
        return fallback_items, "search_fallback"

    if client is not None:
        items, mode = await _run(client)
    else:
        async with httpx.AsyncClient(timeout=18, follow_redirects=True, headers=DEFAULT_HTTP_HEADERS) as own_client:
            items, mode = await _run(own_client)

    result = {
        "items": items[:capped_limit],
        "source_mode": mode,
        "since": norm_since,
        "language": norm_lang,
        "topic": norm_topic,
        "cached": False,
    }
    if items:
        if len(_GITHUB_TRENDING_CACHE) >= 64:
            oldest_key = min(_GITHUB_TRENDING_CACHE.items(), key=lambda kv: kv[1][0])[0]
            _GITHUB_TRENDING_CACHE.pop(oldest_key, None)
        _GITHUB_TRENDING_CACHE[cache_key] = (now_ts, {**result, "items": items})
    return result


def format_github_trending_for_prompt(
    result: dict,
    *,
    include_urls: bool = True,
    max_items: int = 10,
) -> str:
    """将 GitHub 热榜结构化数据格式化为大模型输入上下文（Telegram 含裸链接，QQ 仅保留 owner/repo 全名）"""
    items = (result.get("items") or [])[:max_items]
    period_label = _GITHUB_PERIOD_LABELS.get(result.get("since") or "daily", "今日")
    lang_label = result.get("language") or "全语言"
    topic_label = result.get("topic") or ""
    mode_label = {
        "trending": "GitHub Trending 实时飙升榜",
        "search": "GitHub 主题高星活跃检索",
        "search_fallback": "GitHub Search API 热门新锐榜（Trending 兜底）",
    }.get(result.get("source_mode") or "trending", "GitHub 热门项目")

    header = f"来源：{mode_label} | 周期：{period_label} | 语言：{lang_label}"
    if topic_label:
        header += f" | 主题：{topic_label}"
    if not items:
        return f"{header}\n（暂未抓取到符合条件的开源项目）"

    lines = [header]
    for idx, it in enumerate(items, 1):
        full_name = it.get("full_name") or it.get("title") or ""
        stars = int(it.get("stars") or 0)
        forks = int(it.get("forks") or 0)
        period_stars = int(it.get("period_stars") or 0)
        lang = it.get("language") or "未知"
        desc = it.get("desc") or "无简介"
        delta = f" / {period_label}+{period_stars:,}★" if period_stars > 0 else ""
        row = f"[{idx}] 仓库：{full_name} | 总计 {stars:,}★{delta} | Forks {forks:,} | 语言：{lang} | 简介：{desc}"
        if include_urls and it.get("link"):
            row += f" | URL: {it['link']}"
        lines.append(row)
    return "\n".join(lines)


async def fetch_github_hot_ai_repos(client: httpx.AsyncClient, limit: int = 6) -> list[dict]:
    """拉取真实 GitHub Trending 中的 AI 热门项目 + 近 7 天新锐 AI/Agent 开源项目并去重合并"""
    since_date = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=7)).strftime("%Y-%m-%d")
    params = {
        "q": f"(ai OR llm OR agent OR deepseek OR mcp) created:>{since_date}",
        "sort": "stars",
        "order": "desc",
        "per_page": str(max(6, limit)),
    }

    async def _search_ai() -> list[dict]:
        try:
            r = await client.get(
                "https://api.github.com/search/repositories",
                params=params,
                headers=_github_api_headers(),
            )
            if r.status_code != 200:
                return []
            data = r.json() or {}
        except Exception as e:
            print(f"[NEWS:GH ERR] {e}")
            return []

        items_out: list[dict] = []
        for repo in (data.get("items") or [])[:limit]:
            if not isinstance(repo, dict):
                continue
            name = repo.get("full_name") or ""
            link = repo.get("html_url") or ""
            stars = int(repo.get("stargazers_count") or 0)
            lang = repo.get("language") or "未知"
            desc = " ".join((repo.get("description") or "无简介").split())[:200]
            if name and link:
                items_out.append(
                    {
                        "source": "GitHub Trending AI",
                        "full_name": name,
                        "title": f"{name} ({stars:,}★ · {lang})",
                        "link": link,
                        "desc": desc,
                        "kind": "ai_repo",
                    }
                )
        return items_out

    trending_all, search_ai = await asyncio.gather(
        fetch_github_trending_page(client, since="daily", limit=18),
        _search_ai(),
    )
    trending_ai = [
        {**it, "source": "GitHub Trending AI", "kind": "ai_repo"}
        for it in trending_all
        if _is_ai_or_tech_hot(it.get("full_name", "") + " " + it.get("title", ""), it.get("desc", ""))
    ]
    merged = _dedup_items(trending_ai + search_ai)
    return merged[:limit]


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
