#!/usr/bin/env bash
set -euo pipefail

# Interactive helper to set GitHub Actions secrets locally using `gh`
# Usage: ./scripts/set_github_secrets_local.sh OWNER REPO
# Example: ./scripts/set_github_secrets_local.sh MukoyaKuya Wakili

OWNER="$1"
REPO="$2"

if ! command -v gh >/dev/null 2>&1; then
  echo "ERROR: gh CLI not found. Install GitHub CLI and run 'gh auth login' first." >&2
  exit 1
fi

echo "Setting secrets for $OWNER/$REPO. Enter values when prompted; leave blank to skip."

prompt_set() {
  NAME="$1"
  read -rp "Value for $NAME (paste, press Enter to skip): " VAL
  if [ -n "$VAL" ]; then
    echo "Setting $NAME..."
    echo -n "$VAL" | gh secret set "$NAME" -R "$OWNER/$REPO" -b-
  else
    echo "Skipping $NAME"
  fi
}

prompt_set MPESA_CONSUMER_KEY
prompt_set MPESA_CONSUMER_SECRET
prompt_set MPESA_PASSKEY
prompt_set GEMINI_API_KEY
prompt_set EMAIL_HOST_PASSWORD
prompt_set DJANGO_SECRET_KEY
prompt_set SUPERUSER_PASSWORD
prompt_set SEED_USER_PASSWORD
prompt_set TEST_USER_PASSWORD

echo "Done. Verify secrets in GitHub UI (Settings > Secrets & variables > Actions)."
