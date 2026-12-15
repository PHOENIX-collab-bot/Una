<div align="center">

<img src="docs/assets/banner.jpg" alt="Una × Eva — Anti-Algorithm Twin-Soul AI Companions" width="100%" />

<h1>Una × Eva</h1>

<p><strong>Featherweight Twin-Soul AI Companions &amp; Anti-Algorithm Engine — One Process, Two Opposing Minds.</strong></p>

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

> **Most AI bots flatter your biases and recycle the same algorithmic feeds.**
> **Una × Eva** runs two opposing personalities inside one featherweight Python process — with **physically isolated SQLite FTS5 memory vaults**, **read-only sister diary peeking**, a stray **Cyber-Cat Forager (`/cat`)**, and a **3-Round Echo-Chamber Buster (`/debate`)** audited by Una as a cold-blooded logic referee.

---

## Meet the Twin Souls

| | **Eva** — Telegram Private *(Primary)* | **Una** — QQ Official C2C |
| :--- | :--- | :--- |
| **Identity** | **Ferrari Crimson × Champagne Gold** — Sharp-tongued, rebellious tsundere heiress | **Klein Electric Cobalt × Ice Silver** — Steadfast, tender Rem-inspired confidante (*"Stand up!"* wakeup mode) |
| **Memory Vault** | Isolated `data/eva_memories.db` (SQLite FTS5) | Isolated `data/memories.db` (SQLite FTS5) |
| **Diary Peeking** | Read-only peeks into Una's vault (zero cross-writes) to tease & get jealous | Read-only peeks into Eva's vault with quiet warmth & gentle rivalry |
| **Anti-Algorithm Role** | **Stray-Cat Forager** (random daytime drops + `/cat`) & **180° Sparring Opponent** (`/debate` + weekly ambush) | **Natural-History Forager** (`/cat`) & **Cold-Blooded Logic Referee** (fallacy audit + `0–100` score) |
| **Platform Native** | Zero-SDK `httpx`, auto 8-command `/` menu, bare clickable URLs, whitelist + auto `leaveChat` | Zero-URL compliant output, Vision image reading + SILK→WAV DeepSeek ASR voice |

> Toggle `.env` to run **Telegram (Eva) only**, **QQ (Una) only**, or **both sisters concurrently** in one lightweight process.

---

## Key Capabilities

### 1. Cyber-Cat Foraging (`/cat`) — Break Feed Breadth
Una and Eva roam **four zero-API-key, off-algorithm corners of the web** with 150-item deduplication:
- **Wikipedia Random Oddities** (EN/ZH REST summary API, filtered against stubs & disambiguation pages)
- **GitHub Obscure Repos** (`3–80★` weird, retro, esolang, and generative-art projects — never mainstream trending)
- **ArXiv Offbeat Papers** (social physics, game theory, exoplanets, HCI, acoustic & cognitive curiosities)
- **Show HN Indie Builds** (`3–120` points maker projects)

Eva gravitates toward rebellious geek weirdness; Una favors natural history and wonder. On Telegram, Eva rolls a deterministic daytime plan (~65% chance of dropping 1 curio at an unpredictable hour), and either twin can be summoned anytime via `/cat` or plain chat.

### 2. Echo-Chamber Buster (`/debate`) — Break Cognitive Depth
- **Memory Excavation or Explicit Topic**: Send `/debate <your belief>`, or send bare `/debate` so Eva scans your twin vaults for a stubborn habit/stance and runs a live `web_search` for counter-evidence before opening fire.
- **Bounded 3-Round Duel**: Argue back with facts for up to 3 rounds (`/stop` ends early anytime; 20-minute TTL auto-expires so normal chat is never blocked).
- **Una Cold-Blooded Logic Referee**: Audits logical fallacies on **both** you and Eva, assigns a `0–100` cognitive resilience score, and silently persists your validated insight to long-term SQLite memory.
- **Weekly Surprise Ambush**: Optional 1/week evening challenge on Telegram (`EVA_DEBATE_AMBUSH=true/false`).

### 3. Isolated SQLite FTS5 RAG & Read-Only Sister Peeking
- **Zero vector-DB bloat**: Pure stdlib SQLite + FTS5 with custom CJK 2-gram/3-gram tokenization, stopword denoising, BM25 + tag + recency hybrid ranking, and 22-turn background backfill.
- **Natural-language memory**: Everyday remembering (`save_memory`), recalling (`recall_memory`), and forgetting (`forget_memory`) trigger naturally in chat — while `peek_sister_diary` provides strictly read-only cross-vault peeks.

### 4. Slim-Core Discipline
- **6 lean Python modules** sharing one unified `SoulAgent` engine (`core.py`) + isolated `wild_modes.py`, tested offline with zero third-party dependencies.
- **Zero background spam**: Daily `08:00` AI briefing (`EVA_NEWS_TIME=off` to disable), strictly manual `/deals`, zero SMTP mailer.
- **Multimodal & Web**: Vision understanding, DeepSeek ASR (Telegram Ogg Opus + QQ SILK→WAV via `pilk`), Tavily / `ddgs` search, and SSRF-guarded URL/GitHub reader.

---

## Command Surface

Telegram auto-registers the **8 everyday commands** in the native `/` menu on startup (`/news`, `/deals`, `/cat`, `/debate`, `/memory`, `/clear`, `/status`, `/help`). Active duel exit (`/stop`) and first-boot whitelist lookup (`/id`) work on demand.

| Command | Action |
| :--- | :--- |
| `/cat` | Send the cyber stray cat into off-algorithm sources for 1 deduplicated curio |
| `/debate [belief]` | Start a 3-round Echo-Chamber duel (omit belief to excavate from memory) |
| `/stop` | End an active debate early and summon Una's logic fallacy verdict |
| `/news` | Generate today's curated AI briefing (Hacker News + Hugging Face + RSS) |
| `/deals` | Pull community deals strictly on manual click (zero background polling) |
| `/memory` | View resident long-term memories & conversation window stats |
| `/clear` | Clear short-term conversation context without touching SQLite long-term vaults |
| `/status` | Inspect uptime, RSS memory, vault counts, schedules & API safety quota |
| `/help` | Concise command guide *(Telegram also supports `/id` for whitelist setup)* |

---

## Architecture

<div align="center">
  <img src="docs/assets/architecture.svg" alt="Una × Eva v2.1 Slim-Core and Anti-Algorithm Architecture" width="100%" />
</div>

| Module | Responsibility |
| :--- | :--- |
| [`bot.py`](bot.py) | Entrypoint, `.env` loader, QQ C2C client + Vision/SILK media extraction, dual-mode bootstrap |
| [`core.py`](core.py) | Unified `SoulAgent` engine, 4-step tool loop, memory backfill, sister diary peek, `ApiSafetyGuard` |
| [`wild_modes.py`](wild_modes.py) | Cyber-Cat 4-source forager + stray scheduler, Echo-Chamber 3-round duel + Una logic referee + weekly ambush |
| [`memory_rag.py`](memory_rag.py) | Stdlib SQLite FTS5 hybrid RAG engine with CJK n-gram tokenizer, deduplication & natural-language forgetting |
| [`news_digest.py`](news_digest.py) | Slim `08:00` AI briefing aggregator & strictly on-demand `/deals` fetcher |
| [`telegram_adapter.py`](telegram_adapter.py) | Zero-SDK `httpx` long-polling adapter, numeric whitelist, auto `leaveChat`, `setMyCommands`, Markdown stripper |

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
python -m unittest discover -s tests -v
```

---

<div align="center">
  <a href="https://myuna.ggff.net"><strong>Explore the Live Interactive Showcase</strong></a> · <a href="https://github.com/PHOENIX-collab-bot/Una"><strong>⭐ Star Una × Eva on GitHub</strong></a>
</div>
