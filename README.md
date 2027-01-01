# BullVanta

BullVanta is a personal trading journal and portfolio-management platform with a Telegram bot and Telegram Mini App.

## Current development status

- Existing Python Telegram bot and Supabase project retained.
- Current development work is on the `bullvanta-foundation` branch.
- Deployment runtime now reads secrets from environment variables.
- Community trade-call commands are disabled in the current bot menu; legacy code/database objects are retained but are not part of the current product scope.
- No deployment has been performed.

## Planned product

- Dashboard, multi-account portfolio and interactive trading calendar (`/calendar`) with month navigation and daily trade details.
- Manual trade entry and trade history.
- MT4/MT5 screenshot OCR with user confirmation.
- HTML/CSV statement imports.
- Performance analytics and strategy/psychology tracking.
- Original BullVanta profit cards.
- Telegram bot for quick actions and a Telegram Mini App for the full interface.

## Planned technology

- Vercel for the Mini App frontend.
- Supabase for PostgreSQL, authentication and private storage.
- Python service for the Telegram bot, OCR, report parsing and image generation.
- GitHub for source control and automated checks.

See [docs/architecture.md](docs/architecture.md) and [docs/stage-1-audit.md](docs/stage-1-audit.md).

## Local setup

1. Install Python 3.11.
2. Install Tesseract OCR and the system libraries required by OpenCV.
3. Install dependencies with `pip install -r requirements.txt`.
4. Copy `.env.example` to `.env` and fill in credentials locally.
5. Set the environment variables in your shell or deployment service before starting the bot.

Never commit `.env`, Telegram bot tokens, Supabase secret keys, or service-role keys. Never expose server-side Supabase keys in the Mini App/browser.

The Python container launcher currently lives in `render_main.py` and expects the Docker image's `/app` working directory. This is retained legacy naming, not a requirement to use Render. Hosting is deferred; no deployment has been performed.
