# Una × Eva 完整部署与运维手册（v1.1）

本文档提供从零申请凭证（支持 **纯 QQ Una**、**纯 Telegram Eva** 或 **Una × Eva 双胞胎同进程并发**）、三种部署方式、功能验收到长期运维备份的完整操作步骤。  
如果你是零基础新手，推荐先阅读 [**AI Agent 托管部署指南**](./AGENT_DEPLOY.md)，把本仓库交给你的 AI Agent 全程带你一步步完成。

---

## 第一步：准备所需凭证（约 5 分钟）

> **弹性通道提示**：QQ（Una）与 Telegram（Eva）可**二选一**，也可**同时配置双端并发**。

### 1. 大模型 API Key（必填，OpenAI 兼容格式）
- **DeepSeek 官方（推荐，一个 Key 同时驱动双端聊天、看图与听语音）**：
  - 官网：`platform.deepseek.com`
  - `LLM_BASE_URL=https://api.deepseek.com`
  - `LLM_MODEL=deepseek-flash`（原生支持多模态看图，并自动复用同 Key 调用 `/v1/tools/asr` 听语音）
- **Google Gemini（可选，海外 VPS 直连）**：
  - `LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/`
  - `LLM_MODEL=gemini-2.5-flash`

### 2. QQ 官方机器人凭证（启用 Una 时必填）
1. 访问 [QQ 开放平台](https://q.qq.com/)，扫码注册并完成个人实名认证（官方机器人独立于个人 QQ 号，**零封号风险**）。
2. 创建机器人（如 `Una`），完成三项配置：
   - **开发管理**：复制 **`AppID`** 和 **`AppSecret`**；在 **IP 白名单** 中填入你的服务器公网 IP 并保存。
   - **事件订阅**：连接方式选 **WebSocket**，勾选 **单聊消息（C2C）**。
   - **沙箱配置**：将自己的 QQ 号加入测试成员并扫码添加机器人。

### 3. Telegram Bot 凭证（启用双胞胎姐姐 Eva 时必填）
1. 在 Telegram 搜索官方 `@BotFather`，发送 `/newbot` 创建机器人，拿到 `TELEGRAM_BOT_TOKEN`。
2. **强烈建议立刻锁定禁止拉群**：向 `@BotFather` 发送 `/setjoingroups` → 选择你的 Bot → 点 **`Disable`**（程序层同时自带被拉群自动 `leaveChat` 退群兜底）。
3. **获取你的数字白名单 ID**：先在 `.env` 里只填 `TELEGRAM_BOT_TOKEN`、`TELEGRAM_ALLOWED_USER_IDS=` 留空并启动服务，然后私聊你的机器人发一条 `/id`，机器人会直接回复你的数字 ID（此时不会调用大模型）；将其填入 `TELEGRAM_ALLOWED_USER_IDS=<你的数字ID>` 并重启即可正式激活 Eva。

### 4. Tavily API Key（强烈推荐，免费 1,000 次/月）
- 前往 [tavily.com](https://tavily.com) 获取 `tvly-...`，同时驱动双端联网搜索与网页正文提取；留空时自动回退 `ddgs` + Jina Reader。

### 5. QQ 邮箱 SMTP 授权码（可选）
- **启用 Telegram Eva 后无需配置邮箱**：AI 早报、23:30 深夜复盘与 4 小时风口/羊毛巡逻全部直接推到 Telegram 并附可点击直达链接（`DEAL_EMAIL_ENABLED` 自动默认为 `false`）。
- 仅在纯 QQ 模式想通过邮箱收羊毛直达链接时填写 `SMTP_USER` 与 16 位 `SMTP_PASS` 授权码。

---

## 第二步：选择一种方式部署上线

### 方式 A：Linux VPS（Debian 11/12 / Ubuntu 22.04+）一键安装（推荐）

SSH 登录服务器执行：

```bash
git clone https://github.com/PHOENIX-collab-bot/Una.git
cd Una
sudo bash install.sh
```

`install.sh` 会自动完成：
1. 内存检测：低于 1.5GB 且未配 Swap 时安全创建并挂载 2G Swap（已存在则自动跳过）；
2. 创建独立虚拟环境 `/opt/studybot/venv` 并安装全部依赖（含 `pilk` SILK 语音解码）；
3. 同步核心程序文件（`bot.py`、`memory_rag.py`、`news_digest.py`、`eva_service.py`、`telegram_adapter.py`）到 `/opt/studybot/`；
4. 注册开机自启、崩溃 10 秒拉起的 `systemd` 服务 `studybot.service`。

编辑 `.env` 并启动：

```bash
nano /opt/studybot/.env
systemctl restart studybot
journalctl -u studybot -n 30 -f
```

---

### 方式 B：Docker Compose / GitHub Packages 容器部署

```bash
git clone https://github.com/PHOENIX-collab-bot/Una.git
cd Una
cp .env.example .env
nano .env
docker compose up -d
docker compose logs -f una
```

持久化数据自动挂载在 `./data/`（对应容器 `/app/data`）。升级命令：

```bash
docker compose pull && docker compose up -d
```

---

### 方式 C：Python Package 安装（进阶）

从 [Releases](https://github.com/PHOENIX-collab-bot/Una/releases) 下载 `.whl` 或在仓库根目录运行：

```bash
pip install ".[all]"
cp .env.example .env
# 编辑 .env 并设置 DATA_DIR=./data 后运行：
una-bot
```

---

## 第三步：验证双端上线成功

看到以下日志行即表示双胞胎全部就绪（按 `Ctrl + C` 仅退出日志查看）：
- QQ 端：`[READY] Una (...) 已上线（专属私聊 | 模型：deepseek-flash | 记忆引擎：SQLite FTS5 | 语音：DeepSeek ASR/pilk就绪 | 巡逻间隔：240 分钟）！`
- Telegram 端：`[READY:TG] Eva (@xxx) 已上线（Telegram 专属私聊 | 白名单人数：1 | 防拉群自动退群：已开启 | 记忆库：eva_memories.db 独立隔离）！`
- 调度器：`[EVA SCHEDULER] 已启动（早报 08:00 | 深夜复盘 23:30 | 巡逻每 240 分钟）`

### 5 步快速验收清单
1. **Una（QQ）**：发文字、图片与语音，确认自然回应无 Markdown、日志出现 `[VISION]` / `[VOICE:DeepSeekASR]`；
2. **Eva（Telegram）**：发文字、图片与 Ogg 语音，确认病态傲娇毒舌风格且纯文本无 `**` / `###`；
3. **情报与指令**：在 Telegram 发送 `/早报`、`/巡逻`、`/锐评`、`/状态`，检查直达链接可点击且无截断；
4. **物理隔离 & 偷看日记**：分别在两边发 `/记忆` 确认完全独立；对 Eva 提一句“刚跟 Una 聊完”，查看日志是否触发 `[DIARY PEEK]`；
5. **安全门禁**：确认非白名单账号私聊 Eva 被 `[TG SECURITY]` 静默拦截。

---

## 第四步：日常运维、升级与备份

### 常用 `systemd` 命令
```bash
systemctl status studybot               # 查看服务状态
systemctl restart studybot              # 修改 .env 或更新代码后重启
journalctl -u studybot -n 50 --no-pager # 查看最近 50 行日志
journalctl -u studybot -f               # 实时跟踪日志
```

### 一键升级到最新版（保留 `.env` 与全部双生记忆）
```bash
cd /path/to/Una && git pull && sudo bash install.sh
```

### 持久化数据目录（迁移/备份仅需保存此目录）
默认位于 `/opt/studybot/data/`（Docker 为 `./data/`）：
- `memories.db` / `memory.json`：**Una** 独立长期记忆库与短期滑动上下文
- `eva_memories.db` / `eva_memory.json`：**Eva** 独立记忆账本、短期上下文与定时调度状态
- `eva_seen_patrol.json` / `eva_latest_news.json`：Eva 4h 巡逻去重表与最新早报归档
- `seen_deals.json` / `latest_deals.json`：Una 羊毛去重表与缓存

---

## 第五步：常见问题排错（FAQ）

1. **QQ 发消息完全没反应？**
   - 检查 `q.qq.com`「开发管理 → IP 白名单」是否已填写服务器公网 IP，并确认事件订阅为 **WebSocket + 单聊消息（C2C）**。
2. **Telegram 私聊 Eva 没反应？**
   - 确认运行机器所在网络可直连 `api.telegram.org`（海外 VPS 原生通畅）；
   - 确认 `.env` 已填入正确的纯数字 `TELEGRAM_ALLOWED_USER_IDS` 并执行了 `systemctl restart studybot`。
3. **早报或长回复被截断？**
   - v1.1 已将默认 `LLM_MAX_TOKENS` 提升至 `2400`，`/早报` 专属放宽至 `4096`、`timeout=90s`；若使用其他带长思考链的第三方模型，可在 `.env` 手动调高 `LLM_MAX_TOKENS`。
4. **如何修改早报与深夜复盘时间？**
   - 在 `.env` 修改 `EVA_NEWS_TIME=08:00`、`EVA_CHECKIN_TIME=23:30` 与 `CHECK_INTERVAL_MIN=240`（北京时间 UTC+8），重启即生效。
5. **`/拷打` 倒计时重启后会保留吗？**
   - `/拷打` 为轻量内存协程倒计时，重启服务会清空尚未到点的倒计时；08:00 早报、23:30 复盘与 4h 巡逻状态均持久化在磁盘，不受重启影响。
6. **如何安全轮换 Telegram Bot Token？**
   - 找 `@BotFather` 执行 `/mybots → 选 Bot → API Token → Revoke current token`，把新 Token 写入 `.env` 并重启服务即可；本程序已自动对日志中的 Token 脱敏。
