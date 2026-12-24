# Changelog

This project follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [2.2.0] - 2026-12-24

### Added
- **V2 Dual-Mode Technical Interviewer (`interview_mode.py`, Telegram-exclusive)**:
  - Dual-track `/interview` engine supporting **Hard Mode (`/interview hard`, Eva)** for senior pressure grilling and **Easy Mode (`/interview easy`, Una)** with a full 3-level progressive Hint Ladder (`L1 -> L2 -> L3`).
  - Pre-LLM local PII scrubbing (`[PHONE REDACTED]`, `[EMAIL REDACTED]`, `[ID REDACTED]`, `[WECHAT REDACTED]`) preserving up to `4,000` chars of technical details across `.pdf` (`pypdf`), `.docx` (stdlib XML), `.md`, `.txt`, text paste, URLs, and Telegram voice oral answers (no resume image OCR).
  - Real multi-turn 4-stage flow (`Resume & Project` → `Scenario & Design` → `Candidate Reverse Q&A` → `Una Hiring Bar Debrief`), free clarification turns (max 2, zero rounds burned), `/hint` sideline whisper, `/next` manual stage jump, and `/stop` instant debrief.
  - Strict SQLite memory isolation via `INTERNAL_SOURCES` (`interview_weakness` never leaks into everyday chat, `/memory`, `forget_memory`, or `peek_sister_diary`) plus `/interview wipe`, `/clear`, and mutual exclusion with `/debate`.
- **Telegram Rendering & 9-Command Menu (`telegram_adapter.py`)**:
  - Startup menu upgraded to 9 native commands (`/news`, `/deals`, `/cat`, `/debate`, `/interview`, `/memory`, `/clear`, `/status`, `/help`) plus on-demand `/hint`, `/next`, `/stop`, `/id`.
  - Fence-aware HTML `<pre><code>` / `<b>` formatting with automatic plain-text fallback on Telegram `400` entity errors, automatic `.md` report attachment when `> 3,800` chars, non-native Telegram `.mp3`/`.m4a` audio transcoding via `decode_audio_to_wav_sync`, and round-versioned `3.5s` interview debounce.
- **Optional QQ Access & Owner Pairing Controls (`bot.py`, `core.py`)**:
  - Added `QQ_ALLOWED_OPENIDS` and `QQ_OWNER_OPENID` to prevent cross-user sister-vault leakage or poisoning across QQ and Telegram.
- **4-in-1 Showcase Website & Full Doc Sync (`web/`, `README.md`, `README.zh-CN.md`, `docs/`)**:
  - Upgraded the Haute-Couture Carbon Obsidian showcase (`web/`) with an interactive **Dual-Mode Technical Interview Simulator (`/interview`)**, symmetrical `3×3` 9-command grid, 7-module architecture strip, language-preserving interactive state, and full EN / 中文 / 日本語 sync.
  - Synced all GitHub Markdown docs, issue templates, `pyproject.toml`, and `docs/assets/architecture.svg` to the 7-module / 9-command architecture.

### Fixed (24-Item Multi-Angle Adversarial Audit)
- **Security & Isolation**: Hardened SSRF checks with async DNS resolution, `ip.is_global`, non-canonical IP blocking, and per-hop redirect validation (`safe_stream_download_bytes`); enforced `INTERNAL_SOURCES` isolation in `delete_memory`/`forget_by_query`; added precision PII scrubbing protecting technical terms (`WeChat MiniProgram`, `wxPython`, `git@github.com`) while catching `+86`/hyphenated variants; redacted secrets in logs & silenced `httpx` INFO URLs.
- **Concurrency & State Integrity**: Switched `/interview` and `/debate` to atomic post-LLM state commits with strict non-`bool` JSON type guards; serialized per-user media ingress and added round-versioned debounce checks; stopped debounce & embedded links from hijacking slash commands; added per-user locking, strict daytime/evening time windows, and failed-push rollback to `scheduler_loop`; protected saved resumes/JDs from failed-document caption overwrites and debate collisions.
- **Parsing, Memory & Resilience**: Fixed nested/truncated DSML tag stripping; capped `.docx` ZIP stream extraction (5MB), SILK/ffmpeg audio decompression, and HTTP reads while offloading document parsing to worker threads; fixed QQ zero-URL bare-domain compliance and guarded `post_c2c_message`; unblocked EASY-mode Level-3 Hint Ladder; added SQLite FTS5 auto-backfill, non-destructive substring dedup, and small-store BM25 clamping; hardened empty LLM `choices`, tool-call errors, 3-tier interview JSON parsing, RSS/Atom XHTML parsing, corrupt JSON backup, and monotonic per-kind `ApiSafetyGuard`.
- **Deployment & Frontend Polish**: Fixed `bot.py` local `DATA_DIR` default, `install.sh` `ensurepip`/toolchain/same-dir/swap edge cases, Docker `tzdata`/`ffmpeg`/`init: true`/`SIGTERM` drain & release bundle `pyproject.toml`; preserved active `/interview`/`/debate`/darkroom state across frontend language switches, fixed mobile Reality Curtain scroll hijacking, Cyber-Cat drag lag, darkroom clipping, locked-slider keyboard focus, and `/cat` i18n.

## [2.1.0] - 2026-12-13

### Added
- **反算法破茧双引擎（`wild_modes.py`，零新增第三方依赖）**：
  - **#13 赛博流浪猫拾荒（`/cat` + 自然语言 `cat_forage` 工具）**：并发接入 4 个免 Key 真冷门深海源（Wikipedia 中/英随机摘要、GitHub `3–80★` 怪仓库、ArXiv 跨界冷门论文、Show HN 小众独立作品），支持双魂偏食权重、150 条历史去重，以及 Telegram 端白天（10:30–21:30）每日 65% 概率确定性随机空降（`EVA_CAT_ENABLED=true/false`）。
  - **#18 反算法回音室爆破器（`/debate [观点]` + `/stop`）**：支持显式观点或无参自动只读扫描双记忆库挖靶子，调用 `web_search` 拉取真实反方论据发起 180° 开火；内置 **3 回合有限死斗状态机**、随时 `/stop` 提前结案与 20 分钟自动超时散场；终局召唤 **Una 冷酷逻辑裁判**点名拆解双方逻辑谬误、打出认知抗压分并自动沉淀「破茧洞见」入长期记忆；支持 TG 每周低频傍晚突袭（`EVA_DEBATE_AMBUSH=true/false`）。
- **Telegram 自动菜单升级为 8 命令**：启动自动注册 `/cat`、`/debate`、`/news`、`/deals`、`/memory`、`/clear`、`/status`、`/help`。
- **全新高饱和 Split-Clash 双视觉与前端重塑（`web/`）**：重绘绯红熔金 × 炽电冰钴断裂双界主视觉（同步刷新 `docs/assets/banner.jpg`、`web/assets/una-eva-banner.jpg`、`web/favicon.svg` 与 `docs/assets/architecture.svg`），全面重写官网为整页氛围翻转 + `/cat` 抽盲盒、`/debate` 3 回合含 Una 裁判终审、姐妹偷看日记 3 合 1 可玩剧场（EN 默认 / 中文 / 日本語）。

### Changed & Removed
- **全仓文档大清洗**：精简为顶配双语文档（`README.md` 英文默认 + `README.zh-CN.md`），彻底删除旧日/阿语 README、未引用旧图与所有已淘汰旧功能残影，同步更新 `docs/ARCHITECTURE.md`、`docs/DEPLOYMENT.md`、`docs/AGENT_DEPLOY.md` 与 `AGENTS.md`。

## [2.0.0] - 2026-12-13

### Changed (Slim-Core Architecture Overhaul)
- **统一双魂内核（`core.py`）**：将原 `bot.py` 与 `eva_service.py` 两套重复的对话/记忆/工具循环彻底合并为单一 `SoulAgent` 引擎，Python 代码总体积净减 **~68%**（删减 6,400+ 行冗余代码），同时 **100% 兼容既有 `memories.db` / `eva_memories.db` 与 `.env`**。
- **极简 6 命令体系 + Telegram 自动菜单**：砍掉 30+ 杂乱命令别名，只保留 `/news`、`/deals`、`/memory`、`/clear`、`/status`、`/help`（外加 TG 首次配置 `/id`）；Telegram 启动时自动调用 `setMyCommands` 注册左下角可点击菜单，记事、忘事（新增自然语言 `forget_memory` 工具）、回忆、搜索、读链接全部靠自然语言自动触发。
- **纯按需 `/deals` 羊毛 & 精简 `08:00` 早报**：彻底取消 4 小时后台自动羊毛巡逻与遗留 SMTP 邮件推送，羊毛改为仅在用户显式点击/发送 `/deals` 时即时拉取一次；全进程仅保留 1 个轻量定时任务（每日 AI 科技早报，配置留空或 `off` 可彻底关闭）。

### Removed
- 移除手写 Web 管理后台 `admin_web.py`、独立重复模块 `eva_service.py`、热重载配置与偷看审计日志。
- 移除 GitHub Trending HTML 爬虫与缓存、4 小时后台羊毛巡逻、SMTP 邮件提醒、23:30 深夜打卡、`/拷打`、`/账本`、`/锐评`、`/双人` 剧场与 2 张未使用的旧展示图。

## [1.1.0] - 2026-11-30

### Added
- **Una × Eva 双胞胎架构（Telegram 私人助理 `Eva`）**：零新增第三方依赖（纯 `httpx` 长轮询，`telegram_adapter.py` + `eva_service.py`），支持单跑 QQ（Una）、单跑 Telegram（Eva）或单进程双胞胎并发在线，额外内存 < 3MB。
- **物理级隔离的双生记忆库 + 姐妹偷看日记机制**：Eva 独占 `eva_memories.db` 与 `eva_memory.json`，与 Una 记忆库 100% 不互通；同时引入只读 `peek_sister_diary` 偷看机制，双方聊天提及彼此或偶发触发时会瞥见对方日记片段，自然产生吃醋、阴阳与姐妹护短火花。
- **Eva 病态傲娇 × 高等教育千金词库 × 雷霆冲浪融合人设**：绝对不直球夸人、不发甜，将高端学术/金融/逻辑词汇阴阳与直白雷霆脏话及网感无缝融合。
- **三重隐私与防拉群锁死**：强制 `private` 私聊、数字白名单 `TELEGRAM_ALLOWED_USER_IDS`、以及检测到被拉入非授权群聊/频道时自动调用 `leaveChat` 霸气退群。
- **每日 `08:00` 科技 & AI 圈早报（`news_digest.py` + `/早报`）**：零付费 Key 并发聚合 Hacker News Top API、Hugging Face Daily Papers、GitHub Trending AI 及 AI 官方博客 RSS，由 Eva 毒舌锐评并附原文直达链接推到 Telegram（零邮件）。
- **每晚 `23:30` 主动「雷霆日终复盘」**：Eva 准点主动发消息拷问今日进展，回复后自动触发全火力雷霆锐评并自主沉淀进独立账本。
- **每 `4 小时` AI 风口 + 羊毛联合巡逻（`/巡逻`）**：同时追踪新模型发布、Agent、AI 创作、AI 风口高热讨论与实质羊毛，严选 `KEEP / NONE` 直推 Telegram（零邮件）。
- **Eva 专属有趣指令**：新增 `/锐评`（毒舌拆解文案/链接/图片）、`/拷打`（拖延症急救 + 到点主动查岗）、`/黑历史`（小账本清算）、`/状态`（双胞胎运行内存与熔断额度面板）。
- **四语国际化正式文档 & 双生视觉体系**：以英文作为默认主文档（`README.md`），同步提供简体中文（`README.zh-CN.md`）、日本語（`README.ja.md`）、العربية（`README.ar.md`，RTL 排版）四语正式开源文档，重绘冷月靛蓝 × 炽烈绯金高奢对撞色双角色展示图（`docs/assets/banner.jpg`）与 v1.1 架构图（`docs/assets/architecture.svg`），同步补齐 `docs/RELEASE_NOTES_v1.1.0.md`。

### Fixed
- 修复环境变量整数空值启动崩溃风险（`_env_int`），加固 `save_json` 原子写入，为 `read_url` 直连兜底增加 2MB 流式上限防 OOM，修复羊毛去重表落盘时机防异常丢线索，同步支持 `/重置` 与 `/清空`。
- 修复 `deepseek-flash` 思考链消耗导致 `/早报` 输出截断（放宽早报 `max_tokens=4096` / 巡逻 `3200` / 默认 `2400`，并记录 `[LLM TRUNCATED]`），新增保留裸链接的 `sanitize_for_telegram` 与升级版 `sanitize_for_qq` 彻底消除 Markdown 泄漏。
- 全面安全与可靠性审计加固：Telegram 异常日志自动脱敏 Bot Token、调度器推送确认成功后再锁定当天日期且失败自动 180s 重试、修复动态 `owner_uid` 与跨小时窗口、早报严格禁用偷看 Una 日记、短英文关键词词边界防误报、双端同用户 `asyncio.Lock` 并发锁、`@BotUsername` 菜单指令剥离及 Eva 视觉降级/DSML 查询救援。

## [1.0.0] - 2026-11-26

### Added
- **独立意识双模式人格**：融合“温柔包裹模式”与“‘站起来’唤醒模式”，彻底去除客服腔与生硬 Markdown，仅服务专属私聊（C2C）。
- **无上限 SQLite FTS5 混合 RAG 长期记忆引擎（`memory_rag.py`）**：零第三方依赖，内置中文 2-gram 分词 + 语气词降噪 + `save_memory` 同义联想标签 `tags` + 常驻 12 条核心记忆 + `<5ms` 潜意识自动联想 + `recall_memory` 主动回忆 + 满 22 轮后台漏记补录 + 老版 `memory.json` 自动无损迁移。
- **全套记忆管理指令**：新增 `/记忆`、`/回忆`、`/记住`、`/锁死`、`/忘掉`。
- **QQ 私聊多模态看图**：支持单条最多 3 张、≤8MB 流式下载、PNG/JPEG/GIF/WebP 魔数校验并直连 `deepseek-flash` 多模态识图，历史仅存轻量文本标记。
- **QQ 私聊语音听觉**：新增兼容 `__slots__` 的 `RAW_ATTACHMENTS_CACHE` 原始附件补丁，优先直连 DeepSeek 官方 `POST /v1/tools/asr`（复用 `LLM_API_KEY`），内置 `pilk` SILK v3 解码与 QQ 自带 `asr_refer_text` 兜底。
- **联网搜索 & 网页/GitHub 精读**：Tavily + `ddgs` 双引擎搜索、GitHub API / Tavily Extract / Jina Reader 三级正文读取，以及 DeepSeek DSML 防泄漏保护。
- **3 小时全网羊毛巡逻 & QQ 邮箱推送**：自动巡逻 NodeSeek / LowEndTalk / V2EX / Linux.do 等 RSS 源并发送带直达链接简报。
- **防空转烧 Token 安全阀（`ApiSafetyGuard`）**：消息 `msg_id` 重放去重 + 每分钟/每日硬频控 + 连续 5 次报错自动熔断 120 秒 + `max_tokens` 与超时封顶。
- **标准化开源工程体系**：新增 `install.sh` 一键部署脚本、`Dockerfile` / `docker-compose.yml`、`pyproject.toml`、GitHub Actions CI & Release/GHCR Packages 自动化工作流、离线单元测试 `tests/test_una.py`，以及小白友好的 **AI Agent 托管部署指南（`AGENTS.md` / `docs/AGENT_DEPLOY.md`）**。
