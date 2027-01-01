# Stage 1 — Foundation audit

Audit date: 2027-01-01

## Repository

Repository: Dominik865/bullvanta

Development branch: bullvanta-foundation

Existing project assets include:
- bullvanta.py — deployment Python bot runtime module.
- bullvanta_bot.ipynb — Colab development notebook, retained as an experimentation artifact.
- render_main.py and Dockerfile — container runtime entry point and image definition.
- render.yaml — previous Render worker definition; not deployed or selected as the hosting plan.
- requirements.txt — Python dependencies.

## Existing Supabase project

Project ref: hqfaybgjuklogtyfekoz

Project status at audit: ACTIVE_HEALTHY

Existing application tables:
- users
- user_profiles
- trades
- generated_cards
- active_messages
- trade_calls

The project also has legacy leaderboard and trading_statistics views. They are not part of the current product scope and should not be exposed to Mini App users.

All six application tables have RLS enabled. The current policy audit returned no policies for these tables. Supabase's security advisor reported six informational rls_enabled_no_policy findings. This denies direct client access under the current grants, while the bot uses a server-side secret. Do not add broad public policies. Implement and verify Telegram WebApp identity authentication and per-user ownership before deciding on client policies.

The bullvanta-cards Storage bucket exists and is private, with a 10 MiB file-size limit and PNG-only MIME type. No Storage policies were found, so keep access server-mediated until a deliberate ownership model is in place.

## Changes made on the development branch

- Created bullvanta-foundation from main; main was not changed.
- Replaced Colab-only secret access in bullvanta.py with environment-variable configuration.
- Removed runtime pip/apt installation from the bot module; dependencies belong in the image/build step.
- Made admin IDs configurable through BULLVANTA_ADMIN_IDS.
- Made temporary upload/card directories and card bucket configurable.
- Simplified render_main.py so it no longer monkey-patches Colab modules or subprocess calls.
- Disabled community trade-call commands from the active Telegram command menu and handler registration; legacy code and database objects were retained, not deleted.
- Added .env.example, .gitignore, .dockerignore, architecture documentation, this audit, and a Python syntax-check workflow.
- Updated README setup instructions.

## Not yet done

- No database schema, RLS policy, or Storage policy changes.
- No data deletion or modification.
- No deployment or hosting subscription.
- No bot token or database secret was added to GitHub.
- No live bot runtime test has been performed because credentials are intentionally not retrieved or printed.
- The Colab notebook has not yet been reconciled with the runtime module; treat bullvanta.py on this branch as the current deployment runtime source.
- The GitHub Actions workflow was added, but its execution has not yet been confirmed.
