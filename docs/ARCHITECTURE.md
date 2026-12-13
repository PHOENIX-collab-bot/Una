# Una × Eva Architecture (v2.1 — Slim-Core & Anti-Algorithm Twin Engine)

## Design Principles
1. **One Featherweight Process, Two Opposing Souls**: Both Telegram (`Eva`) and QQ (`Una`) run inside a single `asyncio` process sharing one unified `SoulAgent` engine (`core.py`), while maintaining physically isolated SQLite vaults and distinct personas.
2. **Zero Bloat, Zero Heavy Dependencies**: No vector database, no heavy Telegram SDK, no background spam loops, no SMTP mailer. Pure stdlib SQLite FTS5 + `httpx` + OpenAI-compatible client.
3. **Anti-Algorithm Twin Engine (`wild_modes.py`)**: Isolated in its own thin module so core chat stays fast, clean, and testable.

---

## System Diagram

![Una × Eva v2.1 Architecture](assets/architecture.svg)

---

## Module Breakdown

### 1. `bot.py` — Entrypoint & Platform Bootstrap
- Loads `.env` configuration (gracefully ignoring legacy keys from v1.x).
- Instantiates shared `ApiSafetyGuard`, `AsyncOpenAI`, two isolated `MemoryRAGStore` instances (`data/memories.db` & `data/eva_memories.db`), and two `SoulAgent` instances (`una_agent`, `eva_agent`).
- Houses the QQ `botpy.Client` wrapper, `__slots__`-safe raw attachment cache (`patch_botpy_voice_attachments`), and QQ Vision/SILK→WAV media extraction.
- Runs **QQ + Telegram concurrently**, **Telegram-only** (works even without `qq-botpy`), or **QQ-only**.

### 2. `core.py` — Unified `SoulAgent` Engine
- **Single Conversation & Tool Loop**: Both Una and Eva share one 4-step OpenAI function-calling loop exposing 5 natural-language tools:
  - `web_search` (Tavily primary, `ddgs` fallback)
  - `read_url` (GitHub repo/blob API fast-path → Tavily Extract → Jina Reader → direct HTML fallback, protected by SSRF URL guard)
  - `save_memory`, `recall_memory`, `forget_memory`
  - `cat_forage` (natural-language trigger for Cyber-Cat foraging)
- **Read-Only Sister Diary Peeking (`peek_sister_diary`)**: Reads 1–2 relevant or recent items from the twin sister's SQLite vault when mentioned or probabilistically (25% chance with 3-turn cooldown; strictly disabled during news/cat/debate prompts). Never cross-writes.
- **Background Backfill**: When short-term sliding history reaches 22 turns, the oldest 6 turns are scanned asynchronously for missed important facts (`>= 3★`) and saved into SQLite.
- **Platform Sanitization**: `sanitize_for_qq` strips all URLs and Markdown (1450-char cap); `sanitize_for_telegram` strips raw Markdown while preserving bare clickable URLs.
- **Unified Single-Loop Scheduler (`scheduler_loop`)**: One lightweight 60-second loop checking daily `08:00` AI briefing, stray Cyber-Cat daytime drop, and weekly Echo-Chamber ambush.
- **Safety Guard (`ApiSafetyGuard`)**: Per-minute/per-day rate limits plus automatic circuit breaker on 5 consecutive API errors.

### 3. `wild_modes.py` — Anti-Algorithm Twin Engine (#13 & #18)
- **#13 Cyber-Cat Forager (`/cat`)**:
  - Four zero-API-key off-algorithm sources: Wikipedia EN/ZH random summaries (filtering out stubs/disambiguation), GitHub obscure repos (`stars:3..80` on quirky/retro/creative topics), ArXiv offbeat categories with random offset, and Show HN indie builds (`3–120` points).
  - Soul-weighted preferences (Eva favors rebellious geek oddities; Una favors natural history & wonder) + 150-item seen-URL deduplication stored in state JSON.
  - Deterministic per-day stray-cat scheduler (`10:30–21:30 CST`, 65% drop probability, persisted across restarts).
- **#18 Echo-Chamber Buster (`/debate`)**:
  - Dual target entry: explicit `/debate <belief>` or memory-excavated belief read from both isolated SQLite vaults (falling back to curated cognitive-bias prompts if vaults are empty), paired with live `web_search` counter-evidence.
  - Finite 3-round state machine with `/stop` / surrender early exit and 20-minute TTL auto-expiry so everyday chat is never stuck.
  - Terminal **Una Cold-Blooded Logic Referee**: audits logical fallacies on both sides, assigns a `0–100` cognitive resilience score, and persists validated `"破茧洞见"` insights into long-term memory.
  - Weekly evening ambush scheduler (`18:30–21:30 CST`, once per ISO week, arms the active debate seamlessly).

### 4. `memory_rag.py` — SQLite FTS5 Hybrid Memory Engine
- Exact backward-compatible SQLite schema (`memories`, `meta`, `memories_fts`) with WAL journaling.
- Custom CJK 2-gram/3-gram + ASCII tokenizer and colloquial stopword filter.
- Hybrid ranking: `BM25 × importance + tag exact hit bonus + token match + recency decay`, plus similarity deduplication (`SequenceMatcher >= 0.82` or substring match) and natural-language `forget_by_query`.

### 5. `news_digest.py` — Slim Daily AI News & On-Demand Deals
- `collect_daily_ai_news`: concurrent fetch of Hacker News AI stories, Hugging Face Daily Papers, and 3 curated AI RSS feeds.
- `collect_deals`: strictly on-demand RSS fetch + keyword boundary filter (only runs when user invokes `/deals`).

### 6. `telegram_adapter.py` — Zero-SDK Telegram Adapter
- Pure `httpx` long polling (`getUpdates`), strict private-chat whitelist, automatic `leaveChat` when added to unauthorized groups/channels, automatic `setMyCommands` registration for all 8 commands, Vision/Ogg-Opus ASR, forwarded message context extraction, and Bot Token log redaction.
