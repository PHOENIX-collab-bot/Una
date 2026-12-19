import asyncio
import datetime
import io
import json
import os
import sys
import tempfile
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

        async def _run():
            fake_items = news_digest.parse_feed_xml(rss_xml, "forum")
            with patch.object(news_digest, "fetch_rss_sources", AsyncMock(return_value=fake_items)):
                deals = await news_digest.collect_deals(["https://forum.example/rss"], ["免费", "羊毛"])
            self.assertEqual(len(deals), 1)
            self.assertIn("免费送 API", deals[0]["title"])

        asyncio.run(_run())


class TestCoreAndSoulAgent(unittest.TestCase):
    def test_sanitizers_ssrf_media_and_guard(self):
        qq_out = core.sanitize_for_qq("### **标题** `code` https://example.com/a [点我](https://a.com)")
        self.assertNotIn("https://", qq_out)
        self.assertNotIn("**", qq_out)
        self.assertNotIn("###", qq_out)

        self.assertTrue(core.is_safe_public_url("https://github.com/PHOENIX-collab-bot/Una"))
        self.assertFalse(core.is_safe_public_url("http://127.0.0.1:8787/admin"))
        self.assertFalse(core.is_safe_public_url("http://192.168.1.1/"))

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
                eva.state["cat_plan"] = {"date": "2026-12-13", "will_drop": True, "minute_of_day": 14 * 60, "done": False}
                with patch.object(wild_modes, "forage_one_curio", AsyncMock(return_value=fake_curio2)):
                    self.assertTrue(await wild_modes.maybe_run_cat_tick(eva, "tg:42", _push, t_day))
                    self.assertFalse(await wild_modes.maybe_run_cat_tick(eva, "tg:42", _push, t_day))
                self.assertEqual(len(pushed), 1)
                self.assertIn("随机空降", pushed[0])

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
                iso_y, iso_w, _ = t_eve.isocalendar()
                eva.state["ambush_plan"] = {
                    "week": f"{iso_y}-W{iso_w:02d}",
                    "weekday": t_eve.weekday(),
                    "minute_of_day": 19 * 60,
                    "done": False,
                }
                with patch.object(core, "web_search", AsyncMock(return_value="[1] Context switching cost")):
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

    def test_interview_full_lifecycle_red_flags_voice_hint_drill_pivot_and_weakness_loop(self):
        async def _run():
            with tempfile.TemporaryDirectory() as td:
                td_path = Path(td)
                una_rag = MemoryRAGStore(td_path / "memories.db", bot_name="Una", user_nickname="测试者")
                eva_rag = MemoryRAGStore(td_path / "eva_memories.db", bot_name="Eva", user_nickname="测试者")

                # 预置一条历史未攻克弱点，用于验证复查与攻克后自动消号
                old_w = eva_rag.save_memory(
                    "tg:42",
                    "面试弱点：分布式锁续期与时钟漂移边界讲不清",
                    importance=4,
                    category="目标与计划",
                    tags=["面试弱点", "错题本"],
                    source=interview_mode.WEAKNESS_SOURCE,
                )
                old_wid = int(old_w["id"])

                llm_mock = AsyncMock(
                    side_effect=[
                        # 1. 上传 resume.docx 自动建档 + 红旗预审
                        _fake_llm_resp(
                            json.dumps(
                                {
                                    "resume_card": "AI 后端工程师，主导双魂伴侣引擎与高并发检索服务",
                                    "red_flags": ["只写 QPS 提升 3 倍未写压测基线", "未说明容灾降级策略"],
                                    "eva_roast": "啧，简历里居然敢写 QPS 翻三倍还不给基线和机器规格？面试官第一刀就劈死你。赶紧发 /interview 开烤。",
                                },
                                ensure_ascii=False,
                            )
                        ),
                        # 2. /interview jd 抓取链接入档
                        _fake_llm_resp(
                            json.dumps(
                                {
                                    "jd_card": "高级 AI Agent 后端，重系统稳定性、延迟优化与线上排障",
                                    "eva_comment": "这 JD 写一堆花活，核心就卡你高并发稳态和真实线上排障深度。发 /interview 开考。",
                                },
                                ensure_ascii=False,
                            )
                        ),
                        # 3. 第 1 轮开考（直击历史弱点）
                        _fake_llm_resp(
                            json.dumps(
                                {
                                    "domain": "AI后端工程",
                                    "dimension": "旧弱点复查",
                                    "target_weakness_id": old_wid,
                                    "question": "上次问你分布式锁续期就支支吾吾。今天直接讲：看门狗续期期间发生 GC STW 导致锁提前过期，你怎么防双写脏数据？",
                                },
                                ensure_ascii=False,
                            )
                        ),
                        # 4. 第 2 轮（收到语音口述 -> 原地深挖 drill_streak=1）
                        _fake_llm_resp(
                            json.dumps(
                                {
                                    "action": "drill",
                                    "dimension": "旧弱点复查",
                                    "spotted_flaw": "只提了 fencing token 没说下游存储如何校验",
                                    "strong_point": "知道引入单调递增令牌",
                                    "voice_note": "开头铺垫略长，建议先给结论再展开",
                                    "conquered_weakness_id": None,
                                    "next_weakness_id": None,
                                    "reply": "少拿名词糊弄本小姐！光发 fencing token 有屁用，下游 DB 如果不支持条件 CAS 写入你怎么挡住延迟到达的旧写请求？",
                                },
                                ensure_ascii=False,
                            )
                        ),
                        # 5. /hint -> Una 场边悄悄递小纸条（不消耗轮数）
                        _fake_llm_resp("Una 悄悄提醒你：Eva 在卡的是存储层原子校验闭环。可以从乐观锁版本号和幂等唯一键两个落地点切入哦。"),
                        # 6. 第 3 轮（第 2 次原地深挖 drill_streak=2，且判定旧弱点已答透攻克）
                        _fake_llm_resp(
                            json.dumps(
                                {
                                    "action": "drill",
                                    "dimension": "旧弱点复查",
                                    "spotted_flaw": "",
                                    "strong_point": "完整闭环了 fencing token + DB 乐观锁版本校验",
                                    "voice_note": "",
                                    "conquered_weakness_id": old_wid,
                                    "next_weakness_id": None,
                                    "reply": "行吧，勉强把存储层闭环圆上了。那追问最后一层：如果下游是第三方无版本接口，你又怎么保证幂等？",
                                },
                                ensure_ascii=False,
                            )
                        ),
                        # 7. 第 4 轮（模型就算想继续 drill，状态机因 drill_streak>=2 强制切维 pivot！）
                        _fake_llm_resp(
                            json.dumps(
                                {
                                    "action": "drill",
                                    "dimension": "简历红旗深挖",
                                    "spotted_flaw": "压测基线描述模糊",
                                    "strong_point": "",
                                    "voice_note": "",
                                    "conquered_weakness_id": None,
                                    "next_weakness_id": None,
                                    "reply": "切到你简历里那个 QPS 提升 3 倍的项目：优化前后的 P99、并发连接数和瓶颈火焰图分别是什么？",
                                },
                                ensure_ascii=False,
                            )
                        ),
                        # 8. /next 跳过 -> 第 5 轮切新维度
                        _fake_llm_resp(
                            json.dumps(
                                {
                                    "action": "pivot",
                                    "dimension": "RAG延迟优化",
                                    "spotted_flaw": "简历数据题直接弃权",
                                    "strong_point": "",
                                    "voice_note": "",
                                    "conquered_weakness_id": None,
                                    "next_weakness_id": None,
                                    "reply": "简历自己写的数据都敢跳过？记你一笔。换题：RAG 召回首字延迟超过 3 秒怎么拆解定位和压到 1 秒内？",
                                },
                                ensure_ascii=False,
                            )
                        ),
                        # 9. 第 6 轮最终追问
                        _fake_llm_resp(
                            json.dumps(
                                {
                                    "action": "pivot",
                                    "dimension": "STAR行为面",
                                    "spotted_flaw": "",
                                    "strong_point": "拆解了检索并行与流式输出",
                                    "voice_note": "",
                                    "conquered_weakness_id": None,
                                    "next_weakness_id": None,
                                    "reply": "最后一题：讲一次你和团队架构意见严重冲突并最终推动落地的真实经历，不许讲假大空套话。",
                                },
                                ensure_ascii=False,
                            )
                        ),
                        # 10. 第 6 轮答完 -> Una 冷血 Hiring Bar 终审（消号旧弱点 + 写入新弱点）
                        _fake_llm_resp(
                            json.dumps(
                                {
                                    "verdict_text": (
                                        "Hiring Bar 评级：Lean Hire（76/100：专业深度 21/25、量化证据 14/25、结构表达 20/25、抗压真实度 21/25）。\n"
                                        "口述表达体检：第 1 轮语音回答开场铺垫偏长，建议坚持结论先行。\n"
                                        "致命失分点：简历里的 QPS 3 倍提升竟然直接跳过，真实面试中这属于一票否决级红旗。\n"
                                        "高分话术改写范例：优化前单机 200 QPS、P99 480ms，通过定位 JSON 序列化与索引瓶颈，压测稳定在 620 QPS、P99 110ms。"
                                    ),
                                    "new_weaknesses": ["简历核心项目的压测基线与量化指标必须脱口而出"],
                                    "conquered_weakness_ids": [old_wid],
                                },
                                ensure_ascii=False,
                            )
                        ),
                        # 11. 再次开考 + 答一轮 + 提前 /stop 交卷
                        _fake_llm_resp(
                            json.dumps(
                                {
                                    "domain": "技术面",
                                    "dimension": "系统设计",
                                    "target_weakness_id": None,
                                    "question": "设计一个秒杀库存扣减服务，怎么防超卖又防 Redis 热点打挂？",
                                },
                                ensure_ascii=False,
                            )
                        ),
                        _fake_llm_resp(
                            json.dumps(
                                {
                                    "action": "drill",
                                    "dimension": "系统设计",
                                    "spotted_flaw": "没提热点 key 分片与异步落库失败补偿",
                                    "strong_point": "",
                                    "voice_note": "",
                                    "conquered_weakness_id": None,
                                    "next_weakness_id": None,
                                    "reply": "单 key Lua 碰到十万并发热点照样把单分片打满，异步落库失败丢单怎么赔？",
                                },
                                ensure_ascii=False,
                            )
                        ),
                        _fake_llm_resp(
                            json.dumps(
                                {
                                    "verdict_text": "Hiring Bar 评级：Lean No Hire（58/100）。提前交卷，未展开分片库存设计。",
                                    "new_weaknesses": [],
                                    "conquered_weakness_ids": [],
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
                )
                una = core.SoulAgent(
                    soul_kind="una",
                    name="Una",
                    sister_name="Eva",
                    user_nickname="测试者",
                    extra_persona="",
                    rag=una_rag,
                    sister_rag=eva_rag,
                    state_file=td_path / "una_state.json",
                    llm_model="deepseek-flash",
                    safe_chat_completion=AsyncMock(),
                    api_guard=core.ApiSafetyGuard(),
                    tavily_key="",
                    ai_news_feeds=[],
                    deal_rss_feeds=[],
                    deal_keywords=[],
                )

                # QQ 端 Una 不承载面试拷打，给出温柔引导
                una_msg = await una.handle_message("qq:1", "/interview")
                self.assertIn("Telegram", una_msg)

                # 1. 直接发 .docx 简历文档（无文字）自动触发简历建档 + Eva 红旗预审
                docx_bytes = self._make_sample_docx(["个人简历：主导 AI 后端服务，QPS 提升 3 倍"])
                roast = await eva.handle_message(
                    "tg:42", "", documents=[("my_resume.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document", docx_bytes)]
                )
                self.assertIn("红旗雷区预审", roast)
                self.assertEqual(len(eva.state["interview_profiles"]["tg:42"]["red_flags"]), 2)

                # 2. /interview jd 贴链接自动抓取
                with patch.object(core, "read_url", AsyncMock(return_value="【网页正文】招聘高级 AI Agent 后端工程师")):
                    jd_reply = await eva.handle_message("tg:42", "/interview jd https://example.com/jd/1")
                self.assertIn("目标 JD 已入档", jd_reply)

                # 查看档案包含红旗与旧弱点
                prof_txt = await eva.handle_message("tg:42", "/interview profile")
                self.assertIn("QPS 提升 3 倍", prof_txt)
                self.assertIn("分布式锁续期", prof_txt)

                # 3. 启动 6 轮面试
                q1 = await eva.handle_message("tg:42", "/interview")
                self.assertIn("第 1/6 轮", q1)
                self.assertIsNotNone(interview_mode.get_active_interview(eva, "tg:42"))

                # 第 1 轮直接用语音口述作答（验证不被绕过到 chat()！）
                q2 = await eva.handle_message("tg:42", "", voice_transcripts=["呃这个我觉得可以加一个 fencing token 吧"])
                self.assertIn("第 2/6 轮 · 原地深挖", q2)
                self.assertEqual(interview_mode.get_active_interview(eva, "tg:42")["voice_rounds"], 1)

                # 中途找 Una 递小纸条（不消耗轮数）
                hint_txt = await eva.handle_message("tg:42", "/hint")
                self.assertIn("小纸条", hint_txt)
                self.assertEqual(interview_mode.get_active_interview(eva, "tg:42")["round"], 2)
                self.assertEqual(interview_mode.get_active_interview(eva, "tg:42")["scratchpad"]["hints_used"], 1)

                # 第 2 轮文字回答 -> 第 3 轮原地深挖
                q3 = await eva.handle_message("tg:42", "数据库用 version 乐观锁原子校验 token 递增")
                self.assertIn("第 3/6 轮 · 原地深挖", q3)

                # 第 3 轮答完 -> drill_streak 已达 2，强制切维 pivot！
                q4 = await eva.handle_message("tg:42", "外部无版本接口通过本地幂等事务表+唯一请求号去重")
                self.assertIn("第 4/6 轮 · 切维追击", q4)
                self.assertEqual(interview_mode.get_active_interview(eva, "tg:42")["drill_streak"], 0)

                # 第 4 轮 /next 跳过 -> 第 5 轮
                q5 = await eva.handle_message("tg:42", "/next")
                self.assertIn("第 5/6 轮", q5)
                self.assertEqual(interview_mode.get_active_interview(eva, "tg:42")["scratchpad"]["skips_used"], 1)

                # 第 5 轮作答 -> 第 6 轮
                q6 = await eva.handle_message("tg:42", "并行召回+重排裁剪+流式首字输出把延迟压到 900ms")
                self.assertIn("第 6/6 轮", q6)

                # 第 6 轮作答 -> 自动触发 Una Hiring Bar 终审 + 弱点闭环
                verdict = await eva.handle_message("tg:42", "在存储选型上我用压测数据说服团队放弃过度分布式方案")
                self.assertIn("Una Hiring Bar 终审报告", verdict)
                self.assertIn("Lean Hire", verdict)
                self.assertIn("已攻克并从错题本消号", verdict)
                self.assertIn("已记入面试弱点错题本", verdict)
                self.assertIsNone(interview_mode.get_active_interview(eva, "tg:42"))

                # 验证 SQLite 弱点库：旧弱点已删、新弱点已存
                rem_w = eva_rag.get_memories_by_source("tg:42", interview_mode.WEAKNESS_SOURCE)
                self.assertEqual(len(rem_w), 1)
                self.assertIn("压测基线", rem_w[0]["content"])

                # 提前 /stop 交卷 & TTL 过期自动释放
                await eva.handle_message("tg:42", "/interview 秒杀系统")
                await eva.handle_message("tg:42", "先用 Redis Lua 原子扣减再异步落库")
                early = await eva.handle_message("tg:42", "/stop")
                self.assertIn("Una Hiring Bar 终审报告", early)
                self.assertIsNone(interview_mode.get_active_interview(eva, "tg:42"))

                eva.state["active_interview"]["tg:42"] = {"focus": "stale", "round": 1, "updated_at": 1.0}
                self.assertIsNone(interview_mode.get_active_interview(eva, "tg:42"))

                # /interview reset 只清档案不动错题本
                reset_msg = await eva.handle_message("tg:42", "/interview reset")
                self.assertIn("撕干净", reset_msg)
                self.assertNotIn("tg:42", eva.state["interview_profiles"])
                self.assertEqual(len(eva_rag.get_memories_by_source("tg:42", interview_mode.WEAKNESS_SOURCE)), 1)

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
            finally:
                if old_dir is None:
                    os.environ.pop("DATA_DIR", None)
                else:
                    os.environ["DATA_DIR"] = old_dir


if __name__ == "__main__":
    unittest.main()
