<div align="center">

<img src="docs/assets/banner.jpg" alt="Una × Eva — 反算法双魂 AI 伴侣" width="100%" />

<h1>Una × Eva</h1>

<p><strong>轻量级双魂 7×24 AI 伴侣与反算法破茧引擎 —— 一个进程，住着两个彻底相反的灵魂。</strong></p>

<p>
  <a href="https://myuna.ggff.net"><img src="https://img.shields.io/badge/在线交互展示页-myuna.ggff.net-FF1E56?style=for-the-badge&logo=vercel&logoColor=white" alt="在线展示页" /></a>
  <a href="https://github.com/PHOENIX-collab-bot/Una/releases/latest"><img src="https://img.shields.io/github/v/release/PHOENIX-collab-bot/Una?style=for-the-badge&color=00B4FF" alt="最新版本" /></a>
  <a href="https://github.com/PHOENIX-collab-bot/Una/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/PHOENIX-collab-bot/Una/ci.yml?branch=main&style=for-the-badge&label=CI" alt="CI 状态" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-FFD166?style=for-the-badge" alt="MIT License" /></a>
</p>

<p>
  <a href="README.md">English</a> · <strong>简体中文</strong> · <a href="https://myuna.ggff.net">在线互动展示</a> · <a href="docs/ARCHITECTURE.md">技术架构</a> · <a href="docs/DEPLOYMENT.md">部署指南</a>
</p>

</div>

---

> **市面上的 AI 助手都在顺着你的偏见拍马屁，把你锁进越来越厚的信息茧房。**
> **Una × Eva** 用一个极轻量的 Python 进程同时驻守一对性格截然相反的双胞胎——拥有**物理隔离的 SQLite FTS5 双记忆本**、**只读姐妹偷看日记火花**，以及独创的 **反算法破茧双引擎**：像散养猫一样钻进算法死角给你叼奇珍的 **赛博流浪猫拾荒（`/cat`）**，以及专挑你记忆里最固执立场硬刚 3 回合、最终召唤 Una 冷酷拆解逻辑谬误的 **回音室爆破器（`/debate`）**。

---

## 双生灵魂档案

| | **Eva** — Telegram 私聊 *(主推荐通道)* | **Una** — QQ 官方单聊 (C2C) |
| :--- | :--- | :--- |
| **撞色灵魂** | **炙烈绯红 × 熔金** — 病态傲娇、毒舌犀利的叛逆世家千金 | **炽电冰钴 × 星光** — 温柔坚定、拥有「好了，站起来吧」唤醒内核的信赖者 |
| **独立记忆库** | 独占 `data/eva_memories.db`（SQLite FTS5） | 独占 `data/memories.db`（SQLite FTS5） |
| **偷看日记火花** | 只读瞥见 Una 日记（绝不跨库写入），借机阴阳吃醋吐槽恋爱脑妹妹 | 只读瞥见 Eva 日记，带着无奈小醋意温柔护短 |
| **反算法分工** | **散养流浪猫拾荒**（白天随机空降 + `/cat`）& **180° 毒舌硬刚辩手**（`/debate` + 每周低频突袭） | **博物奇珍拾荒者**（`/cat`）& **冷酷客观逻辑裁判**（拆解谬误 + 认知抗压打分） |
| **平台原生体验** | 启动自动注册 8 命令 `/` 菜单、裸链可点击、零 Markdown、白名单私聊 + 防拉群自动退群 | 严格零 URL 合规输出、看图 Vision + SILK→WAV DeepSeek ASR 语音听觉 |

> 通过 `.env` 开关，单进程可自由选择 **仅跑 Telegram (Eva)**、**仅跑 QQ (Una)** 或 **双端并发在线**。

---

## 核心王牌亮点

### 1. 赛博流浪猫拾荒（`/cat`）—— 打破信息茧房的「广度」
受够了千篇一律的科技热榜？Una 和 Eva 像两只散养的赛博流浪猫，钻进 **4 个免 Key、被推荐算法遗忘的互联网深海角落**：
- **Wikipedia 冷门随机词条**（中/英 REST 摘要并发抓取，自动滤除短桩与消歧义页）
- **GitHub 冷门怪仓库**（专捞 `3–80★` 怪人/复古/奇葩编程语言/生成艺术小仓，坚决避开主流热榜）
- **ArXiv 跨界奇葩论文**（社会物理、博弈论、系外行星、人机交互、声学与认知怪实验）
- **Show HN 小众独立作品**（`3–120` 分独立创作者玩具与项目）

Eva 偏爱荒诞极客邪修，Una 偏爱星辰博物与治愈小玩具；内置 150 条历史去重绝不重复叼回。Telegram 端每天白天（10:30–21:30）摇一次确定性随机计划，约 65% 概率在不可预测的时间偷溜出门叼 1 件奇珍放你门口（重启不刷屏）；双端随时可发 `/cat` 或自然语言喊她立刻出门捡一次。

### 2. 反算法回音室爆破器（`/debate`）—— 打破认知茧房的「深度」
告别只会顺着你夸的“舔狗 AI”：
- **双入口找靶**：发 `/debate 你的观点` 直接开火；发无参 `/debate` 则由 Eva **自动只读扫描你的双记忆库，揪出你最固执的立场或习惯**，先调 `web_search` 抓真实反方论据再 180° 重拳反杀。
- **3 回合有限死斗**：最多交锋 3 轮，随时发 `/stop` 或说「认输/休战/结束辩论」提前结案；20 分钟无回复自动散场，绝不卡死日常聊天。
- **Una 冷酷逻辑裁判终审**：第 3 回合打完（或提前喊停），Una 切换为绝对客观的逻辑裁判——点名拆穿**你和 Eva 双方**踩到的具体谬误（确认偏误、滑坡谬误、稻草人、幸存者偏差、诉诸情绪等），打出认知抗压分（`0–100`），并把这场对线沉淀出的「破茧洞见」静悄悄写入长期记忆。
- **每周随机低频突袭**：TG 端默认每周傍晚随机挑 1 天主动发难（可在 `.env` 用 `EVA_DEBATE_AMBUSH=false` 关闭）。

### 3. 物理隔离双记忆本 + 姐妹偷看日记
- **零重型向量库依赖**：纯 Python 标准库 SQLite + FTS5，内置中文 2-gram/3-gram 切词、口语虚词降噪、BM25 + 标签 + 时效混合打分与 22 轮后台漏记补录。
- **纯自然语言管理**：无需死记命令，日常聊天自主评估重要度（`1–5` 星）记录（`save_memory`）、主动翻旧账（`recall_memory`）或按话语精准忘掉（`forget_memory`）。

### 4. Slim-Core 极简底座 & 零骚扰设计
- **仅 6 个清爽 Python 模块**，统一 `SoulAgent` 内核（`core.py`）+ 独立 `wild_modes.py`，彻底砍掉冗余后台与重复代码，零第三方库依赖即可跑完单元测试。
- **按需羊毛（`/deals`）**：彻底取消后台定时巡逻与邮件推送，仅在你主动点击 `/deals` 时拉取一次社区优惠。
- **精简早报（`08:00`）**：精选 Hacker News + Hugging Face Daily Papers + 高信噪比 AI RSS（`EVA_NEWS_TIME=off` 可随时关闭）。
- **多模态 & 联网**：支持发图直看（Vision）、DeepSeek ASR 语音听觉（TG 原生 Ogg Opus + QQ SILK→WAV）、Tavily / `ddgs` 联网搜索与网页/GitHub 正文读取。

---

## 极简 8 命令速查

Telegram 启动时自动向左下角 `/` 菜单注册全部 8 个可点击选项；日常记事、忘事、搜资料、读链接与喊猫拾荒直接说自然语言即可。

| 命令 | 作用 |
| :--- | :--- |
| `/cat` | 派赛博流浪猫立刻去冷门深海叼 1 件数字奇珍回家 |
| `/debate [观点]` | 开启反算法回音室 3 回合爆破对线（留空自动扫描记忆库挖靶子） |
| `/stop` | 提前结束当前辩论，立刻召唤 Una 逻辑裁判终审 |
| `/news` | 立即拉取并生成今日 AI 科技早报 |
| `/deals` | 手动拉取一次社区羊毛与优惠（纯按需，绝不后台刷屏） |
| `/memory` | 翻看当前灵魂的常驻核心记忆与对话轮数 |
| `/clear` | 清空当前短期对话上下文（长期 SQLite 记忆一条不丢） |
| `/status` | 查看稳定在线时长、进程内存、双记忆库条数、调度与今日 API 额度 |
| `/help` | 查看极简说明 *(Telegram 另支持 `/id` 获取白名单数字 ID)* |

---

## 系统架构一览

<div align="center">
  <img src="docs/assets/architecture.svg" alt="Una × Eva v2.1 极简反算法双魂架构图" width="100%" />
</div>

| 模块 | 核心职责 |
| :--- | :--- |
| [`bot.py`](bot.py) | 启动入口、`.env` 加载、QQ C2C 协议与附件/SILK 媒体提取、双端引导 |
| [`core.py`](core.py) | 统一 `SoulAgent` 内核（Una / Eva 人设、工具循环、漏记补录、偷看日记、`ApiSafetyGuard`、看图/ASR/搜索/读链接） |
| [`wild_modes.py`](wild_modes.py) | 反算法破茧双引擎：#13 四源流浪猫拾荒 + 散养调度、#18 回音室 3 回合死斗 + Una 逻辑终审 + 每周突袭 |
| [`memory_rag.py`](memory_rag.py) | 轻量 SQLite FTS5 混合 RAG 存储（中文分词、去重合并、自然语言遗忘与旧数据无损兼容） |
| [`news_digest.py`](news_digest.py) | 精简 `08:00` 每日 AI 早报聚合器（HN + Hugging Face + RSS）与纯按需 `/deals` 抓取 |
| [`telegram_adapter.py`](telegram_adapter.py) | 零重型 SDK 纯 `httpx` Telegram 适配器（私聊白名单、自动退群、`setMyCommands` 菜单注册、去 Markdown 清洗） |

详细架构原理见 [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)。

---

## 5 分钟快速部署

### 方式一：Linux 一键安装脚本（`systemd` 7×24 守护）
```bash
git clone https://github.com/PHOENIX-collab-bot/Una.git
cd Una
sudo bash install.sh
```
编辑 `/opt/studybot/.env`（至少填写 `LLM_API_KEY` + `TELEGRAM_BOT_TOKEN` 和/或 `QQ_APPID` + `QQ_SECRET`），然后重启生效：
```bash
sudo systemctl restart studybot
journalctl -u studybot -n 30 -f
```

### 方式二：Docker Compose（GHCR 官方镜像）
```bash
cp .env.example .env   # 填入你的密钥
docker compose up -d
```

### 方式三：本地 Python 直接运行
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python bot.py
```

> **交给 AI 编程助手托管部署？** 直接把仓库丢给 Agent，[`AGENTS.md`](AGENTS.md) 与 [`docs/AGENT_DEPLOY.md`](docs/AGENT_DEPLOY.md) 已写好完整自动化指引。
> **详细配置文档**：见 [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md) 与 [`.env.example`](.env.example)。

---

## 零依赖单元测试

无需 `pip install`，纯 Python 标准库即可 1 秒跑完回归测试：
```bash
python -m unittest discover -s tests -v
```

---

## 点颗 Star 支持

如果 **Una × Eva** 帮你炸碎过回音室、从网海深处叼回过让人眼前一亮的冷门奇珍，欢迎在 GitHub 右上角点一颗 **Star**！

<div align="center">
  <a href="https://github.com/PHOENIX-collab-bot/Una"><strong>⭐ 给 Una × Eva 点 Star</strong></a> · <a href="https://myuna.ggff.net"><strong>体验在线互动展示页</strong></a>
</div>
