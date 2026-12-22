---
name: Bug Report
about: Report a bug, crash, or unexpected behavior in Una × Eva
title: "[Bug] "
labels: bug
---

## Description / 问题描述
Clearly and concisely describe what happened and what you expected.

## Reproduction Steps / 复现步骤
1. Deployment method (`install.sh` / Docker Compose / local Python):
2. Platform & soul (`Telegram / Eva` or `QQ C2C / Una`):
3. LLM provider & model (e.g., `deepseek-flash`):
4. Triggering action (chat / `/interview` / `/cat` / `/debate` / `/news` / `/deals` / document / voice / image):

## Redacted Logs / 脱敏日志
> **Warning**: Never paste real API keys, Telegram bot tokens, QQ `AppSecret`, user IDs, or server IPs.

```text
journalctl -u studybot -n 40 --no-pager
```

## Environment / 运行环境
- OS (e.g., Linux / macOS / Windows):
- Python version:
