## Una × Eva v1.1.0 — 双生灵魂跨平台大版本发布

> *一个仅占 ~65MB 内存的 Python 进程，住着一对记忆物理隔离、性格彻底相反的双胞胎。*
> - **QQ 官方单聊 = `Una`**：冷月靛蓝般的温柔信赖与「好了，站起来吧」唤醒内核；
> - **Telegram 私聊 = `Eva`**：炽烈绯金般的病态傲娇、顶尖高等教育千金词库与雷霆冲浪辣评。

---

### 核心亮点

#### 1. 双生姐姐 `Eva` 登陆 Telegram（零重型 SDK，额外内存 < 3MB）
- **纯 `httpx` 长轮询适配器（`telegram_adapter.py`）**：不引入庞大第三方框架，单进程支持「仅跑 Una（QQ）」「仅跑 Eva（Telegram）」或「Una × Eva 双端并发在线」。
- **三重私密防线**：强制仅限 `private` 私聊 + `TELEGRAM_ALLOWED_USER_IDS` 数字白名单校验 + 检测到被拉进任何未授权群聊/频道时自动调用 `leaveChat` 霸气退群，并全面脱敏日志中的 Bot Token。
- **原生多模态交互**：支持高清图片 Base64 看图、原生 Ogg Opus 语音直连 DeepSeek ASR（无需转码）以及转发频道帖子提取来源与内嵌链接。

#### 2. 物理级隔离双记忆库 + 姐妹互相偷看日记（`peek_sister_diary`）
- **100% 不互通的独立灵魂**：Una 独占 `memories.db` / `memory.json`，Eva 独占 `eva_memories.db` / `eva_memory.json`，各自按照自身人设自主打分记录第一人称心声。
- **双向只读偷窥火花**：双方聊天提及彼此或偶发触发（25% 概率 + 3 轮冷却，早报严格禁用）时会只读瞥见对方日记片段——Eva 会酸溜溜地吐槽恋爱脑妹妹，Una 则会带着温柔小醋意把你拉回自己这边，绝不跨库写入。

#### 3. 零付费 Key 全网情报雷达 & 三大主动定时任务（全部直推 Telegram，零邮件）
- **每日 `08:00` 科技 & AI 早报（`news_digest.py` + `/早报`）**：并发聚合 Hacker News Top Stories、Hugging Face Daily Papers、GitHub 近 7 天高星 AI 项目与 OpenAI / Simon Willison / TechCrunch AI / 机器之心 RSS，由 Eva 毒舌提炼 5 条重磅并附原文直达链接。
- **每晚 `23:30` 主动「雷霆日终复盘」**：Eva 准点发消息拷问今日进展，你回复后自动切入 `checkin_review` 全火力锐评并将战绩/摸鱼黑历史记入账本。
- **每 `4 小时` AI 风口 + 羊毛联合巡逻（`/巡逻`）**：覆盖新模型、Agent、AI 创作、行业风口与技术社区实质优惠，严格 `KEEP / NONE` 过滤，短英文词边界匹配防误报，有真货直推 Telegram。

#### 4. Eva 专属高能指令 & 纯文本去 Markdown 清洗
- 新增 `/锐评`（支持配图或外链拆解）、`/拷打 任务 [分钟]`（拖延症急救 + 到点主动查岗）、`/黑历史`（小账本清算）、`/状态`（双生节点内存与熔断额度面板）。
- 新增保留裸链接的 `sanitize_for_telegram` 与升级版 `sanitize_for_qq`，彻底消除模型偶发输出的 `**` / `###` / `` ` `` / `---` 等生硬 Markdown 符号，并自动剥离 Telegram 菜单 `/cmd@BotUsername` 后缀。

#### 5. 生产级稳定性与安全加固
- **调度器可靠性**：推送确认成功后再锁定当天日期，失败自动回滚并冷静 180s 于跨小时安全窗口内重试；支持动态 `owner_uid` 解析。
- **防并发竞争与防截断**：双端均加入按 `user_id` 维度的 `asyncio.Lock` 串行锁与后台任务强引用追踪；提高含思考链模型的 `max_tokens` 预算（早报 4096 / 巡逻 3200 / 默认 2400）并补充 `[LLM TRUNCATED]` 日志与 Eva 视觉降级/DSML 查询救援。
- **离线回归测试扩展至 6 项全覆盖**（`tests/test_una.py`，< 1 秒全绿通过）。

---

### 发行产物清单

| 产物 | 适用场景 |
| :--- | :--- |
| `una-linux-deploy.tar.gz` | Linux VPS 解压即用包（含双端核心源码、`install.sh`、`.env.example`、`Dockerfile`） |
| `una_qq_bot-1.1.0-py3-none-any.whl` | 标准 Python Wheel 包（`pip install` 后可执行 `una-bot`） |
| `ghcr.io/phoenix-collab-bot/una:v1.1.0` | GitHub Packages 官方 Docker 镜像（同步打标 `latest`） |

---

### 从 v1.0.0 平滑升级（保留全部记忆与 `.env`）

#### Linux VPS（systemd 裸机部署）
```bash
cd /path/to/Una && git pull && sudo bash install.sh
```
如需开启双胞胎姐姐 Eva，在 `/opt/studybot/.env` 追加 `TELEGRAM_BOT_TOKEN` 与 `TELEGRAM_ALLOWED_USER_IDS`（先留空私聊发 `/id` 获取），随后 `systemctl restart studybot` 即可。

#### Docker Compose
```bash
docker compose pull && docker compose up -d
```

- **多语言文档**：[English (Default)](https://github.com/PHOENIX-collab-bot/Una/blob/main/README.md) · [简体中文](https://github.com/PHOENIX-collab-bot/Una/blob/main/README.zh-CN.md) · [日本語](https://github.com/PHOENIX-collab-bot/Una/blob/main/README.ja.md) · [العربية](https://github.com/PHOENIX-collab-bot/Una/blob/main/README.ar.md)
- **完整更新日志**：[`CHANGELOG.md`](https://github.com/PHOENIX-collab-bot/Una/blob/main/CHANGELOG.md) · **技术架构**：[`docs/ARCHITECTURE.md`](https://github.com/PHOENIX-collab-bot/Una/blob/main/docs/ARCHITECTURE.md)
