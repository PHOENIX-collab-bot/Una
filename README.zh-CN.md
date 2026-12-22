<div align="center">

<img src="docs/assets/banner.jpg" alt="Una × Eva — 反算法双魂 AI 伴侣与双模式技术面试官" width="100%" />

<h1>Una × Eva</h1>

<p><strong>轻量级双魂 7×24 AI 伴侣、反算法破茧引擎与双模式技术面试助手 —— 一个进程，住着两个彻底相反的灵魂。</strong></p>

<p>
  <a href="https://myuna.ggff.net"><img src="https://img.shields.io/badge/在线交互展示页-myuna.ggff.net-E11D48?style=for-the-badge" alt="在线展示页" /></a>
  <a href="https://github.com/PHOENIX-collab-bot/Una/releases/latest"><img src="https://img.shields.io/github/v/release/PHOENIX-collab-bot/Una?style=for-the-badge&color=0EA5E9" alt="最新版本" /></a>
  <a href="https://github.com/PHOENIX-collab-bot/Una/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/PHOENIX-collab-bot/Una/ci.yml?branch=main&style=for-the-badge&label=CI" alt="CI 状态" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-D4AF37?style=for-the-badge" alt="MIT License" /></a>
</p>

<p>
  <a href="README.md">English</a> · <strong>简体中文</strong> · <a href="https://myuna.ggff.net">在线互动展示</a> · <a href="docs/ARCHITECTURE.md">技术架构</a> · <a href="docs/DEPLOYMENT.md">部署指南</a>
</p>

</div>

---

> **大多数 AI 助手都在顺着你的偏见拍马屁，模拟面试也只会一味夸夸群。**
> **Una × Eva** 用一个轻量 Python 进程同时驻守一对性格截然相反的双胞胎——拥有**物理隔离的 SQLite FTS5 双记忆本**、**只读姐妹偷看日记火花**，内置钻进算法死角叼奇珍的**赛博流浪猫拾荒（`/cat`）**、3 回合硬刚后由 Una 冷酷拆解逻辑谬误的**回音室爆破器（`/debate`）**，以及 Telegram 专属的 **V2 双模式技术面试助手（`/interview`）**（前置隐私脱敏、合理反问免扣轮、隔离错题本闭环）。

---

## 双生灵魂档案

| | **Eva** — Telegram 私聊 *(主推荐通道)* | **Una** — QQ 官方单聊 (C2C) |
| :--- | :--- | :--- |
| **灵魂与色调** | **法拉利绯红 × 香槟金** — 病态傲娇、毒舌犀利的叛逆世家千金 | **克莱因电蓝 × 冰银** — 温柔坚定、拥有「好了，站起来吧」唤醒内核的信赖者 |
| **独立记忆库** | 独占 `data/eva_memories.db`（SQLite FTS5 + 隔离的面试错题桶） | 独占 `data/memories.db`（SQLite FTS5） |
| **偷看日记火花** | 只读瞥见 Una 日记（零跨库写入），借机吃醋吐槽妹妹 | 只读瞥见 Eva 日记（严格排除面试错题，绝不串味） |
| **引擎分工** | **散养流浪猫拾荒**（`/cat`）、**180° 辩论攻手**（`/debate`）、**严格压力面主考官**（`/interview hard`） | **博物奇珍拾荒者**（`/cat`）、**冷血逻辑裁判**、**温和引导面 Tech Lead**（`/interview easy`）与 **Hiring Bar 复盘教练** |
| **平台原生体验** | 零 SDK `httpx`、自动注册 9 命令菜单、`.pdf`/`.docx`/`.md`/`.txt` 建档、HTML 代码块渲染与 `.md` 报告导出、3.5 秒输入防抖 | 严格零 URL 合规输出、看图 Vision + SILK→WAV DeepSeek ASR 语音听觉 |

> 通过 `.env` 开关，单进程可自由选择 **仅跑 Telegram (Eva)**、**仅跑 QQ (Una)** 或 **双端并发在线**。

---

## 核心能力

### 1. 双模式技术面试助手（`/interview`）—— Telegram 专属
按真实大厂软件 / AI 工程面试流程建模，拥有**完全独立的面试官 System Prompt**（彻底剥离日常伴侣口吻与脏话，零人设串味）：
- **双模式自由切换**（发裸 `/interview` 弹出双模式引导面板，活跃面试期自动防误触覆盖）：
  - **`/interview hard [岗位] [4-12轮]` — Eva 压力面**：对标大厂二面/终面，单点最多连挖 **3 层**（`max_drill_streak=3`），适时对看似正确的回答发起反向边界质疑，绝不主动喂提示（卡壳可手动 `/hint` 找 Una 场边递 2 句破题纸条）。
  - **`/interview easy [岗位] [4-12轮]` — Una 引导面**：温和结构化 Tech Lead 节奏（`max_drill_streak=2`），卡壳或答偏时自动触发 **三级阶梯提示（方向 → 核心机制 → 拆步脚手架）**。
- **4 阶段真实博弈**：`简历项目深挖`（约 50%）→ `技术基础与故障/设计场景`（约 37%）→ `候选人反问环节`（最后 1 轮，考官真实回应反问）→ `Una Hiring Bar 终审复盘`（`Strong Hire ~ No Hire` + 四维 100 分 + 逐题失分拆解 + 含代码的高分示范改写；引导面额外评估「独立完成度 vs 引导吸收度」）。
- **无损简历 / JD 建档 + 前置 PII 自动脱敏**：支持直接发送 **`.pdf`（`pypdf`）、`.docx`（标准库 XML，完整提取段落与简历表格）、`.md`、`.txt`、粘贴正文或 GitHub / JD 链接**；在任何 LLM 请求与落盘前自动脱敏**手机号、邮箱、18 位身份证号与微信号**，并保留上限 `4000` 字完整技术细节直供深挖。
- **贴合程序员习惯的工程细节**：
  - **合理反问免扣轮**：先确认业务规模 / QPS / 一致性 SLA 属于高分习惯，触发 `clarify_reply` **不消耗当前轮次**（每题最多 2 次免费澄清）。
  - **语音口述 + 3.5 秒锁外防抖**：支持直接按住发语音模拟开口面试（附加口述表达体检），也支持分段发多条消息（3.5 秒自动聚合防抢答，窗口内补发 `/stop` 或 `/hint` 智能冲刷草稿不吞字）。
  - **HTML 代码块与超长 `.md` 报告**：面试模式保留 `<pre><code>` 与行内 `<code>` 渲染（遇 400 自动降级纯文本不丢消息）；终审超 `3800` 字时先发摘要再附发 `interview_report_YYYYMMDD.md`。
  - **全链路隔离错题本**：暴露的短板以 `source="interview_weakness"` 写入 SQLite，默认从日常聊天、`/memory`、偷看日记与 `/debate` 中彻底屏蔽；下次开考优先复查、答透自动消号，`/interview wipe` 一键彻底销毁。面试期间自动避让流浪猫与辩论突袭推送。

### 2. 赛博流浪猫拾荒（`/cat`）—— 打破信息茧房的「广度」
双魂像散养的赛博流浪猫，钻进 **4 个免 Key、被推荐算法遗忘的互联网深海角落**（内置 150 条去重）：
- **Wikipedia 冷门随机词条**（中/英 REST 摘要并发抓取，自动滤除短桩与消歧义页）
- **GitHub 冷门怪仓库**（专捞 `3–80★` 怪人/复古/奇葩编程语言/生成艺术小仓，绝不碰主流热榜）
- **ArXiv 跨界冷门论文**（社会物理、博弈论、系外行星、人机交互、声学与认知怪实验）
- **Show HN 独立小作**（`3–120` 分个人创作者作品）

Eva 偏爱极客邪修，Una 偏爱星辰博物。Telegram 端每天白天（10:30–21:30）摇一次确定性随机计划，约 65% 概率空降 1 件奇珍；双端随时可发 `/cat` 或自然语言召唤。

### 3. 反算法回音室爆破器（`/debate`）—— 打破认知茧房的「深度」
- **双入口找靶**：发 `/debate 你的观点` 直接开火；发无参 `/debate` 则由 Eva 只读扫描日常双记忆库揪出你最固执的立场，先调 `web_search` 抓真实反方证据再 180° 开火。
- **有限 3 回合死斗**：支持文字或语音反驳，最多 3 轮（随时 `/stop` 提前结案，20 分钟超时自动散场，与 `/interview` 双向互斥）。
- **Una 冷酷逻辑裁判终审**：点名拆穿**你和 Eva 双方**踩到的具体谬误，给出 `0–100` 认知抗压分，并把沉淀出的「破茧洞见」静默写入长期 SQLite 记忆。
- **每周低频突袭**：Telegram 端支持每周随机 1 次傍晚突袭挑战（`EVA_DEBATE_AMBUSH=true/false` 可关，活跃面试期自动避让）。

### 4. 物理隔离 SQLite FTS5 RAG 与 Slim-Core 极简纪律
- **仅 7 个清爽 Python 模块**，统一 `SoulAgent` 内核（`core.py`），零第三方库依赖（`python -S`）即可跑完单元测试。
- **零向量库负担**：纯标准库 SQLite + FTS5，内置中文 2-gram/3-gram 切词、口语虚词降噪、BM25 + 标签 + 时效混合打分、同源去重合并与 22 轮后台漏记补录。
- **零骚扰**：`08:00` 精简早报（`EVA_NEWS_TIME=off` 可关）、`/deals` 纯手动按需拉取、零 SMTP 邮件推送。

---

## 命令速查

Telegram 启动时自动向原生 `/` 菜单注册 **9 个常用命令**（`/news`、`/deals`、`/cat`、`/debate`、`/interview`、`/memory`、`/clear`、`/status`、`/help`）；会话控制（`/hint`、`/next`、`/stop`）与首次白名单查询（`/id`）按需触发。

| 命令 | 作用 |
| :--- | :--- |
| `/interview` | 双模式技术面试引导（支持 `hard` / `easy` / `resume` / `jd` / `profile` / `reset` / `wipe`，Telegram 专属） |
| `/cat` | 派赛博流浪猫立刻去冷门深海叼 1 件不重复的数字奇珍 |
| `/debate [观点]` | 开启 3 回合回音室爆破对线（留空自动扫描记忆库挖靶子） |
| `/hint` · `/next` · `/stop` | 会话控制：求助提示 / 跳过当前面试题 / 提前结束面试或辩论并召唤 Una 终审 |
| `/news` | 立即生成今日精选 AI 早报（Hacker News + Hugging Face + RSS） |
| `/deals` | 手动拉取一次社区羊毛与优惠（纯按需，绝不后台刷屏） |
| `/memory` | 翻看当前灵魂的常驻日常核心记忆与对话轮数 |
| `/clear` | 清空当前短期对话上下文与活跃会话（长期 SQLite 记忆与简历档案不丢） |
| `/status` | 查看稳定在线时长、进程内存、双记忆库条数、面试档案与错题数、调度与今日 API 额度 |
| `/help` | 查看极简说明 *(Telegram 另支持 `/id` 获取白名单数字 ID)* |

---

## 系统架构

<div align="center">
  <img src="docs/assets/architecture.svg" alt="Una × Eva 极简反算法与双模式技术面试架构图" width="100%" />
</div>

| 模块 | 核心职责 |
| :--- | :--- |
| [`bot.py`](bot.py) | 启动入口、`.env` 加载、QQ C2C 协议与看图/SILK 媒体提取、双端引导 |
| [`core.py`](core.py) | 统一 `SoulAgent` 内核、4 步工具循环（6 工具）、语音/文档/会话路由、偷看日记、`ApiSafetyGuard`、60s 单循环调度 |
| [`interview_mode.py`](interview_mode.py) | Telegram V2 双模式技术面试引擎（`hard`/`easy`）、`.pdf`/`.docx`/`.md`/`.txt` 解析、PII 脱敏、4 阶段多轮博弈、三级 JSON 防泄露 |
| [`wild_modes.py`](wild_modes.py) | 四源流浪猫拾荒 + 散养调度、回音室 3 回合死斗 + Una 逻辑终审 + 每周突袭 |
| [`memory_rag.py`](memory_rag.py) | 纯标准库 SQLite FTS5 混合 RAG 存储（中文分词、`INTERNAL_SOURCES` 内部源隔离、自然语言遗忘） |
| [`news_digest.py`](news_digest.py) | 精简 `08:00` 每日 AI 早报聚合器与纯按需 `/deals` 抓取 |
| [`telegram_adapter.py`](telegram_adapter.py) | 零重型 SDK 纯 `httpx` Telegram 适配器（白名单、自动退群、9 命令菜单、HTML 代码块、`.md` 导出、3.5s 面试防抖） |

完整设计细节见 [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)。

---

## 5 分钟快速部署

### 方式一：Linux `systemd` 一键安装
```bash
git clone https://github.com/PHOENIX-collab-bot/Una.git
cd Una
sudo bash install.sh
```
编辑 `/opt/studybot/.env`（填入 `LLM_API_KEY` + `TELEGRAM_BOT_TOKEN` 和/或 `QQ_APPID` + `QQ_SECRET`），然后重启：
```bash
sudo systemctl restart studybot
journalctl -u studybot -n 30 -f
```

### 方式二：Docker Compose（GHCR）
```bash
cp .env.example .env   # 填入你的密钥
docker compose up -d
```

### 方式三：本地 Python
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python bot.py
```

> **交给 AI 编程助手托管部署？** 直接让 Agent 阅读 [`AGENTS.md`](AGENTS.md) 与 [`docs/AGENT_DEPLOY.md`](docs/AGENT_DEPLOY.md)。
> **详细配置与无损升级文档**：[`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md) 与 [`.env.example`](.env.example)。

---

## 零依赖单元测试

无需 `pip install`，纯 Python 标准库即可跑完回归测试：
```bash
python -S -m unittest discover -s tests -v
```

---

<div align="center">
  <a href="https://myuna.ggff.net"><strong>体验在线高定互动展示页</strong></a> · <a href="https://github.com/PHOENIX-collab-bot/Una"><strong>⭐ 给 Una × Eva 点 Star</strong></a>
</div>
