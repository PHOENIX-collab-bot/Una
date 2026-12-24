## Una × Eva v2.2.0 — V2 Dual-Mode Technical Interviewer & 24-Point Security/Stability Hardening

> *One featherweight Python process, 7 core modules, 9 native Telegram commands — now featuring a production-grade Dual-Mode Technical Interviewer (`/interview`) and full-stack adversarial security, concurrency, and resilience hardening.*

---

### Highlights

#### 1. V2 Dual-Mode Technical Interviewer (`interview_mode.py`, Telegram-Exclusive)
- **Two Contrasting Interview Tracks**:
  - **Hard Mode (`/interview hard`, Eva)** — Senior architect pressure grilling (up to 3-layer deep probing, anti-bluff boundary verification, no unsolicited spoilers).
  - **Easy Mode (`/interview easy`, Una)** — Structured Tech Lead guidance with a full **3-level progressive Hint Ladder (`L1 → L2 → L3`)** when stuck while keeping normal follow-up probing capped at 2 layers.
- **Pre-LLM Privacy & Document Ingestion**: Locally scrubs phones (including `+86` / hyphenated formats), IDs, emails (preserving `git@github.com` / internal hosts), and WeChat IDs (preserving `WeChat MiniProgram` / `wxPython` / `微信OAuth2`) before any LLM call or disk write. Supports `.pdf` (`pypdf`), `.docx` (stdlib XML), `.md`, `.txt`, pasted text, URLs, and Telegram voice oral answers (no noisy image/screenshot OCR).
- **Real 4-Stage Multi-Turn Loop**: `PROJECT_DEEP_DIVE` → `TECH_SCENARIO` → `REVERSE_QA` → `DEBRIEF` (Una Hiring Bar 4-dimension rubric, `<pre><code>` rewrites, and `.md` file export when `> 3,800` chars). Supports up to 2 free clarification turns per question (zero rounds burned), `/hint` sideline whispers, `/next`, and `/stop`.
- **Physical Weakness-Vault Isolation (`INTERNAL_SOURCES`)**: Weaknesses saved under `source="interview_weakness"` are completely isolated from everyday chat, `/memory`, `forget_memory`, and sister diary peeking; `/interview wipe` clears all interview data without touching normal memories.

#### 2. 24-Item Multi-Angle Adversarial Security, Concurrency & Stability Hardening
- **Security & Isolation**: Async DNS + `ip.is_global` + per-hop manual redirect SSRF validation (`safe_stream_download_bytes`); explicit dual-soul owner pairing + optional `QQ_ALLOWED_OPENIDS` / `QQ_OWNER_OPENID` blocking cross-user sister-vault leaks; `INTERNAL_SOURCES` enforcement in `delete_memory`/`forget_by_query`; global secret log redaction & silenced `httpx` INFO URLs.
- **Concurrency & State Integrity**: Atomic post-LLM state commits for `/interview` and `/debate` (transient errors never destroy verdicts or skip rounds) + strict non-`bool` JSON guards; per-user serialized media ingress & round-versioned `3.5s` interview debounce that never hijacks `/` commands; lock-safe `scheduler_loop` with strict daytime/evening windows and rollback on failed ambush pushes; resume/JD protection against failed-document caption overwrites.
- **Resilience, Memory & Rendering**: Nested/truncated DSML tag stripping; streaming 5MB `.docx` XML cap, pre-read SILK/ffmpeg audio size checks, and thread-offloaded document extraction; QQ zero-URL bare-domain hardening; SQLite FTS5 auto-backfill, non-destructive substring dedup, and small-store BM25 clamping; fence-aware Telegram HTML chunking & `.mp3`/`.m4a` transcoding; monotonic per-kind `ApiSafetyGuard`; graceful `SIGTERM` task drain; resilient RSS/Atom XHTML parsing.
- **Deployment & 4-in-1 Showcase (`web/`)**: Fixed `DATA_DIR` local default, `install.sh` `ensurepip`/toolchain/same-dir/swap handling, Docker `tzdata`/`ffmpeg`/`init: true`/log rotation, and upgraded the Carbon Obsidian showcase website to a 4-in-1 lab with language-preserving state across EN / 中文 / 日本語.

---

### Release Artifacts

| Artifact | Target Use Case |
| :--- | :--- |
| `una-linux-deploy.tar.gz` | Linux VPS drop-in bundle (all 7 core modules, `install.sh`, `pyproject.toml`, `.env.example`, `Dockerfile`) |
| `una_qq_bot-2.2.0-py3-none-any.whl` | Standard Python Wheel (`pip install` provides `una-bot` CLI) |
| `ghcr.io/phoenix-collab-bot/una:v2.2.0` | Official GHCR Docker image (also tagged `latest`) |

---

### Smooth Upgrade from v2.1.0 / v2.0.0 / v1.x

```bash
cd /path/to/Una && git pull && sudo bash install.sh
```
- Existing `data/memories.db`, `data/eva_memories.db`, `data/memory.json`, `data/eva_state.json`, and `.env` remain 100% compatible with zero data loss.
- **Dual-Channel Note (QQ + Telegram)**: To keep Una (QQ) reading Eva's (Telegram) sister diary under the new cross-user privacy isolation, add `QQ_ALLOWED_OPENIDS=<your_openid>` (or `QQ_OWNER_OPENID=<your_openid>`) to `.env` and restart. Telegram-only setups require no `.env` changes.
