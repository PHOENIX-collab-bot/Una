# Una × Eva 技术架构与核心机制解析（v1.1）

本文档面向开发者与希望深度定制 Una × Eva 的用户，详细阐述**单进程双生并发架构**、**物理隔离双 SQLite FTS5 混合 RAG**、**姐妹只读偷看日记机制**、**多模态视觉/语音流水线**、**零 Key AI 情报雷达**以及**防空转熔断安全阀**的工程实现细节。

---

## 1. 单进程双生并发架构（~65MB 常驻内存）

为了让两套性格完全相反、记忆严格隔离的 AI 伴侣能够稳定共存在一台 **2 核 1G 最低配 VPS** 上，v1.1 采用「单事件循环双适配器」设计，不引入任何重型 Telegram SDK 或独立数据库进程：

- **Una 通道（[`bot.py`](../bot.py)）**：通过官方 `qq-botpy` WebSocket 接入 QQ 单聊（C2C），免公网端口、零封号风险；
- **Eva 通道（[`telegram_adapter.py`](../telegram_adapter.py) + [`eva_service.py`](../eva_service.py)）**：纯 `httpx.AsyncClient` 长轮询（Long Polling），额外内存增量 **< 3MB**；
- **弹性运行模式**：`bot.py` 的 `main()` 根据 `.env` 自动判定——可仅启动 Una、仅启动 Eva，或双端同进程并发运行；
- **同用户串行锁**：Una 与 Eva 均维护按 `user_id` 维度的 `asyncio.Lock`（`chat_locks`），避免连续快发消息引发对话历史或复盘状态竞态。

---

## 2. 物理级隔离双 RAG 记忆库 + 只读偷看日记（`memory_rag.py`）

为了实现“聊几年都不丢记忆，单次对话上下文不膨胀，且双胞胎记忆严格不串库”，系统将存储层拆分为两套完全独立的 SQLite 数据库：

| 维度 | Una（QQ C2C） | Eva（Telegram Private） |
| :--- | :--- | :--- |
| 长期记忆库 | `data/memories.db` | `data/eva_memories.db` |
| 短期滑动窗口与状态 | `data/memory.json` | `data/eva_memory.json` |
| 心声写入风格 | 温柔细腻、第一人称珍惜 | 嘴硬傲娇、高端词库阴阳 + 雷霆吐槽 |
| 跨库写入 | **绝对禁止** | **绝对禁止** |
| 姐妹只读偷窥 | `peek_sister_diary(eva_rag)` | `peek_sister_diary(una_rag)` |

```mermaid
flowchart TB
    subgraph WritePath["各自独立写入通道（互不串写）"]
        W1["自主调用 save_memory<br/>评 3~5 分 + 人设心声 + 3~6 同义 Tags"]
        W2["用户手动 /记住 内容<br/>直接置顶 pinned=1, ★5"]
        W3["满 22 轮后台漏记补录器<br/>异步扫描最旧 6 轮补录 3~4 分事实"]
    end

    W1 & W2 & W3 --> Dedup["智能去重与 Tags 合并<br/>(SequenceMatcher ≥ 0.82 原地更新)"]
    Dedup --> SQLite[("SQLite WAL 表 memories<br/>+ FTS5 虚拟表 memories_fts")]

    subgraph ReadPath["双通道读取 + 姐妹只读偷窥"]
        R1["常驻视野（Top 12）<br/>所有永存 pinned + 最高星级最新记忆"]
        R2["通道 A：潜意识自动联想（<5ms）<br/>中文 2-gram + 语气词降噪 + BM25/Tags 混合打分"]
        R3["通道 B：主动回忆工具 recall_memory<br/>跨词/按分类翻查本人全库"]
        R4["只读偷看 peek_sister_diary<br/>提及姐妹必触发 / 平时 25% + 3 轮冷却<br/>早报场景强制关闭 (prob=0.0)"]
    end

    SQLite --> R1 & R2 & R3
    R1 & R2 & R3 & R4 --> LLM["注入各自独立 System Prompt"]
```

### 关键工程取舍
- **为什么不用本地 Embedding / 向量库？** `bge-m3` 等本地向量模型占用 600MB~1.5GB 内存，在 1G VPS 上极易 OOM；Python 内置 `sqlite3` + FTS5 内存增量 < 5MB，检索耗时 **< 5ms**。
- **中文分词与跨词联想方案**：
  1. 轻量中文 2-gram / 3-gram 切分 + 语气助词切分（`的了吗呢吧啊呀哦嘛哇`）+ 90+ 口语虚词降噪；
  2. 写入时由模型附带 3~6 个同义场景 `tags`，FTS5 对 `tags_tok` 赋予 **2.2× 权重**，无需向量即可跨词命中；
  3. 严格防误触门槛（`strict_gate`），日常寒暄返回 0 条避免出戏；
  4. 所有连接由 `@contextlib.contextmanager` 在事务结束后立即 `close()`，杜绝 FD 泄漏。

---

## 3. 双平台多模态输入管道（看图片 + 听语音 + 转发精读）

```mermaid
flowchart LR
    QQ["QQ C2C 事件"] --> Patch["__slots__ 兼容外部缓存<br/>RAW_ATTACHMENTS_CACHE"]
    TG["Telegram Private Update"] --> TGSec["私聊校验 + 数字白名单<br/>非授权群聊自动 leaveChat"]

    Patch & TGSec --> Branch{"附件类型分发"}

    Branch -->|"图片 (≤8MB)"| ImgDL["流式下载 + 魔数校验<br/>PNG/JPEG/GIF/WebP → Base64"]
    ImgDL --> Vision["deepseek-flash 多模态看图<br/>(失败自动降级纯文本回复)"]

    Branch -->|"QQ 语音 (.silk/wav)"| Silk["voice_wav_url 优先<br/>缺失时 pilk 解码 SILK → WAV"]
    Branch -->|"TG 语音 (.oga/opus)"| Ogg["原生 Ogg Opus 零转码直传"]
    Silk & Ogg --> ASR["DeepSeek 官方 ASR<br/>POST /v1/tools/asr (复用同 Key)"]
    ASR --> Chat["自然融入对话与 RAG"]
```

- **`qq-botpy` `__slots__` 兼容**：使用模块级有界 `OrderedDict`（上限 100 条并在 `finally` 即时清理）缓存原始附件，避免向 `__slots__` 实例动态写属性触发 `AttributeError`。
- **DeepSeek DSML 防泄漏**：多轮工具调用每轮持续传入 `tools`；若仍偶发泄漏 `<｜DSML｜>` 标签，双端 `[DSML GUARD]` 均会自动提取泄露的 `query` 补搜、清洗标签并切无工具纯文本通道汇总。
- **平台定制清洗器**：
  - `sanitize_for_qq`：屏蔽未备案外部 URL（替换为 `[链接已省略]`）并深度剥离所有 Markdown 符号；
  - `sanitize_for_telegram`：用占位符保护所有裸 URL（确保链接可点击），同时剥离 `**` / `*` / `###` / `` ` `` / `---` / `> ` 并按 4000 字符智能分段。

---

## 4. 零付费 Key 情报雷达与调度状态机（`news_digest.py` + `eva_service.py`）

- **多源并发抓取**：`asyncio.gather` 并发拉取 Hacker News Top API、Hugging Face Daily Papers API、GitHub Search API（近 7 天新锐高星 AI 项目）、AI 官方博客 RSS 及技术社区羊毛 RSS。
- **精准词边界过滤**：对短英文词（`ai` / `rag` / `api` 等长度 ≤ 3 词条）使用 `(?<![a-z0-9])kw(?![a-z0-9])` 正则匹配，彻底剔除 `email` / `daily` / `storage` / `capital` 等误报。
- **失败不丢任务的调度器**：
  - 08:00 早报与 23:30 深夜复盘采用跨小时安全的 25 分钟触发窗口；
  - **仅当 `push_callback` 返回 `True` 后才落盘当天完成日期**；若遭遇接口波动或推送失败，自动回滚 `pending_checkin` 并冷静 180 秒后在窗口内重试；
  - 4 小时巡逻仅在 LLM 成功筛选返回后再写入 `eva_seen_patrol.json`，防止异常丢线索。

---

## 5. 共享防空转安全阀与隐私保护（`ApiSafetyGuard`）

```mermaid
flowchart TD
    Event["收到 QQ / Telegram 消息或定时任务"] --> Sec{"安全入口校验"}
    Sec -->|"QQ 重复 msg_id"| Skip1["[DEDUP] 忽略重放 (0 消耗)"]
    Sec -->|"TG 非私聊 / 非白名单"| Skip2["[TG SECURITY] 拦截或自动 leaveChat"]
    Sec -->|"放行"| Guard{"共享 ApiSafetyGuard"}
    Guard -->|"熔断冷静期 / 超 20次/分 / 超 300次/天"| Block["ApiGuardBlocked 拦截并提示"]
    Guard -->|"放行"| Call["safe_chat_completion / ASR<br/>(动态 max_tokens 2400~4096 · timeout 45~90s)"]
    Call -->|"成功"| Reset["consecutive_errors = 0"]
    Call -->|"报错 ≥ 5 次"| Open["[CIRCUIT OPEN] 自动熔断 120 秒"]
```

- **日志脱敏**：`TelegramBotAdapter._redact()` 拦截所有网络异常信息中的明文 Bot Token，防止 `httpx` URL 泄漏进 `journalctl`。
- **SSRF 与 OOM 保护**：`read_url` 禁止访问内网/回环/保留 IP，直连回退严格采用 2MB 流式下载上限。
