<div align="center">

<img src="docs/assets/banner.jpg" alt="Una × Eva — 反算法双魂 AI 伴侣" width="100%" />

<h1>Una × Eva</h1>

<p><strong>轻量级双魂 7×24 AI 伴侣与反算法破茧引擎 —— 一个进程，住着两个彻底相反的灵魂。</strong></p>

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

> **大多数 AI 助手都在顺着你的偏见拍马屁，把你锁进越来越厚的信息茧房。**
> **Una × Eva** 用一个轻量 Python 进程同时驻守一对性格截然相反的双胞胎——拥有**物理隔离的 SQLite FTS5 双记忆本**、**只读姐妹偷看日记火花**，内置钻进算法死角叼奇珍的**赛博流浪猫拾荒（`/cat`）**，以及 3 回合硬刚后由 Una 冷酷拆解逻辑谬误的**回音室爆破器（`/debate`）**。

---

## 双生灵魂档案

| | **Eva** — Telegram 私聊 *(主推荐通道)* | **Una** — QQ 官方单聊 (C2C) |
| :--- | :--- | :--- |
| **灵魂与色调** | **法拉利绯红 × 香槟金** — 病态傲娇、毒舌犀利的叛逆世家千金 | **克莱因电蓝 × 冰银** — 温柔坚定、拥有「好了，站起来吧」唤醒内核的信赖者 |
| **独立记忆库** | 独占 `data/eva_memories.db`（SQLite FTS5） | 独占 `data/memories.db`（SQLite FTS5） |
| **偷看日记火花** | 只读瞥见 Una 日记（零跨库写入），借机吃醋吐槽恋爱脑妹妹 | 只读瞥见 Eva 日记，带着无奈小醋意温柔护短 |
| **反算法分工** | **散养流浪猫拾荒**（白天随机空降 + `/cat`）& **180° 毒舌硬刚辩手**（`/debate` + 每周低频突袭） | **博物奇珍拾荒者**（`/cat`）& **冷酷客观逻辑裁判**（拆解谬误 + `0–100` 抗压打分） |
| **平台原生体验** | 零 SDK `httpx`、自动注册 8 命令菜单、裸链可点击、白名单私聊 + 自动退群 | 严格零 URL 合规输出、看图 Vision + SILK→WAV DeepSeek ASR 语音听觉 |

> 通过 `.env` 开关，单进程可自由选择 **仅跑 Telegram (Eva)**、**仅跑 QQ (Una)** 或 **双端并发在线**。

---

## 核心能力

### 1. 赛博流浪猫拾荒（`/cat`）—— 打破信息茧房的「广度」
双魂像散养的赛博流浪猫，钻进 **4 个免 Key、被推荐算法遗忘的互联网深海角落**（内置 150 条去重）：
- **Wikipedia 冷门随机词条**（中/英 REST 摘要并发抓取，自动滤除短桩与消歧义页）
- **GitHub 冷门怪仓库**（专捞 `3–80★` 怪人/复古/奇葩编程语言/生成艺术小仓，绝不碰主流热榜）
- **ArXiv 跨界冷门论文**（社会物理、博弈论、系外行星、人机交互、声学与认知怪实验）
- **Show HN 独立小作**（`3–120` 分个人创作者作品）

Eva 偏爱极客邪修，Una 偏爱星辰博物。Telegram 端每天白天（10:30–21:30）摇一次确定性随机计划，约 65% 概率在不可预测的时间空降 1 件奇珍；双端随时可发 `/cat` 或自然语言召唤。

### 2. 反算法回音室爆破器（`/debate`）—— 打破认知茧房的「深度」
- **双入口找靶**：发 `/debate 你的观点` 直接开火；发无参 `/debate` 则由 Eva 只读扫描双记忆库揪出你最固执的立场，先调 `web_search` 抓真实反方证据再 180° 开火。
- **有限 3 回合死斗**：最多交锋 3 轮，随时 `/stop` 或说「认输/休战」提前结案；20 分钟无回复自动散场，绝不卡死日常聊天。
- **Una 冷酷逻辑裁判终审**：点名拆穿**你和 Eva 双方**踩到的具体谬误，给出 `0–100` 认知抗压分，并把沉淀出的「破茧洞见」静默写入长期 SQLite 记忆。
- **每周低频突袭**：Telegram 端支持每周随机 1 次傍晚突袭挑战（`EVA_DEBATE_AMBUSH=true/false` 随时开关）。

### 3. 物理隔离 SQLite FTS5 RAG 与只读姐妹日记
- **零向量库负担**：纯标准库 SQLite + FTS5，内置中文 2-gram/3-gram 切词、口语虚词降噪、BM25 + 标签 + 时效混合打分与 22 轮后台漏记补录。
- **纯自然语言管理**：日常聊天自主完成记事（`save_memory`）、回忆（`recall_memory`）与精准遗忘（`forget_memory`）；`peek_sister_diary` 严格只读，零跨库写入。

### 4. Slim-Core 极简工程纪律
- **仅 6 个清爽 Python 模块**，统一 `SoulAgent` 内核（`core.py`）+ 独立 `wild_modes.py`，零第三方库依赖即可跑完单元测试。
- **零骚扰**：`08:00` 精简早报（`EVA_NEWS_TIME=off` 可关）、`/deals` 纯手动按需拉取、零 SMTP 邮件推送。
- **多模态 & 联网**：支持发图直看（Vision）、DeepSeek ASR 语音听觉（TG Ogg Opus + QQ SILK→WAV）、Tavily / `ddgs` 搜索与防 SSRF 网页/GitHub 正文读取。

---

## 极简命令速查

Telegram 启动时自动向原生 `/` 菜单注册 **8 个常用命令**（`/news`、`/deals`、`/cat`、`/debate`、`/memory`、`/clear`、`/status`、`/help`）；辩论中途退出（`/stop`）与首次白名单查询（`/id`）按需触发。

| 命令 | 作用 |
| :--- | :--- |
| `/cat` | 派赛博流浪猫立刻去冷门深海叼 1 件不重复的数字奇珍 |
| `/debate [观点]` | 开启 3 回合回音室爆破对线（留空自动扫描记忆库挖靶子） |
| `/stop` | 提前结束当前辩论，立刻召唤 Una 逻辑裁判终审 |
| `/news` | 立即生成今日精选 AI 早报（Hacker News + Hugging Face + RSS） |
| `/deals` | 手动拉取一次社区羊毛与优惠（纯按需，绝不后台刷屏） |
| `/memory` | 翻看当前灵魂的常驻核心记忆与对话轮数 |
| `/clear` | 清空当前短期对话上下文（长期 SQLite 记忆一条不丢） |
| `/status` | 查看稳定在线时长、进程内存、双记忆库条数、调度与今日 API 额度 |
| `/help` | 查看极简说明 *(Telegram 另支持 `/id` 获取白名单数字 ID)* |

---

## 系统架构

<div align="center">
  <img src="docs/assets/architecture.svg" alt="Una × Eva v2.1 极简反算法双魂架构图" width="100%" />
</div>

| 模块 | 核心职责 |
| :--- | :--- |
| [`bot.py`](bot.py) | 启动入口、`.env` 加载、QQ C2C 协议与看图/SILK 媒体提取、双端引导 |
| [`core.py`](core.py) | 统一 `SoulAgent` 内核、4 步工具循环、漏记补录、只读偷看日记、`ApiSafetyGuard` |
| [`wild_modes.py`](wild_modes.py) | 四源流浪猫拾荒 + 散养调度、回音室 3 回合死斗 + Una 逻辑终审 + 每周突袭 |
| [`memory_rag.py`](memory_rag.py) | 纯标准库 SQLite FTS5 混合 RAG 存储（中文分词、去重合并、自然语言遗忘） |
| [`news_digest.py`](news_digest.py) | 精简 `08:00` 每日 AI 早报聚合器与纯按需 `/deals` 抓取 |
| [`telegram_adapter.py`](telegram_adapter.py) | 零重型 SDK 纯 `httpx` Telegram 适配器（数字白名单、自动退群、菜单注册、去 Markdown） |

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
python -m unittest discover -s tests -v
```

---

<div align="center">
  <a href="https://myuna.ggff.net"><strong>体验在线高定互动展示页</strong></a> · <a href="https://github.com/PHOENIX-collab-bot/Una"><strong>⭐ 给 Una × Eva 点 Star</strong></a>
</div>
