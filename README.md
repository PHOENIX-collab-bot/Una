<div align="center">

<img src="docs/assets/banner.jpg" alt="Una × Eva — Anti-Algorithm Twin-Soul AI Companions" width="100%" />

<h1>Una × Eva</h1>

<p><strong>Featherweight Twin-Soul AI Companions & Anti-Algorithm Engine — One Process, Two Opposing Minds.</strong></p>

<p>
  <a href="https://myuna.ggff.net"><img src="https://img.shields.io/badge/Live_Showcase-myuna.ggff.net-FF1E56?style=for-the-badge&logo=vercel&logoColor=white" alt="Live Showcase" /></a>
  <a href="https://github.com/PHOENIX-collab-bot/Una/releases/latest"><img src="https://img.shields.io/github/v/release/PHOENIX-collab-bot/Una?style=for-the-badge&color=00B4FF" alt="Latest Release" /></a>
  <a href="https://github.com/PHOENIX-collab-bot/Una/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/PHOENIX-collab-bot/Una/ci.yml?branch=main&style=for-the-badge&label=CI" alt="CI Status" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-FFD166?style=for-the-badge" alt="MIT License" /></a>
</p>

<p>
  <strong>English</strong> · <a href="README.zh-CN.md">简体中文</a> · <a href="https://myuna.ggff.net">Interactive Showcase</a> · <a href="docs/ARCHITECTURE.md">Architecture</a> · <a href="docs/DEPLOYMENT.md">Deployment</a>
</p>

</div>

---

> **Most AI bots flatter your biases and feed you the same algorithmic slop.**
> **Una × Eva** runs two fiercely contrasting personalities inside a single featherweight Python process — with **physically isolated SQLite FTS5 memory vaults**, **read-only sister diary peeking**, and a built-in **Anti-Algorithm Twin Engine**: a stray **Cyber-Cat Forager (`/cat`)** that drags oddities out of the forgotten corners of the internet, and a **3-Round Echo-Chamber Buster (`/debate`)** where Eva attacks your most stubborn beliefs with live counter-evidence and Una delivers a cold-blooded logical fallacy verdict.

---

## Meet the Twin Souls

| | **Eva** — Telegram Private *(Primary)* | **Una** — QQ Official C2C |
| :--- | :--- | :--- |
| **Palette & Soul** | **Vivid Crimson × Molten Gold** — Pathologically tsundere, sharp-tongued rebellious heiress | **Electric Cobalt × Starlight** — Steadfast, tender Rem-inspired confidante with *"Stand up!"* wakeup mode |
| **Memory Vault** | Isolated `data/eva_memories.db` (SQLite FTS5) | Isolated `data/memories.db` (SQLite FTS5) |
| **Diary Peeking** | Read-only peeks into Una's diary (never cross-writes) to tease & get jealous | Read-only peeks into Eva's diary with quiet affection & gentle rivalry |
| **Anti-Algorithm Role** | **Stray-Cat Forager** (random daytime drops + `/cat`) & **180° Brutal Sparring Opponent** (`/debate` + weekly ambush) | **Oddball Natural-History Forager** (`/cat`) & **Cold-Blooded Logic Referee** (fallacy audit & cognitive score) |
| **Platform Native** | Auto-registered 8-command `/` menu, bare clickable URLs, zero Markdown, private whitelist + auto `leaveChat` | Zero-URL compliant output, Vision + SILK→WAV DeepSeek ASR voice listening |

> You can run **Telegram (Eva) only**, **QQ (Una) only**, or **both twins concurrently** in one lightweight process by toggling `.env`.

---

## Killer Highlights

### 1. Cyber-Cat Foraging (`/cat`) — Break the Breadth of Your Bubble
Tired of identical tech headlines? Treat Una and Eva like free-roaming cyber stray cats that wander into **four zero-API-key, off-algorithm deep-web corners**:
- **Wikipedia Random Oddities** (EN/ZH REST summary API with stub/disambiguation filtering)
- **GitHub Obscure Repos** (`3–80★` weird/retro/esolang/generative-art projects — strictly avoiding mainstream trending lists)
- **ArXiv Offbeat Papers** (social physics, game theory, exoplanets, HCI, acoustic & cognitive oddities)
- **Show HN Indie Creations** (`3–120` points indie maker builds)

Eva gravitates toward rebellious geek weirdness; Una gravitates toward wonder, natural history, and cozy curios. On Telegram, Eva autonomously rolls a deterministic daytime plan (~65% chance of dropping 1 deduplicated curio at an unpredictable hour), and you can summon either twin anytime via `/cat` or natural language.

### 2. Echo-Chamber Buster (`/debate`) — Break the Depth of Your Bubble
Stop letting AI validate your blind spots:
- **Dual Target Entry**: Send `/debate <your belief>` directly, or send bare `/debate` so Eva **excavates the most stubborn stance from your twin memory vaults** and runs a live `web_search` for real counter-evidence before opening fire.
- **3-Round Finite Duel**: Argue back with facts for up to 3 rounds (send `/stop` or surrender anytime; auto-expires after 20 minutes so normal chat is never trapped).
- **Una Cold-Blooded Logic Referee**: At Round 3 (or early `/stop`), Una strips away favoritism, calls out specific logical fallacies from **both** you and Eva (confirmation bias, strawman, slippery slope, survivorship bias, appeal to emotion), scores your cognitive resilience (`0–100`), and silently saves your hard-won upgraded insight into long-term memory.
- **Optional Weekly Ambush**: On Telegram, Eva can launch 1 surprise evening challenge per week (`EVA_DEBATE_AMBUSH=true/false`).

### 3. Isolated SQLite FTS5 Memory & Sister Diary Peeking
- **Zero vector-DB overhead**: Pure stdlib SQLite + FTS5 with custom CJK 2-gram/3-gram tokenization, stopword denoising, BM25 + tag + recency hybrid scoring, and automatic background backfill.
- **Natural-language memory**: Just talk normally — both twins autonomously judge importance (`1–5`), remember (`save_memory`), recall (`recall_memory`), or forget (`forget_memory`) without ugly manual CRUD commands.
- **Read-only sister rivalry**: Both SQLite vaults stay strictly separate, while `peek_sister_diary` lets each twin occasionally catch a glimpse of her sister's notebook.

### 4. Slim-Core Architecture & Clean 8-Command Surface
- **6 crisp Python modules (`~2,900` lines total)** — zero bloat, unified `SoulAgent` engine (`core.py`), isolated `wild_modes.py`, and zero-dependency stdlib CI tests.
- **On-Demand Deals (`/deals`)**: Zero background spam, zero SMTP email — community deals are fetched *only* when you explicitly click `/deals`.
- **Single Daily Briefing (`08:00`)**: Curated Hacker News + Hugging Face Daily Papers + high-signal AI RSS (disable anytime with `EVA_NEWS_TIME=off`).
- **Multimodal & Web**: Vision image understanding, DeepSeek ASR voice transcription (Telegram native Ogg Opus + QQ SILK→WAV via `pilk`), Tavily / `ddgs` search, and GitHub/URL reader.

---

## Minimalist Command Surface

Telegram automatically registers all 8 commands in the native `/` menu on startup. Everyday memory, forgetting, web search, URL reading, and foraging also work naturally in plain conversation.

| Command | Action |
| :--- | :--- |
| `/cat` | Send the cyber stray cat into off-algorithm corners to bring back 1 curio |
| `/debate [belief]` | Start a 3-round Echo-Chamber Buster duel (omit belief to excavate from memory) |
| `/stop` | End an active debate early and summon Una's logical fallacy verdict |
| `/news` | Generate today's slim AI & tech briefing immediately |
| `/deals` | Pull community deals on demand (strictly manual, zero background polling) |
| `/memory` | Inspect resident long-term memories & conversation window stats |
| `/clear` | Clear short-term conversation context (long-term SQLite vault stays intact) |
| `/status` | Check uptime, resident RSS memory, vault counts, schedules, and API safety quota |
| `/help` | Show concise command guide *(Telegram also supports `/id` for whitelist setup)* |

---

## Architecture Overview

<div align="center">
  <img src="docs/assets/architecture.svg" alt="Una × Eva v2.1 Slim-Core & Anti-Algorithm Architecture" width="100%" />
</div>

| Module | Responsibility |
| :--- | :--- |
| [`bot.py`](bot.py) | Entrypoint, `.env` loader, QQ C2C client + attachment/SILK media extraction, dual-mode bootstrap |
| [`core.py`](core.py) | Unified `SoulAgent` engine (Una & Eva personas, LLM tool loop, memory backfill, sister diary peek, `ApiSafetyGuard`, Vision/ASR/Search/URL tools) |
| [`wild_modes.py`](wild_modes.py) | Anti-Algorithm Twin Engine: #13 Cyber-Cat 4-source forager + stray scheduler, #18 Echo-Chamber 3-round duel + Una logic referee + weekly ambush |
| [`memory_rag.py`](memory_rag.py) | Lightweight SQLite FTS5 hybrid RAG engine with CJK n-gram tokenizer, deduplication & natural-language forgetting |
| [`news_digest.py`](news_digest.py) | Slim `08:00` AI briefing aggregator (HN + Hugging Face + RSS) & strictly on-demand `/deals` collector |
| [`telegram_adapter.py`](telegram_adapter.py) | Zero-SDK `httpx` Telegram long-polling adapter, whitelist guard, auto `leaveChat`, `setMyCommands`, Markdown stripper |

Read the full deep dive in [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

---

## 5-Minute Quick Start

### Option A — One-Line Linux Installer (`systemd`)
```bash
git clone https://github.com/PHOENIX-collab-bot/Una.git
cd Una
sudo bash install.sh
```
Edit `/opt/studybot/.env` (at minimum `LLM_API_KEY` + `TELEGRAM_BOT_TOKEN` and/or `QQ_APPID` + `QQ_SECRET`), then:
```bash
sudo systemctl restart studybot
journalctl -u studybot -n 30 -f
```

### Option B — Docker Compose (GHCR)
```bash
cp .env.example .env   # fill in your keys
docker compose up -d
```

### Option C — Local Python Run
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python bot.py
```

> **AI Agent Deployment?** Hand this repo directly to your coding agent — [`AGENTS.md`](AGENTS.md) and [`docs/AGENT_DEPLOY.md`](docs/AGENT_DEPLOY.md) contain step-by-step autonomous setup instructions.
> **Full Configuration Reference:** See [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md) and [`.env.example`](.env.example).

---

## Testing & Quality

Zero-dependency stdlib unit tests run cleanly with no `pip install`:
```bash
python -m unittest discover -s tests -v
```

---

## Star & Support

If **Una × Eva** broke your echo chamber, brought back a bizarre GitHub gem, or made you smile — a Star on GitHub keeps this featherweight project alive and visible.

<div align="center">
  <a href="https://github.com/PHOENIX-collab-bot/Una"><strong>⭐ Star Una × Eva on GitHub</strong></a> · <a href="https://myuna.ggff.net"><strong>Explore Live Interactive Showcase</strong></a>
</div>
