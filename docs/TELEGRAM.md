# Telegram notifications

Optional push for critical reef events.

## Setup

1. Talk to [@BotFather](https://t.me/BotFather) → create a bot → copy token.
2. Start a chat with the bot (or add it to a group).
3. Get `chat_id` (e.g. via `@userinfobot` or `getUpdates` after messaging the bot).
4. In `.env`:

```
TELEGRAM_ENABLED=true
TELEGRAM_BOT_TOKEN=123456:ABC...
TELEGRAM_CHAT_ID=123456789
TELEGRAM_NOTIFY_PRIORITIES=E,A
TELEGRAM_DIGEST_ENABLED=true
TELEGRAM_DIGEST_HOUR=9
```

## Behaviour

- On each new **UNACK** alarm with priority in `TELEGRAM_NOTIFY_PRIORITIES` (default **E,A**) → one push.
- Re-raise after clear gets a new `raised_at` → new push.
- **W/C** stay silent by default (set priorities to `E,A,W` if needed).
- Daily digest at `TELEGRAM_DIGEST_HOUR` local time: mode + active alarm summary.
- Successful sends are noted in the Event journal (`telegram_sent` / `telegram_digest`).

If token/chat are empty or `TELEGRAM_ENABLED=false`, notifier is a no-op.
