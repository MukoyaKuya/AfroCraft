#!/usr/bin/env bash
set -euo pipefail

# Usage: ./update_github_secrets.sh OWNER REPO NAME VALUE
# Requires either: `gh` CLI authenticated, or a GITHUB_TOKEN env var with repo scope.

OWNER="$1"
REPO="$2"
NAME="$3"
VALUE="$4"

if command -v gh >/dev/null 2>&1; then
  echo "Using gh to update secret $NAME"
  gh secret set "$NAME" -R "$OWNER/$REPO" -b"$VALUE"
  exit 0
fi

if [ -z "${GITHUB_TOKEN:-}" ]; then
  echo "ERROR: gh not found and GITHUB_TOKEN not set. Set GITHUB_TOKEN or install gh CLI." >&2
  exit 1
fi

# Use GitHub REST API to create/update an Actions secret.
# See: https://docs.github.com/en/rest/actions/secrets

# Get public key for repo
resp=$(curl -s -H "Authorization: token $GITHUB_TOKEN" "https://api.github.com/repos/$OWNER/$REPO/actions/secrets/public-key")
key_id=$(echo "$resp" | python -c "import sys, json; print(json.load(sys.stdin)['key_id'])")
key=$(echo "$resp" | python -c "import sys, json; print(json.load(sys.stdin)['key'])")

# Encrypt value using Python (libsodium not available reliably); use PyNaCl if available
python - <<PY
import base64, json, os
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives import hashes

# Fallback: Use GitHub recommended method via your local gh CLI or use okteto script.
print('Automatic encryption not implemented in this script. Use `gh` or provide a script with PyNaCl.')
PY

echo "Please use gh CLI or a vetted script to upload secrets. See docs/security/ROTATION_STEPS.md for details."
