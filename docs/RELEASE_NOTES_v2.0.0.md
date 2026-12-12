## Una × Eva v2.0.0 — Slim-Core 极致精简架构发布

> *狠做减法，留下最纯粹、最耐用的双魂内核。*
> 合并重复引擎、砍掉 6,400+ 行臃肿叠加模块、指令从 40+ 收束至 6 个核心入口，**同时 100% 无损兼容旧版 `memories.db` / `eva_memories.db` 与 `.env`**。

---

### 核心变化

#### 1. 统一双魂引擎 `SoulAgent`（`core.py`），代码减重 ~68%
- 彻底合并原 `bot.py` 与 `eva_service.py` 两套重复的对话循环、工具调用与记忆检索逻辑，Una（QQ）与 Eva（Telegram）共享同一套轻量 `SoulAgent` 内核，各自保持原汁原味的人设、独立 SQLite FTS5 记忆库与只读姐妹偷看日记机制。
- 完整保留看图（Vision）、QQ SILK→WAV / Telegram Ogg 语音转文字（DeepSeek ASR）、联网搜索（Tavily / ddgs）以及网页/GitHub 正文精读。

#### 2. 极简 6 命令 + Telegram 自动可点击菜单
- 砍掉 30+ 冗余斜杠别名，全平台统一为 6 个清晰命令：`/news`、`/deals`、`/memory`、`/clear`、`/status`、`/help`（另保留 TG 首次配置用 `/id`）。
- Telegram 启动时自动调用 `setMyCommands` 注册左下角 `/` 菜单，点一下即可直达；记事、忘事（新增自然语言 `forget_memory`）、翻回忆、搜资料、读链接全部直接用自然语言触发。

#### 3. 羊毛改为纯按需 `/deals`，后台仅留 1 个早报定时
- 彻底移除 4 小时后台自动羊毛巡逻与遗留 SMTP 邮件推送，只有用户显式点击/发送 `/deals` 时才即时拉取一次社区羊毛，绝不后台刷屏。
- 精简 `08:00` 每日 AI 科技早报信源（Hacker News + Hugging Face Papers + 高信噪比 AI RSS），`EVA_NEWS_TIME` 留空或填 `off` 可完全关闭定时。

#### 4. 彻底移除的非核心臃肿项
- 移除 `admin_web.py`、`eva_service.py`、GitHub Trending 爬虫、`/双人` 剧场、23:30 定时打卡、`/拷打`、`/账本`、`/锐评`、遗留 SMTP 发邮件与 2 张未引用的旧图。

---

### 发行产物清单

| 产物 | 适用场景 |
| :--- | :--- |
| `una-linux-deploy.tar.gz` | Linux VPS 解压即用包（含精简 5 模块、`install.sh`、`.env.example`、`Dockerfile`） |
| `una_qq_bot-2.0.0-py3-none-any.whl` | 标准 Python Wheel 包（`pip install` 后可执行 `una-bot`） |
| `ghcr.io/phoenix-collab-bot/una:v2.0.0` | GitHub Packages 官方 Docker 镜像（同步打标 `latest`） |

---

### 从 v1.x 平滑升级（老记忆一条不丢）

```bash
cd /path/to/Una && git pull && sudo bash install.sh
```
已有 `.env` 里的旧配置项会被自动忽略，既有 `data/memories.db` 与 `data/eva_memories.db` 直接原样加载无需迁移。
