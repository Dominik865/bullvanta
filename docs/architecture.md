# BullVanta architecture

## Product scope

BullVanta is a personal trading journal and portfolio-management product. It has:
- A Telegram bot for quick actions, uploads, confirmations and notifications.
- A Telegram Mini App for the full mobile-first dashboard.
- One shared Supabase database for both interfaces.

Community features and public leaderboards are out of the current product scope. No direct MT4/MT5 broker connection is planned; trades are entered manually or imported by the user.

## Planned deployment

- **Vercel:** React/Next.js Mini App frontend and lightweight web endpoints.
- **Supabase:** PostgreSQL, authentication and private object storage.
- **GitHub:** source control and automated checks.
- **Python processing service:** Telegram bot runtime, OCR (Tesseract/OpenCV), HTML/CSV parsing and Pillow-based card generation.

Vercel serverless functions are not a replacement for a persistent Python bot process or a full Tesseract/OpenCV runtime. Keep those workloads in a separate Python service. Select the provider only after comparing current free allowances and operational limits; no paid deployment is approved by this document.

## Data access and security

- The existing bot uses a server-side Supabase secret. Keep it only in server environment variables.
- Never put a Supabase secret/service-role key in the Mini App or any NEXT_PUBLIC_ variable.
- Existing application tables have RLS enabled but currently have no RLS policies. This intentionally denies direct client access. Do not add broad public policies.
- Supabase no longer automatically exposes newly created public-schema tables through the Data API. Any future table intended for Data API use needs an explicit, reviewed GRANT as well as correctly scoped RLS policies.
- Before the Mini App reads or writes user data, implement and test a Telegram WebApp identity verification flow on the server, map verified Telegram users to application users, and add narrowly scoped policies or keep all access behind authenticated server endpoints.
- The existing bullvanta-cards Storage bucket is private. Keep it private; serve files through authenticated, short-lived signed URLs or server-mediated delivery.

## Trade ingestion

1. Manual entry.
2. MT4/MT5 screenshot recognition with a review/confirmation step.
3. HTML/CSV statement import with user preview and confirmation (XLSX can follow later).\n\nThe current Telegram importer accepts `.csv`, `.html` and `.htm` files up to 5 MB, previews up to five rows, excludes rows without a recognisable symbol and BUY/SELL direction, and limits each confirmed import to 200 trades. Re-uploading the exact same report is blocked using its content fingerprint. Test coverage currently uses representative synthetic MT-style CSV/HTML samples; real broker-export variants still need compatibility testing.

Never treat OCR output as authoritative without user confirmation. Avoid duplicate trade creation when the same screenshot is submitted again.

## Performance calculations

Use a single tested calculation layer for P&L, X multiples, win rate, profit factor, drawdown and calendar aggregates. Keep currencies and account-level aggregation explicit. Do not mix different account currencies without conversion rules.

## Development workflow

- Work on a feature branch, not directly on main.
- Make small commits and run automated checks.
- Review database changes before applying them.
- Do not deploy, enable public access, or incur paid charges without explicit approval.
