# BullVanta 2.0

Clean rebuild of the Telegram trading journal and community platform. The legacy implementation on `main` is untouched.

## Implemented in this branch
- Telegram bot entry point, welcome menu, help and Telegram ID command
- Telegram-first profile creation (requires the new database schema)
- Private trade creation workflow: symbol, side, entry, quantity and risk amount
- Input validation for symbols, positive finite numeric values and trade dates
- Private journal list (latest 15 trades), including full trade IDs
- Close an open trade by selecting it and entering an exit price
- Delete a selected trade only after an explicit confirmation; deletion is scoped to the owner
- Owner-scoped trade notes through `/note TRADE_UUID your note text`
- Realised gross P/L, win rate, R-multiple, profit factor, expectancy, average win/loss and maximum drawdown summary
- Telegram monthly trading calendar via `/calendar` or `/calendar YYYY-MM`, showing opened/closed counts and realised gross P/L by day
- Admin command gate based on configured Telegram numeric IDs
- CSV export with spreadsheet-formula injection protection\n- Automated unit tests and GitHub Actions checks on Python 3.11 and 3.12

## Planned next
- Edit trades and richer journal filters
- Broker-aware contract-size and fee/swap calculations
- Screenshot OCR with user confirmation
- Shareable profit cards
- Trader profiles, opt-in leaderboard and full admin tools
- Telegram Mini App / web dashboard

## Architecture
Python Telegram bot, Supabase Postgres, and a separately deployed web Mini App. The Mini App is planned and is not deployed in this foundation.

## Setup
1. Use Python 3.11+.
2. Install: `pip install -r requirements.txt`
3. Copy `.env.example` to `.env` and fill in your private values.
4. Run: `python -m bot.main`
5. Test: `pytest`

Never commit `.env`. Keep the Supabase secret key and Telegram token server-side only.

## Database safety
`database/schema.sql` is an initial proposal for a NEW empty BullVanta Supabase project. It has not been run. Do not apply it to the legacy database. The bot uses a server-side Supabase secret key, so every repository operation must derive the profile from the verified Telegram sender and scope trade queries by that profile. Never accept a client-supplied owner ID.

## Calculation limitation
The Telegram close-trade workflow still uses the simple legacy gross-P/L formula and is not suitable for broker-lot reporting. A separate tested broker-aware calculation primitive is available in `trading/broker_pnl.py`: it requires explicit contract size and accepts round-trip costs. Inputs must come from the broker's symbol specification; no XAUUSD/BTCUSDT contract defaults are assumed. Currency conversion, spread/tick execution modelling and automatic broker-spec retrieval are not implemented. Do not rely on current Telegram P/L as live-account net P/L.


Latest maintenance: protected read-only admin commands and calendar navigation are included in the Telegram foundation. CI validates supported Python versions.
