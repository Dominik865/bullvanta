# Stage 1 — Foundation audit

Audit date: 2027-01-01

## Repository

Repository: Dominik865/bullvanta

Development branch: bullvanta-foundation

Existing project assets include:
- bullvanta.py — generated Python bot runtime module.
- bullvanta_bot.ipynb — Colab development notebook.
- render_main.py and Dockerfile — previous container runtime setup.
- render.yaml — previous Render worker definition.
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

The project also has existing leaderboard and trading_statistics database objects; inspect their definitions before reuse. Community features are not part of the current product scope.

All six application tables have RLS enabled. The current policy audit returned no policies for these tables. Supabase's security advisor reported six informational rls_enabled_no_policy findings. This blocks direct Data API access under the current permissions, but the bot uses a server-side secret. Do not add policies until the Mini App authentication and ownership model is implemented.

The bullvanta-cards Storage bucket exists and is private, with a 10 MiB file-size limit and PNG-only MIME type.

## Changes made on the development branch

- Created bullvanta-foundation from main.
- Replaced Colab-only secret access in bullvanta.py with environment-variable configuration.
- Removed runtime pip/apt installation from the bot module; dependencies belong in the image/build step.
- Made admin IDs configurable through BULLVANTA_ADMIN_IDS.
- Made temporary upload/card directories and card bucket configurable.
- Simplified render_main.py so it no longer monkey-patches Colab modules or subprocess calls.
- Added .env.example, .gitignore and this architecture/audit documentation.

## Not yet done

- No database schema or policy changes.
- No data deletion or modification.
- No deployment or hosting subscription.
- No bot token or database secret was added to GitHub.
- No live bot runtime test has been performed because credentials are intentionally not retrieved or printed.
- The Colab notebook has not yet been reconciled with the runtime module; treat the deployment module as the current branch's runtime source until that is done.
