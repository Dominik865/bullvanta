#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail

REPO_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$REPO_DIR"

echo "BullVanta GitHub updater"
echo "Checking local changes..."

if ! git diff --quiet || ! git diff --cached --quiet; then
  echo "STOP: You have local edits. Nothing was changed."
  echo "Save or back up those edits before updating."
  exit 1
fi

if [ -n "$(git ls-files --others --exclude-standard)" ]; then
  echo "STOP: Untracked files are present. Nothing was changed."
  echo "Move or back up those files before updating."
  exit 1
fi

echo "Fetching latest code from GitHub..."
git fetch origin main

echo "Applying safe fast-forward update..."
git pull --ff-only origin main

echo "BullVanta code is now synced with GitHub."
echo "This updates files only; it does not change your Supabase database."
