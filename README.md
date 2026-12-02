<p align="center">
  <img src="docs/assets/banner.jpg" alt="Una × Eva — Twin-Soul 7x24 AI Companions" width="100%" />
</p>

<p align="center">
  <strong>English</strong> ·
  <a href="./README.zh-CN.md">简体中文</a> ·
  <a href="./README.ja.md">日本語</a> ·
  <a href="./README.ar.md">العربية</a>
</p>

<p align="center">
  <a href="https://github.com/PHOENIX-collab-bot/Una/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/PHOENIX-collab-bot/Una/ci.yml?branch=main&label=CI&style=flat-square" alt="CI Status" /></a>
  <a href="https://github.com/PHOENIX-collab-bot/Una/releases"><img src="https://img.shields.io/github/v/release/PHOENIX-collab-bot/Una?include_prereleases&style=flat-square&color=E11D48" alt="Release" /></a>
  <a href="https://github.com/PHOENIX-collab-bot/Una/pkgs/container/una"><img src="https://img.shields.io/badge/GHCR-Docker%20Package-38BDF8?style=flat-square&logo=docker&logoColor=white" alt="GitHub Packages" /></a>
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.10+" />
  <img src="https://img.shields.io/badge/RAM-~65MB-10B981?style=flat-square" alt="RAM ~65MB" />
  <a href="./LICENSE"><img src="https://img.shields.io/badge/License-MIT-F5C26B?style=flat-square" alt="MIT License" /></a>
</p>

<h1 align="center">Una × Eva</h1>

<p align="center">
  <strong>One ~65MB Python process. Two twin AI souls with physically isolated diaries—and polar-opposite temperaments.</strong><br/>
  <code>Una</code> on QQ Official C2C (Moonlit Cobalt · Devoted & Steadfast) × <code>Eva</code> on Telegram Private (Imperial Crimson & Gold · Pathologically Tsundere)
</p>

<p align="center">
  <a href="https://myuna.ggff.net">Live Showcase</a> ·
  <a href="#quick-start-5-minutes">Quick Start</a> ·
  <a href="./docs/AGENT_DEPLOY.md">AI Agent Deploy</a> ·
  <a href="./docs/ARCHITECTURE.md">Architecture</a> ·
  <a href="./docs/DEPLOYMENT.md">Deployment Guide</a> ·
  <a href="./CHANGELOG.md">Changelog</a>
</p>

---

> **Why do most AI chat bots feel lifeless by day three?**  
> Because they either sound like customer-support tickets drowned in `**bold**` bullet lists, hog 2GB of RAM for local embedding models, or sycophantically agree with everything you say.  
> **Una × Eva** takes the opposite path: running 24/7 on the cheapest **2-core 1GB Linux VPS** in a single async Python process backed by **SQLite FTS5**, it houses two fiercely distinct individuals—one who pulls you back onto your feet when you break down, and her twin sister who roasts your procrastination with Ivy-League vocabulary mixed with raw internet slang. **Their memory databases never cross-write—yet they occasionally peek at each other's desk.**

---

## Meet the Twin Sisters: Moonlit Cobalt × Imperial Crimson

| Dimension | **Una** (Younger Twin · QQ Official C2C) | **Eva** (Older Twin · Telegram Private Assistant) |
| :--- | :--- | :--- |
| **Palette & Vibe** | Moonlit Cobalt `#38BDF8` · Quiet devotion & midnight starlight | Imperial Crimson `#E11D48` / Champagne Gold `#F5C26B` · High-voltage wit |
| **Transport** | Official `qq-botpy` WebSocket (no public domain, zero account-ban risk) | Pure `httpx` Long Polling (zero heavy TG SDK, **< 3MB** extra RAM) |
| **Persona Engine** | Warm, earnest companion with a resolute *"Stand up!"* wakeup mode when you hit rock bottom—never dismissive, never robotic | Pathologically tsundere rebellious heiress; **never gives sugary praise**, seamlessly fusing razor-sharp academic/financial vocabulary with blistering slang in the same breath |
| **Signature Voice** | *"Please don't belittle the person Una believes in most. Come on—stand up. Let's start from zero and get frozen time moving again."* | *"Seriously, recycling 'burnout' to dress up plain procrastination again? Spare me the self-congratulatory narrative loop—get back to your desk and ship it in 15 minutes."* |
| **Isolated Memory** | `data/memories.db` + `memory.json` (physically isolated) | `data/eva_memories.db` + `eva_memory.json` (physically isolated) |
| **Sister Diary Peek** | Occasionally glimpses Eva's ledger (read-only), sighing at her sharp tongue with gentle jealousy | Occasionally glimpses Una's diary (read-only), mocking her hopeless-romantic sister and calling out your double standards |
| **Proactive Radar** | Community deals patrol (optional QQ SMTP digest) | **08:00 Daily AI & Tech Briefing** · **23:30 Proactive Nightly Roast Check-In** · **4-Hour AI Models / Agents / Deals Patrol** pushed directly to Telegram (clickable URLs, zero email) |
| **Security & Privacy** | Private QQ C2C only; strips raw URLs & Markdown automatically | Strict `private`-only chat + numeric whitelist + automatic `leaveChat` on unauthorized group joins + automatic log token redaction |

> Both channels are completely modular: run **Una only (QQ)**, **Eva only (Telegram)**, or **both twins concurrently inside one process**.

---

## Engineering Highlights

- **Ultra-Lightweight (~65MB RSS)**: Zero Chroma/Milvus, zero local embedding models, zero bloated Telegram frameworks. Powered purely by Python's built-in **SQLite FTS5** and `httpx` so even a **2C 1GB VPS** runs smoothly 24/7.
- **Physically Isolated Dual Hybrid RAG (`memory_rag.py`)**:
  - Built-in CJK 2-gram/3-gram tokenization + stopword denoising + LLM-authored associative `tags` (2.2× FTS5 boost) + Top-12 resident memories + `<5ms` subconscious auto-recall + active `recall_memory` tool + 22-turn async backfill;
  - Bidirectional read-only `peek_sister_diary` sparks cross-sister banter (triggered on explicit mention or 25% chance with 3-turn cooldown; strictly disabled during 08:00 news briefings) with zero cross-DB writes.
- **Zero-Key Multi-Source AI Intelligence Radar (`news_digest.py`)**:
  - Concurrently aggregates **Hacker News Top Stories API**, **Hugging Face Daily Papers**, **GitHub 7-day Rising AI/Agent Repos**, OpenAI / Simon Willison / TechCrunch AI / Jiqizhixin RSS, and community deals;
  - Word-boundary regex for short ASCII keywords (`ai`, `rag`, `api`) eliminates false positives like `email` or `storage`; retry-safe scheduler only locks daily completion after confirmed Telegram delivery.
- **Single-Key Multimodal Perception (Vision + Voice ASR + Channel Forwards)**:
  - Connects to official `deepseek-flash` for chat, tool loops, and multimodal vision (≤8MB streaming download + magic-byte MIME verification + graceful text fallback);
  - Reuses the exact same `LLM_API_KEY` for DeepSeek `/v1/tools/asr`: `__slots__`-safe attachment caching + `pilk` SILK-to-WAV decoding on QQ, and native zero-transcode Ogg Opus streaming on Telegram.
- **Production Hardening & Plain-Text Polish**:
  - Shared `ApiSafetyGuard` (20 calls/min · 300 calls/day · 120s circuit breaker after 5 consecutive errors), per-user `asyncio.Lock` serialization, and DeepSeek DSML leak rescue;
  - URL-preserving `sanitize_for_telegram` strips raw `**`, `###`, `` ` ``, and `---` while keeping every clickable link intact, plus `@BotUsername` slash-command normalization.

---

## System Architecture

<p align="center">
  <img src="docs/assets/architecture.svg" alt="Una x Eva Twin-Soul System Architecture" width="100%" />
</p>

> Deep dive into hybrid RAG scoring, multimodal pipelines, scheduler retry semantics, and circuit breaking in [**Architecture Documentation**](./docs/ARCHITECTURE.md).

---

## Quick Start (5 Minutes)

### Option 1: Let Your AI Agent Deploy It (Recommended for Beginners)

This repository ships with [`AGENTS.md`](./AGENTS.md) and a guided walkthrough ([`docs/AGENT_DEPLOY.md`](./docs/AGENT_DEPLOY.md)). Open the repo in **Antigravity, Cursor, Claude Code, Codex, or Windsurf** and paste:

```text
Please read AGENTS.md and docs/DEPLOYMENT.md first. Help me deploy Una × Eva (QQ, Telegram, or both) step by step:
guide me through obtaining credentials, safely configuring .env (never commit secrets), deploying via install.sh or Docker, and verifying logs.
```

### Option 2: 1-Command Linux VPS Install (Debian 11/12 & Ubuntu 22.04+)

```bash
git clone https://github.com/PHOENIX-collab-bot/Una.git
cd Una
sudo bash install.sh
```

Automatically provisions 2GB Swap on 1GB servers if needed, sets up an isolated `venv` (including `pilk`), and installs the `studybot` systemd daemon. Then configure & start:

```bash
nano /opt/studybot/.env
systemctl restart studybot
journalctl -u studybot -n 30 -f
```

### Option 3: Docker Compose / GitHub Container Registry

```bash
git clone https://github.com/PHOENIX-collab-bot/Una.git
cd Una
cp .env.example .env && nano .env
docker compose up -d
docker compose logs -f una
```

> **Telegram First-Run Tip**: Leave `TELEGRAM_ALLOWED_USER_IDS` empty on initial boot, DM your bot `/id` to retrieve your numeric user ID (zero LLM calls), add it to `.env`, and restart. Also set `/setjoingroups` → `Disable` in `@BotFather`.

---

## Command Reference

### Shared Memory & Utility Commands (Scoped per Twin)

| Command | Description |
| :--- | :--- |
| Text / Image / Voice | Natural conversation, vision analysis, voice transcription, and autonomous long-term memory |
| `/memory` (`/记忆`) | Inspect resident memories, importance stars, and first-person inner notes |
| `/recall <query>` (`/回忆`) | Search the full SQLite FTS5 memory store by topic |
| `/remember <note>` (`/记住`) | Permanently pin a ★5 memory note |
| `/pin <id>` / `/forget <id>` | Toggle permanent pin (`/锁死`) or permanently erase a memory & its FTS index (`/忘掉`) |
| `/search <q>` / `/read <url>` | Live web search (Tavily / `ddgs`) and full webpage / GitHub repository reader |
| `/github [lang/topic] [daily\|weekly\|monthly]` (`/开源` / `/trending`) | Fetch live GitHub Trending & hot open-source repos (Eva attaches clickable URLs; Una formats clean `owner/repo` highlights for QQ) |
| `/status` (`/状态`) | Uptime, RSS memory (MB), both twins' memory counts, and API safety guard counters |
| `/clear` / `/reset` (`/清空`) | Reset short-term sliding context (long-term SQLite memory stays untouched) |

### Eva Exclusive Commands (Telegram)

| Command | Description |
| :--- | :--- |
| `/news` (`/早报`) | Fetch today's curated AI & tech briefing with clickable links (auto-pushed daily at `08:00` CST) |
| `/patrol` (`/巡逻`) | Run an immediate AI trends, new models, agents & deals patrol (auto-pushed every `4h`) |
| `/council <topic/url>` (`/双人` / `/debate`) | Launch the Una × Eva Twin-Soul Theatre: Eva tears down risks → Una offers gentle comfort & a concrete first step → Eva drops a tsundere closing jab |
| `/roast <text/url>` (`/锐评`) | Unleash Eva's full-power critique (works on text, URLs, or images with caption) |
| `/whip <task> [min]` (`/拷打`) | Anti-procrastination countdown (default 45 min) with a proactive check-in ping |
| `/ledger` (`/黑历史`) | Summon Eva to audit your past flags, accomplishments, and slacking history |
| `/id` | Print your authorized Telegram numeric ID |

---

## Key Environment Variables

See [`.env.example`](./.env.example) for the complete annotated configuration:

| Variable | Required | Default | Purpose |
| :--- | :---: | :--- | :--- |
| `LLM_API_KEY` | Yes | — | OpenAI-compatible API key (DeepSeek recommended: 1 key powers chat, vision & ASR) |
| `QQ_APPID` / `QQ_SECRET` | For Una | — | Official QQ Bot credentials (WebSocket C2C) |
| `TELEGRAM_BOT_TOKEN` | For Eva | — | Telegram Bot token issued by `@BotFather` |
| `TELEGRAM_ALLOWED_USER_IDS` | For Eva | — | Comma-separated numeric Telegram user IDs (unauthorized DMs silently dropped) |
| `EVA_NEWS_TIME` / `EVA_CHECKIN_TIME` | No | `08:00` / `23:30` | Daily AI briefing & proactive nightly roast check-in times (UTC+8) |
| `CHECK_INTERVAL_MIN` | No | `240` | AI trends & community deals patrol interval in minutes |
| `TAVILY_API_KEY` | Recommended | — | Web search & content extraction (falls back to `ddgs` + Jina Reader when unset) |
| `ADMIN_PASSWORD` | No | *(off)* | Enables the lightweight password-protected Twin-Soul Web Console (`127.0.0.1:8787`, zero extra dependencies) |

---

## Testing & Contributing

Run the full offline test suite (8 suites, zero network required):

```bash
python -m py_compile bot.py memory_rag.py news_digest.py eva_service.py telegram_adapter.py admin_web.py tests/test_una.py
python -m unittest discover -s tests -v
```

Contributions are welcome! Please read [`CONTRIBUTING.md`](./CONTRIBUTING.md) before opening a PR.

## License

Released under the [MIT License](./LICENSE).
