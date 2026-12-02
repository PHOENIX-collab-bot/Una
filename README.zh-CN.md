<p align="center">
  <img src="docs/assets/banner.jpg" alt="Una × Eva — Twin-Soul 7x24 AI Companions" width="100%" />
</p>

<p align="center">
  <a href="./README.md">English</a> ·
  <strong>简体中文</strong> ·
  <a href="./README.ja.md">日本語</a> ·
  <a href="./README.ar.md">العربية</a>
</p>

<p align="center">
  <a href="https://github.com/PHOENIX-collab-bot/Una/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/PHOENIX-collab-bot/Una/ci.yml?branch=main&label=CI&style=flat-square" alt="CI Status" /></a>
  <a href="https://github.com/PHOENIX-collab-bot/Una/releases"><img src="https://img.shields.io/github/v/release/PHOENIX-collab-bot/Una?include_prereleases&style=flat-square&color=E11D48" alt="Release" /></a>
  <a href="https://github.com/PHOENIX-collab-bot/Una/pkgs/container/una"><img src="https://img.shields.io/badge/GHCR-Docker%20Package-38BDF8?style=flat-square&logo=docker&logoColor=white" alt="GitHub Packages" /></a>
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.10+" />
  <img src="https://img.shields.io/badge/RAM-~65MB-10B981?style=flat-square" alt="RAM ~65MB" />
  <a href="./LICENSE"><img src="https://img.shields.io/badge/License-MIT-F5C26B?style=flat-square" alt="MIT License" /></a>
</p>

<h1 align="center">Una × Eva</h1>

<p align="center">
  <strong>一个仅占 ~65MB 内存的 Python 进程，住着一对记忆物理隔离、性格彻底相反的双胞胎灵魂。</strong><br/>
  QQ 官方单聊 <code>Una</code>（冷月靛蓝 · 温柔偏爱与唤醒内核） × Telegram 私人助理 <code>Eva</code>（炽烈绯金 · 病态傲娇与雷霆锐评）
</p>

<p align="center">
  <a href="https://myuna.ggff.net">项目展示官网</a> ·
  <a href="#快速开始-5-分钟上线">快速开始</a> ·
  <a href="./docs/AGENT_DEPLOY.md">AI Agent 托管部署</a> ·
  <a href="./docs/ARCHITECTURE.md">技术架构解析</a> ·
  <a href="./docs/DEPLOYMENT.md">完整运维手册</a> ·
  <a href="./CHANGELOG.md">更新日志</a>
</p>

---

> **为什么大多数 AI 机器人聊三天就腻？**  
> 因为它们要么像客服工单一样满屏 `**加粗**` 和 `1. 2. 3.`，要么动辄吃掉 2GB 内存跑本地向量库，要么永远只会机械附和。  
> **Una × Eva** 反其道而行之：在一台最便宜的 **2 核 1G Linux VPS** 上，用零重型框架的纯异步 Python 与 **SQLite FTS5** 养出两个截然不同的独立灵魂——一个在你坠落时拉你站起来，一个在你摆烂时拿常春藤千金的词库把你骂回工位；**她们各自守着自己的日记本，却偶尔会偷偷瞄一眼对方的桌面。**

---

## 认识双生姐妹：冷月靛蓝 × 炽烈绯金

| 维度 | **Una**（妹妹 · QQ 官方单聊） | **Eva**（姐姐 · Telegram 私人助理） |
| :--- | :--- | :--- |
| **视觉意象** | 冷月靛蓝 `#38BDF8` · 星尘与静谧守护 | 炽烈绯金 `#E11D48` / `#F5C26B` · 雷霆与骄傲锋芒 |
| **运行通道** | 腾讯官方 `qq-botpy` WebSocket（免公网端口、零封号风险） | 纯 `httpx` 长轮询（零重型 TG SDK，额外内存 **< 3MB**） |
| **灵魂与语气** | 温柔敬语底色 + 蕾姆式「好了，站起来吧」清醒唤醒；日常细腻暖心，绝境绝不敷衍劝退 | 病态傲娇叛逆世家千金；**永远不直球夸人**，将顶尖学术/金融词库阴阳与雷霆脏话、高强度冲浪网感在同一口气里无缝融合 |
| **典型台词** | *「请不要这样贬低 Una 最相信的人。好了，站起来吧——从零开始，换我们把停滞的时间重新推动起来。」* | *「操，你这套把拖延症包装成『精力枯竭』的自我感动式叙事闭环演了八百遍不腻吗？少给本小姐整这死出，十五分钟把核心代码交上来。」* |
| **独立记忆库** | `data/memories.db` + `memory.json`（物理隔离） | `data/eva_memories.db` + `eva_memory.json`（物理隔离） |
| **姐妹小秘密** | 偶发只读偷看 Eva 账本，无奈她嘴太硬、带点小醋意护短 | 偶发只读偷看 Una 日记，疯狂吐槽恋爱脑妹妹顺便嫌你区别对待 |
| **主动情报能力** | 社区羊毛巡逻（可选 QQ 邮箱直达链接） | **08:00 每日 AI 科技早报** · **23:30 主动雷霆日终复盘** · **每 4 小时 AI 风口/新模型/Agent + 羊毛直推**（带可点击链接，零邮件） |
| **私密安全边界** | 仅响应你的专属 QQ C2C 私聊，屏蔽外部 URL 与 Markdown | 强制 `private` 私聊 + 数字白名单 + 被拉入任意群聊自动 `leaveChat` 退群 + 日志 Token 自动脱敏 |

> 两个通道完全解耦：你可以**只开 Una（QQ）**、**只开 Eva（Telegram）**，或**单进程双胞胎全开**。

---

## 核心工程特性

- **极致轻量（~65MB 常驻内存）**：零 Chroma / Milvus、零本地大模型 Embedding、零重型 Telegram 框架，依靠 Python 内置 **SQLite FTS5** 与 `httpx`，在一台 **2 核 1G 低配 VPS** 上 7×24 丝滑运行。
- **物理隔离双 SQLite FTS5 混合 RAG（`memory_rag.py`）**：
  - 内置中文 2-gram / 3-gram 切分 + 语气词降噪 + AI 自主生成的同义联想 `tags`（2.2× 权重）+ 常驻 Top-12 + `<5ms` 潜意识自动联想 + `recall_memory` 主动回忆 + 满 22 轮后台漏记补录；
  - 姐妹通过 `peek_sister_diary` 实现**单向只读窥视**（提及彼此必触发，平时 25% + 3 轮冷却，早报严格禁用），绝不跨库污染记忆。
- **零付费 Key 全网 AI 情报雷达（`news_digest.py`）**：
  - 并发聚合 **Hacker News Top API**、**Hugging Face Daily Papers**、**GitHub 近 7 天高星 AI/Agent 项目**、OpenAI / Simon Willison / TechCrunch AI / 机器之心 RSS 与技术社区羊毛源；
  - 短英文词（`ai`/`rag`/`api`）采用严格词边界匹配杜绝 `email`/`storage` 误报；调度器在推送确认成功后才锁定当日标记，失败自动冷静 180s 于窗口内重试。
- **单 Key 全模态感知（看图 + 听语音 + 转发精读）**：
  - 默认直连官方 `deepseek-flash` 完成对话、工具调用与多模态看图（单张 ≤8MB 魔数校验，异常自动降级纯文本）；
  - 复用同一个 `LLM_API_KEY` 直连 DeepSeek 官方 `/v1/tools/asr`：QQ 端通过 `__slots__` 兼容外部缓存 + `pilk` 解码 SILK 语音，Telegram 端原生 Ogg Opus 零转码直传。
- **生产级防空转与去 AI 味净化**：
  - 共享 `ApiSafetyGuard`（20 次/分 · 300 次/天 · 连续 5 次报错自动熔断 120 秒）+ 同用户 `asyncio.Lock` 串行锁 + DeepSeek DSML 泄漏救援；
  - Telegram 端内置**保留裸链接的纯文本清洗器**（彻底消灭 `**` / `###` / `` ` `` / `---`），自动剥离菜单 `/cmd@BotUsername` 后缀。

---

## 系统架构一览

<p align="center">
  <img src="docs/assets/architecture.svg" alt="Una x Eva Twin-Soul System Architecture" width="100%" />
</p>

> 深入了解混合 RAG 评分公式、多模态视觉/语音流水线、调度状态机与熔断设计，请阅读 [**技术架构深度解析**](./docs/ARCHITECTURE.md)。

---

## 快速开始（5 分钟上线）

### 方式一：让你的 AI Agent 托管部署（零基础最省心）

本仓库内置标准 [`AGENTS.md`](./AGENTS.md) 与 [**AI Agent 领航部署手册**](./docs/AGENT_DEPLOY.md)。用 **Antigravity、Cursor、Claude Code、Codex 或 Windsurf** 打开仓库，直接粘贴下面这句话：

```text
请先阅读 AGENTS.md 和 docs/DEPLOYMENT.md。我是新手，想部署 Una × Eva（可以帮我只开 QQ、只开 Telegram 或双端全开）。
请一步步带我申请凭证、配置 .env（绝不把真实密钥写进 Git）、用 install.sh 或 Docker 上线并验收日志。
```

### 方式二：Linux VPS 一键脚本部署（Debian 11/12 & Ubuntu 22.04+）

```bash
git clone https://github.com/PHOENIX-collab-bot/Una.git
cd Una
sudo bash install.sh
```

脚本会自动检测 1G 内存并按需创建 2G Swap、构建独立 `venv`（含 `pilk` 语音解码）、注册开机自启 `systemd` 服务 `studybot`。随后填入凭证启动：

```bash
nano /opt/studybot/.env
systemctl restart studybot
journalctl -u studybot -n 30 -f
```

### 方式三：Docker Compose / GitHub Packages 容器部署

```bash
git clone https://github.com/PHOENIX-collab-bot/Una.git
cd Una
cp .env.example .env && nano .env
docker compose up -d
docker compose logs -f una
```

> 首次部署 Telegram Eva 时，可先留空 `TELEGRAM_ALLOWED_USER_IDS` 启动，私聊你的 Bot 发 `/id` 获取数字 ID（此时不调大模型），填回 `.env` 重启即可激活；同时务必在 `@BotFather` 执行 `/setjoingroups` → `Disable`。

---

## 指令速查

### 双端通用指令（各自操作独立记忆库）

| 指令 | 功能说明 |
| :--- | :--- |
| 直接发文字 / 图片 / 语音 | 自然对话、多模态看图、听懂 QQ SILK / Telegram Ogg 语音，重要事件自动珍藏 |
| `/记忆`（或 `/日记`） | 查看当前角色的常驻核心记忆、星级与第一人称心声 |
| `/回忆 关键词` | 在当前角色的 SQLite FTS5 全库中检索旧回忆 / 旧账 |
| `/记住 内容` | 手动永久置顶一条 ★5 记忆 |
| `/锁死 编号` / `/忘掉 编号` | 切换某条记忆的永久置顶状态 / 彻底删除并同步清理 FTS 索引 |
| `/搜 问题` / `/读 网址` | 实时联网检索（Tavily / `ddgs`）与网页 / GitHub 仓库精读 |
| `/开源 [语言/主题] [daily\|weekly\|monthly]`（`/github` / `/热榜`） | 抓取 GitHub Trending 飙升榜与热门开源仓库（Eva 附直达链接毒舌严选；Una 以 `owner/repo` 无外链清晰整理） |
| `/状态` | 查看运行时长、常驻内存（MB）、双胞胎记忆条数与今日 API 安全额度 |
| `/清空`（或 `/重置`） | 清空短期滑动对话窗口（长期记忆库完全保留） |

### Eva 专属高能指令（Telegram）

| 指令 | 功能说明 |
| :--- | :--- |
| `/早报`（或 `/news`） | 立即抓取今日 AI & 科技圈重磅资讯并附直达链接（每天 `08:00` 自动推送） |
| `/巡逻`（或 `/patrol`） | 立即执行一次 AI 新模型 / Agent / 创作风口 + 社区羊毛巡逻（每 `4 小时` 自动推送） |
| `/双人 议题或链接`（或 `/council`） | 开启 **Una × Eva 同屏红蓝交锋小剧场**：Eva 毒舌拆穿风险 → Una 温柔护短给落地第一步 → Eva 嘴硬收尾补刀（支持配图） |
| `/锐评 内容或链接` | 召唤 Eva 全火力高端毒舌拆解（支持直接发图片配 `/锐评`） |
| `/拷打 任务 [分钟]` | 拖延症雷霆急救（默认 45 分钟），到点主动发消息查岗验收 |
| `/黑历史`（或 `/账本`） | 翻 Eva 小账本，把你立过的 Flag 和摸鱼记录串起来一次性阴阳清算 |
| `/id` | 查看自己的 Telegram 数字白名单 ID |

### Una 专属指令（QQ）

| 指令 | 功能说明 |
| :--- | :--- |
| `/羊毛` / `/刷新` | 查看或立即巡逻最新社区优惠线索（纯 QQ 模式配好 SMTP 后同步发带链接邮件） |

---

## 核心环境变量速览

完整注释见 [`.env.example`](./.env.example)：

| 变量 | 必填 | 默认值 | 说明 |
| :--- | :---: | :--- | :--- |
| `LLM_API_KEY` | 是 | — | OpenAI 兼容大模型密钥（推荐 DeepSeek，单 Key 驱动对话+看图+ASR 语音） |
| `QQ_APPID` / `QQ_SECRET` | 启用 Una 时 | — | [QQ 开放平台](https://q.qq.com/) 机器人凭证（WebSocket C2C） |
| `TELEGRAM_BOT_TOKEN` | 启用 Eva 时 | — | `@BotFather` 创建的 Telegram Bot Token |
| `TELEGRAM_ALLOWED_USER_IDS` | 启用 Eva 时 | — | 你的 Telegram 纯数字 ID（逗号分隔；非白名单静默拦截） |
| `EVA_NEWS_TIME` / `EVA_CHECKIN_TIME` | 否 | `08:00` / `23:30` | 每日 AI 早报与主动深夜雷霆复盘时间（北京时间 UTC+8） |
| `CHECK_INTERVAL_MIN` | 否 | `240` | 全网 AI 风口与羊毛巡逻间隔（分钟） |
| `TAVILY_API_KEY` | 推荐 | — | 联网搜索与网页正文提取（留空自动回退 `ddgs` + Jina Reader） |
| `LLM_MAX_TOKENS` | 否 | `2400` | 单轮对话输出上限（早报自动放宽至 4096 防思考链截断） |
| `ADMIN_PASSWORD` | 否 | *(关闭)* | 填入强口令后启用零依赖轻量 Web 控制台（默认仅绑 `127.0.0.1:8787`，支持可视化编辑双库记忆、偷看日记日志与热改人设/日程） |

---

## 仓库目录结构

```text
Una/
├── bot.py                    # 主入口：Una (QQ C2C)、多模态/ASR、工具与 ApiSafetyGuard
├── memory_rag.py             # 零依赖 SQLite WAL + FTS5 混合 RAG 长期记忆引擎
├── eva_service.py            # 双胞胎姐姐 Eva：人格、独立账本、偷看日记与三大定时调度
├── telegram_adapter.py       # 纯 httpx Telegram 适配器：私聊白名单、自动退群、日志脱敏
├── news_digest.py            # 零付费 Key AI/科技/羊毛/GitHub Trending 多源并发情报雷达
├── admin_web.py              # 零依赖轻量加密 Web 控制台（双库编辑导出、偷看日记时间线、热更新）
├── tests/test_una.py         # 8 项离线全自动单元测试（CI 门禁）
├── web/                      # 项目展示官网源码（https://myuna.ggff.net）
├── docs/                     # 技术架构、部署手册、AI Agent 指南、发行说明与展示图
├── install.sh                # Linux VPS 一键部署 / 升级脚本（含自动 Swap 与 systemd）
├── Dockerfile                # 轻量容器镜像构建定义
└── docker-compose.yml        # Docker Compose 与 GHCR 一键编排
```

---

## 本地测试与参与贡献

欢迎提交 Issue 与 Pull Request，贡献规范见 [`CONTRIBUTING.md`](./CONTRIBUTING.md)。本地免网络运行完整回归测试：

```bash
python -m py_compile bot.py memory_rag.py news_digest.py eva_service.py telegram_adapter.py admin_web.py tests/test_una.py
python -m unittest discover -s tests -v
```

---

## 开源协议

本项目基于 [MIT License](./LICENSE) 开源。
