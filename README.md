# OTP Panel Bot

## Railway deployment

1. Create a Railway service from this repository.
2. Add these service variables in Railway:
   - `BOT_TOKEN` (required) — Telegram bot token
   - `API_KEY` (required) — number panel API key
   - `DATA_DIR` (optional) — persistent data directory, for example `/data`
3. Deploy. The start command is `python bot.py`.

Railway's local filesystem is ephemeral. To keep the bot's JSON data across deploys, attach a Railway volume mounted at `/data` and set `DATA_DIR=/data`.
