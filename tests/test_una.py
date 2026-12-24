import asyncio
import datetime
import io
import json
import os
import sys
import tempfile
import time
import types
import unittest
import zipfile
from pathlib import Path
from unittest.mock import AsyncMock, patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _install_stubs():
    """在无第三方依赖的纯净 CI 环境下注入最小 stub，确保单元测试零依赖运行"""
    if "httpx" not in sys.modules:
        m = types.ModuleType("httpx")

        class _DummyClient:
            def __init__(self, *a, **kw):
                pass

            async def __aenter__(self):
                return self

            async def __aexit__(self, *a):
                return False

            async def aclose(self):
                pass

        m.AsyncClient = _DummyClient
        sys.modules["httpx"] = m

    if "dotenv" not in sys.modules:
        m = types.ModuleType("dotenv")
        m.load_dotenv = lambda *a, **kw: False
        sys.modules["dotenv"] = m

    if "openai" not in sys.modules:
        m = types.ModuleType("openai")

        class _DummyOpenAI:
            def __init__(self, *a, **kw):
                self.chat = types.SimpleNamespace(completions=types.SimpleNamespace(create=AsyncMock()))

        m.AsyncOpenAI = _DummyOpenAI
        sys.modules["openai"] = m


_install_stubs()

import core  # noqa: E402
import interview_mode  # noqa: E402
import news_digest  # noqa: E402
import wild_modes  # noqa: E402
from memory_rag import MemoryRAGStore  # noqa: E402
from telegram_adapter import (  # noqa: E402
    TELEGRAM_BOT_COMMANDS,
    TelegramBotAdapter,
    _markdown_to_telegram_html,
    extract_forwarded_context,
    normalize_telegram_command,
    sanitize_for_telegram,
    split_telegram_chunks,
)


def _fake_llm_resp(content: str = "", tool_calls=None):
    msg = types.SimpleNamespace(content=content, tool_calls=tool_calls)
    return types.SimpleNamespace(choices=[types.SimpleNamespace(message=msg)])


class TestMemoryRAG(unittest.TestCase):
    def test_save_dedup_search_forget_and_migrate(self):
        with tempfile.TemporaryDirectory() as td:
            store = MemoryRAGStore(Path(td) / "memories.db", bot_name="Una", user_nickname="测试者")
            migrated = store.migrate_from_legacy_json(
                {
                    "core_memories": {
                        "u1": [{"content": "年底想去北海道看雪和滑雪", "importance": 5, "category": "约定与羁绊", "tags": ["北海道", "旅行"]}]
                    },
                    "notes": {"u1": ["不要吃香菜"]},
                }
            )
            self.assertEqual(migrated, 2)
            self.assertEqual(store.count_memories("u1"), 2)

            # 相似内容自动合并去重
            res = store.save_memory("u1", "年底想去北海道看雪和滑雪！", importance=4, category="约定与羁绊", tags=["滑雪"])
            self.assertEqual(res["status"], "updated")
            self.assertEqual(store.count_memories("u1"), 2)

            # 中文检索与关键词删除
            hits = store.search_memories("u1", "北海道旅行", limit=3, strict_gate=True)
            self.assertTrue(any("北海道" in h["content"] for h in hits))

            deleted = store.forget_by_query("u1", "香菜")
            self.assertIsNotNone(deleted)
            self.assertEqual(store.count_memories("u1"), 1)

            # P1-9a: 短碎片命中子串去重时，绝不能截断覆写更完整的老记忆，也不降级原有分类
            rich_text = "特意提醒：对花生和海鲜严重过敏，外出聚餐一定要提前告知服务员"
            r_rich = store.save_memory("u1", rich_text, importance=5, category="特意叮嘱", tags=["过敏"], pinned=True)
            r_short = store.save_memory("u1", "对花生和海鲜严重过敏", importance=3, category="其他", tags=["海鲜"])
            self.assertEqual(r_short["status"], "updated")
            self.assertEqual(r_short["id"], r_rich["id"])
            self.assertEqual(r_short["content"], rich_text)
            self.assertEqual(r_short["category"], "特意叮嘱")

            # P1-9b: 小库（仅 1 条记忆）下 FTS5 BM25 IDF 截断为 1e-6 时，strict_gate 仍能准确命中精确单关键词
            small_store = MemoryRAGStore(Path(td) / "small.db", bot_name="Una", user_nickname="测试者")
            small_store.save_memory("u2", "周末准备升级家里的 PostgreSQL 集群版本", importance=4, category="目标与计划", tags=["数据库"])
            small_hits = small_store.search_memories("u2", "PostgreSQL", limit=3, strict_gate=True)
            self.assertEqual(len(small_hits), 1)

            # P1-9c: 旧库缺失 memories_fts 行时，重启初始化自动回填恢复检索
            with small_store._connect() as conn:
                conn.execute("DELETE FROM memories_fts")
            reopened = MemoryRAGStore(Path(td) / "small.db", bot_name="Una", user_nickname="测试者")
            self.assertEqual(len(reopened.search_memories("u2", "PostgreSQL", limit=3, strict_gate=True)), 1)

            # P2-4: legacy 迁移遇 importance=None 或非法 ts 不崩溃
            mig_store = MemoryRAGStore(Path(td) / "legacy_bad.db", bot_name="Una", user_nickname="测试者")
            self.assertEqual(
                mig_store.migrate_from_legacy_json(
                    {"core_memories": {"u3": [{"content": "旧数据容错测试条目", "importance": None, "ts": "invalid"}]}}
                ),
                1,
            )


class TestNewsAndDeals(unittest.TestCase):
    def test_parse_rss_atom_and_on_demand_deals(self):
        rss_xml = """<?xml version="1.0"?>
        <rss><channel>
          <item><title>OpenAI 免费送 API 额度福利</title><link>https://example.com/a</link><description>限时免费白嫖</description></item>
          <item><title>今天天气不错</title><link>https://example.com/b</link><description>随便聊聊</description></item>
        </channel></rss>"""
        atom_xml = """<?xml version="1.0"?>
        <feed xmlns="http://www.w3.org/2005/Atom">
          <entry><title>DeepSeek 开源新推理模型</title><link href="https://example.com/c" rel="alternate"/><summary>新架构发布</summary></entry>
        </feed>"""

        self.assertEqual(len(news_digest.parse_feed_xml(rss_xml, "test")), 2)
        self.assertEqual(news_digest.parse_feed_xml(atom_xml, "atom")[0]["link"], "https://example.com/c")

        # P2-2a: Atom XHTML 标题/摘要、RSS <content:encoded> 及主 HTML alternate 链接防被 JSON 链接覆写
        xhtml_atom = """<?xml version="1.0"?>
        <feed xmlns="http://www.w3.org/2005/Atom">
          <entry>
            <title type="xhtml"><div xmlns="http://www.w3.org/1999/xhtml">XHTML <b>Rich</b> Title</div></title>
            <link href="https://example.com/post.html" rel="alternate" type="text/html"/>
            <link href="https://example.com/post.json" rel="alternate" type="application/json"/>
            <summary type="xhtml"><div xmlns="http://www.w3.org/1999/xhtml">Nested summary body</div></summary>
          </entry>
        </feed>"""
        parsed_x = news_digest.parse_feed_xml(xhtml_atom, "xhtml")
        self.assertEqual(len(parsed_x), 1)
        self.assertEqual(parsed_x[0]["title"], "XHTML Rich Title")
        self.assertEqual(parsed_x[0]["link"], "https://example.com/post.html")
        self.assertIn("Nested summary body", parsed_x[0]["desc"])

        rss_enc = """<?xml version="1.0"?>
        <rss xmlns:content="http://purl.org/rss/1.0/modules/content/"><channel>
          <item><title>Encoded Item</title><link>https://example.com/e</link><content:encoded><![CDATA[<p>Body from encoded</p>]]></content:encoded></item>
        </channel></rss>"""
        self.assertIn("Body from encoded", news_digest.parse_feed_xml(rss_enc, "enc")[0]["desc"])

        async def _run():
            fake_items = news_digest.parse_feed_xml(rss_xml, "forum")
            with patch.object(news_digest, "fetch_rss_sources", AsyncMock(return_value=fake_items)):
                deals = await news_digest.collect_deals(["https://forum.example/rss"], ["免费", "羊毛"])
            self.assertEqual(len(deals), 1)
            self.assertIn("免费送 API", deals[0]["title"])

            # P2-2b: 单个早报源异常不得拖垮 asyncio.gather
            with (
                patch.object(news_digest, "fetch_hackernews_ai", AsyncMock(side_effect=RuntimeError("bad hn item"))),
                patch.object(news_digest, "fetch_huggingface_papers", AsyncMock(return_value=[{"source": "HF", "title": "Paper A", "link": "https://hf.co/a", "desc": "ok"}])),
                patch.object(news_digest, "fetch_rss_sources", AsyncMock(return_value=[])),
            ):
                news_out = await news_digest.collect_daily_ai_news()
            self.assertEqual(len(news_out), 1)
            self.assertEqual(news_out[0]["title"], "Paper A")

        asyncio.run(_run())


class TestCoreAndSoulAgent(unittest.TestCase):
    def test_sanitizers_ssrf_media_and_guard(self):
        qq_out = core.sanitize_for_qq(
            "### **标题** `code` https://example.com/a HTTPS://openai.com/news/1 [点我](HTTP://a.com) "
            "//cdn.example.com/x www.v2ex.com github.com/PHOENIX-collab-bot/Una t.me/demo linux.do | Python 3.11 bot.py Node.js"
        )
        for blocked in ("https://", "HTTPS://", "HTTP://", "example.com", "openai.com", "v2ex.com", "github.com", "t.me", "linux.do"):
            self.assertNotIn(blocked, qq_out)
        self.assertNotIn("**", qq_out)
        self.assertNotIn("###", qq_out)
        for kept in ("Python 3.11", "bot.py", "Node.js"):
            self.assertIn(kept, qq_out)
        self.assertNotIn(".", core._safe_source_label("www.v2ex.com", allow_urls=False))

        # P1-4: 嵌套/截断/孤立 DSML 闭合标签彻底清除，确保空回复兜底重试不被击穿
        nested_dsml = (
            '<｜DSML｜function_calls><｜DSML｜invoke name="web_search">'
            '<｜DSML｜parameter name="query">test</｜DSML｜parameter>'
            "</｜DSML｜invoke></｜DSML｜function_calls>"
        )
        self.assertEqual(core.strip_dsml(nested_dsml), "")
        self.assertEqual(core.strip_dsml(f"前面{nested_dsml}后面"), "前面后面")
        self.assertEqual(
            core.strip_dsml('好的<｜DSML｜function_calls><｜DSML｜invoke name="s"><｜DSML｜parameter>leaked'),
            "好的",
        )
        self.assertEqual(core.strip_dsml("纯残余</｜DSML｜invoke></｜DSML｜function_calls>"), "纯残余")

        self.assertTrue(core.is_safe_public_url("https://github.com/PHOENIX-collab-bot/Una"))
        self.assertFalse(core.is_safe_public_url("http://127.0.0.1:8787/admin"))
        self.assertFalse(core.is_safe_public_url("http://192.168.1.1/"))
        # P0-1: 阿里云元数据 / CGNAT / 组播 / 非规范 IP / 尾点 localhost / 内网域名全部拦截
        for bad_url in (
            "http://100.100.100.200/latest/meta-data/",
            "http://[::ffff:100.100.100.200]/",
            "http://[::ffff:127.0.0.1]/",
            "http://224.0.0.1/",
            "http://2130706433/",
            "http://0x7f000001/",
            "http://127.1/",
            "http://0177.0.0.1/",
            "http://localhost./",
            "http://metadata.google.internal/",
            "http://host.docker.internal/",
        ):
            self.assertFalse(core.is_safe_public_url(bad_url), f"Should block SSRF URL: {bad_url}")

        async def _test_ssrf_async():
            loop = asyncio.get_running_loop()
            fake_private_dns = AsyncMock(return_value=[(2, 1, 6, "", ("100.100.100.200", 80))])
            with patch.object(loop, "getaddrinfo", fake_private_dns):
                self.assertFalse(await core.validate_public_url_async("http://evil-rebind.example/"))

            fake_public_dns = AsyncMock(return_value=[(2, 1, 6, "", ("93.184.216.34", 443))])
            with patch.object(loop, "getaddrinfo", fake_public_dns):
                self.assertTrue(await core.validate_public_url_async("https://public.example/doc"))

                # 模拟 302 跳转至云元数据 -> 必须被逐跳拦截
                class _FakeStreamResp:
                    def __init__(self, status_code, headers=None, body=b""):
                        self.status_code = status_code
                        self.headers = headers or {}
                        self._body = body

                    async def __aenter__(self):
                        return self

                    async def __aexit__(self, *a):
                        return False

                    def raise_for_status(self):
                        if self.status_code >= 400:
                            raise RuntimeError(f"HTTP {self.status_code}")

                    async def aiter_bytes(self):
                        if self._body:
                            yield self._body

                class _FakeClient:
                    def __init__(self, responses):
                        self._responses = list(responses)
                        self.seen = []

                    def stream(self, method, url, **kw):
                        self.seen.append((url, kw.get("follow_redirects")))
                        return self._responses.pop(0)

                c_block = _FakeClient([_FakeStreamResp(302, {"location": "http://169.254.169.254/latest/meta-data/"})])
                self.assertIsNone(await core.safe_stream_download_bytes(c_block, "https://public.example/hop", 1024))
                self.assertEqual(len(c_block.seen), 1)
                self.assertFalse(c_block.seen[0][1])

                c_ok = _FakeClient(
                    [
                        _FakeStreamResp(302, {"location": "/final"}),
                        _FakeStreamResp(200, {"content-length": "5"}, b"hello"),
                    ]
                )
                self.assertEqual(await core.safe_stream_download_bytes(c_ok, "https://public.example/start", 1024), b"hello")

        asyncio.run(_test_ssrf_async())

        self.assertEqual(core.detect_image_mime(b"\x89PNG\r\n\x1a\n1234"), "image/png")
        self.assertEqual(core.detect_asr_audio_format(b"OggS1234"), ("voice.ogg", "audio/ogg"))
        self.assertTrue(core.is_silk_audio(b"\x02#!SILK_V3abc"))

        guard = core.ApiSafetyGuard(max_per_min=2, max_per_day=10, breaker_threshold=2, cooldown_sec=60)
        self.assertTrue(guard.check_allowed()[0])
        self.assertTrue(guard.check_allowed()[0])
        self.assertFalse(guard.check_allowed()[0])
        guard.record_error(RuntimeError("boom1"))
        guard.record_error(RuntimeError("boom2"))
        self.assertFalse(guard.check_allowed()[0])

        # P2-4a: ASR 连续报错熔断绝不连坐全局 LLM 通道，且 get_daily_used 自动修剪过期记录
        guard2 = core.ApiSafetyGuard(max_per_min=10, max_per_day=10, breaker_threshold=2, cooldown_sec=60)
        guard2.record_error(RuntimeError("asr1"), kind="ASR")
        guard2.record_error(RuntimeError("asr2"), kind="ASR")
        self.assertFalse(guard2.check_allowed("ASR")[0])
        self.assertTrue(guard2.check_allowed("LLM")[0])
        guard2.day_calls.appendleft(time.monotonic() - 90000.0)
        self.assertEqual(guard2.get_daily_used(), 1)

        # P2-4b: load_json 遇非 dict 或损坏 JSON 自动备份 .corrupt.* 并返回默认 dict
        with tempfile.TemporaryDirectory() as td_j:
            p_arr = Path(td_j) / "state.json"
            p_arr.write_text("[]", encoding="utf-8")
            loaded = core.load_json(p_arr, {"history": {}})
            self.assertEqual(loaded, {"history": {}})
            self.assertTrue(any(f.name.startswith("state.json.corrupt.") for f in Path(td_j).iterdir()))

        # P2-1: 全局密钥脱敏（覆盖注册密钥、Telegram Bot URL 与 Bearer Header）
        core.register_secret("sk-super-secret-123456")
        red = core.redact_secrets(
            "POST https://api.telegram.org/bot998877:ABCdefGHI_12345/sendMessage Authorization: Bearer sk-super-secret-123456"
        )
        self.assertNotIn("sk-super-secret-123456", red)
        self.assertNotIn("ABCdefGHI_12345", red)
        self.assertIn("<REDACTED>", red)

    def test_twin_isolation_commands_tools_and_news_schedule(self):
        async def _run():
            with tempfile.TemporaryDirectory() as td:
                td_path = Path(td)
                una_rag = MemoryRAGStore(td_path / "memories.db", bot_name="Una", user_nickname="测试者")
                eva_rag = MemoryRAGStore(td_path / "eva_memories.db", bot_name="Eva", user_nickname="测试者")
                una_rag.save_memory("qq:1", "和 Una 约定冬天去看海", importance=5, category="约定与羁绊", tags=["看海"])

                llm_mock = AsyncMock(
                    side_effect=[
                        # 1. /news
                        _fake_llm_resp("今日早报：三条精选 https://example.com/news"),
                        # 2. /deals
                        _fake_llm_resp("按需羊毛：一条有效优惠 https://example.com/deal"),
                        # 3. 自然语言触发 save_memory 工具 + 最终回复
                        _fake_llm_resp(
                            "",
                            tool_calls=[
                                types.SimpleNamespace(
                                    id="tc1",
                                    function=types.SimpleNamespace(
                                        name="save_memory",
                                        arguments=json.dumps(
                                            {
                                                "content": "喜欢喝冰美式",
                                                "importance": 4,
                                                "category": "偏好与习惯",
                                                "feeling": "嘴上嫌苦心里记住了",
                                                "tags": ["咖啡", "冰美式"],
                                            },
                                            ensure_ascii=False,
                                        ),
                                    ),
                                )
                            ],
                        ),
                        _fake_llm_resp("行吧，勉强记在账本里了。"),
                        # 4. 定时早报
                        _fake_llm_resp("早上八点早报准时送达 https://example.com/8am"),
                    ]
                )
                guard = core.ApiSafetyGuard()
                eva = core.SoulAgent(
                    soul_kind="eva",
                    name="Eva",
                    sister_name="Una",
                    user_nickname="测试者",
                    extra_persona="",
                    rag=eva_rag,
                    sister_rag=una_rag,
                    state_file=td_path / "eva_state.json",
                    llm_model="deepseek-flash",
                    safe_chat_completion=llm_mock,
                    api_guard=guard,
                    tavily_key="",
                    ai_news_feeds=[],
                    deal_rss_feeds=[],
                    deal_keywords=["免费"],
                    news_time_str="08:00",
                )

                # 姐妹只读偷看日记（提及“妹妹”必触发，且绝不跨库写入 Eva 库）
                sys_prompt = eva.build_system_prompt("tg:99", query_text="我刚找妹妹聊完天", force_peek_prob=1.0)
                self.assertIn("看海", sys_prompt)
                self.assertEqual(eva_rag.count_memories("tg:99"), 0)

                # P0-2: 跨用户隔离验证 — 开放 QQ（无白名单/无绑定主人）的陌生人绝对不能窥探 Telegram 主人的 Eva 记忆库
                eva_rag.save_memory("tg:99", "TG主人的高度机密项目代号：ProjectOrion", importance=5, category="重要经历", tags=["机密"])
                open_una = core.SoulAgent(
                    soul_kind="una",
                    name="Una",
                    sister_name="Eva",
                    user_nickname="测试者",
                    extra_persona="",
                    rag=una_rag,
                    sister_rag=eva_rag,
                    state_file=td_path / "open_una_state.json",
                    llm_model="deepseek-flash",
                    safe_chat_completion=llm_mock,
                    api_guard=guard,
                    tavily_key="",
                    ai_news_feeds=[],
                    deal_rss_feeds=[],
                    deal_keywords=[],
                    news_time_str="",
                    owner_user_id="",
                    sister_owner_user_id="tg:99",
                    allowed_user_ids=set(),
                )
                stranger_prompt = open_una.build_system_prompt("qq:stranger", query_text="偷看姐姐 Eva 的日记", force_peek_prob=1.0)
                self.assertNotIn("ProjectOrion", stranger_prompt)
                self.assertEqual(open_una.resolve_sister_uid("qq:stranger"), "")

                # 多 QQ 用户写入 una_rag 且未显式绑定 QQ_OWNER_OPENID 时，Eva 拒绝模糊 latest_user_id() 防投毒
                una_rag.save_memory("qq:stranger", "陌生人的投毒记忆：PoisonToken999", importance=5, category="重要经历", tags=["投毒"])
                self.assertEqual(eva.resolve_sister_uid("tg:99"), "")
                poison_prompt = eva.build_system_prompt("tg:99", query_text="妹妹的日记里写了什么", force_peek_prob=1.0)
                self.assertNotIn("PoisonToken999", poison_prompt)

                # 显式绑定主人配对后，主人可安全读取配对库，非主人仍被拒绝
                paired_eva = core.SoulAgent(
                    soul_kind="eva",
                    name="Eva",
                    sister_name="Una",
                    user_nickname="测试者",
                    extra_persona="",
                    rag=eva_rag,
                    sister_rag=una_rag,
                    state_file=td_path / "paired_eva_state.json",
                    llm_model="deepseek-flash",
                    safe_chat_completion=llm_mock,
                    api_guard=guard,
                    tavily_key="",
                    ai_news_feeds=[],
                    deal_rss_feeds=[],
                    deal_keywords=[],
                    news_time_str="",
                    owner_user_id="tg:99",
                    sister_owner_user_id="qq:1",
                )
                self.assertEqual(paired_eva.resolve_sister_uid("tg:99"), "qq:1")
                self.assertEqual(paired_eva.resolve_sister_uid("tg:other"), "")
                paired_prompt = paired_eva.build_system_prompt("tg:99", query_text="妹妹日记", force_peek_prob=1.0)
                self.assertIn("看海", paired_prompt)
                self.assertNotIn("PoisonToken999", paired_prompt)

                # 清理测试用临时数据，不影响下方原有断言
                eva_rag.forget_by_query("tg:99", "ProjectOrion")
                una_rag.forget_by_query("qq:stranger", "PoisonToken999")

                # 核心命令检查
                help_txt = await eva.handle_message("tg:99", "/help")
                self.assertIn("/deals", help_txt)
                self.assertIn("/interview", help_txt)
                self.assertIn("仅手动 /deals", await eva.handle_message("tg:99", "/status"))
                self.assertIn("还是空的", await eva.handle_message("tg:99", "/memory"))

                with patch.object(
                    core, "collect_daily_ai_news", AsyncMock(return_value=[{"source": "HN", "title": "New LLM", "desc": "200分", "link": "https://example.com/news"}])
                ):
                    news_reply = await eva.handle_message("tg:99", "/news")
                self.assertIn("今日早报", news_reply)

                with patch.object(
                    core, "collect_deals", AsyncMock(return_value=[{"source": "V2EX", "title": "免费API", "desc": "送额度", "link": "https://example.com/deal"}])
                ):
                    deals_reply = await eva.handle_message("tg:99", "/deals")
                self.assertIn("按需羊毛", deals_reply)

                # 自然语言调用 save_memory
                chat_reply = await eva.handle_message("tg:99", "记住我喜欢喝冰美式")
                self.assertIn("记在账本", chat_reply)
                self.assertEqual(eva_rag.count_memories("tg:99"), 1)
                self.assertEqual(una_rag.count_memories("qq:1"), 1)

                # /clear 只清短期对话，不动长期记忆
                await eva.handle_message("tg:99", "/clear")
                self.assertEqual(len(eva.state["history"].get("tg:99", [])), 0)
                self.assertEqual(eva_rag.count_memories("tg:99"), 1)

                # 每日 08:00 唯一调度任务：同一天只发一次
                pushed: list[str] = []

                async def _push(txt: str) -> bool:
                    pushed.append(txt)
                    return True

                fake_805 = datetime.datetime(2026, 12, 13, 8, 5, tzinfo=datetime.timezone(datetime.timedelta(hours=8)))
                with (
                    patch.object(core, "now_cst", return_value=fake_805),
                    patch.object(
                        core, "collect_daily_ai_news", AsyncMock(return_value=[{"source": "HN", "title": "Morning", "desc": "300分", "link": "https://example.com/8am"}])
                    ),
                ):
                    self.assertTrue(await eva.run_daily_news_tick("tg:99", _push))
                    self.assertFalse(await eva.run_daily_news_tick("tg:99", _push))
                self.assertEqual(len(pushed), 1)

        asyncio.run(_run())


class TestTelegramAdapter(unittest.TestCase):
    def test_sanitize_commands_whitelist_and_menu_registration(self):
        self.assertEqual(normalize_telegram_command("/deals@EvaBot", "EvaBot"), "/deals")
        cleaned = sanitize_for_telegram("### **重点** `foo` https://example.com/a_b_c [链接](https://a.com/x_y)")
        self.assertNotIn("**", cleaned)
        self.assertNotIn("###", cleaned)
        self.assertIn("https://example.com/a_b_c", cleaned)
        self.assertIn("https://a.com/x_y", cleaned)
        self.assertGreaterEqual(len(split_telegram_chunks("a\n\n" * 2000, limit=1000)), 2)
        self.assertIn("频道A", extract_forwarded_context({"forward_origin": {"type": "channel", "chat": {"title": "频道A"}}}))

        async def _run():
            calls: list[tuple[str, dict]] = []
            dummy_agent = types.SimpleNamespace(name="Eva", handle_message=AsyncMock(return_value="ok"))
            adapter = TelegramBotAdapter(
                bot_token="123456:FAKE_TOKEN_FOR_TEST_ONLY",
                allowed_user_ids={42},
                push_chat_id=42,
                agent=dummy_agent,
                stream_download_bytes=AsyncMock(return_value=None),
                detect_image_mime=lambda b: None,
                detect_asr_audio_format=lambda b: None,
                transcribe_audio_deepseek=AsyncMock(return_value=""),
                strip_dsml=core.strip_dsml,
            )

            async def _fake_post(method: str, payload: dict):
                calls.append((method, payload))
                return {"ok": True, "result": True}

            adapter.api_post = _fake_post  # type: ignore

            # 自动注册 9 个菜单命令（含 /deals /cat /debate /interview）
            self.assertTrue(await adapter.register_bot_commands())
            self.assertEqual(calls[0][0], "setMyCommands")
            reg_cmds = [c["command"] for c in calls[0][1]["commands"]]
            self.assertEqual(reg_cmds, [c["command"] for c in TELEGRAM_BOT_COMMANDS])
            self.assertEqual(len(reg_cmds), 9)
            for req_cmd in ("deals", "cat", "debate", "interview"):
                self.assertIn(req_cmd, reg_cmds)

            # 被拉入群聊自动退群
            await adapter.handle_update(
                {"my_chat_member": {"chat": {"id": -1001, "type": "supergroup"}, "new_chat_member": {"status": "member"}}}
            )
            self.assertTrue(any(m == "leaveChat" and p["chat_id"] == -1001 for m, p in calls))

            # 非白名单私聊拦截
            await adapter.handle_update({"message": {"chat": {"id": 999, "type": "private"}, "from": {"id": 999}, "text": "hi"}})
            dummy_agent.handle_message.assert_not_awaited()

            # 白名单私聊放行
            await adapter.handle_update({"message": {"chat": {"id": 42, "type": "private"}, "from": {"id": 42}, "text": "/deals"}})
            dummy_agent.handle_message.assert_awaited_once()

            # P2-1: /id 遇 Telegram 网络异常时安全脱敏捕获，不外泄含 Bot Token 的未捕获 traceback
            orig_send = adapter.send_text
            adapter.send_text = AsyncMock(side_effect=RuntimeError("https://api.telegram.org/bot123456:FAKE_TOKEN_FOR_TEST_ONLY/sendMessage 429"))  # type: ignore
            await adapter.handle_update({"message": {"chat": {"id": 42, "type": "private"}, "from": {"id": 42}, "text": "/id"}})
            adapter.send_text = orig_send  # type: ignore

            # 支持下载白名单私聊发送的 .txt/.docx/.pdf 文档并透传给 agent
            adapter._download_tg_file = AsyncMock(return_value=(b"# My Resume\nBuilt high-throughput RAG", "resume.md"))  # type: ignore
            await adapter.handle_update(
                {
                    "message": {
                        "chat": {"id": 42, "type": "private"},
                        "from": {"id": 42},
                        "caption": "/interview resume",
                        "document": {"file_id": "doc1", "file_name": "resume.md", "mime_type": "text/markdown"},
                    }
                }
            )
            last_kwargs = dummy_agent.handle_message.await_args.kwargs
            self.assertEqual(len(last_kwargs["documents"]), 1)
            self.assertEqual(last_kwargs["documents"][0][0], "resume.md")

        asyncio.run(_run())

    def test_html_rendering_400_fallback_long_md_attachment_and_debounce(self):
        # AC 9a: 代码块、行内代码与尖括号 HTML 安全转义
        rendered = _markdown_to_telegram_html(
            "**重点结论**：用 `SELECT *` 时注意\n```python\nif a < 1 and b > 2:\n    pass\n```",
            core.strip_dsml,
        )
        self.assertIn("<b>重点结论</b>", rendered)
        self.assertIn("<code>SELECT *</code>", rendered)
        self.assertIn("<pre><code>if a &lt; 1 and b &gt; 2:\n    pass</code></pre>", rendered)

        # P2-3a: c# 围栏语言、字面量 \x00PRE0\x00 与跨代码块 **加粗** 不破坏 HTML
        edge_html = _markdown_to_telegram_html(
            "**开始\n```c#\nvar x = 1;\n```\n结束** `\x00PRE0\x00`",
            core.strip_dsml,
        )
        self.assertIn("<pre><code>var x = 1;</code></pre>", edge_html)
        self.assertNotIn("<b><pre>", edge_html)
        self.assertNotIn("<code><pre>", edge_html)

        # P2-3b: 代码围栏感知拆片自动闭合与重开
        fenced_long = "```python\n" + ("def f(x):\n    return x + 1\n\n" * 60) + "```"
        f_chunks = split_telegram_chunks(fenced_long, limit=600, preserve_fences=True)
        self.assertGreaterEqual(len(f_chunks), 2)
        for fc in f_chunks:
            self.assertEqual(fc.count("```") % 2, 0)

        async def _run():
            posts: list[tuple[str, dict]] = []
            multiparts: list[tuple[str, dict, dict]] = []
            in_iv = True

            dummy_agent = types.SimpleNamespace(
                name="Eva",
                is_in_interview=lambda uid: in_iv,
                handle_message=AsyncMock(return_value="收到合并作答：`ok`"),
            )
            fake_decode = lambda raw, ext: b"RIFF1234WAVEfmt " if ext == ".mp3" else None
            adapter = TelegramBotAdapter(
                bot_token="123456:FAKE_TOKEN_FOR_TEST_ONLY",
                allowed_user_ids={42},
                push_chat_id=42,
                agent=dummy_agent,
                stream_download_bytes=AsyncMock(return_value=None),
                detect_image_mime=lambda b: None,
                detect_asr_audio_format=core.detect_asr_audio_format,
                transcribe_audio_deepseek=AsyncMock(return_value="转写出的 MP3 语音内容"),
                strip_dsml=core.strip_dsml,
                decode_audio_to_wav_sync=fake_decode,
                debounce_seconds=0.06,
            )

            fail_html_once = {"flag": False}

            async def _fake_post(method: str, payload: dict):
                if method == "sendMessage" and payload.get("parse_mode") == "HTML" and fail_html_once["flag"]:
                    fail_html_once["flag"] = False
                    raise RuntimeError("400 Bad Request: can't parse entities")
                posts.append((method, payload))
                return {"ok": True, "result": True}

            async def _fake_multipart(method: str, data: dict, files: dict):
                multiparts.append((method, data, files))
                return {"ok": True, "result": True}

            adapter.api_post = _fake_post  # type: ignore
            adapter.api_post_multipart = _fake_multipart  # type: ignore

            # P2-3c: <2600 字但大量 <>& 转义膨胀超 4090 的 HTML 代码块必须自动细分，全部以 HTML 模式发完不降级
            heavy_angles = "```cpp\n" + ("a<b<c<d<e>>>> && x<y;\n" * 100) + "```"
            self.assertLess(len(heavy_angles), 2600)
            self.assertGreater(len(_markdown_to_telegram_html(heavy_angles, core.strip_dsml)), 4090)
            posts.clear()
            self.assertTrue(await adapter.send_text(42, heavy_angles, use_html=True))
            angle_msgs = [p for m, p in posts if m == "sendMessage"]
            self.assertGreaterEqual(len(angle_msgs), 2)
            self.assertTrue(all(p.get("parse_mode") == "HTML" and len(p["text"]) <= 4096 for p in angle_msgs))
            posts.clear()

            # P2-3d: Telegram audio (.mp3) 经 decode_audio_to_wav_sync 转码后成功送入 ASR
            adapter._download_tg_file = AsyncMock(return_value=(b"ID3mp3data", "voice.mp3"))  # type: ignore
            _, _, v_texts, f_v, _, _ = await adapter._extract_media({"audio": {"file_id": "a1", "file_name": "note.mp3"}})
            self.assertEqual(f_v, 0)
            self.assertEqual(v_texts, ["转写出的 MP3 语音内容"])

            # AC 9b: HTML 400 解析异常自动降级纯文本重发，绝不丢消息
            fail_html_once["flag"] = True
            self.assertTrue(await adapter.send_text(42, "**加粗** `code`", use_html=True))
            sent_msgs = [p for m, p in posts if m == "sendMessage"]
            self.assertEqual(len(sent_msgs), 1)
            self.assertNotIn("parse_mode", sent_msgs[0])
            self.assertIn("加粗 code", sent_msgs[0]["text"])

            # AC 9c: 面试活跃期连续 2 条纯文本在防抖窗口内合并为 1 次 handle_message 调用
            posts.clear()
            await adapter.handle_update({"message": {"chat": {"id": 42, "type": "private"}, "from": {"id": 42}, "text": "第一段思路：本地缓存"}})
            await asyncio.sleep(0.015)
            await adapter.handle_update({"message": {"chat": {"id": 42, "type": "private"}, "from": {"id": 42}, "text": "第二段补充：singleflight 防击穿"}})
            dummy_agent.handle_message.assert_not_awaited()
            await asyncio.sleep(0.09)
            dummy_agent.handle_message.assert_awaited_once()
            merged_arg = dummy_agent.handle_message.await_args.args[1]
            self.assertEqual(merged_arg, "第一段思路：本地缓存\n第二段补充：singleflight 防击穿")
            html_sent = [p for m, p in posts if m == "sendMessage"]
            self.assertEqual(html_sent[-1].get("parse_mode"), "HTML")
            self.assertIn("<code>ok</code>", html_sent[-1]["text"])

            # AC 9d: 防抖窗口内紧跟 /stop -> 立即穿透执行且通过 flushed_draft 保留刚打的回答，超长报告自动发 .md 附件
            dummy_agent.handle_message.reset_mock()
            long_report = "【Una Hiring Bar 终审报告】\n**总评：Hire (82/100)**\n\n" + ("逐题拆解与示范改写细节段落。\n\n" * 260)

            async def _on_stop(*args, **kwargs):
                nonlocal in_iv
                in_iv = False
                return long_report

            dummy_agent.handle_message.side_effect = _on_stop
            await adapter.handle_update({"message": {"chat": {"id": 42, "type": "private"}, "from": {"id": 42}, "text": "补充最后一点幂等方案"}})
            await adapter.handle_update({"message": {"chat": {"id": 42, "type": "private"}, "from": {"id": 42}, "text": "/stop"}})
            dummy_agent.handle_message.assert_awaited_once()
            self.assertEqual(dummy_agent.handle_message.await_args.args[1], "/stop")
            self.assertEqual(dummy_agent.handle_message.await_args.kwargs.get("flushed_draft"), "补充最后一点幂等方案")
            self.assertEqual(len(multiparts), 1)
            self.assertEqual(multiparts[0][0], "sendDocument")
            doc_tuple = multiparts[0][2]["document"]
            self.assertTrue(doc_tuple[0].startswith("interview_report_") and doc_tuple[0].endswith(".md"))

            # P1-1: 防抖窗口内发送其他斜杠命令（如 /debate /status /interview clear）绝不能被草稿吞噬；
            # 带内嵌 text_link 的斜杠命令也必须保持 "/" 开头
            in_iv = True
            dummy_agent.handle_message.reset_mock()
            dummy_agent.handle_message.side_effect = None
            dummy_agent.handle_message.return_value = "cmd_ok"
            await adapter.handle_update({"message": {"chat": {"id": 42, "type": "private"}, "from": {"id": 42}, "text": "写一半的回答草稿"}})
            await adapter.handle_update({"message": {"chat": {"id": 42, "type": "private"}, "from": {"id": 42}, "text": "/debate"}})
            self.assertEqual(dummy_agent.handle_message.await_args.args[1], "/debate")

            dummy_agent.handle_message.reset_mock()
            await adapter.handle_update({"message": {"chat": {"id": 42, "type": "private"}, "from": {"id": 42}, "text": "另一段草稿"}})
            await adapter.handle_update({"message": {"chat": {"id": 42, "type": "private"}, "from": {"id": 42}, "text": "/interview  clear"}})
            self.assertEqual(dummy_agent.handle_message.await_args.args[1], "/interview  clear")

            dummy_agent.handle_message.reset_mock()
            await adapter.handle_update(
                {
                    "message": {
                        "chat": {"id": 42, "type": "private"},
                        "from": {"id": 42},
                        "text": "/interview jd 高级后端岗位",
                        "entities": [{"type": "text_link", "offset": 14, "length": 6, "url": "https://example.com/jd"}],
                    }
                }
            )
            linked_cmd = dummy_agent.handle_message.await_args.args[1]
            self.assertTrue(linked_cmd.startswith("/interview jd"))
            self.assertIn("https://example.com/jd", linked_cmd)

            # P1-2a: 慢语音 + 立即 /stop 必须严格按到达先后入锁保序（先处理语音，再执行 /stop）
            order: list[str] = []

            async def _slow_media(m: dict):
                if m.get("voice"):
                    await asyncio.sleep(0.05)
                    return [], 0, ["这是慢速语音作答"], 0, [], 0
                return [], 0, [], 0, [], 0

            async def _track_handle(uid, txt, **kw):
                order.append("voice" if kw.get("voice_transcripts") else txt)
                return "ok"

            adapter._extract_media = _slow_media  # type: ignore
            dummy_agent.handle_message = AsyncMock(side_effect=_track_handle)
            t_voice = asyncio.create_task(
                adapter.handle_update(
                    {"message": {"chat": {"id": 42, "type": "private"}, "from": {"id": 42}, "voice": {"file_id": "v1"}}}
                )
            )
            await asyncio.sleep(0.005)
            t_stop = asyncio.create_task(
                adapter.handle_update(
                    {"message": {"chat": {"id": 42, "type": "private"}, "from": {"id": 42}, "text": "/stop"}}
                )
            )
            await asyncio.gather(t_voice, t_stop)
            self.assertEqual(order, ["voice", "/stop"])

            # P1-2b: 防抖轮次版本校验 — 在第 1 轮期间补发的追评，若轮次已推进到第 2 轮，不得误作为第 2 轮完整回答提交
            cur_tok = {"val": (1000.0, 1)}
            dummy_agent.get_interview_token = lambda uid: cur_tok["val"]
            dummy_agent.handle_message = AsyncMock(return_value="should_not_run")
            posts.clear()
            await adapter.handle_update({"message": {"chat": {"id": 42, "type": "private"}, "from": {"id": 42}, "text": "补充 QPS 5000"}})
            cur_tok["val"] = (1000.0, 2)
            await asyncio.sleep(0.09)
            dummy_agent.handle_message.assert_not_awaited()
            self.assertTrue(any("已推进到第 2 轮" in p.get("text", "") for m, p in posts if m == "sendMessage"))

        asyncio.run(_run())


class TestWildModes(unittest.TestCase):
    def test_cyber_cat_forage_and_stray_scheduler(self):
        async def _run():
            with tempfile.TemporaryDirectory() as td:
                td_path = Path(td)
                eva_rag = MemoryRAGStore(td_path / "eva_memories.db", bot_name="Eva", user_nickname="测试者")
                llm_mock = AsyncMock(
                    side_effect=[
                        _fake_llm_resp("路过赛博垃圾场顺手叼回来的怪仓库 https://github.com/weird/toy"),
                        _fake_llm_resp("散养随机空降奇珍 https://en.wikipedia.org/wiki/Oddity"),
                    ]
                )
                eva = core.SoulAgent(
                    soul_kind="eva",
                    name="Eva",
                    sister_name="Una",
                    user_nickname="测试者",
                    extra_persona="",
                    rag=eva_rag,
                    sister_rag=None,
                    state_file=td_path / "eva_state.json",
                    llm_model="deepseek-flash",
                    safe_chat_completion=llm_mock,
                    api_guard=core.ApiSafetyGuard(),
                    tavily_key="",
                    ai_news_feeds=[],
                    deal_rss_feeds=[],
                    deal_keywords=[],
                    cat_enabled=True,
                )

                fake_curio1 = {
                    "source": "GitHub 冷门怪仓库 (esolang)",
                    "title": "weird/toy (12★ · Rust)",
                    "url": "https://github.com/weird/toy",
                    "summary": "A bizarre terminal toy.",
                    "key": "https://github.com/weird/toy",
                }
                with patch.object(wild_modes, "forage_one_curio", AsyncMock(return_value=fake_curio1)):
                    reply = await eva.handle_message("tg:42", "/cat")
                self.assertIn("赛博垃圾场", reply)
                self.assertIn("https://github.com/weird/toy", eva.state["cat_seen"])

                # 散养随机计划：同一天命中后绝不重复推送
                pushed: list[str] = []

                async def _push(txt: str) -> bool:
                    pushed.append(txt)
                    return True

                fake_curio2 = {
                    "source": "Wikipedia 冷门词条 (EN)",
                    "title": "Oddity",
                    "url": "https://en.wikipedia.org/wiki/Oddity",
                    "summary": "A strange historical footnote.",
                    "key": "https://en.wikipedia.org/wiki/Oddity",
                }
                t_day = datetime.datetime(2026, 12, 13, 15, 0, tzinfo=datetime.timezone(datetime.timedelta(hours=8)))
                t_late = datetime.datetime(2026, 12, 13, 23, 50, tzinfo=datetime.timezone(datetime.timedelta(hours=8)))
                eva.state["cat_plan"] = {"date": "2026-12-13", "will_drop": True, "minute_of_day": 14 * 60, "done": False}
                with patch.object(wild_modes, "forage_one_curio", AsyncMock(return_value=fake_curio2)):
                    # P1-3: 深夜 23:50 不触发散养流浪猫
                    self.assertFalse(await wild_modes.maybe_run_cat_tick(eva, "tg:42", _push, t_late))
                    self.assertTrue(await wild_modes.maybe_run_cat_tick(eva, "tg:42", _push, t_day))
                    self.assertFalse(await wild_modes.maybe_run_cat_tick(eva, "tg:42", _push, t_day))
                self.assertEqual(len(pushed), 1)
                self.assertIn("随机空降", pushed[0])

                # P2-2c: /cat 单个拾荒源抛异常时自动降级到其他源，不中止整次拾荒
                with (
                    patch.object(wild_modes, "_forage_github_obscure", AsyncMock(side_effect=RuntimeError("bad gh json"))),
                    patch.object(wild_modes, "_forage_show_hn_indie", AsyncMock(return_value=None)),
                    patch.object(wild_modes, "_forage_arxiv_oddities", AsyncMock(return_value=None)),
                    patch.object(wild_modes, "_forage_wikipedia", AsyncMock(return_value=fake_curio2)),
                ):
                    picked = await wild_modes.forage_one_curio("eva", [])
                self.assertIsNotNone(picked)
                self.assertEqual(picked["title"], "Oddity")

        asyncio.run(_run())

    def test_echo_chamber_debate_3_rounds_early_stop_ttl_and_ambush(self):
        async def _run():
            with tempfile.TemporaryDirectory() as td:
                td_path = Path(td)
                una_rag = MemoryRAGStore(td_path / "memories.db", bot_name="Una", user_nickname="测试者")
                eva_rag = MemoryRAGStore(td_path / "eva_memories.db", bot_name="Eva", user_nickname="测试者")
                una_rag.save_memory("qq:1", "坚信熬夜肝代码效率最高", importance=4, category="偏好与习惯", tags=["熬夜"])

                llm_mock = AsyncMock(
                    side_effect=[
                        # 1. 无参 /debate 记忆挖靶 JSON
                        _fake_llm_resp('{"belief": "熬夜肝代码效率最高", "search_query": "sleep deprivation coding bugs"}'),
                        # 2. 第 1 回合开炮
                        _fake_llm_resp("睡眠剥夺会让缺陷率飙升，别拿肾上腺素当效率！"),
                        # 3. 第 2 回合反杀
                        _fake_llm_resp("你举的只是幸存者偏差，隔天返工时间怎么不算？"),
                        # 4. 第 3 回合加压
                        _fake_llm_resp("最后一次机会，拿出长期产出而非单晚爽感的证据！"),
                        # 5. Una 冷酷逻辑裁判终审（含破茧洞见）
                        _fake_llm_resp(
                            "谬误拆解：主人犯了幸存者偏差，Eva 略微忽略了深夜无打扰环境的客观增益。\n"
                            "认知抗压评分：78/100，能自洽但证据偏单薄。\n"
                            "破茧洞见：深夜高效源于无打扰而非睡眠剥夺，应把深度块前移至白天。"
                        ),
                        # 6. 带参 /debate 开炮 + 提前 /stop 结案
                        _fake_llm_resp("谁说完美主义更好？先发粗糙版才能拿到真实反馈。"),
                        _fake_llm_resp("谬误拆解：提前休战。\n认知抗压评分：70/100。\n破茧洞见：小步快跑胜过闭门造车。"),
                        # 7. 每周低频突袭
                        _fake_llm_resp('{"belief": "多任务并行效率更高", "search_query": "multitasking productivity loss"}'),
                        _fake_llm_resp("突袭开火：认知切换税会吃掉你 40% 的有效工时！"),
                    ]
                )
                eva = core.SoulAgent(
                    soul_kind="eva",
                    name="Eva",
                    sister_name="Una",
                    user_nickname="测试者",
                    extra_persona="",
                    rag=eva_rag,
                    sister_rag=una_rag,
                    state_file=td_path / "eva_state.json",
                    llm_model="deepseek-flash",
                    safe_chat_completion=llm_mock,
                    api_guard=core.ApiSafetyGuard(),
                    tavily_key="",
                    ai_news_feeds=[],
                    deal_rss_feeds=[],
                    deal_keywords=[],
                    debate_ambush_enabled=True,
                )

                with patch.object(core, "web_search", AsyncMock(return_value="[1] Sleep study shows higher bug rate")):
                    r1 = await eva.handle_message("tg:42", "/debate")
                self.assertIn("第 1/3 回合", r1)
                self.assertIsNotNone(wild_modes.get_active_debate(eva, "tg:42"))

                r2 = await eva.handle_message("tg:42", "可是半夜没人打扰思路最连贯啊")
                self.assertIn("第 2/3 回合", r2)

                r3 = await eva.handle_message("tg:42", "我昨晚两小时就把重构写完了")
                self.assertIn("第 3/3 回合", r3)

                verdict = await eva.handle_message("tg:42", "好吧，其实主要是白天消息太碎")
                self.assertIn("Una 逻辑终审裁决", verdict)
                self.assertIsNone(wild_modes.get_active_debate(eva, "tg:42"))
                # 验证破茧洞见已自动沉淀入长期记忆
                self.assertEqual(eva_rag.count_memories("tg:42"), 1)

                # 显式观点 + /stop 提前结案 + 20 分钟超时自动清除
                with patch.object(core, "web_search", AsyncMock(return_value="[1] Iterate fast")):
                    await eva.handle_message("tg:42", "/debate 必须做到完美再发布")
                early = await eva.handle_message("tg:42", "/stop")
                self.assertIn("Una 逻辑终审裁决", early)
                self.assertIsNone(wild_modes.get_active_debate(eva, "tg:42"))

                eva.state["active_debate"]["tg:42"] = {"topic": "stale", "round": 0, "updated_at": 1.0}
                self.assertIsNone(wild_modes.get_active_debate(eva, "tg:42"))

                # 每周低频突袭：同一周只触发一次，且自动进入对线态
                pushed: list[str] = []

                async def _push(txt: str) -> bool:
                    pushed.append(txt)
                    return True

                t_eve = datetime.datetime(2026, 12, 13, 20, 0, tzinfo=datetime.timezone(datetime.timedelta(hours=8)))
                t_midnight = datetime.datetime(2026, 12, 13, 0, 15, tzinfo=datetime.timezone(datetime.timedelta(hours=8)))
                iso_y, iso_w, _ = t_eve.isocalendar()
                eva.state["ambush_plan"] = {
                    "week": f"{iso_y}-W{iso_w:02d}",
                    "weekday": 0,  # 周一 < 周日，模拟周中重启抽到更早星期
                    "minute_of_day": 19 * 60,
                    "done": False,
                }
                # P1-3a: 凌晨 00:15 即使 weekday > plan["weekday"] 也绝不突袭
                self.assertFalse(await wild_modes.maybe_run_debate_ambush_tick(eva, "tg:42", _push, t_midnight))

                # P1-3b: 推送失败必须回滚 active_debate（零幽灵辩论）且保持 done=False 允许重试
                async def _push_fail(txt: str) -> bool:
                    return False

                llm_mock.side_effect = [
                    _fake_llm_resp('{"belief": "多任务并行效率更高", "search_query": "multitasking productivity loss"}'),
                    _fake_llm_resp("突袭失败测试"),
                    _fake_llm_resp('{"belief": "多任务并行效率更高", "search_query": "multitasking productivity loss"}'),
                    _fake_llm_resp("突袭开火：认知切换税会吃掉你 40% 的有效工时！"),
                ]
                with patch.object(core, "web_search", AsyncMock(return_value="[1] Context switching cost")):
                    self.assertFalse(await wild_modes.maybe_run_debate_ambush_tick(eva, "tg:42", _push_fail, t_eve))
                    self.assertIsNone(wild_modes.get_active_debate(eva, "tg:42"))
                    self.assertFalse(eva.state["ambush_plan"]["done"])
                    self.assertTrue(await wild_modes.maybe_run_debate_ambush_tick(eva, "tg:42", _push, t_eve))
                    self.assertFalse(await wild_modes.maybe_run_debate_ambush_tick(eva, "tg:42", _push, t_eve))
                self.assertEqual(len(pushed), 1)
                self.assertIsNotNone(wild_modes.get_active_debate(eva, "tg:42"))

        asyncio.run(_run())


class TestInterviewMode(unittest.TestCase):
    @staticmethod
    def _make_sample_docx(paragraphs: list[str], table_rows: list[list[str]] | None = None) -> bytes:
        ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
        parts = [f'<w:document xmlns:w="{ns}"><w:body>']
        for p in paragraphs:
            parts.append(f"<w:p><w:r><w:t>{p}</w:t></w:r></w:p>")
        if table_rows:
            parts.append("<w:tbl>")
            for row in table_rows:
                parts.append("<w:tr>")
                for cell in row:
                    parts.append(f"<w:tc><w:p><w:r><w:t>{cell}</w:t></w:r></w:p></w:tc>")
                parts.append("</w:tr>")
            parts.append("</w:tbl>")
        parts.append("</w:body></w:document>")
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("word/document.xml", "".join(parts).encode("utf-8"))
        return buf.getvalue()

    def test_document_extractors_md_txt_docx_pdf_and_errors(self):
        txt, err = interview_mode.extract_document_text("# 简历\n负责 AI Agent 引擎".encode("utf-8"), "cv.md", "text/markdown")
        self.assertEqual(err, "")
        self.assertIn("AI Agent", txt)

        gb_txt, gb_err = interview_mode.extract_document_text("后端开发工程师 3年经验".encode("gb18030"), "resume.txt", "text/plain")
        self.assertEqual(gb_err, "")
        self.assertIn("后端开发", gb_txt)

        docx_bytes = self._make_sample_docx(
            ["张三 · 高级后端工程师"],
            table_rows=[["项目名称", "Una Twin Engine"], ["核心成果", "SQLite FTS5 毫秒召回"]],
        )
        dtxt, derr = interview_mode.extract_document_text(docx_bytes, "zhangsan_resume.docx")
        self.assertEqual(derr, "")
        self.assertIn("张三", dtxt)
        self.assertIn("Una Twin Engine", dtxt)
        self.assertIn("SQLite FTS5", dtxt)

        _, doc_err = interview_mode.extract_document_text(b"old binary doc", "old.doc", "application/msword")
        self.assertIn(".docx", doc_err)

        _, zip_err = interview_mode.extract_document_text(b"PK\x03\x04", "archive.zip", "application/zip")
        self.assertIn("暂不支持", zip_err)

        # P1-5: 超限 .docx 与伪造 ZipInfo.file_size=10 的解压炸弹均必须被拦截（跨 Python 3.11/3.12/3.13 一致有效）
        import hashlib

        big_docx = self._make_sample_docx([hashlib.sha256(f"blk-{i}".encode()).hexdigest() for i in range(600)])
        with patch.object(interview_mode, "MAX_DOC_XML_UNCOMPRESSED", 1024):
            over_txt, over_err = interview_mode.extract_document_text(big_docx, "over.docx")
        self.assertEqual(over_txt, "")
        self.assertIn("过大", over_err)

        orig_getinfo = zipfile.ZipFile.getinfo

        def _spoofed_getinfo(zf_self, name):
            info = orig_getinfo(zf_self, name)
            info.file_size = 10  # 伪造中央目录头谎称只有 10 字节
            return info

        with (
            patch.object(interview_mode, "MAX_DOC_XML_UNCOMPRESSED", 1024),
            patch.object(zipfile.ZipFile, "getinfo", _spoofed_getinfo),
        ):
            bomb_txt, bomb_err = interview_mode.extract_document_text(big_docx, "bomb.docx")
        self.assertEqual(bomb_txt, "")
        self.assertTrue("过大" in bomb_err or "损坏" in bomb_err)

        # PDF：存在 pypdf 时正常提取；纯扫描件给出看图建议；缺依赖时优雅降级
        fake_pypdf = types.ModuleType("pypdf")

        class _GoodReader:
            def __init__(self, bio):
                self.pages = [types.SimpleNamespace(extract_text=lambda: "Alice Resume: Distributed Systems & LLM Serving P99 120ms")]

        fake_pypdf.PdfReader = _GoodReader  # type: ignore
        with patch.dict(sys.modules, {"pypdf": fake_pypdf}):
            ptxt, perr = interview_mode.extract_document_text(b"%PDF-1.4 fake", "alice.pdf", "application/pdf")
        self.assertEqual(perr, "")
        self.assertIn("Distributed Systems", ptxt)

        class _ScanReader:
            def __init__(self, bio):
                self.pages = [types.SimpleNamespace(extract_text=lambda: "   ")]

        fake_pypdf.PdfReader = _ScanReader  # type: ignore
        with patch.dict(sys.modules, {"pypdf": fake_pypdf}):
            _, scan_err = interview_mode.extract_document_text(b"%PDF-1.4 scan", "scan.pdf", "application/pdf")
        self.assertIn("扫描件", scan_err)

        with patch.dict(sys.modules, {"pypdf": None}):
            _, missing_err = interview_mode.extract_document_text(b"%PDF-1.4 no-lib", "cv.pdf", "application/pdf")
        self.assertIn("pypdf", missing_err)

    def test_pii_scrub_three_tier_json_safety_and_prompt_isolation(self):
        # AC 1: PII 脱敏（手机号、邮箱、身份证号、微信号 100% 脱敏且技术指标无损）
        raw_cv = (
            "候选人：李雷 | 手机：13812345678 | 邮箱：lilei.dev@techcorp.cn\n"
            "身份证：11010119980512345X | 微信：LiLei_Backend99\n"
            "核心项目：主导 Redis Cluster 16384 槽迁移与 Raft WAL Fsync Batching，P99 降至 4.2ms（Python 3.11）。"
        )
        clean_cv, kinds = interview_mode._scrub_pii(raw_cv)
        self.assertNotIn("13812345678", clean_cv)
        self.assertNotIn("lilei.dev@techcorp.cn", clean_cv)
        self.assertNotIn("11010119980512345X", clean_cv)
        self.assertNotIn("LiLei_Backend99", clean_cv)
        for expected_kind in ("证件号", "手机号", "邮箱", "微信号"):
            self.assertIn(expected_kind, kinds)
        self.assertIn("Redis Cluster 16384", clean_cv)
        self.assertIn("P99 降至 4.2ms", clean_cv)

        # P1-6: 格式变体 PII 必须脱敏，同时绝不误杀技术术语 / Git SSH / 订单号
        tricky_cv = (
            "电话 +86 138-1234-5678 / 8613812345678 | 身份证 110101 19950101 1234\n"
            "微信账号：zhangsan_dev | WECHAT: _alice_99\n"
            "技术栈：WeChat MiniProgram、wxPython、wxWidgets、微信OpenAPI、微信OAuth2\n"
            "仓库 git@github.com:org/repo.git 与内网 user@db.prod.local，排障订单号 13900001234。"
        )
        clean_tricky, _ = interview_mode._scrub_pii(tricky_cv)
        for leak in ("138-1234-5678", "8613812345678", "110101 19950101 1234", "zhangsan_dev", "_alice_99"):
            self.assertNotIn(leak, clean_tricky)
        for keep in ("WeChat MiniProgram", "wxPython", "wxWidgets", "微信OpenAPI", "微信OAuth2", "git@github.com:org/repo.git", "user@db.prod.local", "订单号 13900001234"):
            self.assertIn(keep, clean_tricky)

        # 移除单字 "过" 误触跳题
        self.assertFalse(interview_mode.is_interview_next_text("过"))
        self.assertTrue(interview_mode.is_interview_next_text("跳过这题"))

        # AC 6: 三级安全 JSON 解析兜底（正常 JSON -> 截断 JSON 提取 reply -> 严重损坏暗盒熔断防泄露）
        p1, r1 = interview_mode._extract_safe_json_and_reply(
            '{"user_intent": "answer", "action": "drill", "reply": "请说明 fencing token 的存储层校验方式"}',
            "兜底提问",
        )
        self.assertEqual(p1["action"], "drill")
        self.assertIn("fencing token", r1)

        p2, r2 = interview_mode._extract_safe_json_and_reply(
            '{"user_intent": "answer", "action": "drill", "dimension": "并发控制", "reply": "CAS 自旋重试风暴怎么压制',
            "兜底提问",
        )
        self.assertEqual(p2.get("action"), "drill")
        self.assertEqual(r2, "CAS 自旋重试风暴怎么压制")

        _, r3 = interview_mode._extract_safe_json_and_reply(
            '{"user_intent": "answer", "spotted_flaw": "候选人完全在胡编乱造", "answer_quality": "wrong", BROKEN_NO_REPLY',
            "安全兜底追问：请补充你方案的降级边界。",
        )
        self.assertEqual(r3, "安全兜底追问：请补充你方案的降级边界。")
        self.assertNotIn("spotted_flaw", r3)
        self.assertNotIn("胡编乱造", r3)

        # P1-10: 单遍反转义保真 \\n、尾随 \ 截断恢复、空 reply 保留结构字段、以及带前缀的破损 jd_card 拦截
        self.assertEqual(interview_mode._unescape_json_string_fragment(r"foo\\nbar"), r"foo\nbar")
        _, r_bs = interview_mode._extract_safe_json_and_reply(
            '{"action": "drill", "reply": "请分析日志路径 C:\\\\var\\\\',
            "兜底提问",
        )
        self.assertIn("日志路径", r_bs)
        p_empty, r_empty = interview_mode._extract_safe_json_and_reply(
            '{"spotted_flaw": "缺压测数据", "reply": ""}',
            "兜底提问",
        )
        self.assertEqual(p_empty.get("spotted_flaw"), "缺压测数据")
        self.assertEqual(r_empty, "兜底提问")
        _, r_jd_leak = interview_mode._extract_safe_json_and_reply(
            '分析如下：\n{"jd_card": "高级后端", "tech_stack": ["Go"], "rev',
            "建档兜底",
            reply_key="review",
        )
        self.assertEqual(r_jd_leak, "建档兜底")

        # AC 8.2: Prompt 严格隔离自检（interview_mode.py 0 处调用 build_system_prompt，且 hard/easy 实质差异化）
        iv_src = (ROOT / "interview_mode.py").read_text(encoding="utf-8")
        self.assertNotIn("build_system_prompt(", iv_src)
        dummy_sess = {"interviewer": "Eva", "focus": "后端", "domain": "技术", "open_weaknesses": [], "scratchpad": {}}
        dummy_prof = {
            "resume_clean": "前段简介 " + ("工程背景填充 " * 70) + " 关键深层细节：自研 Raft WAL Fsync 批处理压至 3.8ms",
            "attack_vectors": [{"project": "KV引擎", "claim": "吞吐翻倍", "probe_angle": "写放大与崩溃一致性"}],
        }
        hard_sys = interview_mode.build_interview_system_prompt("hard", dummy_sess, dummy_prof)
        easy_sys = interview_mode.build_interview_system_prompt("easy", {**dummy_sess, "interviewer": "Una"}, dummy_prof)
        self.assertIn("Raft WAL Fsync 批处理压至 3.8ms", hard_sys)
        self.assertIn("不主动提供答案提示", hard_sys)
        self.assertIn("自动三级阶梯提示", easy_sys)
        for banned in ("蠢货", "纯纯小丑", "本小姐"):
            self.assertNotIn(banned, hard_sys)
            self.assertNotIn(banned, easy_sys)

        # AC 3b: V1 老存档（仅有 resume_raw / red_flags）向下兼容测试
        legacy_prof = {"resume_raw": "V1旧存档：独立实现 RocksDB Compaction 限流器，手机 13987654321", "red_flags": ["缺少尾延迟对比数据"]}
        legacy_sys = interview_mode.build_interview_system_prompt("hard", dummy_sess, legacy_prof)
        self.assertIn("RocksDB Compaction 限流器", legacy_sys)
        self.assertIn("缺少尾延迟对比数据", legacy_sys)
        self.assertNotIn("13987654321", legacy_sys)

    def test_v2_dual_modes_clarify_4_stages_memory_isolation_wipe_and_mutual_exclusion(self):
        async def _run():
            with tempfile.TemporaryDirectory() as td:
                td_path = Path(td)
                una_rag = MemoryRAGStore(td_path / "memories.db", bot_name="Una", user_nickname="测试者")
                eva_rag = MemoryRAGStore(td_path / "eva_memories.db", bot_name="Eva", user_nickname="测试者")

                # 写入 1 条日常记忆 + 1 条面试错题，验证 AC 7 全链路隔离
                eva_rag.save_memory("tg:42", "日常偏好：每天早上喝手冲咖啡", importance=4, category="偏好与习惯", tags=["咖啡"])
                old_w = eva_rag.save_memory(
                    "tg:42",
                    "面试弱点：分布式锁看门狗续期与 GC STW 边界没讲清",
                    importance=4,
                    category="目标与计划",
                    tags=["面试弱点", "分布式锁"],
                    source=interview_mode.WEAKNESS_SOURCE,
                )
                old_wid = int(old_w["id"])

                # AC 7: get_resident / get_recent / search / count / 偷看日记 / 辩论挖靶 / 日常删记忆 均彻底屏蔽 interview_weakness
                self.assertEqual(eva_rag.count_memories("tg:42"), 1)
                self.assertTrue(all(m["source"] != interview_mode.WEAKNESS_SOURCE for m in eva_rag.get_resident_memories("tg:42")))
                self.assertTrue(all(m["source"] != interview_mode.WEAKNESS_SOURCE for m in eva_rag.get_recent_memories("tg:42")))
                self.assertEqual(eva_rag.search_memories("tg:42", "分布式锁看门狗", strict_gate=False), [])
                # P0-3: 日常聊天按 #ID 删除绝不能触碰或泄露 interview_weakness
                self.assertIsNone(eva_rag.forget_by_query("tg:42", f"#{old_wid}"))
                self.assertIsNone(eva_rag.delete_memory("tg:42", old_wid))
                self.assertEqual(len(eva_rag.get_memories_by_source("tg:42", interview_mode.WEAKNESS_SOURCE)), 1)
                peeked = core.peek_sister_diary(eva_rag, "una:qq1", "Eva", "分布式锁", force_prob=1.0)
                self.assertTrue(all("分布式锁" not in m["content"] for m in peeked))

                llm_mock = AsyncMock(
                    side_effect=[
                        # 1. 上传含 PII 的长简历 .docx 自动脱敏建档
                        _fake_llm_resp(
                            json.dumps(
                                {
                                    "resume_card": "高级 AI 后端工程师，负责高并发检索网关与分布式任务引擎",
                                    "tech_stack": ["Python", "Redis", "PostgreSQL", "RAG"],
                                    "attack_vectors": [
                                        {"project": "检索网关", "claim": "QPS 提升 3 倍", "probe_angle": "压测基线与缓存一致性"}
                                    ],
                                    "review": "简历项目主线清晰，但 `QPS 提升 3 倍` 缺少压测并发度与 P99 基线说明。",
                                },
                                ensure_ascii=False,
                            )
                        ),
                        # 2. /interview hard AI后端 4 -> R1 PROJECT_DEEP_DIVE 开场提问
                        _fake_llm_resp(
                            json.dumps(
                                {
                                    "action": "pivot",
                                    "domain": "AI后端工程",
                                    "dimension": "旧弱点与锁机制",
                                    "next_weakness_id": old_wid,
                                    "reply": "直接看你检索网关里的分布式锁：客户端发生长时间 GC STW 导致锁过期后，如何防止旧节点恢复后写入脏数据？",
                                },
                                ensure_ascii=False,
                            )
                        ),
                        # 3. 候选人第 1 次反问澄清 -> 免扣轮次 (clarify 1/2)
                        _fake_llm_resp(
                            json.dumps(
                                {
                                    "user_intent": "clarify",
                                    "answer_quality": "na",
                                    "action": "clarify_reply",
                                    "dimension": "旧弱点与锁机制",
                                    "reply": "下游是主从 PostgreSQL，写峰值约 `3000 TPS`，要求强一致绝不允许旧写覆盖新写。请给出你的方案。",
                                },
                                ensure_ascii=False,
                            )
                        ),
                        # 4. 候选人第 2 次反问澄清 -> 免扣轮次 (clarify 2/2)
                        _fake_llm_resp(
                            json.dumps(
                                {
                                    "user_intent": "clarify",
                                    "answer_quality": "na",
                                    "action": "clarify_reply",
                                    "dimension": "旧弱点与锁机制",
                                    "reply": "允许修改表结构增加版本字段。现在请正面作答。",
                                },
                                ensure_ascii=False,
                            )
                        ),
                        # 5. 候选人同一题第 3 次仍试图澄清 -> 超出 2 次免费上限，强制推进到 R2 PROJECT_DEEP_DIVE！
                        _fake_llm_resp(
                            json.dumps(
                                {
                                    "user_intent": "clarify",
                                    "answer_quality": "acceptable",
                                    "action": "drill",
                                    "dimension": "锁令牌校验",
                                    "conquered_weakness_id": old_wid,
                                    "strong_point": "给出了 fencing token + PG version 条件更新闭环",
                                    "reply": "这块闭环了。那如果更新 PG 成功后同步失效 Redis 缓存失败，高并发读写下怎么避免长期脏缓存？",
                                },
                                ensure_ascii=False,
                            )
                        ),
                        # 6. R2 答完 -> 跨阶段进入 R3 TECH_SCENARIO（强制切维）
                        _fake_llm_resp(
                            json.dumps(
                                {
                                    "user_intent": "answer",
                                    "answer_quality": "vague",
                                    "action": "pivot",
                                    "dimension": "RAG延迟排障",
                                    "spotted_flaw": "延迟双删休眠时长拍脑袋未结合主从延迟指标",
                                    "voice_note": "语音开头略绕，建议先抛核心架构结论",
                                    "reply": "进入实战排障场景：线上 RAG 接口 P99 突然从 `1.1s` 飙到 `6.5s`，你会按什么优先级排查并快速止血？",
                                },
                                ensure_ascii=False,
                            )
                        ),
                        # 7. R3 答完 -> 进入最后第 4/4 轮 REVERSE_QA（候选人反问环节）
                        _fake_llm_resp(
                            json.dumps(
                                {
                                    "user_intent": "answer",
                                    "answer_quality": "strong",
                                    "action": "to_reverse_qa",
                                    "dimension": "候选人反问",
                                    "strong_point": "分检索耗时与首 Token 耗时分段止血清晰",
                                    "reply": "排障链路很清楚。技术问题我们先聊到这里，最后几分钟，你对我们的业务场景、团队技术栈或者这个岗位有什么想问我的吗？",
                                },
                                ensure_ascii=False,
                            )
                        ),
                        # 8. R4 候选人提出反问 -> 主考官 wrap_up 简短回应
                        _fake_llm_resp(
                            json.dumps(
                                {
                                    "user_intent": "answer",
                                    "answer_quality": "strong",
                                    "action": "wrap_up",
                                    "dimension": "候选人反问",
                                    "strong_point": "反问聚焦 Agent 线上评测闭环，工程视野很好",
                                    "reply": "问得很准，我们目前最大的挑战正是多步工具调用的线上回归评测与成本平衡。",
                                },
                                ensure_ascii=False,
                            )
                        ),
                        # 9. 自动触发 DEBRIEF 终审报告（消号旧弱点 + 写入新弱点）
                        _fake_llm_resp(
                            json.dumps(
                                {
                                    "verdict_text": (
                                        "**总评与 Hiring Bar**：`Hire`（83/100：技术深度 22/25、工程权衡与证据 19/25、沟通结构 20/25、真实度与抗压 22/25）。\n"
                                        "**反问环节简评**：聚焦 Agent 线上评测痛点，体现了良好的工程视野。\n"
                                        "**逐题关键信号与失分拆解**：缓存失效边界处对主从复制延迟估算偏主观。\n"
                                        "**高分示范改写**：建议优先订阅 `binlog` 异步重试失效，并以 `version` 兜底。"
                                    ),
                                    "new_weaknesses": ["缓存与数据库一致性中主从延迟边界需补充量化依据"],
                                    "conquered_weakness_ids": [old_wid],
                                },
                                ensure_ascii=False,
                            )
                        ),
                        # 10. 开启 /interview easy 默认 8 轮 + 卡壳自动触发三级阶梯提示
                        _fake_llm_resp(
                            json.dumps(
                                {
                                    "action": "pivot",
                                    "dimension": "连接池调优",
                                    "reply": "我们温和梳理一下数据库连接池：当突发流量打满连接池时，除了调大 `max_connections` 还能怎么保护数据库？",
                                },
                                ensure_ascii=False,
                            )
                        ),
                        _fake_llm_resp(
                            json.dumps(
                                {
                                    "user_intent": "stuck",
                                    "answer_quality": "honest_unknown",
                                    "action": "hint_and_guide",
                                    "hint_level": 1,
                                    "dimension": "连接池调优",
                                    "honest_unknown": "连接池排队快速失败与舱壁隔离",
                                    "reply": "没关系，先提示一个方向（Level 1）：如果所有非核心慢查询和核心交易共用同一个池子会发生什么？顺着隔离思路想想。",
                                },
                                ensure_ascii=False,
                            )
                        ),
                    ]
                )

                eva = core.SoulAgent(
                    soul_kind="eva",
                    name="Eva",
                    sister_name="Una",
                    user_nickname="测试者",
                    extra_persona="",
                    rag=eva_rag,
                    sister_rag=una_rag,
                    state_file=td_path / "eva_state.json",
                    llm_model="deepseek-flash",
                    safe_chat_completion=llm_mock,
                    api_guard=core.ApiSafetyGuard(),
                    tavily_key="",
                    ai_news_feeds=[],
                    deal_rss_feeds=[],
                    deal_keywords=[],
                    cat_enabled=True,
                    debate_ambush_enabled=True,
                )

                # AC 2a: 裸 /interview 与未写模式的 /interview AI后端 均只返回双模式引导，不强开会话
                guide1 = await eva.handle_message("tg:42", "/interview")
                self.assertIn("/interview hard", guide1)
                self.assertIn("/interview easy", guide1)
                self.assertFalse(eva.is_in_interview("tg:42"))

                guide2 = await eva.handle_message("tg:42", "/interview AI后端")
                self.assertIn("/interview hard AI后端", guide2)
                self.assertIn("/interview easy AI后端", guide2)
                self.assertFalse(eva.is_in_interview("tg:42"))

                # AC 1 & AC 3a: 上传含手机号邮箱的长简历 .docx，自动脱敏并保留深层技术正文
                long_detail = "核心深层细节：自研混合检索网关支持 singleflight 并发合并与熔断降级"
                docx_bytes = self._make_sample_docx(
                    [f"手机 13800138000 邮箱 test@abc.com | " + ("项目经历描述 " * 40) + long_detail]
                )
                ingest_msg = await eva.handle_message(
                    "tg:42",
                    "",
                    documents=[("resume.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document", docx_bytes)],
                )
                self.assertIn("已自动脱敏", ingest_msg)
                stored_prof = eva.state["interview_profiles"]["tg:42"]
                self.assertNotIn("13800138000", stored_prof["resume_clean"])
                self.assertNotIn("test@abc.com", stored_prof["resume_clean"])
                self.assertIn(long_detail, stored_prof["resume_clean"])

                # AC 2b: /interview hard AI后端 4 -> mode="hard", max_rounds=4, max_drill_streak=3, 会话不重复拷贝简历正文
                q1 = await eva.handle_message("tg:42", "/interview hard AI后端 4")
                self.assertIn("Eva 压力面 · 第 1/4 轮", q1)
                sess = interview_mode.get_active_interview(eva, "tg:42")
                self.assertIsNotNone(sess)
                self.assertEqual(sess["mode"], "hard")
                self.assertEqual(sess["max_rounds"], 4)
                self.assertEqual(sess["max_drill_streak"], 3)
                self.assertEqual(sess["stage"], interview_mode.STAGE_PROJECT)
                self.assertNotIn("profile_brief", sess)

                # 防误触保护：面试中途再发 /interview easy 不会覆盖当前进度
                guard_msg = await eva.handle_message("tg:42", "/interview easy")
                self.assertIn("正在进行的面试", guard_msg)
                self.assertEqual(interview_mode.get_active_interview(eva, "tg:42")["mode"], "hard")

                # AC 8: 面试活跃期间，散养猫与回音室辩论突袭均自动避让不打断
                now_t = datetime.datetime(2026, 12, 19, 20, 0, tzinfo=datetime.timezone(datetime.timedelta(hours=8)))
                eva.state["cat_plan"] = {"date": "2026-12-19", "will_drop": True, "minute_of_day": 12 * 60, "done": False}
                iso_y, iso_w, _ = now_t.isocalendar()
                eva.state["ambush_plan"] = {
                    "week": f"{iso_y}-W{iso_w:02d}",
                    "weekday": now_t.weekday(),
                    "minute_of_day": 19 * 60,
                    "done": False,
                }
                self.assertFalse(await wild_modes.maybe_run_cat_tick(eva, "tg:42", AsyncMock(return_value=True), now_t))
                self.assertFalse(await wild_modes.maybe_run_debate_ambush_tick(eva, "tg:42", AsyncMock(return_value=True), now_t))

                # AC 4: 连续 2 次反问澄清均不消耗轮次，第 3 次超出免费额度正常推进到第 2 轮
                c1 = await eva.handle_message("tg:42", "请问下游存储是什么？峰值写入 TPS 大概多少？")
                self.assertIn("第 1/4 轮 · 约束澄清 (1/2，不扣轮次)", c1)
                self.assertEqual(interview_mode.get_active_interview(eva, "tg:42")["round"], 1)
                self.assertEqual(interview_mode.get_active_interview(eva, "tg:42")["drill_streak"], 0)

                c2 = await eva.handle_message("tg:42", "允许在表结构上加 version 版本列吗？")
                self.assertIn("第 1/4 轮 · 约束澄清 (2/2，不扣轮次)", c2)
                self.assertEqual(interview_mode.get_active_interview(eva, "tg:42")["round"], 1)

                # 验证多轮 messages 结构（含 system + assistant + user 多条真实轮次，且 System Prompt 含完整脱敏简历细节）
                sent_messages = llm_mock.await_args.kwargs["messages"]
                self.assertGreaterEqual(len(sent_messages), 4)
                self.assertEqual(sent_messages[0]["role"], "system")
                self.assertIn(long_detail, sent_messages[0]["content"])

                r2 = await eva.handle_message("tg:42", "我用单调递增 fencing token 配合 PG version 条件更新，顺便再问一个细节？")
                self.assertIn("第 2/4 轮", r2)
                self.assertEqual(interview_mode.get_active_interview(eva, "tg:42")["round"], 2)

                # AC 5: R2 语音作答 -> R3 TECH_SCENARIO -> R4 REVERSE_QA -> DEBRIEF 终审闭环
                r3 = await eva.handle_message("tg:42", "", voice_transcripts=["先写数据库再删缓存，配合延迟双删兜底"])
                self.assertIn("第 3/4 轮", r3)
                self.assertEqual(interview_mode.get_active_interview(eva, "tg:42")["stage"], interview_mode.STAGE_SCENARIO)

                r4 = await eva.handle_message("tg:42", "先看检索召回与 LLM 首字耗时分位数，开启语义缓存降级止血")
                self.assertIn("第 4/4 轮 · 候选人反问环节", r4)
                self.assertEqual(interview_mode.get_active_interview(eva, "tg:42")["stage"], interview_mode.STAGE_REVERSE_QA)

                debrief = await eva.handle_message("tg:42", "团队目前在 Agent 线上评测与回归上最大的工程挑战是什么？")
                self.assertIn("Eva 回应反问", debrief)
                self.assertIn("Una Hiring Bar 终审报告", debrief)
                self.assertIn("已攻克并从错题本消号", debrief)
                self.assertIn("已记入面试弱点错题本", debrief)
                self.assertFalse(eva.is_in_interview("tg:42"))

                # 旧弱点已消号，新弱点已入错题本且依然不污染日常记忆
                weak_after = eva_rag.get_memories_by_source("tg:42", interview_mode.WEAKNESS_SOURCE)
                self.assertEqual(len(weak_after), 1)
                self.assertIn("主从延迟", weak_after[0]["content"])
                self.assertEqual(eva_rag.count_memories("tg:42"), 1)

                # AC 2c & P1-8: /interview easy 默认 8 轮、max_drill_streak=2，且连续卡壳可顺序走通 L1 -> L2 -> L3 再强制切维
                ez1 = await eva.handle_message("tg:42", "/interview easy")
                self.assertIn("Una 引导面 · 第 1/8 轮", ez1)
                ez_sess = interview_mode.get_active_interview(eva, "tg:42")
                self.assertEqual(ez_sess["mode"], "easy")
                self.assertEqual(ez_sess["max_rounds"], 8)
                self.assertEqual(ez_sess["max_drill_streak"], 2)

                ez2 = await eva.handle_message("tg:42", "这块我没实际调优过，有点卡壳")
                self.assertIn("阶梯引导 L1", ez2)
                self.assertEqual(interview_mode.get_active_interview(eva, "tg:42")["scratchpad"]["auto_hints_given"], 1)

                # 继续卡壳 2 次 -> L2 与 L3 必须全部可达，第 4 次自动强制 pivot 归零提示等级
                llm_mock.side_effect = [
                    _fake_llm_resp(
                        json.dumps(
                            {"user_intent": "stuck", "action": "hint_and_guide", "hint_level": 2, "dimension": "连接池调优", "reply": "Level 2：关注队列等待超时与舱壁隔离。"},
                            ensure_ascii=False,
                        )
                    ),
                    _fake_llm_resp(
                        json.dumps(
                            {"user_intent": "stuck", "action": "hint_and_guide", "hint_level": 3, "dimension": "连接池调优", "reply": "Level 3：拆两步，第一步如何隔离慢查询？"},
                            ensure_ascii=False,
                        )
                    ),
                    _fake_llm_resp(
                        json.dumps(
                            {"user_intent": "stuck", "action": "hint_and_guide", "hint_level": 3, "dimension": "缓存治理", "reply": "我们先换个维度聊缓存雪崩。"},
                            ensure_ascii=False,
                        )
                    ),
                ]
                ez3 = await eva.handle_message("tg:42", "还是不太明白怎么隔离")
                self.assertIn("阶梯引导 L2", ez3)
                ez4 = await eva.handle_message("tg:42", "能再拆细一点吗")
                self.assertIn("阶梯引导 L3", ez4)
                self.assertEqual(interview_mode.get_active_interview(eva, "tg:42")["current_hint_level"], 3)
                ez5 = await eva.handle_message("tg:42", "这题实在不会了")
                self.assertNotIn("阶梯引导", ez5)
                self.assertEqual(interview_mode.get_active_interview(eva, "tg:42")["current_hint_level"], 0)

                # AC 7b: /interview wipe 彻底清空简历、JD、活跃会话及所有 interview_weakness，但保留日常记忆
                wipe_msg = await eva.handle_message("tg:42", "/interview wipe")
                self.assertIn("销毁了 1 条", wipe_msg)
                self.assertFalse(eva.is_in_interview("tg:42"))
                self.assertNotIn("tg:42", eva.state["interview_profiles"])
                self.assertEqual(eva_rag.get_memories_by_source("tg:42", interview_mode.WEAKNESS_SOURCE), [])
                self.assertEqual(eva_rag.count_memories("tg:42"), 1)

        asyncio.run(_run())

    def test_resume_doc_two_step_reject_image_and_chat_empty_retry(self):
        async def _run():
            with tempfile.TemporaryDirectory() as td:
                td_path = Path(td)
                eva_rag = MemoryRAGStore(td_path / "eva_memories.db", bot_name="Eva", user_nickname="测试者")
                fake_img = ["data:image/png;base64,iVBORw0KGgo="]

                llm_mock = AsyncMock(
                    side_effect=[
                        # 1. /interview resume 后紧跟发 .docx 简历 -> 脱敏入档
                        _fake_llm_resp(
                            json.dumps(
                                {
                                    "resume_card": "后端工程师，主导分布式日志采集引擎",
                                    "tech_stack": ["Go", "Kafka"],
                                    "attack_vectors": [{"project": "日志引擎", "claim": "50MB/s", "probe_angle": "反压与磁盘刷盘"}],
                                    "review": "日志采集引擎吞吐指标不错，需补充反压丢数策略。",
                                },
                                ensure_ascii=False,
                            )
                        ),
                        # 2. /interview 后直接普通闲聊 -> 退出 auto_media 并进入 chat；首轮 DSML 空回复自动无 tools 重试
                        _fake_llm_resp("<｜DSML｜function_calls></｜DSML｜function_calls>"),
                        _fake_llm_resp("今晚吃拉面吧，别磨叽了。"),
                    ]
                )
                eva = core.SoulAgent(
                    soul_kind="eva",
                    name="Eva",
                    sister_name="Una",
                    user_nickname="测试者",
                    extra_persona="",
                    rag=eva_rag,
                    sister_rag=None,
                    state_file=td_path / "eva_state.json",
                    llm_model="deepseek-flash",
                    safe_chat_completion=llm_mock,
                    api_guard=core.ApiSafetyGuard(),
                    tavily_key="",
                    ai_news_feeds=[],
                    deal_rss_feeds=[],
                    deal_keywords=[],
                )

                # /interview + 图片 或 /interview resume 后发纯图 -> 明确拒绝图片识图，引导改发文档/文字，不消耗 LLM
                img_reject1 = await eva.handle_message("tg:42", "/interview", image_data_urls=fake_img)
                self.assertIn("暂不支持图片识别", img_reject1)
                await eva.handle_message("tg:42", "/interview resume")
                img_reject2 = await eva.handle_message("tg:42", "", image_data_urls=fake_img)
                self.assertIn("暂不支持图片识别", img_reject2)
                llm_mock.assert_not_awaited()

                # 分步发文档：先发 /interview，再紧跟发 .docx 简历 -> 自动脱敏建档
                await eva.handle_message("tg:42", "/interview")
                docx_bytes = self._make_sample_docx(["王五 手机 13711112222，主导分布式日志采集引擎，吞吐 50MB/s"])
                res1 = await eva.handle_message(
                    "tg:42",
                    "",
                    documents=[("profile_v1.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document", docx_bytes)],
                )
                self.assertIn("简历已入档", res1)
                self.assertIn("已自动脱敏", res1)
                self.assertNotIn("13711112222", eva.state["interview_profiles"]["tg:42"]["resume_clean"])
                self.assertIn("分布式日志采集引擎", eva.state["interview_profiles"]["tg:42"]["resume_clean"])

                # P0-4: 已建档简历的防误覆写保护 —
                # (1) 带附言上传损坏/不支持附件（无论是 /interview resume <附言> 还是等待上传窗内），直接返回文档报错且绝不拿附言覆写已有简历
                saved_before = eva.state["interview_profiles"]["tg:42"]["resume_clean"]
                bad_cmd_res = await eva.handle_message(
                    "tg:42",
                    "/interview resume 更新版简历",
                    documents=[("bad.doc", "application/msword", b"legacy binary")],
                )
                self.assertIn(".docx", bad_cmd_res)
                self.assertEqual(eva.state["interview_profiles"]["tg:42"]["resume_clean"], saved_before)

                await eva.handle_message("tg:42", "/interview resume")
                self.assertTrue(eva.has_pending_interview_upload("tg:42"))
                # (2) 简历待上传期，每周辩论突袭必须避让，避免辩论反驳覆写简历
                t_ambush = datetime.datetime(2026, 12, 19, 20, 0, tzinfo=datetime.timezone(datetime.timedelta(hours=8)))
                iso_y, iso_w, _ = t_ambush.isocalendar()
                eva.state["ambush_plan"] = {
                    "week": f"{iso_y}-W{iso_w:02d}",
                    "weekday": t_ambush.weekday(),
                    "minute_of_day": 19 * 60,
                    "done": False,
                }
                self.assertFalse(await wild_modes.maybe_run_debate_ambush_tick(eva, "tg:42", AsyncMock(return_value=True), t_ambush))

                bad_pending_res = await eva.handle_message(
                    "tg:42",
                    "这是我的最新简历附言",
                    documents=[("broken.zip", "application/zip", b"PK\x03\x04")],
                )
                self.assertIn("暂不支持", bad_pending_res)
                self.assertEqual(eva.state["interview_profiles"]["tg:42"]["resume_clean"], saved_before)
                self.assertTrue(eva.has_pending_interview_upload("tg:42"))

                # (3) 待上传期间手动触发 /debate 会清理 pending_upload，不让辩论反驳覆写简历
                interview_mode.clear_pending_interview_upload(eva, "tg:42")

                # /interview 后发普通闲聊文字 -> 不拦截，且 chat() 遇 DSML 空回复时自动无 tools 重试不返回“走神了”
                await eva.handle_message("tg:42", "/interview")
                chat_res = await eva.handle_message("tg:42", "今晚吃什么好")
                self.assertIn("拉面", chat_res)
                self.assertNotIn("走神", chat_res)

        asyncio.run(_run())

    def test_atomic_post_llm_state_and_strict_json_type_guards(self):
        """P0-5: 终审/中途 LLM 失败不丢会话与回合，bool/非列表/字符串 hint_level 不崩盘且不误删 #1"""
        async def _run():
            with tempfile.TemporaryDirectory() as td:
                td_path = Path(td)
                eva_rag = MemoryRAGStore(td_path / "eva_memories.db", bot_name="Eva", user_nickname="测试者")
                w1 = eva_rag.save_memory(
                    "tg:42",
                    "面试弱点：高并发下限流算法边界条件缺失",
                    importance=4,
                    category="目标与计划",
                    tags=["限流"],
                    source=interview_mode.WEAKNESS_SOURCE,
                )
                self.assertEqual(int(w1["id"]), 1)

                llm_mock = AsyncMock(
                    side_effect=[
                        # 1. /interview easy 开场
                        _fake_llm_resp(json.dumps({"action": "pivot", "dimension": "限流", "reply": "请对比令牌桶与漏桶。"}, ensure_ascii=False)),
                        # 2. 第 1 轮 LLM 吐 hint_level="L2" 与 conquered_weakness_id=True（绝不能报错也不能删 #1）
                        _fake_llm_resp(
                            json.dumps(
                                {
                                    "user_intent": "stuck",
                                    "action": "hint_and_guide",
                                    "hint_level": "L2",
                                    "conquered_weakness_id": True,
                                    "reply": "先想想突发流量的容忍度差异。",
                                },
                                ensure_ascii=False,
                            )
                        ),
                        # 3. /stop 首次终审 LLM 瞬态 502 超时 -> 会话必须保留，允许重试！
                        RuntimeError("502 Bad Gateway"),
                        # 4. 重试 /stop -> LLM 吐 conquered_weakness_ids=5（非列表 int）也不崩盘且保留 #1
                        _fake_llm_resp(
                            json.dumps(
                                {"verdict_text": "总评：Lean Hire（74/100）。", "conquered_weakness_ids": 5, "new_weaknesses": []},
                                ensure_ascii=False,
                            )
                        ),
                        # 5. /debate 第 1 轮开火 -> 中途反驳 LLM 失败不跳回合 -> 重试成功进入第 2/3 回合
                        _fake_llm_resp("开炮：微服务对小团队就是过度设计。"),
                        RuntimeError("transient timeout"),
                        _fake_llm_resp("反杀：请拿出团队人数与故障恢复耗时数据。"),
                    ]
                )
                eva = core.SoulAgent(
                    soul_kind="eva",
                    name="Eva",
                    sister_name="Una",
                    user_nickname="测试者",
                    extra_persona="",
                    rag=eva_rag,
                    sister_rag=None,
                    state_file=td_path / "eva_state.json",
                    llm_model="deepseek-flash",
                    safe_chat_completion=llm_mock,
                    api_guard=core.ApiSafetyGuard(),
                    tavily_key="",
                    ai_news_feeds=[],
                    deal_rss_feeds=[],
                    deal_keywords=[],
                )

                await eva.handle_message("tg:42", "/interview easy 限流 4")
                r2 = await eva.handle_message("tg:42", "不太清楚区别")
                self.assertIn("阶梯引导 L2", r2)
                # True 绝不能被当成 1 加入 conquered_weakness_ids
                self.assertEqual(interview_mode.get_active_interview(eva, "tg:42")["scratchpad"].get("conquered_weakness_ids", []), [])

                with self.assertRaises(RuntimeError):
                    await eva.handle_message("tg:42", "/stop")
                # 失败后会话完好保留，未丢失实录
                self.assertTrue(eva.is_in_interview("tg:42"))

                verdict = await eva.handle_message("tg:42", "/stop")
                self.assertIn("Lean Hire", verdict)
                self.assertFalse(eva.is_in_interview("tg:42"))
                # #1 错题完好无损，未被 True 误删
                self.assertEqual(len(eva_rag.get_memories_by_source("tg:42", interview_mode.WEAKNESS_SOURCE)), 1)

                # 辩论中途 LLM 失败不跳回合、不重复写入 transcript
                with patch.object(core, "web_search", AsyncMock(return_value="[1] Monolith first")):
                    await eva.handle_message("tg:42", "/debate 小团队应该直接上微服务")
                with self.assertRaises(RuntimeError):
                    await eva.handle_message("tg:42", "解耦更方便")
                deb_after_err = wild_modes.get_active_debate(eva, "tg:42")
                self.assertEqual(deb_after_err["round"], 0)
                self.assertEqual(len(deb_after_err["transcript"]), 1)

                r2_deb = await eva.handle_message("tg:42", "解耦更方便")
                self.assertIn("第 2/3 回合", r2_deb)

        asyncio.run(_run())


class TestBotBootstrap(unittest.TestCase):
    def test_bot_imports_cleanly_in_temp_dir(self):
        with tempfile.TemporaryDirectory() as td:
            old_dir = os.environ.get("DATA_DIR")
            os.environ["DATA_DIR"] = td
            try:
                sys.modules.pop("bot", None)
                import bot  # noqa: E402

                self.assertEqual(bot.una_agent.soul_kind, "una")
                self.assertEqual(bot.eva_agent.soul_kind, "eva")
                self.assertEqual(bot.una_agent.news_time_str, "")
                # P0-6: 未配置或空 DATA_DIR 时默认落盘至项目同级 data/（不再强建 /opt/studybot/data）
                self.assertEqual(bot._resolve_data_dir(""), Path(bot.__file__).resolve().parent / "data")
                self.assertEqual(bot._resolve_data_dir("   "), Path(bot.__file__).resolve().parent / "data")
                self.assertEqual(bot._resolve_data_dir(td), Path(td))
                # P2-4c: _parse_int_set 拒绝 --123 与 Unicode 上标数字 ²，EVA_NEWS_TIME=no 正确关闭早报
                self.assertEqual(bot._parse_int_set("--123, 42, -100, ²"), {42, -100})
                self.assertIsNone(bot._parse_int_opt("--99"))
                self.assertIsNone(bot._parse_int_opt("²"))
                no_news_agent = core.SoulAgent(
                    soul_kind="eva",
                    name="Eva",
                    sister_name="Una",
                    user_nickname="测试者",
                    extra_persona="",
                    rag=MemoryRAGStore(Path(td) / "no_news.db", bot_name="Eva", user_nickname="测试者"),
                    sister_rag=None,
                    state_file=Path(td) / "no_news.json",
                    llm_model="deepseek-flash",
                    safe_chat_completion=AsyncMock(),
                    api_guard=core.ApiSafetyGuard(),
                    tavily_key="",
                    ai_news_feeds=[],
                    deal_rss_feeds=[],
                    deal_keywords=[],
                    news_time_str="no",
                )
                self.assertEqual(no_news_agent.news_time_str, "")

                # P1-10a: safe_chat_completion 遇空 choices 必须记入 api_guard 错误并抛异常（不绕过熔断）
                async def _check_empty_choices():
                    before_errs = bot.api_guard.consecutive_errors
                    with patch.object(
                        bot.llm_client.chat.completions,
                        "create",
                        AsyncMock(return_value=types.SimpleNamespace(choices=[])),
                    ):
                        with self.assertRaises(RuntimeError):
                            await bot.safe_chat_completion(model="test", messages=[])
                    self.assertEqual(bot.api_guard.consecutive_errors, before_errs + 1)
                    bot.api_guard.record_success()

                asyncio.run(_check_empty_choices())

                # P1-10b: chat() 遇非 dict tool_calls.arguments ("null"/"[]") 与工具异常不崩盘
                async def _check_bad_tool_args():
                    rag_t = MemoryRAGStore(Path(td) / "tool_err.db", bot_name="Eva", user_nickname="测试者")
                    mock_llm = AsyncMock(
                        side_effect=[
                            _fake_llm_resp(
                                "",
                                tool_calls=[
                                    types.SimpleNamespace(
                                        id="tc_bad",
                                        function=types.SimpleNamespace(name="save_memory", arguments="null"),
                                    ),
                                    types.SimpleNamespace(
                                        id="tc_boom",
                                        function=types.SimpleNamespace(name="web_search", arguments='{"query": "test"}'),
                                    ),
                                ],
                            ),
                            _fake_llm_resp("虽然刚才工具出了点小状况，但我已经正常接住了。"),
                        ]
                    )
                    ag = core.SoulAgent(
                        soul_kind="eva",
                        name="Eva",
                        sister_name="Una",
                        user_nickname="测试者",
                        extra_persona="",
                        rag=rag_t,
                        sister_rag=None,
                        state_file=Path(td) / "tool_err.json",
                        llm_model="deepseek-flash",
                        safe_chat_completion=mock_llm,
                        api_guard=core.ApiSafetyGuard(),
                        tavily_key="",
                        ai_news_feeds=[],
                        deal_rss_feeds=[],
                        deal_keywords=[],
                    )
                    with patch.object(core, "web_search", AsyncMock(side_effect=RuntimeError("network down"))):
                        ans = await ag.chat("tg:77", "帮我查一下")
                    self.assertIn("正常接住了", ans)

                asyncio.run(_check_bad_tool_args())
            finally:
                if old_dir is None:
                    os.environ.pop("DATA_DIR", None)
                else:
                    os.environ["DATA_DIR"] = old_dir


if __name__ == "__main__":
    unittest.main()
