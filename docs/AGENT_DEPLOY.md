# 小白专属：让你的 AI Agent 一键部署 Una × Eva

如果你对 Linux 命令行、SSH 或 Docker 运维不熟悉，**最省心的做法就是把本仓库直接交给你的 AI Agent**（如 **Antigravity、Cursor、Claude Code、OpenAI Codex、Windsurf** 等）。

本仓库根目录内置了标准化协议 [`AGENTS.md`](../AGENTS.md)，任何支持读取仓库的 AI Agent 打开后都会自动掌握 Una（QQ）与 Eva（Telegram）的架构、隐私安全红线与一键部署步骤，像私人运维工程师一样带你跑通。

---

## 协作流程图

```mermaid
sequenceDiagram
    actor User as 你（部署新手）
    participant Agent as 你的 AI Agent (Antigravity / Cursor / Claude Code)
    participant Platforms as QQ 开放平台 / Telegram BotFather / DeepSeek
    participant VPS as 你的 Linux VPS / Docker

    User->>Agent: 1. 打开本仓库并发送“一键领航提示词”
    Agent->>User: 2. 确认想启用 Una(QQ)、Eva(TG) 或双胞胎全开，列出极简凭证清单
    User->>Platforms: 3. 按指引申请对应凭证（并关闭 TG 拉群权限）
    User->>Agent: 4. 告知服务器部署方式与个性化称呼
    Agent->>VPS: 5. 生成配置并执行 install.sh 或 docker compose
    VPS-->>User: 6. 看到 [READY] / [READY:TG]，双端发消息验收上线
```

---

## 第一步：把仓库放到本地并用 AI Agent 打开

```bash
git clone https://github.com/PHOENIX-collab-bot/Una.git
```

*(没装 Git 也可直接在 GitHub 页面点击 **Code → Download ZIP** 解压，再用你的 AI Agent 打开文件夹。)*

---

## 第二步：复制一段提示词直接发给你的 Agent

### 场景 A：零基础部署双胞胎（Una + Eva 全家桶，最推荐）

```text
请先阅读本仓库的 AGENTS.md 和 docs/DEPLOYMENT.md。
我是零基础新手，想在我的服务器上部署 Una × Eva v1.1（QQ 的 Una + Telegram 的 Eva，或者先只开其中一个）。
请按以下节奏带我一步步完成（每次只让我做 1~2 件事，别一次丢一堆命令）：
1. 先问我打算开 QQ(Una)、Telegram(Eva) 还是双端全开，并只列出对应【必填】凭证的申请步骤；
2. 提醒我为 Telegram Bot 在 @BotFather 开启 /setjoingroups -> Disable 禁止拉群，并带我用 /id 拿到白名单数字 ID；
3. 帮我生成安全的配置操作命令（严禁把真实密钥写进仓库文件或提交到 Git），用 install.sh 或 docker compose 部署上线；
4. 部署完成后帮我核对日志中的 [READY]、[READY:TG]、[EVA SCHEDULER] 并带我做文字/图片/语音/早报验收。
```

---

### 场景 B：已部署 Una v1.0，想无损升级并激活 Telegram 姐姐 Eva

```text
请阅读 AGENTS.md 与 docs/RELEASE_NOTES_v1.1.0.md。
我的 Linux VPS 已经在跑 Una v1.0（目录 /opt/studybot，服务名 studybot）。
请帮我：
1. 在保留服务器现有 .env 与 memories.db 零丢失的前提下，同步升级到 v1.1；
2. 指导我在 @BotFather 创建 Eva 机器人、关闭加群权限，并安全追加 TELEGRAM_BOT_TOKEN 与 TELEGRAM_ALLOWED_USER_IDS 到服务器 .env；
3. 重启服务并检查 journalctl 日志，确认 Una 与 Eva 双端并发在线且记忆库物理隔离。
```

---

### 场景 C：定制专属于你的姐妹人设或作息时间

```text
请阅读 bot.py（Una 提示词）、eva_service.py（Eva 提示词）和 .env.example。
我想微调她们的名字、称呼、早报时间（EVA_NEWS_TIME）或深夜复盘时间（EVA_CHECKIN_TIME），或者调整部分性格细节。
请在不破坏 save_memory / recall_memory 工具、双向只读偷看日记、DSML 防泄漏、以及 Telegram 禁止 Markdown 输出规则的前提下帮我修改，改完后运行 `python -m unittest discover -s tests -v` 确认全部测试通过。
```

---

## 给新手的 4 条安全提醒

1. **绝不把真实密钥提交到公开仓库**：`QQ_SECRET`、`TELEGRAM_BOT_TOKEN`、`LLM_API_KEY`、`TAVILY_API_KEY` 只应保存在被 `.gitignore` 忽略的 `.env` 文件里。
2. **Telegram 必须配置数字白名单**：`TELEGRAM_ALLOWED_USER_IDS` 只填你自己的数字 ID；未配置白名单前机器人仅响应 `/id`，绝不消耗大模型额度。
3. **QQ 端别忘填公网 IP 白名单**：QQ 发消息无响应时，90% 是 `q.qq.com` 后台「开发管理 → IP 白名单」漏填了 VPS 公网 IP。
4. **自带防空转烧 Token 熔断保护**：双端共享 `ApiSafetyGuard`（20 次/分 · 300 次/天 · 连续 5 次报错熔断 120 秒），新手放心折腾也不会意外刷爆余额。
