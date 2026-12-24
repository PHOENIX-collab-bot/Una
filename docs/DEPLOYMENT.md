# Deployment Guide — Una × Eva

Una × Eva runs as a single lightweight Python process and supports three operating modes via `.env`:
- **Telegram Only (`Eva`)** — recommended fastest start (requires only `TELEGRAM_BOT_TOKEN` + `LLM_API_KEY`)
- **QQ Only (`Una`)** — requires `QQ_APPID` + `QQ_SECRET` + `LLM_API_KEY`
- **Dual-Soul Concurrent (`Una × Eva`)** — configure both channels in `.env`

---

## 1. Prerequisites & Keys

| Variable | Required | Purpose |
| :--- | :---: | :--- |
| `LLM_API_KEY` | Yes | OpenAI-compatible API key (defaults to DeepSeek `deepseek-flash` with Vision + ASR) |
| `TELEGRAM_BOT_TOKEN` | Telegram mode | From `@BotFather` (`/newbot`; run `/setjoingroups` → `Disable`) |
| `TELEGRAM_ALLOWED_USER_IDS` | Telegram mode | Comma-separated numeric user IDs; leave empty on first boot, DM `/id` to obtain yours, then fill & restart |
| `QQ_APPID` / `QQ_SECRET` | QQ mode | From QQ Open Platform (`https://q.qq.com/`) |
| `QQ_ALLOWED_OPENIDS` / `QQ_OWNER_OPENID` | Optional (QQ) | Restrict QQ C2C access to specific `openid`s and explicitly bind dual-soul cross-vault diary peeking |
| `TAVILY_API_KEY` | Optional | Recommended free key (`https://tavily.com`) for live search & `/debate` counter-evidence |
| `EVA_NEWS_TIME` | Optional | Daily AI briefing time in Beijing `HH:MM` (default `08:00`; set `off` to disable) |
| `EVA_CAT_ENABLED` | Optional | Stray Cyber-Cat random daytime drops on Telegram (`true`/`false`, default `true`) |
| `EVA_DEBATE_AMBUSH` | Optional | Weekly surprise Echo-Chamber ambush on Telegram (`true`/`false`, default `true`) |

See [`.env.example`](../.env.example) for all optional tuning knobs (`LLM_BASE_URL`, `LLM_MODEL`, `BOT_NAME`, `EVA_NAME`, `USER_NICKNAME`, `AI_NEWS_FEEDS`, `RSS_FEEDS`, `DEAL_KEYWORDS`, `API_MAX_CALLS_PER_MIN`, `API_MAX_CALLS_PER_DAY`).

---

## 2. Linux VPS (`systemd`, Recommended)

```bash
git clone https://github.com/PHOENIX-collab-bot/Una.git
cd Una
sudo bash install.sh
```

1. Edit `/opt/studybot/.env` and fill in your keys:
   ```bash
   sudo nano /opt/studybot/.env
   ```
2. Restart and verify startup logs:
   ```bash
   sudo systemctl restart studybot
   journalctl -u studybot -n 30 -f
   ```

### Smooth Upgrade from v1.x / v2.0
```bash
cd /path/to/Una && git pull && sudo bash install.sh
```
Existing `data/memories.db`, `data/eva_memories.db`, `data/memory.json`, `data/eva_state.json`, and `.env` remain 100% compatible with zero data loss.

---

## 3. Docker Compose (GHCR)

```bash
git clone https://github.com/PHOENIX-collab-bot/Una.git
cd Una
cp .env.example .env
nano .env
docker compose up -d
docker compose logs -f
```

Prebuilt multi-release images are published automatically to `ghcr.io/phoenix-collab-bot/una:latest`.

---

## 4. Local Python Development & Testing

```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
python bot.py
```

Run the zero-dependency unit test suite (requires only Python stdlib):
```bash
python -S -m unittest discover -s tests -v
```
