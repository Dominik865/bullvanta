# BullVanta 2.0

Clean rebuild of the Telegram trading journal and community platform. The legacy implementation on `main` is untouched.

## Planned capabilities
- Telegram bot and Mini App workspace
- Trade journal, history, calendar and performance analytics
- Screenshot OCR with user confirmation
- Shareable profit cards
- Trader profiles, opt-in leaderboard and protected admin tools

## Architecture
Python Telegram bot, Supabase Postgres, and a separately deployed web Mini App. The Mini App is planned and is not deployed in this foundation.

## Setup
1. Use Python 3.11+.
2. Install: `pip install -r requirements.txt`
3. Copy `.env.example` to `.env` and fill in your private values.
4. Run: `python -m bot.main`
5. Test: `pytest`

Never commit `.env`. Keep the Supabase secret key and Telegram token server-side only.

`database/schema.sql` is an initial proposal for a NEW empty database. It has not been run. Do not apply it to the legacy database without explicit approval and backup.

Build stages: foundation; user onboarding and trade CRUD; journal/analytics; OCR; profit cards; Mini App; admin/leaderboard; deployment. Later-stage features are planned, not implemented yet.
