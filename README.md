<div align="center">

<img src="docs/assets/banner.jpg" alt="Una × Eva — Anti-Algorithm Twin-Soul AI Companions & Dual-Mode Technical Interviewer" width="100%" />

<h1>Una × Eva</h1>

<p><strong>Featherweight Twin-Soul AI Companions, Anti-Algorithm Engine &amp; Dual-Mode Technical Interviewer — One Process, Two Opposing Minds.</strong></p>

<p>
  <a href="https://myuna.ggff.net"><img src="https://img.shields.io/badge/Live_Showcase-myuna.ggff.net-E11D48?style=for-the-badge" alt="Live Showcase" /></a>
  <a href="https://github.com/PHOENIX-collab-bot/Una/releases/latest"><img src="https://img.shields.io/github/v/release/PHOENIX-collab-bot/Una?style=for-the-badge&color=0EA5E9" alt="Latest Release" /></a>
  <a href="https://github.com/PHOENIX-collab-bot/Una/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/PHOENIX-collab-bot/Una/ci.yml?branch=main&style=for-the-badge&label=CI" alt="CI Status" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-D4AF37?style=for-the-badge" alt="MIT License" /></a>
</p>

<p>
  <strong>English</strong> · <a href="README.zh-CN.md">简体中文</a> · <a href="https://myuna.ggff.net">Interactive Showcase</a> · <a href="docs/ARCHITECTURE.md">Architecture</a> · <a href="docs/DEPLOYMENT.md">Deployment</a>
</p>

</div>

---

> **Most AI bots flatter your biases, recycle algorithmic feeds, and turn mock interviews into empty cheerleading.**
> **Una × Eva** runs two opposing minds inside one featherweight Python process — with **physically isolated SQLite FTS5 memory vaults**, **read-only sister diary peeking**, a stray **Cyber-Cat Forager (`/cat`)**, a **3-Round Echo-Chamber Buster (`/debate`)**, and a **V2 Dual-Mode Technical Interviewer (`/interview`)** on Telegram featuring PII auto-scrubbing, free clarification turns, and an isolated weak-spot vault.

---

## Meet the Twin Souls

| | **Eva** — Telegram Private *(Primary)* | **Una** — QQ Official C2C |
| :--- | :--- | :--- |
| **Identity** | **Ferrari Crimson × Champagne Gold** — Sharp-tongued, rebellious tsundere heiress | **Klein Electric Cobalt × Ice Silver** — Steadfast, tender Rem-inspired confidante (*"Stand up!"* wakeup mode) |
| **Memory Vault** | Isolated `data/eva_memories.db` (SQLite FTS5 + isolated `interview_weakness` bucket) | Isolated `data/memories.db` (SQLite FTS5) |
| **Diary Peeking** | Read-only peeks into Una's vault (zero cross-writes) to tease & get jealous | Read-only peeks into Eva's vault (strictly excludes interview weaknesses) |
| **Engine Roles** | **Stray-Cat Forager** (`/cat`), **180° Debate Attacker** (`/debate`), **Hard-Mode Pressure Interviewer** (`/interview hard`) | **Natural-History Forager** (`/cat`), **Cold-Blooded Logic Referee**, **Easy-Mode Guided Lead** (`/interview easy`) & **Hiring Bar Coach** |
| **Platform Native** | Zero-SDK `httpx`, auto 9-command `/` menu, `.pdf`/`.docx`/`.md`/`.txt` ingestion, HTML `<pre><code>` & `.md` report export, 3.5s interview debounce | Zero-URL compliant output, Vision image reading + SILK→WAV DeepSeek ASR voice |

> Toggle `.env` to run **Telegram (Eva) only**, **QQ (Una) only**, or **both sisters concurrently** in one lightweight process.

---

## Key Capabilities

### 1. Dual-Mode Technical Interviewer (`/interview`) — Telegram Exclusive
Engineered around real senior engineering interviews instead of textbook Q&A slop, with **completely isolated interviewer System Prompts** (zero companion slang or roleplay bleed):
- **Two Distinct Modes** (bare `/interview` opens the mode selector; active sessions are protected against accidental overwrite):
  - **`/interview hard [role] [4–12]` — Eva Pressure Interview**: Staff/Hiring-Manager bar, up to **3 layers** of drill-down (`max_drill_streak=3`), reverse boundary challenges on seemingly right answers, zero unsolicited hints (summon Una's 2-sentence whisper anytime via `/hint`).
  - **`/interview easy [role] [4–12]` — Una Guided Interview**: Constructive Tech Lead rhythm (`max_drill_streak=2`) with an automatic **3-Level Hint Ladder** (Direction → Key Mechanism → Sub-Step Scaffold) when stuck.
- **4-Stage Realistic Flow**: `PROJECT_DEEP_DIVE` (~50%) → `TECH_SCENARIO` (~37%) → `REVERSE_QA` (candidate asks the interviewer real engineering questions) → `DEBRIEF` (**Una Hiring Committee Verdict**: `Strong Hire ~ No Hire`, 4-dimension `/100` rubric, gold-standard rewrites with code blocks, and independent vs. guided scoring in Easy mode).
- **Lossless Resume / JD Ingestion + Auto PII Scrub**: Drop `.pdf` (`pypdf`), `.docx` (pure stdlib XML — paragraphs & tables), `.md`, `.txt`, pasted text, or a GitHub/JD URL. Automatically scrubs **mobile numbers, emails, ID numbers, and WeChat IDs** *before* any LLM call or disk write, preserving full scrubbed project details (`<= 4000` chars) for deep technical probing.
- **Real Interview Ergonomics**:
  - **Free Clarification Turns**: Asking valid scope/QPS/SLA constraints triggers `clarify_reply` **without burning a round** (up to 2 free clarifications per question).
  - **Voice Oral Mock + 3.5s Debounce**: Answer by voice note (ASR + verbal structure critique) or burst-type multi-message thoughts (3.5s lock-free aggregation with smart `/stop` & `/hint` draft flush).
  - **Telegram HTML Code & `.md` Export**: Renders `<pre><code>` & inline `<code>` safely (auto-falling back to plain text on HTTP 400); debriefs over `3800` chars send a crisp summary plus `interview_report_YYYYMMDD.md`.
  - **Zero-Contamination Weakness Vault**: Exposed gaps save to `source="interview_weakness"`, strictly excluded from daily chat, `/memory`, sister diary peeking, and `/debate`. Conquered weaknesses auto-clear; `/interview wipe` destroys profile, session, and all weakness records cleanly. Active interviews automatically pause stray `/cat` and `/debate` ambush ticks.

### 2. Cyber-Cat Foraging (`/cat`) — Break Feed Breadth
Una and Eva roam **four zero-API-key, off-algorithm corners of the web** with 150-item deduplication:
- **Wikipedia Random Oddities** (EN/ZH REST summary API, filtered against stubs & disambiguation pages)
- **GitHub Obscure Repos** (`3–80★` weird, retro, esolang, and generative-art projects — never mainstream trending)
- **ArXiv Offbeat Papers** (social physics, game theory, exoplanets, HCI, acoustic & cognitive curiosities)
- **Show HN Indie Builds** (`3–120` points maker projects)

Eva gravitates toward rebellious geek weirdness; Una favors natural history and wonder. On Telegram, Eva rolls a deterministic daytime plan (~65% chance of dropping 1 curio at an unpredictable hour), and either twin can be summoned anytime via `/cat` or plain chat.

### 3. Echo-Chamber Buster (`/debate`) — Break Cognitive Depth
- **Memory Excavation or Explicit Topic**: Send `/debate <your belief>`, or send bare `/debate` so Eva scans your daily vaults for a stubborn habit/stance and runs a live `web_search` for counter-evidence before opening fire.
- **Bounded 3-Round Duel**: Argue back with text or voice for up to 3 rounds (`/stop` ends early anytime; 20-minute TTL auto-expires; mutually exclusive with `/interview`).
- **Una Cold-Blooded Logic Referee**: Audits logical fallacies on **both** you and Eva, assigns a `0–100` cognitive resilience score, and silently persists your validated insight to long-term SQLite memory.
- **Weekly Surprise Ambush**: Optional 1/week evening challenge on Telegram (`EVA_DEBATE_AMBUSH=true/false`, auto-paused during active interviews).

### 4. Isolated SQLite FTS5 RAG & Slim-Core Discipline
- **7 lean Python modules** sharing one unified `SoulAgent` engine (`core.py`), tested offline with **zero third-party dependencies** (`python -S`).
- **Zero vector-DB bloat**: Pure stdlib SQLite + FTS5 with custom CJK 2-gram/3-gram tokenization, stopword denoising, BM25 + tag + recency hybrid ranking, same-bucket deduplication, and 22-turn background backfill.
- **Zero background spam**: Daily `08:00` AI briefing (`EVA_NEWS_TIME=off` to disable), strictly manual `/deals`, zero SMTP mailer.

---

## Command Surface

Telegram auto-registers all **9 everyday commands** in the native `/` menu on startup (`/news`, `/deals`, `/cat`, `/debate`, `/interview`, `/memory`, `/clear`, `/status`, `/help`). Active session controls (`/hint`, `/next`, `/stop`) and first-boot whitelist lookup (`/id`) work on demand.

| Command | Action |
| :--- | :--- |
| `/interview` | Dual-mode technical interviewer guide (`hard` / `easy` / `resume` / `jd` / `profile` / `reset` / `wipe`, Telegram) |
| `/cat` | Send the cyber stray cat into off-algorithm sources for 1 deduplicated curio |
| `/debate [belief]` | Start a 3-round Echo-Chamber duel (omit belief to excavate from memory) |
| `/hint` · `/next` · `/stop` | In-session controls: request hint / skip question / end interview or debate early for verdict |
| `/news` | Generate today's curated AI briefing (Hacker News + Hugging Face + RSS) |
| `/deals` | Pull community deals strictly on manual click (zero background polling) |
| `/memory` | View resident long-term daily memories & conversation window stats |
| `/clear` | Clear short-term conversation context & active sessions without touching SQLite long-term vaults |
| `/status` | Inspect uptime, RSS memory, vault counts, interview profile status, schedules & API safety quota |
| `/help` | Concise command guide *(Telegram also supports `/id` for whitelist setup)* |

---

## Architecture

<div align="center">
  <img src="docs/assets/architecture.svg" alt="Una × Eva Slim-Core, Anti-Algorithm & Dual-Mode Interview Architecture" width="100%" />
</div>

| Module | Responsibility |
| :--- | :--- |
| [`bot.py`](bot.py) | Entrypoint, `.env` loader, QQ C2C client + Vision/SILK media extraction, dual-mode bootstrap |
| [`core.py`](core.py) | Unified `SoulAgent` engine, 4-step tool loop (6 tools), voice/doc/session routing, sister diary peek, `ApiSafetyGuard`, 60s scheduler |
| [`interview_mode.py`](interview_mode.py) | Telegram V2 Dual-Mode Technical Interviewer (`hard`/`easy`), `.pdf`/`.docx`/`.md`/`.txt` parser, PII scrub, 4-stage engine, 3-tier JSON guard |
| [`wild_modes.py`](wild_modes.py) | Cyber-Cat 4-source forager + stray scheduler, Echo-Chamber 3-round duel + Una logic referee + weekly ambush |
| [`memory_rag.py`](memory_rag.py) | Stdlib SQLite FTS5 hybrid RAG engine with CJK n-gram tokenizer, `INTERNAL_SOURCES` isolation & natural-language forgetting |
| [`news_digest.py`](news_digest.py) | Slim `08:00` AI briefing aggregator & strictly on-demand `/deals` fetcher |
| [`telegram_adapter.py`](telegram_adapter.py) | Zero-SDK `httpx` long-polling adapter, whitelist, auto `leaveChat`, 9-cmd menu, HTML code blocks, `.md` export & 3.5s interview debounce |

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for the full design breakdown.

---

## 5-Minute Quick Start

### Option A — Linux `systemd` One-Liner
```bash
git clone https://github.com/PHOENIX-collab-bot/Una.git
cd Una
sudo bash install.sh
```
Edit `/opt/studybot/.env` (`LLM_API_KEY` + `TELEGRAM_BOT_TOKEN` and/or `QQ_APPID` + `QQ_SECRET`), then:
```bash
sudo systemctl restart studybot
journalctl -u studybot -n 30 -f
```

### Option B — Docker Compose (GHCR)
```bash
cp .env.example .env   # fill in your keys
docker compose up -d
```

### Option C — Local Python
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python bot.py
```

> **Autonomous AI Agent Setup?** Point your coding agent to [`AGENTS.md`](AGENTS.md) and [`docs/AGENT_DEPLOY.md`](docs/AGENT_DEPLOY.md).
> **Full Config & Upgrade Reference:** [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md) and [`.env.example`](.env.example).

---

## Testing

Zero-dependency stdlib unit tests run cleanly without `pip install`:
```bash
python -S -m unittest discover -s tests -v
```

---

<div align="center">
  <a href="https://myuna.ggff.net"><strong>Explore the Live Interactive Showcase</strong></a> · <a href="https://github.com/PHOENIX-collab-bot/Una"><strong>⭐ Star Una × Eva on GitHub</strong></a>
</div>
