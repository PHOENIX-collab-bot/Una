# Una × Eva Architecture (Slim-Core, Anti-Algorithm & Dual-Mode Interview Engine)

## Design Principles
1. **One Featherweight Process, Two Opposing Souls**: Both Telegram (`Eva`) and QQ (`Una`) run inside a single `asyncio` process sharing one unified `SoulAgent` engine (`core.py`), while maintaining physically isolated SQLite vaults and distinct personas.
2. **Zero Bloat, Minimal Dependencies**: No vector database, no heavy Telegram SDK, no background spam loops, no SMTP mailer. Pure stdlib SQLite FTS5 + `httpx` + OpenAI-compatible client (+ lightweight pure-Python `pypdf` for PDF resume text extraction; `.docx`/`.md`/`.txt` use stdlib only).
3. **Strict Domain Isolation**: Everyday companion prompts never bleed into technical interviews (`interview_mode.py` has zero calls to `build_system_prompt`), and internal interview weakness records (`INTERNAL_SOURCES`) never contaminate daily chat, `/memory`, sister diary peeking, or `/debate` excavation.

---

## System Diagram

![Una × Eva Architecture](assets/architecture.svg)

---

## 7 Core Modules Breakdown

### 1. `bot.py` — Entrypoint & Platform Bootstrap
- Loads `.env` configuration (gracefully ignoring legacy keys from v1.x).
- Instantiates shared `ApiSafetyGuard`, `AsyncOpenAI`, two isolated `MemoryRAGStore` instances (`data/memories.db` & `data/eva_memories.db`), and two `SoulAgent` instances (`una_agent`, `eva_agent`).
- Houses the QQ `botpy.Client` wrapper, `__slots__`-safe raw attachment cache (`patch_botpy_voice_attachments`), and QQ Vision/SILK→WAV media extraction.
- Runs **QQ + Telegram concurrently**, **Telegram-only** (works even without `qq-botpy`), or **QQ-only**.

### 2. `core.py` — Unified `SoulAgent` Engine
- **Single Conversation & Tool Loop**: Both Una and Eva share one 4-step OpenAI function-calling loop exposing **6 natural-language tools**:
  - `web_search` (Tavily primary, `ddgs` fallback)
  - `read_url` (GitHub repo/blob API fast-path → Tavily Extract → Jina Reader → direct HTML fallback, protected by SSRF URL guard)
  - `save_memory`, `recall_memory`, `forget_memory`
  - `cat_forage` (natural-language trigger for Cyber-Cat foraging)
- **Resilient Chat Retry**: If a tool-enabled completion returns empty or DSML-only output, logs a diagnostic trace and performs 1 clean retry without `tools`.
- **Read-Only Sister Diary Peeking (`peek_sister_diary`)**: Reads 1–2 relevant or recent daily items from the twin sister's SQLite vault when mentioned or probabilistically (25% chance with 3-turn cooldown; strictly disabled during news/cat/debate prompts and strictly excluding `INTERNAL_SOURCES`). Never cross-writes.
- **Session & Multimodal Routing**: Voice transcripts route cleanly into active `/interview` and `/debate` sessions; short-lived `interview_pending_upload` (5-min TTL) enables two-step `/interview` or `/interview resume|jd` document/text uploads without hijacking normal chat.
- **Background Backfill**: When short-term sliding history reaches 22 turns, the oldest 6 turns are scanned asynchronously for missed important facts (`>= 3★`) and saved into SQLite.
- **Unified Single-Loop Scheduler (`scheduler_loop`)**: One lightweight 60-second loop checking daily `08:00` AI briefing, stray Cyber-Cat daytime drop, and weekly Echo-Chamber ambush — automatically pausing stray cat & ambush ticks whenever `is_in_interview(uid)` is active.
- **Safety Guard (`ApiSafetyGuard`)**: Per-minute/per-day rate limits plus automatic circuit breaker on 5 consecutive API errors.

### 3. `interview_mode.py` — Telegram V2 Dual-Mode Technical Interviewer
- **Lossless Document Extraction + Pre-LLM PII Scrubbing**:
  - Parses `.pdf` (lazy-imported `pypdf` with scanned-PDF detection & graceful fallback), `.docx` (pure stdlib `zipfile` + XML covering paragraphs & tables with 20 MB XML-bomb cap), `.md`, `.txt` (UTF-8 / GB18030), pasted text, and public URLs.
  - `_scrub_pii()` strips Chinese mobile numbers, emails, 18-digit ID cards, and prefixed WeChat IDs *before* any LLM call or disk persistence, storing up to 4,000 chars of scrubbed technical detail (`resume_clean`) plus structured `attack_vectors` (with full downward compatibility for V1 `resume_raw`/`red_flags`).
- **Dual Modes & Isolated System Prompts**:
  - `hard` (**Eva Pressure Interview**, `max_drill_streak=3`): Senior/Staff bar, reverse-boundary challenge on seemingly correct answers, zero unsolicited hints, manual Una whisper via `/hint`.
  - `easy` (**Una Guided Interview**, `max_drill_streak=2`): Constructive Tech Lead rhythm with an automatic **3-Level Hint Ladder** (`hint_level` 1 → 2 → 3).
  - Bare `/interview` or mode-less `/interview <role>` displays the prefilled mode selector; active sessions (45-min TTL) block accidental restarts until `/stop` or `/interview reset`.
- **4-Stage Real Multi-Turn Engine & Three-Tier Safe JSON Parser**:
  - Builds genuine multi-turn `messages` arrays (compressing turns older than the last 10 into a concise summary) and progresses dynamically across `PROJECT_DEEP_DIVE` → `TECH_SCENARIO` → `REVERSE_QA` → `DEBRIEF`.
  - Recognizes valid scoping questions (`user_intent="clarify"`) for up to **2 free clarification turns per question** (`round` and `drill_streak` stay unchanged).
  - `_extract_safe_json_and_reply()` guarantees hidden scratchpad fields (`spotted_flaw`, `user_intent`, `answer_quality`, etc.) can never leak to the candidate even on truncated or malformed LLM output.
- **Hiring Committee `DEBRIEF` & Isolated Weakness Vault**:
  - Produces `Strong Hire ~ No Hire` verdict, 4-dimension `/100` rubric, reverse-QA critique, verbal delivery diagnostics (when answered by voice), and high-scoring rewrites with code blocks.
  - Auto-clears conquered old weaknesses and saves 0–2 new concrete technical gaps under `source="interview_weakness"`; `/interview wipe` cleanly removes profile, session, and all weakness rows.

### 4. `wild_modes.py` — Anti-Algorithm Twin Engine
- **Cyber-Cat Forager (`/cat`)**: Four zero-API-key off-algorithm sources (Wikipedia EN/ZH random, GitHub `3–80★`, ArXiv offbeat categories, Show HN `3–120` pts), soul-weighted preferences, 150-item dedup, and deterministic daytime stray-cat scheduler (`10:30–21:30 CST`, 65% probability, auto-skipped during interviews).
- **Echo-Chamber Buster (`/debate`)**: Explicit or memory-excavated belief + live `web_search` counter-evidence, 3-round bounded duel (text or voice), `/stop` early exit, 20-min TTL, mutually exclusive with `/interview`, terminal **Una Cold-Blooded Logic Referee** persisting `"破茧洞见"` insights, plus optional weekly evening ambush.

### 5. `memory_rag.py` — SQLite FTS5 Hybrid Memory Engine
- Backward-compatible SQLite schema (`memories`, `meta`, `memories_fts`) with WAL journaling.
- Custom CJK 2-gram/3-gram + ASCII tokenizer, colloquial stopword filter, BM25 + tag + recency hybrid ranking, and natural-language `forget_by_query`.
- **`INTERNAL_SOURCES` Isolation**: `("interview_weakness",)` is excluded by default from `get_resident_memories`, `get_recent_memories`, `search_memories`, `count_memories`, and `latest_user_id`, and `save_memory` deduplication stays strictly within matching source buckets. Dedicated `get_memories_by_source` and `delete_memories_by_source` serve the interview weakness vault.

### 6. `news_digest.py` — Slim Daily AI News & On-Demand Deals
- `collect_daily_ai_news`: concurrent fetch of Hacker News AI stories, Hugging Face Daily Papers, and 3 curated AI RSS feeds.
- `collect_deals`: strictly on-demand RSS fetch + keyword boundary filter (only runs when user invokes `/deals`).

### 7. `telegram_adapter.py` — Zero-SDK Telegram Adapter
- Pure `httpx` long polling (`getUpdates`), strict private-chat whitelist, automatic `leaveChat` on unauthorized groups, auto `setMyCommands` registration for all **9 commands**, document/image/Ogg-Opus ASR handling, and Bot Token log redaction.
- **Interview HTML & `.md` Export**: `_markdown_to_telegram_html` converts fenced `<pre><code>`, inline `<code>`, and `<b>` while HTML-escaping everything else; automatically falls back to `sanitize_for_telegram` plain text on HTTP 400. Super-long interview reports (`> 3800` chars) send a concise preview followed by `interview_report_YYYYMMDD.md` via multipart `sendDocument`.
- **Lock-Free 3.5s Debounce**: Aggregates burst multi-message plain-text interview answers outside `agent.locks[user_id]` before calling `handle_message`; `/stop` and `/hint` bypass immediately while flushing buffered draft text so nothing is lost.
