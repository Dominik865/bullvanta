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
- Telegram monthly trading calendar via `/calendar` or `/calendar YYYY-MM`
- Monthly trading-calendar aggregation for opened/closed trades and daily realised gross P/L (tested helper; not yet surfaced in Telegram UI)
- Admin command gate based on configured Telegram numeric IDs
- Automated unit tests and GitHub Actions workflow

## Planned next
- Edit/delete trades and richer journal filters
- Broker-aware contract-size and fee/swap calculations
- Trading calendar and detailed analytics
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
The current gross P/L calculation is `(exit - entry) × quantity` for long trades (reversed for shorts). It does not yet apply broker contract size, commissions, swaps, spread or currency conversion. Enter quantity in the same underlying units expected by that formula; do not assume an MT5 lot is equivalent to one unit. Broker-aware sizing is a required next stage before relying on P/L for live-account reporting.
