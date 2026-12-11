import asyncio
import importlib.util
import os
import pathlib
import sys
import tempfile
import types
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from memory_rag import MemoryRAGStore


def _install_bot_stubs():
    """为离线 CI/本地单元测试提供轻量级依赖桩（无需真实网络或外部 SDK）"""
    stubs = {}

    botpy_mod = types.ModuleType("botpy")

    class DummyClient:
        def __init__(self, *args, **kwargs):
            pass

    botpy_mod.Client = DummyClient
    botpy_mod.Intents = lambda **kwargs: kwargs
    stubs["botpy"] = botpy_mod

    msg_mod = types.ModuleType("botpy.message")

    class FakeAuthor:
        __slots__ = ("user_openid",)

        def __init__(self, uid):
            self.user_openid = uid

    class FakeC2CMessage:
        """刻意使用 __slots__ 严格还原真实 qq-botpy 行为，防止属性注入回归"""

        __slots__ = ("_api", "id", "content", "attachments", "author")

        class _Attachments:
            __slots__ = ("content_type", "filename", "url")

            def __init__(self, data):
                self.content_type = data.get("content_type")
                self.filename = data.get("filename")
                self.url = data.get("url")

        def __init__(self, api, event_id, data):
            self._api = api
            self.id = data.get("id", "m1")
            self.content = data.get("content", "")
            self.author = FakeAuthor(data.get("author", {}).get("user_openid", "u_test"))
            self.attachments = [self._Attachments(a) for a in data.get("attachments", [])]

    msg_mod.C2CMessage = FakeC2CMessage
    stubs["botpy.message"] = msg_mod

    httpx_mod = types.ModuleType("httpx")

    class FakeAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

    httpx_mod.AsyncClient = FakeAsyncClient
    stubs["httpx"] = httpx_mod

    dotenv_mod = types.ModuleType("dotenv")
    dotenv_mod.load_dotenv = lambda: None
    stubs["dotenv"] = dotenv_mod

    openai_mod = types.ModuleType("openai")
    openai_mod.AsyncOpenAI = lambda **kwargs: object()
    stubs["openai"] = openai_mod

    return stubs


def _load_bot_namespace(data_dir: pathlib.Path) -> dict:
    saved_env = {}
    env_keys = (
        "LLM_BASE_URL",
        "LLM_MODEL",
        "ASR_API_URL",
        "ASR_API_KEY",
        "BOT_NAME",
        "USER_NICKNAME",
        "CHECK_INTERVAL_MIN",
        "API_MAX_CALLS_PER_MIN",
        "API_MAX_CALLS_PER_DAY",
        "DATA_DIR",
        "TELEGRAM_BOT_TOKEN",
        "TELEGRAM_ALLOWED_USER_IDS",
        "TELEGRAM_PUSH_CHAT_ID",
        "EVA_NAME",
        "EVA_USER_NICKNAME",
        "EVA_NEWS_TIME",
        "EVA_CHECKIN_TIME",
        "DEAL_EMAIL_ENABLED",
        "SMTP_USER",
        "SMTP_PASS",
    )
    for k in env_keys:
        saved_env[k] = os.environ.pop(k, None)
    os.environ["DATA_DIR"] = str(data_dir)

    stubs = _install_bot_stubs()
    saved_mods = {k: sys.modules.get(k) for k in stubs}
    sys.modules.update(stubs)

    try:
        src = (REPO_ROOT / "bot.py").read_text(encoding="utf-8")
        ns: dict = {"__name__": "bot_test_module", "__file__": str(REPO_ROOT / "bot.py")}
        exec(compile(src, str(REPO_ROOT / "bot.py"), "exec"), ns)
        ns["_FakeC2CMessage"] = stubs["botpy.message"].C2CMessage
        return ns
    finally:
        for k, prev in saved_mods.items():
            if prev is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = prev
        for k, prev in saved_env.items():
            if prev is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = prev


class TestMemoryRAGStore(unittest.TestCase):
    def test_fts5_rag_migration_recall_and_cleanup(self):
        with tempfile.TemporaryDirectory() as td:
            db_path = pathlib.Path(td) / "memories.db"
            rag = MemoryRAGStore(db_path, bot_name="Una", user_nickname="测试用户")
            self.assertTrue(rag.fts_enabled)

            legacy = {
                "core_memories": {
                    "u1": [
                        {
                            "content": "约定今年一起完成独立开源项目",
                            "importance": 5,
                            "category": "约定与羁绊",
                            "feeling": "Una 很期待那一天的到来",
                            "date": "2026-11-26",
                            "ts": 1700000000,
                        }
                    ]
                },
                "notes": {"u1": ["喜欢喝冰美式"]},
            }
            self.assertEqual(rag.migrate_from_legacy_json(legacy), 2)
            self.assertEqual(rag.migrate_from_legacy_json(legacy), 0)

            r_hok = rag.save_memory(
                "u1",
                "计划年底去北海道看雪",
                importance=3,
                category="目标与计划",
                feeling="想一起看雪",
                tags=["旅行", "日本", "滑雪", "度假"],
                custom_ts=1700000100,
            )
            r_cat = rag.save_memory(
                "u1",
                "家里养了一只橘猫叫年糕",
                importance=3,
                category="偏好与习惯",
                feeling="年糕一定很粘人",
                tags=["宠物", "猫咪", "橘猫"],
                custom_ts=1700000101,
            )

            # 插入 14 条语义互不相同的高星记忆，使北海道与橘猫滑出常驻前 12 名
            high_topics = [
                "今年要完成独立开发产品正式上线",
                "承诺每周至少早睡三次绝不熬夜",
                "最看重真诚和彼此信任的长期关系",
                "去年夏天独自克服了重大项目难关",
                "一直梦想拥有安静舒适的个人工作室",
                "习惯在深夜听钢琴曲整理一天思绪",
                "坚持每天睡前写技术复盘笔记",
                "希望明年带家人去海边悠闲休假",
                "对极简美学桌面布置有强烈偏爱",
                "早餐喜欢喝热拿铁配现烤牛角包",
                "正在系统深入研究分布式存储引擎",
                "曾约定遇到情绪低谷绝不独自硬扛",
                "对复古机械表和胶片摄影非常着迷",
                "周末喜欢去独立书店安静读半天书",
            ]
            for i, tp in enumerate(high_topics):
                rag.save_memory(
                    "u1",
                    tp,
                    importance=5,
                    category="重要经历",
                    feeling=f"心声{i}",
                    custom_ts=1700001000 + i,
                )

            self.assertEqual(rag.count_memories("u1"), 18)
            resident_ids = {m["id"] for m in rag.get_resident_memories("u1", limit=12)}
            self.assertNotIn(r_hok["id"], resident_ids)
            self.assertNotIn(r_cat["id"], resident_ids)

            # 跨词标签联想：未提“北海道”，仅提“旅行”也能召回
            hits_trip = rag.search_memories(
                "u1", "冬天好想出去旅行散心呀", limit=6, exclude_ids=resident_ids, strict_gate=True
            )
            self.assertTrue(any(m["id"] == r_hok["id"] for m in hits_trip))

            # 带语气助词的 2 字中文名词召回（“橘猫呢”）
            hits_cat = rag.search_memories(
                "u1", "橘猫呢最近乖不乖", limit=6, exclude_ids=resident_ids, strict_gate=True
            )
            self.assertTrue(any(m["id"] == r_cat["id"] for m in hits_cat))

            # 寒暄降噪：普通问候不应误召回
            for casual in ("早安 Una", "今天有点困", "哈哈好的谢谢"):
                self.assertEqual(
                    len(rag.search_memories("u1", casual, limit=6, exclude_ids=resident_ids, strict_gate=True)),
                    0,
                )

            # 去重合并 tags + 锁死 + 删除清理 FTS
            rag.save_memory("u1", "计划年底去北海道看雪！", importance=4, category="目标与计划", feeling="更新", tags=["温泉"])
            self.assertEqual(rag.count_memories("u1"), 18)
            self.assertTrue(rag.toggle_pin("u1", r_hok["id"])["pinned"])
            self.assertIsNotNone(rag.delete_memory("u1", r_cat["id"]))
            self.assertEqual(rag.count_memories("u1"), 17)
            self.assertFalse(any(m["id"] == r_cat["id"] for m in rag.search_memories("u1", "橘猫", strict_gate=False)))


class TestBotCoreAndSafety(unittest.TestCase):
    def test_defaults_multimodal_slots_voice_and_circuit_breaker(self):
        with tempfile.TemporaryDirectory() as td:
            ns = _load_bot_namespace(pathlib.Path(td) / "botdata")

            self.assertEqual(ns["LLM_BASE_URL"], "https://api.deepseek.com")
            self.assertEqual(ns["LLM_MODEL"], "deepseek-flash")
            self.assertEqual(ns["ASR_API_URL"], "https://api.deepseek.com/v1/tools/asr")
            self.assertEqual(ns["CHECK_INTERVAL_MIN"], 240)
            self.assertEqual(len(ns["BOT_TOOLS"]), 5)

            # 图片与音频魔数识别
            self.assertEqual(ns["detect_image_mime"](b"\x89PNG\r\n\x1a\nxxxx"), "image/png")
            self.assertEqual(ns["detect_image_mime"](b"\xff\xd8\xff\xe0xxxx"), "image/jpeg")
            self.assertEqual(ns["detect_asr_audio_format"](b"RIFF\x24\x00\x00\x00WAVEfmt "), ("voice.wav", "audio/wav"))
            self.assertEqual(ns["detect_asr_audio_format"](b"OggS\x00\x02xxxx"), ("voice.ogg", "audio/ogg"))
            self.assertTrue(ns["is_silk_audio"](b"\x02#!SILK_V3xxxx"))

            # DSML & URL 清洗
            cleaned = ns["sanitize_for_qq"]("**标题** <｜DSML｜ calls>x</｜DSML｜ calls> https://example.com")
            self.assertNotIn("DSML", cleaned)
            self.assertNotIn("https://", cleaned)
            self.assertNotIn("**", cleaned)

            # 严格 __slots__ 语音消息 + 重放去重 + ASR 失败回退 QQ asr_refer_text
            FakeC2CMessage = ns["_FakeC2CMessage"]

            class FakeAPI:
                def __init__(self):
                    self.sent = []

                async def post_c2c_message(self, **kwargs):
                    self.sent.append(kwargs)

            api = FakeAPI()
            msg = FakeC2CMessage(
                api,
                "evt1",
                {
                    "id": "msg_001",
                    "content": "",
                    "author": {"user_openid": "u_demo"},
                    "attachments": [
                        {
                            "content_type": "voice",
                            "filename": "v.silk",
                            "url": "https://cdn.example.com/v.silk",
                            "voice_wav_url": "https://cdn.example.com/v.wav",
                            "asr_refer_text": "QQ兜底文本",
                        }
                    ],
                },
            )
            atts = ns["get_message_attachments"](msg)
            self.assertEqual(atts[0]["voice_wav_url"], "https://cdn.example.com/v.wav")

            async def run_async_checks():
                async def fake_dl(client, url, max_bytes):
                    return b"RIFF\x24\x00\x00\x00WAVEfmt 1234"

                async def fake_asr_err(client, audio_bytes, fn, mime):
                    raise RuntimeError("asr timeout")

                captured = {}

                async def fake_chat(uid, text, image_data_urls=None, is_voice=False):
                    captured.update({"uid": uid, "text": text, "is_voice": is_voice})
                    return "Una 听清啦！"

                ns["_stream_download_bytes"] = fake_dl
                ns["transcribe_audio_deepseek"] = fake_asr_err
                ns["chat_with_companion"] = fake_chat

                bot_client = ns["CompanionBotClient"]()
                await bot_client.on_c2c_message_create(msg)
                self.assertEqual(len(api.sent), 1)
                self.assertTrue(captured["is_voice"])
                self.assertEqual(captured["text"], "QQ兜底文本")
                self.assertNotIn("msg_001", ns["RAW_ATTACHMENTS_CACHE"])

                # 同一 msg_id 重放必须去重跳过
                await bot_client.on_c2c_message_create(msg)
                self.assertEqual(len(api.sent), 1)

                # 指令烟雾测试
                r_note = await bot_client.handle_message("u_demo", "/记住 喜欢喝拿铁")
                self.assertIn("永久加锁", r_note)
                r_mem = await bot_client.handle_message("u_demo", "/记忆")
                self.assertIn("喜欢喝拿铁", r_mem)
                r_rec = await bot_client.handle_message("u_demo", "/回忆 拿铁")
                self.assertIn("喜欢喝拿铁", r_rec)

            asyncio.run(run_async_checks())

            # 熔断与频控检查
            guard = ns["ApiSafetyGuard"]()
            for i in range(5):
                ok, _ = guard.check_allowed("LLM")
                self.assertTrue(ok)
                guard.record_error(RuntimeError(f"err {i}"))
            ok_after, reason = guard.check_allowed("LLM")
            self.assertFalse(ok_after)
            self.assertIn("熔断保护", reason)

            # 羊毛筛选防空邮件逻辑检查（NONE / 负面语义不发邮件，KEEP 仅保留精选）
            sample_deals = [
                {"source": "v2ex", "title": "求推荐免费 API", "link": "https://a.test/1", "desc": "水帖"},
                {"source": "nodeseek", "title": "黑五 5 折 VPS", "link": "https://a.test/2", "desc": "年付 $10"},
                {"source": "linux.do", "title": "官方送 $50 Token 额度", "link": "https://a.test/3", "desc": "限时活动"},
            ]
            has1, _, sel1 = ns["parse_deals_selection"]("NONE", sample_deals)
            self.assertFalse(has1)
            self.assertEqual(sel1, [])

            has2, _, sel2 = ns["parse_deals_selection"]("这一轮暂时没看到特别划算的消息呢", sample_deals)
            self.assertFalse(has2)
            self.assertEqual(sel2, [])

            has3, body3, sel3 = ns["parse_deals_selection"]("KEEP: 2, 3\n这两条挺划算的，VPS 年付只要 10 刀。", sample_deals)
            self.assertTrue(has3)
            self.assertEqual([d["title"] for d in sel3], ["黑五 5 折 VPS", "官方送 $50 Token 额度"])
            self.assertNotIn("KEEP:", body3)

            # 人格规则检查：严禁机械煽情收尾 + 忠于原著“好了，站起来吧”
            sys_prompt = ns["build_companion_system_prompt"]("u_demo")
            self.assertIn("严禁机械煽情收尾", sys_prompt)
            self.assertIn("好了，站起来吧", sys_prompt)
            self.assertNotIn("靠在Una身边喘口气", sys_prompt)

    def test_hardening_atomic_json_env_reset_and_patrol_retry(self):
        with tempfile.TemporaryDirectory() as td:
            data_dir = pathlib.Path(td) / "hardened"
            ns = _load_bot_namespace(data_dir)

            # Direct _env_int test with empty / invalid / missing env vars
            os.environ["TEST_ENV_EMPTY"] = ""
            os.environ["TEST_ENV_BAD"] = "abc"
            try:
                self.assertEqual(ns["_env_int"]("TEST_ENV_EMPTY", 180, 10), 180)
                self.assertEqual(ns["_env_int"]("TEST_ENV_BAD", 20, 5), 20)
                self.assertEqual(ns["_env_int"]("TEST_ENV_MISSING", 300, 50), 300)
            finally:
                os.environ.pop("TEST_ENV_EMPTY", None)
                os.environ.pop("TEST_ENV_BAD", None)

            # Atomic save_json: valid content and zero *.tmp residue
            target_json = data_dir / "nested" / "sample.json"
            ns["save_json"](target_json, {"ok": True, "items": ["Una"]})
            self.assertEqual(ns["load_json"](target_json, {}), {"ok": True, "items": ["Una"]})
            self.assertEqual(list(target_json.parent.glob("*.tmp")), [])

            # /清空 and /重置 both clear short-term history while preserving SQLite memories
            ns["memory_rag"].save_memory("u_clear", "喜欢喝冰美式", importance=5, category="偏好与习惯", feeling="记住啦")
            ns["save_turn"]("u_clear", "hi", "hello")
            self.assertEqual(len(ns["memory_store"]["history"]["u_clear"]), 2)

            bot_client = ns["CompanionBotClient"]()

            async def run_clear_and_patrol():
                await bot_client.handle_message("u_clear", "/清空")
                self.assertNotIn("u_clear", ns["memory_store"]["history"])
                self.assertEqual(ns["memory_rag"].count_memories("u_clear"), 1)

                ns["save_turn"]("u_clear", "hi2", "hello2")
                await bot_client.handle_message("u_clear", "/重置")
                self.assertNotIn("u_clear", ns["memory_store"]["history"])
                self.assertEqual(ns["memory_rag"].count_memories("u_clear"), 1)

                # patrol_deals: AI failure must NOT persist seen_deals.json
                deal_link = "https://example.test/deal-black-friday"
                ns["DEAL_KEYWORDS"] = ["vps"]

                async def fake_feeds():
                    return [{"source": "test", "title": "Black Friday VPS", "link": deal_link, "desc": "cheap vps"}]

                async def fake_sum_err(deals):
                    raise RuntimeError("boom")

                ns["fetch_all_feeds"] = fake_feeds
                ns["summarize_deals_with_persona"] = fake_sum_err
                with self.assertRaises(RuntimeError):
                    await ns["patrol_deals"]()
                self.assertFalse(ns["SEEN_FILE"].exists())

                async def fake_sum_ok(deals):
                    return False, "全是水帖", []

                ns["summarize_deals_with_persona"] = fake_sum_ok
                _, cnt = await ns["patrol_deals"]()
                self.assertEqual(cnt, 0)
                self.assertTrue(ns["SEEN_FILE"].exists())
                self.assertIn(deal_link, ns["load_json"](ns["SEEN_FILE"], []))

            asyncio.run(run_clear_and_patrol())

    def test_eva_isolated_memory_sister_peeking_and_commands(self):
        with tempfile.TemporaryDirectory() as td:
            data_dir = pathlib.Path(td) / "twins"
            ns = _load_bot_namespace(data_dir)

            # 1. 物理隔离检查：Una 记忆在 memories.db，Eva 记忆在 eva_memories.db，互不污染
            una_rag = ns["memory_rag"]
            eva = ns["get_eva_service"]()
            self.assertNotEqual(una_rag.db_path, eva.eva_rag.db_path)

            una_rag.save_memory(
                "qq_owner",
                "约定忙完去海边看一次日落",
                importance=5,
                category="约定与羁绊",
                feeling="Una 会一直替他记着那片海",
                tags=["海边", "约定", "日落"],
            )
            eva.eva_rag.save_memory(
                "tg:999",
                "立下 Flag 明天前写完接口重构",
                importance=4,
                category="目标与计划",
                feeling="嘴上嫌弃他拖延，其实倒要看看这家伙明天能不能交出像样的代码",
                tags=["重构", "Flag", "代码"],
            )
            self.assertEqual(una_rag.count_memories("qq_owner"), 1)
            self.assertEqual(eva.eva_rag.count_memories("tg:999"), 1)
            self.assertEqual(una_rag.count_memories("tg:999"), 0)
            self.assertEqual(eva.eva_rag.count_memories("qq_owner"), 0)

            # 2. 双向只读偷看对方日记：提及对方名字必定触发，但绝不跨库写入
            eva_prompt = eva.build_eva_system_prompt("tg:999", query_text="我刚跟 Una 聊完")
            self.assertIn("海边看一次日落", eva_prompt)
            self.assertIn("永远不直球夸人", eva_prompt)
            self.assertIn("无缝混血融合", eva_prompt)
            self.assertEqual(eva.eva_rag.count_memories("tg:999"), 1)

            una_prompt = ns["build_companion_system_prompt"]("qq_owner", query_text="刚才 Eva 骂我了")
            self.assertIn("写完接口重构", una_prompt)
            self.assertEqual(una_rag.count_memories("qq_owner"), 1)

            # 3. 23:30 深夜复盘状态机 + /锐评 + /拷打 + /黑历史 + /状态
            captured_modes = []

            async def fake_llm(**kwargs):
                sys_msg = kwargs["messages"][0]["content"]
                captured_modes.append(sys_msg)
                msg_obj = types.SimpleNamespace(content="哼，勉强过了本小姐的最低审美基准线。", tool_calls=None)
                return types.SimpleNamespace(choices=[types.SimpleNamespace(message=msg_obj)])

            eva.safe_chat_completion = fake_llm

            async def run_eva_flows():
                checkin = await eva.build_nightly_checkin_prompt("tg:999")
                self.assertTrue(bool(checkin))
                self.assertIn("tg:999", eva.state["pending_checkin"])

                # 下一条回复自动进入 checkin_review 雷霆复盘模式并清除待复盘状态
                await eva.handle_message("tg:999", "今天把接口写完了一半")
                self.assertNotIn("tg:999", eva.state["pending_checkin"])
                self.assertIn("深夜雷霆日终复盘模式", captured_modes[-1])

                # /锐评
                await eva.handle_message("tg:999", "/锐评 我写了个纯静态网页")
                self.assertIn("大小姐雷霆锐评模式", captured_modes[-1])

                # /拷打 触发定时查岗任务
                await eva.handle_message("tg:999", "/拷打 写完单元测试 1")
                self.assertEqual(len(eva.active_whip_tasks), 1)
                for task in list(eva.active_whip_tasks):
                    task.cancel()

                # /黑历史 & /状态 & /记忆 & /清空
                ledger_reply = await eva.handle_message("tg:999", "/黑历史")
                self.assertTrue(bool(ledger_reply))
                status_reply = await eva.handle_message("tg:999", "/状态")
                self.assertIn("双生节点状态", status_reply)
                mem_reply = await eva.handle_message("tg:999", "/记忆")
                self.assertIn("写完接口重构", mem_reply)
                await eva.handle_message("tg:999", "/清空")
                self.assertNotIn("tg:999", eva.state["history"])
                self.assertEqual(eva.eva_rag.count_memories("tg:999"), 1)

                # /早报 参数预算校验（防止含思考链模型在长早报输出时触及 max_tokens 截断）
                import eva_service as eva_mod

                orig_daily = eva_mod.collect_daily_ai_news
                news_call_kwargs = {}

                async def fake_daily_news(feeds=None):
                    return [{"source": "HN", "title": "Agentic LLM", "link": "https://example.test/n1", "desc": "HN 300分"}]

                async def capture_news_llm(**kwargs):
                    news_call_kwargs.update(kwargs)
                    msg_obj = types.SimpleNamespace(content="一、测试早报完整输出\nhttps://example.test/n1", tool_calls=None)
                    return types.SimpleNamespace(choices=[types.SimpleNamespace(message=msg_obj, finish_reason="stop")])

                eva_mod.collect_daily_ai_news = fake_daily_news
                eva.safe_chat_completion = capture_news_llm
                try:
                    briefing = await eva.build_daily_news_briefing()
                    self.assertIn("https://example.test/n1", briefing)
                    self.assertGreaterEqual(news_call_kwargs.get("max_tokens", 0), 3000)
                    self.assertGreaterEqual(news_call_kwargs.get("timeout", 0), 60)
                finally:
                    eva_mod.collect_daily_ai_news = orig_daily

            asyncio.run(run_eva_flows())

    def test_telegram_security_auto_leave_multimodal_and_patrol_no_email(self):
        stubs = _install_bot_stubs()
        saved_mods = {k: sys.modules.get(k) for k in stubs}
        sys.modules.update(stubs)
        try:
            import eva_service as eva_mod
            from news_digest import parse_feed_xml
            from telegram_adapter import (
                TelegramBotAdapter,
                extract_forwarded_context,
                sanitize_for_telegram,
                split_telegram_chunks,
            )

            # RSS/Atom 解析 + Telegram 外链保留 & 长文切分
            sample_xml = """<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom">
                <entry><title>New Open-Source Agent Model</title><link href="https://example.test/agent"/><summary>Fast 7B reasoning agent</summary></entry>
            </feed>"""
            parsed = parse_feed_xml(sample_xml, "demo")
            self.assertEqual(len(parsed), 1)
            self.assertEqual(parsed[0]["link"], "https://example.test/agent")
            cleaned_tg = sanitize_for_telegram(
                "### 标题\n**加粗重点** 与 *斜体* 和 `code_block` [原文](https://example.test/foo_bar_baz)\n---\n> 引用一句"
            )
            self.assertIn("https://example.test/foo_bar_baz", cleaned_tg)
            self.assertIn("加粗重点", cleaned_tg)
            self.assertNotIn("**", cleaned_tg)
            self.assertNotIn("###", cleaned_tg)
            self.assertNotIn("`", cleaned_tg)
            self.assertNotIn("---", cleaned_tg)
            self.assertNotIn("](https://", cleaned_tg)
            self.assertGreaterEqual(len(split_telegram_chunks(("A" * 2500) + "\n\n" + ("B" * 2500), limit=3000)), 2)

            fwd = extract_forwarded_context(
                {
                    "forward_origin": {"type": "channel", "chat": {"title": "AI Daily"}},
                    "entities": [{"type": "text_link", "url": "https://example.test/post"}],
                }
            )
            self.assertIn("AI Daily", fwd)
            self.assertIn("https://example.test/post", fwd)

            with tempfile.TemporaryDirectory() as td:
                data_dir = pathlib.Path(td) / "tg_sec"
                ns = _load_bot_namespace(data_dir)
                eva = ns["get_eva_service"]()

                api_calls: list[tuple[str, dict]] = []
                handled_inputs: list[dict] = []

                async def fake_handle_message(uid, text, **kwargs):
                    handled_inputs.append({"uid": uid, "text": text, **kwargs})
                    return "收到，链接留着：https://example.test/ok"

                eva.handle_message = fake_handle_message

                async def fake_dl(client, url, max_bytes):
                    return b"OggS\x00\x02fake-opus-voice"

                async def fake_asr(client, audio_bytes, fn, mime):
                    return "语音转写测试内容"

                adapter = TelegramBotAdapter(
                    bot_token="123:TEST",
                    allowed_user_ids={10001},
                    push_chat_id=10001,
                    eva_service=eva,
                    stream_download_bytes=fake_dl,
                    detect_image_mime=ns["detect_image_mime"],
                    detect_asr_audio_format=ns["detect_asr_audio_format"],
                    transcribe_audio_deepseek=fake_asr,
                    strip_dsml=ns["strip_dsml"],
                )

                async def fake_api_post(method, payload):
                    api_calls.append((method, payload))
                    if method == "getFile":
                        return {"ok": True, "result": {"file_path": "voice/v1.oga"}}
                    return {"ok": True, "result": {}}

                adapter.api_post = fake_api_post

                async def run_tg_checks():
                    # 1. 被拉入群聊 -> 立即自动 leaveChat 退群
                    await adapter.handle_update(
                        {
                            "my_chat_member": {
                                "chat": {"id": -100888, "type": "supergroup", "title": "陌生群"},
                                "new_chat_member": {"status": "member"},
                            }
                        }
                    )
                    self.assertTrue(any(m == "leaveChat" and p["chat_id"] == -100888 for m, p in api_calls))

                    # 2. 非白名单私聊 -> 静默拦截，0 转发 0 回复
                    before_calls = len(api_calls)
                    await adapter.handle_update(
                        {
                            "message": {
                                "chat": {"id": 99999, "type": "private"},
                                "from": {"id": 99999, "username": "stranger"},
                                "text": "hello",
                            }
                        }
                    )
                    self.assertEqual(len(handled_inputs), 0)
                    self.assertEqual(len(api_calls), before_calls)

                    # 3. 白名单用户发原生 Ogg 语音 -> 直连 ASR 并带链接回复
                    await adapter.handle_update(
                        {
                            "message": {
                                "chat": {"id": 10001, "type": "private"},
                                "from": {"id": 10001, "username": "owner"},
                                "voice": {"file_id": "voice_abc"},
                            }
                        }
                    )
                    self.assertEqual(len(handled_inputs), 1)
                    self.assertEqual(handled_inputs[0]["voice_transcripts"], ["语音转写测试内容"])
                    sent_msgs = [p["text"] for m, p in api_calls if m == "sendMessage"]
                    self.assertTrue(any("https://example.test/ok" in t for t in sent_msgs))

                    # 4. 4h 巡逻：AI 报错绝不落盘 seen；AI 成功后直推 TG 且 0 邮件
                    orig_collect = eva_mod.collect_patrol_items

                    async def fake_collect(**kwargs):
                        return [
                            {
                                "source": "HackerNews",
                                "title": "DeepSeek New Agentic Model",
                                "link": "https://example.test/ds-agent",
                                "desc": "HN 500分",
                            }
                        ]

                    eva_mod.collect_patrol_items = fake_collect
                    try:
                        async def boom_llm(**kwargs):
                            raise RuntimeError("api down")

                        eva.safe_chat_completion = boom_llm
                        with self.assertRaises(RuntimeError):
                            await eva.run_four_hour_patrol(force_reply=True)
                        self.assertFalse(eva.seen_patrol_file.exists())

                        async def keep_llm(**kwargs):
                            msg_obj = types.SimpleNamespace(
                                content="KEEP: 1\n操，总算出了个像样的新 Agent 模型，勉强值得你睁眼看看。",
                                tool_calls=None,
                            )
                            return types.SimpleNamespace(choices=[types.SimpleNamespace(message=msg_obj)])

                        eva.safe_chat_completion = keep_llm
                        should_push, msg_txt, cnt = await eva.run_four_hour_patrol(force_reply=True)
                        self.assertTrue(should_push)
                        self.assertEqual(cnt, 1)
                        self.assertIn("https://example.test/ds-agent", msg_txt)
                        self.assertTrue(eva.seen_patrol_file.exists())
                    finally:
                        eva_mod.collect_patrol_items = orig_collect

                asyncio.run(run_tg_checks())
        finally:
            for k, prev in saved_mods.items():
                if prev is None:
                    sys.modules.pop(k, None)
                else:
                    sys.modules[k] = prev

    def test_audit_hardening_regressions(self):
        """覆盖全面审计修复项：Token 日志脱敏、@Bot 指令剥离、短词误命中、早报不偷看日记、调度器失败重试与同用户并发锁"""
        import datetime

        stubs = _install_bot_stubs()
        saved_mods = {k: sys.modules.get(k) for k in stubs}
        sys.modules.update(stubs)
        try:
            import eva_service as eva_mod
            from news_digest import _is_ai_or_tech_hot
            from telegram_adapter import TelegramBotAdapter, normalize_telegram_command

            # 1. 短英文词边界过滤：防 "ai" 误命中 "email/daily/main"、"rag" 误命中 "storage"、"api" 误命中 "capital"
            self.assertFalse(_is_ai_or_tech_hot("Daily email storage upgrade on main server"))
            self.assertFalse(_is_ai_or_tech_hot("Capital container waiting for shipping"))
            self.assertTrue(_is_ai_or_tech_hot("New AI Agent with local RAG API released"))
            self.assertTrue(_is_ai_or_tech_hot("国产AI助手发布新推理模型"))

            # 2. Telegram @BotUsername 菜单后缀剥离
            self.assertEqual(normalize_telegram_command("/news@MyDemoBot", "MyDemoBot"), "/news")
            self.assertEqual(normalize_telegram_command("/roast@MyDemoBot 看看这个", "mydemobot"), "/roast 看看这个")
            self.assertEqual(normalize_telegram_command("/id@MyDemoBot"), "/id")
            self.assertEqual(normalize_telegram_command("/news@OtherBot", "MyDemoBot"), "/news@OtherBot")

            with tempfile.TemporaryDirectory() as td:
                data_dir = pathlib.Path(td) / "audit_data"
                ns = _load_bot_namespace(data_dir)
                eva = ns["get_eva_service"]()
                una_rag = ns["memory_rag"]

                # 3. QQ sanitize_for_qq 深度清除 Markdown 同时屏蔽链接
                qq_clean = ns["sanitize_for_qq"](
                    "### 标题\n**加粗** *斜体* `code` [点这里](https://example.test/a)\n---\n> 引用"
                )
                self.assertIn("[链接已省略]", qq_clean)
                self.assertNotIn("https://", qq_clean)
                self.assertNotIn("**", qq_clean)
                self.assertNotIn("###", qq_clean)
                self.assertNotIn("`", qq_clean)
                self.assertNotIn("---", qq_clean)

                # 4. TelegramBotAdapter._redact 绝不让明文 Bot Token 泄漏到日志
                fake_tok = "999888777:AAFakeSecretTokenValue1234567890"
                adapter = TelegramBotAdapter(
                    bot_token=fake_tok,
                    allowed_user_ids={10001},
                    push_chat_id=10001,
                    eva_service=eva,
                    stream_download_bytes=ns["_stream_download_bytes"],
                    detect_image_mime=ns["detect_image_mime"],
                    detect_asr_audio_format=ns["detect_asr_audio_format"],
                    transcribe_audio_deepseek=ns["transcribe_audio_deepseek"],
                    strip_dsml=ns["strip_dsml"],
                )
                redacted = adapter._redact(f"502 Bad Gateway for url https://api.telegram.org/bot{fake_tok}/getUpdates")
                self.assertNotIn(fake_tok, redacted)
                self.assertIn("<BOT_TOKEN>", redacted)

                # 5. 早报严格禁用偷看 Una 日记（即便 Una 记忆库存在内容也绝不注入早报）
                una_rag.save_memory(
                    "qq_owner",
                    "和 Una 约定下个月去京都赏樱",
                    importance=5,
                    category="约定与羁绊",
                    feeling="私密日记绝不能进科技早报",
                    tags=["京都", "约定", "AI"],
                )
                captured_news_sys = []
                orig_daily = eva_mod.collect_daily_ai_news

                async def fake_daily_news(feeds=None):
                    return [{"source": "HN", "title": "LLM News", "link": "https://example.test/x", "desc": "HN 200"}]

                async def fake_news_llm(**kwargs):
                    captured_news_sys.append(kwargs["messages"][0]["content"])
                    msg_obj = types.SimpleNamespace(content="一、测试早报\nhttps://example.test/x", tool_calls=None)
                    return types.SimpleNamespace(choices=[types.SimpleNamespace(message=msg_obj, finish_reason="stop")])

                eva_mod.collect_daily_ai_news = fake_daily_news
                eva.safe_chat_completion = fake_news_llm
                try:
                    asyncio.run(eva.build_daily_news_briefing())
                    self.assertNotIn("京都赏樱", captured_news_sys[-1])
                finally:
                    eva_mod.collect_daily_ai_news = orig_daily

                # 6. 调度器跨小时窗口 + 失败不锁定日期 + 动态 owner_uid 解析 + 并发锁串行化
                eva.news_hour, eva.news_min = 8, 45
                eva.checkin_hour, eva.checkin_min = 23, 30
                self.assertTrue(eva._in_schedule_window(datetime.datetime(2026, 12, 1, 9, 5), 8, 45))
                self.assertFalse(eva._in_schedule_window(datetime.datetime(2026, 12, 1, 9, 15), 8, 45))

                async def run_sched_and_lock_checks():
                    eva.now_cst = lambda: datetime.datetime(2026, 12, 1, 23, 35)
                    owner_box = {"uid": "tg:777888"}
                    push_outcomes = [False, True]
                    pushed_msgs = []

                    async def flaky_push(msg: str) -> bool:
                        pushed_msgs.append(msg)
                        return push_outcomes.pop(0)

                    eva.set_push_callback(flaky_push)
                    runtime = {"next_patrol_ts": 9e18, "news_retry_after": 0.0, "checkin_retry_after": 0.0}

                    # 第一次推送失败：不得写入 last_checkin_date，且必须回滚 pending_checkin
                    await eva.run_scheduler_tick(lambda: owner_box["uid"], runtime=runtime)
                    self.assertEqual(eva.state["last_checkin_date"], "")
                    self.assertNotIn("tg:777888", eva.state["pending_checkin"])
                    self.assertGreater(runtime["checkin_retry_after"], 0.0)

                    # 冷静期过后重试成功：写入 last_checkin_date 并激活真实 owner_uid 的 pending_checkin
                    runtime["checkin_retry_after"] = 0.0
                    await eva.run_scheduler_tick(lambda: owner_box["uid"], runtime=runtime)
                    self.assertEqual(eva.state["last_checkin_date"], "2026-12-01")
                    self.assertIn("tg:777888", eva.state["pending_checkin"])

                    # 同用户并发消息必须按锁严格串行（无并发重叠）
                    in_flight = 0
                    max_overlap = 0

                    async def slow_llm(**kwargs):
                        nonlocal in_flight, max_overlap
                        in_flight += 1
                        max_overlap = max(max_overlap, in_flight)
                        await asyncio.sleep(0.03)
                        in_flight -= 1
                        msg_obj = types.SimpleNamespace(content="哼，排队滚过来。", tool_calls=None)
                        return types.SimpleNamespace(choices=[types.SimpleNamespace(message=msg_obj)])

                    eva.safe_chat_completion = slow_llm
                    await asyncio.gather(
                        eva.handle_message("tg:777888", "第一句"),
                        eva.handle_message("tg:777888", "第二句"),
                    )
                    self.assertEqual(max_overlap, 1)

                asyncio.run(run_sched_and_lock_checks())
        finally:
            for k, prev in saved_mods.items():
                if prev is None:
                    sys.modules.pop(k, None)
                else:
                    sys.modules[k] = prev

    def test_github_trending_parser_cache_fallback_and_twin_commands(self):
        """覆盖 GitHub Trending 零依赖 HTML 解析、参数归一化、TTL 缓存、Search API 兜底与 Una/Eva 双端路由"""
        import datetime

        stubs = _install_bot_stubs()
        saved_mods = {k: sys.modules.get(k) for k in stubs}
        sys.modules.update(stubs)
        nd = None
        try:
            import news_digest as nd
            import eva_service as eva_mod
            from telegram_adapter import sanitize_for_telegram

            nd.clear_github_trending_cache()

            # 1. HTML 解析器测试（含未闭合 <img class="avatar"> 贡献者头像、嵌套标签、缺失语言等真实边缘场景）
            sample_html = """
            <html><body>
            <article class="Box-row">
              <h2 class="h3 lh-condensed">
                <a href="/acme/super-agent">
                  <span class="text-normal">acme /</span> super-agent
                </a>
              </h2>
              <p class="col-9 color-fg-muted my-1 pr-4">
                Ultra-fast local <a href="https://example.test">AI</a> agent runtime in Python.
              </p>
              <div class="f6 color-fg-muted mt-2">
                <span class="d-inline-block ml-0 mr-3">
                  <span itemprop="programmingLanguage">Python</span>
                </span>
                <a href="/acme/super-agent/stargazers"> 12,345 </a>
                <a href="/acme/super-agent/forks"> 1,234 </a>
                <span class="d-inline-block mr-3">
                  Built by <img class="avatar mb-1 avatar-user" src="https://avatars.githubusercontent.com/u/1">
                </span>
                <span class="d-inline-block float-sm-right">
                  <svg viewBox="0 0 16 16"></svg> 842 stars today
                </span>
              </div>
            </article>
            <article class="Box-row">
              <h2 class="h3 lh-condensed">
                <a href="/open-lab/awesome-prompts">open-lab / awesome-prompts</a>
              </h2>
              <div class="f6 color-fg-muted mt-2">
                <a href="/open-lab/awesome-prompts/stargazers">3,210</a>
                <a href="/open-lab/awesome-prompts/forks">456</a>
                <span class="d-inline-block float-sm-right">199 stars this week</span>
              </div>
            </article>
            </body></html>
            """
            parsed = nd.parse_github_trending_html(sample_html, since="daily", limit=10)
            self.assertEqual(len(parsed), 2)
            self.assertEqual(parsed[0]["full_name"], "acme/super-agent")
            self.assertEqual(parsed[0]["stars"], 12345)
            self.assertEqual(parsed[0]["forks"], 1234)
            self.assertEqual(parsed[0]["period_stars"], 842)
            self.assertEqual(parsed[0]["language"], "Python")
            self.assertIn("AI agent runtime", parsed[0]["desc"])
            self.assertEqual(parsed[1]["full_name"], "open-lab/awesome-prompts")
            self.assertEqual(parsed[1]["language"], "未知")
            self.assertEqual(parsed[1]["period_stars"], 199)

            # 2. 参数归一化测试（中英周期、语言别名、主题词）
            self.assertEqual(nd.parse_github_trending_args("/开源"), {"since": "daily", "language": "", "topic": ""})
            self.assertEqual(
                nd.parse_github_trending_args("/开源 py weekly"),
                {"since": "weekly", "language": "python", "topic": ""},
            )
            self.assertEqual(
                nd.parse_github_trending_args("/github 本周 c++"),
                {"since": "weekly", "language": "c++", "topic": ""},
            )
            self.assertEqual(
                nd.parse_github_trending_args("/trending 月榜 agent mcp"),
                {"since": "monthly", "language": "", "topic": "agent mcp"},
            )

            # 3. TTL 缓存 + Search API 兜底 + GITHUB_TOKEN 注入测试
            class _FakeResp:
                def __init__(self, status_code: int, text: str = "", json_data=None):
                    self.status_code = status_code
                    self.text = text
                    self._json = json_data

                def json(self):
                    return self._json

            calls = []

            class _FakeClient:
                async def get(self, url, params=None, headers=None):
                    calls.append((url, params or {}, headers or {}))
                    if "github.com/trending" in url:
                        if "/rust" in url:
                            return _FakeResp(503, "Service Unavailable")
                        return _FakeResp(200, sample_html)
                    if "api.github.com/search/repositories" in url:
                        return _FakeResp(
                            200,
                            json_data={
                                "items": [
                                    {
                                        "full_name": "rust-org/blaze-db",
                                        "html_url": "https://github.com/rust-org/blaze-db",
                                        "stargazers_count": 4800,
                                        "forks_count": 320,
                                        "language": "Rust",
                                        "description": "Zero-copy embedded engine",
                                    }
                                ]
                            },
                        )
                    return _FakeResp(404, "")

            async def run_engine_checks():
                client = _FakeClient()
                r1 = await nd.collect_github_trending(since="daily", limit=5, client=client)
                self.assertEqual(r1["source_mode"], "trending")
                self.assertFalse(r1["cached"])
                self.assertEqual(len(r1["items"]), 2)
                self.assertEqual(len(calls), 1)

                # 第二次相同参数命中 15 分钟 TTL 缓存（0 网络请求）
                r2 = await nd.collect_github_trending(since="daily", limit=5, client=client)
                self.assertTrue(r2["cached"])
                self.assertEqual(len(calls), 1)

                # Trending 503 自动降级至 Search API，并注入可选 GITHUB_TOKEN
                r3 = await nd.collect_github_trending(
                    language="rust", since="weekly", limit=5, github_token="ghp_test_token_123", client=client
                )
                self.assertEqual(r3["source_mode"], "search_fallback")
                self.assertEqual(r3["items"][0]["full_name"], "rust-org/blaze-db")
                self.assertEqual(calls[-1][2].get("Authorization"), "Bearer ghp_test_token_123")

                # 指定 topic 直接走 Search API
                r4 = await nd.collect_github_trending(topic="mcp", since="monthly", limit=5, client=client)
                self.assertEqual(r4["source_mode"], "search")
                self.assertEqual(len(r4["items"]), 1)

                # Prompt 格式化：Telegram 带裸链接，QQ 严格无链接且保留 owner/repo
                tg_prompt = nd.format_github_trending_for_prompt(r1, include_urls=True)
                qq_prompt = nd.format_github_trending_for_prompt(r1, include_urls=False)
                self.assertIn("https://github.com/acme/super-agent", tg_prompt)
                self.assertIn("acme/super-agent", qq_prompt)
                self.assertNotIn("https://", qq_prompt)

            asyncio.run(run_engine_checks())

            # 4. Una (QQ) 与 Eva (Telegram) 双端 /开源 指令 + Tool Calling + 可选定时调度测试
            with tempfile.TemporaryDirectory() as tmp:
                ns = _load_bot_namespace(pathlib.Path(tmp) / "gh_data")
                fake_result = {
                    "items": parsed,
                    "source_mode": "trending",
                    "since": "weekly",
                    "language": "python",
                    "topic": "",
                    "cached": False,
                }

                async def fake_collect_trending(**kwargs):
                    return {**fake_result, "since": kwargs.get("since", "daily"), "language": kwargs.get("language", "")}

                orig_eva_collect = eva_mod.collect_github_trending
                eva_mod.collect_github_trending = fake_collect_trending
                ns["collect_github_trending"] = fake_collect_trending

                try:
                    # 4a. Eva (Telegram): /开源 + fetch_github_trending 工具 + 可选定时调度
                    eva_llm_prompts = []

                    async def fake_eva_llm(**kwargs):
                        eva_llm_prompts.append(kwargs["messages"])
                        msg_obj = types.SimpleNamespace(
                            content="哼，今天榜单就这俩还能入眼。\n1. **acme/super-agent**（12,345★ / 今日+842★ · Python）：轻量本地 Agent。\nhttps://github.com/acme/super-agent",
                            tool_calls=None,
                        )
                        return types.SimpleNamespace(choices=[types.SimpleNamespace(message=msg_obj)])

                    eva_default = eva_mod.EvaService(
                        data_dir=pathlib.Path(tmp) / "eva_default",
                        eva_name="Eva",
                        una_name="Una",
                        user_nickname="测试主人",
                        extra_persona="",
                        llm_model="deepseek-flash",
                        safe_chat_completion=fake_eva_llm,
                        api_guard=ns["api_guard"],
                        web_search=ns["web_search"],
                        read_url=ns["read_url"],
                        strip_dsml=ns["strip_dsml"],
                        save_json=ns["save_json"],
                        load_json=ns["load_json"],
                        now_cst=lambda: datetime.datetime(2026, 12, 1, 20, 5),
                        una_rag=ns["memory_rag"],
                        deal_rss_feeds=[],
                        ai_news_feeds=[],
                        deal_keywords=[],
                    )
                    self.assertFalse(eva_default.github_trending_enabled)

                    eva_sched = eva_mod.EvaService(
                        data_dir=pathlib.Path(tmp) / "eva_sched",
                        eva_name="Eva",
                        una_name="Una",
                        user_nickname="测试主人",
                        extra_persona="",
                        llm_model="deepseek-flash",
                        safe_chat_completion=fake_eva_llm,
                        api_guard=ns["api_guard"],
                        web_search=ns["web_search"],
                        read_url=ns["read_url"],
                        strip_dsml=ns["strip_dsml"],
                        save_json=ns["save_json"],
                        load_json=ns["load_json"],
                        now_cst=lambda: datetime.datetime(2026, 12, 1, 20, 5),
                        una_rag=ns["memory_rag"],
                        deal_rss_feeds=[],
                        ai_news_feeds=[],
                        deal_keywords=[],
                        github_trending_time_str="20:00",
                    )
                    self.assertTrue(eva_sched.github_trending_enabled)

                    async def run_eva_checks():
                        reply = await eva_default.handle_message("tg:1001", "/开源 python weekly")
                        cleaned_tg = sanitize_for_telegram(reply, ns["strip_dsml"])
                        self.assertIn("https://github.com/acme/super-agent", cleaned_tg)
                        self.assertNotIn("**", cleaned_tg)

                        tool_out = await eva_default._execute_tool(
                            "tg:1001", "fetch_github_trending", {"language": "python", "since": "daily"}, ""
                        )
                        self.assertIn("https://github.com/acme/super-agent", tool_out)

                        # 可选每日 20:00 定时推：失败不锁日期，成功锁日期
                        outcomes = [False, True]
                        pushed = []

                        async def push_cb(msg: str) -> bool:
                            pushed.append(msg)
                            return outcomes.pop(0)

                        eva_sched.set_push_callback(push_cb)
                        rt = {
                            "next_patrol_ts": 9e18,
                            "news_retry_after": 0.0,
                            "checkin_retry_after": 0.0,
                            "gh_retry_after": 0.0,
                        }
                        await eva_sched.run_scheduler_tick("tg:1001", runtime=rt)
                        self.assertEqual(eva_sched.state["last_github_trending_date"], "")
                        self.assertGreater(rt["gh_retry_after"], 0.0)

                        rt["gh_retry_after"] = 0.0
                        await eva_sched.run_scheduler_tick("tg:1001", runtime=rt)
                        self.assertEqual(eva_sched.state["last_github_trending_date"], "2026-12-01")
                        self.assertEqual(len(pushed), 2)

                    asyncio.run(run_eva_checks())

                    # 4b. Una (QQ): /开源 指令 + fetch_github_trending 工具（无外链、无 [链接已省略]、保留 owner/repo）
                    async def fake_una_llm(**kwargs):
                        msg_obj = types.SimpleNamespace(
                            content="Una 帮你整理了今天热门开源项目：\n1. acme/super-agent（12,345★，今日 +842★，Python）：轻量本地 Agent 运行时，很适合学习。",
                            tool_calls=None,
                        )
                        return types.SimpleNamespace(choices=[types.SimpleNamespace(message=msg_obj)])

                    ns["safe_chat_completion"] = fake_una_llm
                    bot_client = ns["CompanionBotClient"](intents=None)

                    async def run_una_checks():
                        una_reply = await bot_client.handle_message("qq_owner", "/开源 python")
                        qq_clean = ns["sanitize_for_qq"](una_reply)
                        self.assertIn("acme/super-agent", qq_clean)
                        self.assertNotIn("http://", qq_clean)
                        self.assertNotIn("https://", qq_clean)
                        self.assertNotIn("[链接已省略]", qq_clean)

                        una_tool = await ns["execute_tool_call"](
                            "qq_owner", "fetch_github_trending", {"language": "python", "since": "daily"}, ""
                        )
                        self.assertIn("acme/super-agent", una_tool)
                        self.assertNotIn("https://", una_tool)

                    asyncio.run(run_una_checks())
                finally:
                    eva_mod.collect_github_trending = orig_eva_collect
        finally:
            if nd is not None:
                nd.clear_github_trending_cache()
            for k, prev in saved_mods.items():
                if prev is None:
                    sys.modules.pop(k, None)
                else:
                    sys.modules[k] = prev

    def test_twin_council_theatre_and_admin_web_console(self):
        """覆盖 Telegram /双人 同屏小剧场、偷看日记日志与轻量加密 AdminWebServer 全链路"""
        import datetime
        import json
        import urllib.request

        stubs = _install_bot_stubs()
        saved_mods = {k: sys.modules.get(k) for k in stubs}
        sys.modules.update(stubs)
        try:
            import eva_service as eva_mod
            from admin_web import AdminWebServer
            from telegram_adapter import sanitize_for_telegram

            with tempfile.TemporaryDirectory() as tmp:
                data_dir = pathlib.Path(tmp) / "council_admin"
                ns = _load_bot_namespace(data_dir)
                una_rag = ns["memory_rag"]

                # 预置 Una 独立记忆，用于验证 /双人 只读复用与偷看日记落盘
                una_rag.save_memory(
                    "qq_owner",
                    "一直梦想做出一款极简高口碑的独立开源产品",
                    importance=5,
                    category="目标与计划",
                    feeling="Una 会一直陪着他一步步走近这个梦想。",
                    tags=["独立开发", "开源", "梦想"],
                    pinned=True,
                )
                una_count_before = una_rag.count_all_memories()

                act_calls = []

                async def fake_council_llm(**kwargs):
                    idx = len(act_calls)
                    act_calls.append(kwargs["messages"])
                    replies = [
                        "操，连 6 个月现金流跑道都没算清就想裸辞？先把你那套自我感动式独立开发幻觉收起来。",
                        "姐姐说话总是这么冲呢……不过 Una 知道你一直想做出一款属于自己的开源作品，我们先用下班两周跑出最小验证版本好不好？",
                        "……行吧，Una 净惯着你。两周内把最小版本交出来给本小姐审，敢烂尾就等着挨批。",
                    ]
                    txt = replies[idx % len(replies)]
                    msg_obj = types.SimpleNamespace(content=txt, tool_calls=None)
                    return types.SimpleNamespace(choices=[types.SimpleNamespace(message=msg_obj)])

                eva = eva_mod.EvaService(
                    data_dir=data_dir,
                    eva_name="Eva",
                    una_name="Una",
                    user_nickname="测试主人",
                    extra_persona="",
                    llm_model="deepseek-flash",
                    safe_chat_completion=fake_council_llm,
                    api_guard=ns["api_guard"],
                    web_search=ns["web_search"],
                    read_url=ns["read_url"],
                    strip_dsml=ns["strip_dsml"],
                    save_json=ns["save_json"],
                    load_json=ns["load_json"],
                    now_cst=lambda: datetime.datetime(2026, 12, 2, 13, 0),
                    una_rag=una_rag,
                    deal_rss_feeds=[],
                    ai_news_feeds=[],
                    deal_keywords=[],
                    una_persona_getter=lambda: ns["EXTRA_PERSONA"],
                )
                eva.eva_rag.save_memory(
                    "tg:888",
                    "上周立下 Flag 要按时上线新版本",
                    importance=4,
                    category="目标与计划",
                    feeling="记死在账本里防他摸鱼。",
                    tags=["flag", "上线"],
                )

                # 触发一次显式偷看日记并验证 diary_peek_log.json 落盘
                peeked = eva_mod.peek_sister_diary(
                    una_rag,
                    reader_key="eva:tg:888",
                    sister_name="Una",
                    current_text="Una 最近记了什么",
                    log_dir=data_dir,
                )
                self.assertGreaterEqual(len(peeked), 1)
                peek_events = eva_mod.load_peek_events(data_dir, limit=20)
                self.assertEqual(len(peek_events), 1)
                self.assertEqual(peek_events[0]["reader_soul"], "eva")
                self.assertEqual(peek_events[0]["target_soul"], "una")

                # 运行 /双人 同屏小剧场 + AdminWebServer 全功能与安全校验
                ns["_eva_service_singleton"] = eva

                async def run_all():
                    # 1. /双人 指令 -> 三幕完整、无 Markdown、Una 侧只读零写入
                    theatre = await eva.handle_message("tg:888", "/双人 纠结要不要辞职全职做独立开发")
                    cleaned = sanitize_for_telegram(theatre, ns["strip_dsml"])
                    self.assertIn("【Eva · 绯红毒舌拆局】", cleaned)
                    self.assertIn("【Una · 冰蓝温柔兜底】", cleaned)
                    self.assertIn("【Eva · 嘴硬补刀收尾】", cleaned)
                    self.assertEqual(len(act_calls), 3)
                    # Act 2 system prompt 中应只读读取到 Una 的独立记忆
                    self.assertIn("极简高口碑的独立开源产品", act_calls[1][0]["content"])
                    # Una 数据库未被跨库写入
                    self.assertEqual(una_rag.count_all_memories(), una_count_before)

                    # 2. AdminWebServer 鉴权、CSRF、限频、CRUD、导出、热更新与真实环回 TCP
                    srv = AdminWebServer(
                        host="127.0.0.1",
                        port=0,
                        password="UltraStrongTestPassword!2026",
                        data_dir=data_dir,
                        una_rag=una_rag,
                        eva_rag=eva.eva_rag,
                        eva_service=eva,
                        api_guard=ns["api_guard"],
                        get_runtime_settings=ns["get_runtime_settings"],
                        apply_runtime_settings=ns["apply_runtime_settings"],
                        get_status_extra=lambda: {
                            "qq_enabled": True,
                            "tg_enabled": True,
                            "tavily_configured": True,
                            "github_token_configured": False,
                            "llm_model": "deepseek-flash",
                        },
                    )

                    # 未登录访问 /api/status -> 401
                    st, _, _ = await srv.handle_request("GET", "/api/status", {}, b"")
                    self.assertEqual(st, 401)

                    # 缺少 X-Requested-With 防 CSRF 头 -> 403
                    st, _, _ = await srv.handle_request(
                        "POST", "/api/auth/login", {}, json.dumps({"password": "UltraStrongTestPassword!2026"}).encode()
                    )
                    self.assertEqual(st, 403)

                    # 连续 8 次错误密码 -> 第 9 次触发 429 限频
                    for _ in range(8):
                        st_bad, _, _ = await srv.handle_request(
                            "POST",
                            "/api/auth/login",
                            {"x-requested-with": "UnaAdmin"},
                            json.dumps({"password": "wrong"}).encode(),
                            client_ip="10.0.0.99",
                        )
                        self.assertEqual(st_bad, 401)
                    st_rate, hdr_rate, _ = await srv.handle_request(
                        "POST",
                        "/api/auth/login",
                        {"x-requested-with": "UnaAdmin"},
                        json.dumps({"password": "wrong"}).encode(),
                        client_ip="10.0.0.99",
                    )
                    self.assertEqual(st_rate, 429)
                    self.assertIn("Retry-After", hdr_rate)

                    # 正确密码登录并拿到 HttpOnly Cookie
                    st_ok, hdr_ok, _ = await srv.handle_request(
                        "POST",
                        "/api/auth/login",
                        {"x-requested-with": "UnaAdmin"},
                        json.dumps({"password": "UltraStrongTestPassword!2026"}).encode(),
                        client_ip="127.0.0.1",
                    )
                    self.assertEqual(st_ok, 200)
                    set_cookie = hdr_ok.get("Set-Cookie", "")
                    self.assertIn("HttpOnly", set_cookie)
                    self.assertIn("SameSite=Strict", set_cookie)
                    cookie_pair = set_cookie.split(";", 1)[0]
                    auth_hdrs = {"cookie": cookie_pair, "x-requested-with": "UnaAdmin"}

                    # Status & Peeks 检查（绝不泄露明文密码）
                    st_s, _, body_s = await srv.handle_request("GET", "/api/status", auth_hdrs, b"")
                    self.assertEqual(st_s, 200)
                    status_obj = json.loads(body_s.decode("utf-8"))
                    self.assertEqual(status_obj["una_memories"], 1)
                    self.assertEqual(status_obj["eva_memories"], 1)
                    self.assertEqual(status_obj["peek_count"], 1)
                    self.assertNotIn("UltraStrongTestPassword", body_s.decode("utf-8"))

                    # 新增 -> 编辑(重同步 FTS5) -> Pin -> 导出 -> 删除
                    st_c, _, body_c = await srv.handle_request(
                        "POST",
                        "/api/memories",
                        auth_hdrs,
                        json.dumps(
                            {
                                "soul": "eva",
                                "content": "初始测试记忆条目",
                                "importance": 4,
                                "category": "目标与计划",
                                "feeling": "测试心声",
                                "tags": ["初始"],
                                "pinned": False,
                            }
                        ).encode("utf-8"),
                    )
                    self.assertEqual(st_c, 200)
                    new_id = json.loads(body_c.decode("utf-8"))["item"]["id"]

                    st_u, _, body_u = await srv.handle_request(
                        "PUT",
                        f"/api/memories/eva/{new_id}",
                        auth_hdrs,
                        json.dumps({"content": "完成量子级架构重写", "tags": ["量子重写"], "pinned": True}).encode("utf-8"),
                    )
                    self.assertEqual(st_u, 200)
                    self.assertTrue(json.loads(body_u.decode("utf-8"))["item"]["pinned"])

                    # FTS5 立即检索到编辑后的新关键词
                    st_q, _, body_q = await srv.handle_request("GET", "/api/memories?soul=eva&q=%E9%87%8F%E5%AD%90", auth_hdrs, b"")
                    self.assertEqual(st_q, 200)
                    q_items = json.loads(body_q.decode("utf-8"))["items"]
                    self.assertTrue(any(it["id"] == new_id for it in q_items))

                    # 导出 Markdown 与 JSON
                    st_md, hdr_md, body_md = await srv.handle_request("GET", "/api/memories/eva/export?format=md", auth_hdrs, b"")
                    self.assertEqual(st_md, 200)
                    self.assertIn("attachment", hdr_md.get("Content-Disposition", ""))
                    self.assertIn("完成量子级架构重写", body_md.decode("utf-8"))

                    # 删除
                    st_d, _, _ = await srv.handle_request("DELETE", f"/api/memories/eva/{new_id}", auth_hdrs, b"")
                    self.assertEqual(st_d, 200)
                    self.assertIsNone(eva.eva_rag.get_memory_by_id(new_id))

                    # 热更新日程与双生人设（立即同步 EvaService 与 bot.EXTRA_PERSONA）
                    st_cfg, _, body_cfg = await srv.handle_request(
                        "POST",
                        "/api/settings",
                        auth_hdrs,
                        json.dumps(
                            {
                                "eva_news_time": "09:15",
                                "eva_github_trending_time": "21:30",
                                "patrol_interval_min": 180,
                                "eva_extra_persona": "冲刺周加倍毒舌",
                                "una_extra_persona": "冲刺周温柔简短鼓励",
                            }
                        ).encode("utf-8"),
                    )
                    self.assertEqual(st_cfg, 200)
                    self.assertEqual((eva.news_hour, eva.news_min), (9, 15))
                    self.assertTrue(eva.github_trending_enabled)
                    self.assertEqual((eva.gh_hour, eva.gh_min), (21, 30))
                    self.assertEqual(eva.extra_persona, "冲刺周加倍毒舌")
                    self.assertEqual(ns["EXTRA_PERSONA"], "冲刺周温柔简短鼓励")
                    self.assertTrue((data_dir / "runtime_settings.json").exists())

                    # 手动触发双人小剧场 API
                    st_tr, _, body_tr = await srv.handle_request(
                        "POST",
                        "/api/trigger",
                        auth_hdrs,
                        json.dumps({"action": "council", "topic": "是否开源发布 v1.2", "push": False}).encode("utf-8"),
                    )
                    self.assertEqual(st_tr, 200)
                    self.assertIn("双人同屏小剧场", json.loads(body_tr.decode("utf-8"))["output"])

                    # 真实本地环回 TCP 启动与健康检查（纯 stdlib urllib，零第三方依赖）
                    await srv.start()
                    try:
                        def _http_get(url: str) -> tuple[int, str]:
                            with urllib.request.urlopen(url, timeout=5) as resp:
                                return int(resp.status), resp.read().decode("utf-8")

                        st_h, body_h = await asyncio.to_thread(_http_get, f"http://127.0.0.1:{srv.bound_port}/api/health")
                        self.assertEqual(st_h, 200)
                        self.assertTrue(json.loads(body_h).get("ok"))
                        st_p, body_p = await asyncio.to_thread(_http_get, f"http://127.0.0.1:{srv.bound_port}/")
                        self.assertEqual(st_p, 200)
                        self.assertIn("Una × Eva Console", body_p)
                    finally:
                        await srv.stop()

                asyncio.run(run_all())
        finally:
            for k, prev in saved_mods.items():
                if prev is None:
                    sys.modules.pop(k, None)
                else:
                    sys.modules[k] = prev


if __name__ == "__main__":
    unittest.main()
