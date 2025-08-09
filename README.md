# INFUTURE VPN Telegram Bot (Test-ready)

This package contains a minimal Telegram bot implementing:
- Menu with tariffs (Standard / Premium)
- Test payment flow (Crypto test / Tinkoff test simulation)
- One-time issuance queue: each file/key is removed after being issued
- Admin commands to add files/keys and to simulate payment confirmations
- SQLite DB for persistence

## Quickstart (local testing)

1. Install Python 3.10+
2. Create virtualenv and install requirements:
   ```
   python -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```
3. Copy or edit `.env` values (see `.env.example`) and set your TELEGRAM_BOT_TOKEN and ADMIN_ID.
4. Place your `change55.conf` into the project root or into `assets/` directory. The repository already includes the provided `change55.conf`.
5. Start the bot:
   ```
   python main.py
   ```

## Deploy to Render (free tier)
1. Create a Render account and a new Web Service (or Background Worker) for Python.
2. Upload this repo (zip) or connect via Git.
3. Set environment variables on Render: TELEGRAM_BOT_TOKEN, ADMIN_ID, ADMIN_PASSWORD, CRYPTOPAY_TOKEN, TINKOFF_TERMINAL, TINKOFF_SECRET
4. Start the service. The bot will run 24/7 on Render's free tier (with occasional restarts).

## Notes on real payments
- This sample uses **test** flows (simulate payment buttons). To integrate real CryptoPay or Tinkoff Sberbank API:
  - Replace simulated handlers in `main.py` with real API calls (create invoice, webhook handling).
  - For Tinkoff, use TerminalKey and Secret to create payments and verify webhooks.
  - For CryptoPay, obtain API token from @CryptoPayBot and use official SDK or HTTP API.

## Admin commands
- `/admin <password>` — check admin entry (password is in ADMIN_PASSWORD env variable)
- Reply to a file with `/add_file` to add Standard file to the queue
- `/add_key <vless_key_text>` — add premium key
- `/list` — show counts of remaining assets
- `/simpay <order_id>` — simulate payment (admin only)

## Structure
- `main.py` — bot logic and handlers
- `db.py` — sqlite helper and queues
- `assets/` — place to store .conf files and premium_keys.txt
