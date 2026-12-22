# Contributing to Una × Eva

Contributions of all kinds are welcome — bug fixes, documentation improvements, persona/memory tuning, and new capabilities that keep the runtime featherweight.

## Quick Local Setup

```bash
git clone https://github.com/PHOENIX-collab-bot/Una.git
cd Una
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[all]"
cp .env.example .env
```

## Pre-Commit Checklist

1. **Run the zero-dependency offline unit test suite** (no real API keys required):
   ```bash
   python -m py_compile bot.py core.py interview_mode.py memory_rag.py news_digest.py telegram_adapter.py wild_modes.py tests/test_una.py
   python -S -m unittest discover -s tests -v
   ```
2. **Validate shell scripts** (if `install.sh` was modified):
   ```bash
   bash -n install.sh
   ```
3. **Validate showcase frontend** (if `web/` was modified):
   ```bash
   node --check web/app.js
   ```
4. **Strict privacy & secret hygiene**:
   - Never commit `.env`, API keys, Telegram `BOT_TOKEN`, QQ `AppSecret`, user IDs, server IPs, or SQLite vaults (`data/memories.db`, `data/eva_memories.db`).
5. **Slim-core engineering invariants**:
   - Keep the runtime featherweight and single-process — avoid heavy local ML models, vector databases, or unnecessary third-party SDKs.
   - Maintain strict isolation between Eva (`data/eva_memories.db`) and Una (`data/memories.db`), and keep `INTERNAL_SOURCES` (such as `interview_weakness`) isolated from everyday chat, `/memory`, and `peek_sister_diary`.
   - `qq-botpy`'s `C2CMessage` uses `__slots__` — never attach ad-hoc attributes directly to message instances.
   - Route every paid LLM API call through `safe_chat_completion` / `ApiSafetyGuard`.

## Commit Style

Follow [Conventional Commits](https://www.conventionalcommits.org/):
- `feat:` new feature or mode
- `fix:` bug fix
- `docs:` documentation and architecture diagram updates
- `refactor:` code cleanup or restructuring
- `test:` unit test coverage
