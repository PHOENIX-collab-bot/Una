# AI Agent Deployment Guide (Una × Eva)

This repository implements **Una × Eva** — a featherweight single-process Python 7×24 twin-soul AI companion, anti-algorithm engine, and dual-mode technical interviewer:
- **Eva (Telegram Private, Primary)** — Ferrari crimson × champagne gold tsundere heiress with isolated `data/eva_memories.db`, auto-registered 9-command `/` menu, daily `08:00` AI briefing, stray **Cyber-Cat Forager (`/cat`)**, **3-Round Echo-Chamber Buster (`/debate`)**, and **V2 Dual-Mode Technical Interviewer (`/interview`)** (`hard` Eva pressure / `easy` Una guided, `.pdf`/`.docx`/`.md`/`.txt` ingestion with pre-LLM PII scrubbing, HTML code blocks & `.md` report export, 3.5s debounce, isolated weakness vault).
- **Una (QQ Official C2C)** — steadfast Klein electric-cobalt companion with isolated `data/memories.db`, Vision + SILK→WAV DeepSeek ASR voice listening, zero-URL compliant output, plus Logic Referee & Hiring Bar Coach roles.
- **On-Demand Deals (`/deals`)** — strictly user-triggered (zero background polling, zero SMTP email).

## 7 Core Python Modules
`bot.py`, `core.py`, `interview_mode.py`, `wild_modes.py`, `memory_rag.py`, `news_digest.py`, `telegram_adapter.py`

## Autonomous Deployment Steps
1. Ensure Python 3.10+ (`venv` + `pip`) or Docker is installed.
2. Copy `.env.example` to `.env` and populate at minimum:
   - `LLM_API_KEY` (and optional `LLM_BASE_URL` / `LLM_MODEL`, defaults to DeepSeek `deepseek-flash`).
   - At least one chat platform: `TELEGRAM_BOT_TOKEN` + `TELEGRAM_ALLOWED_USER_IDS` (leave IDs blank on first boot, DM `/id` to get your numeric ID, then fill & restart) and/or `QQ_APPID` + `QQ_SECRET`.
3. Optional knobs: `TAVILY_API_KEY` (live web search & `/debate` counter-evidence), `EVA_NEWS_TIME=08:00` (or `off`), `EVA_CAT_ENABLED=true`, `EVA_DEBATE_AMBUSH=true`.
4. Run on Linux VPS with `sudo bash install.sh` (creates `/opt/studybot/venv`, installs `requirements.txt` including `pypdf` for PDF resumes, enables `systemd` service `studybot`), or with Docker via `docker compose up -d`.
5. Verify tests offline (zero pip deps required): `python -S -m unittest discover -s tests -v`.
6. Never commit `.env`, `data/*.db`, bot tokens, or personal numeric IDs.

See `docs/AGENT_DEPLOY.md` and `docs/DEPLOYMENT.md` for full details.
