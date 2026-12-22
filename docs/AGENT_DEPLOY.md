# Autonomous AI Agent Deployment Checklist

Use this runbook when delegating deployment of **Una × Eva** to an AI coding agent.

## 1. Verify Repository Layout
Confirm all 7 core Python modules exist:
- `bot.py`
- `core.py`
- `interview_mode.py`
- `wild_modes.py`
- `memory_rag.py`
- `news_digest.py`
- `telegram_adapter.py`

## 2. Collect Minimum Secrets from User
Ask the user for only what is needed:
1. `LLM_API_KEY` (and optional custom `LLM_BASE_URL` / `LLM_MODEL`; default is DeepSeek `deepseek-flash`).
2. `TELEGRAM_BOT_TOKEN` (for Eva) and/or `QQ_APPID` + `QQ_SECRET` (for Una).
3. Optional `TAVILY_API_KEY` (enables fast web search and real counter-evidence in `/debate`).
4. Optional nickname (`USER_NICKNAME`) and anti-algorithm toggles (`EVA_CAT_ENABLED`, `EVA_DEBATE_AMBUSH`, `EVA_NEWS_TIME`).

## 3. Install & Configure
- **Linux VPS**: run `sudo bash install.sh`, populate `/opt/studybot/.env` (`chmod 600`), then run `sudo systemctl restart studybot`.
- **Docker**: copy `.env.example` to `.env`, populate secrets, run `docker compose up -d`.

## 4. First-Boot Telegram Whitelist Flow
1. Start the service with `TELEGRAM_ALLOWED_USER_IDS=` left empty.
2. Have the user DM `/id` to the Telegram bot to obtain their numeric ID.
3. Write `TELEGRAM_ALLOWED_USER_IDS=<numeric_id>` into `.env` and restart.
4. Confirm `[READY:TG]` appears in logs and Telegram's `/` menu displays all 9 commands (`/news`, `/deals`, `/cat`, `/debate`, `/interview`, `/memory`, `/clear`, `/status`, `/help`).

## 5. Offline Verification
Run before finishing:
```bash
python -m py_compile bot.py core.py interview_mode.py wild_modes.py memory_rag.py news_digest.py telegram_adapter.py tests/test_una.py
python -S -m unittest discover -s tests -v
```
