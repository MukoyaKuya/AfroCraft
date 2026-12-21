# Rotation & Announcement Plan

## Summary
We removed `data_export.json` from git history and stopped tracking `.env` locally. Next steps: rotate leaked credentials, update secrets in CI/GitHub, and notify collaborators so they can re-sync.

---

## Secrets to rotate (priority order)
1. M-Pesa
   - `MPESA_CONSUMER_KEY`
   - `MPESA_CONSUMER_SECRET`
   - `MPESA_PASSKEY`
2. Google / GEMINI API keys
   - Revoke the exposed key and create a new restricted key
3. Email app password(s)
   - Revoke or generate a new app password
4. Django `SECRET_KEY`
   - Replace with a new long random key in production environments
5. Any other provider keys found in your environment (double-check `.env`, cloud consoles, and CI secrets)

---

## Rotation checklist
- Immediately revoke/exchange each affected credential in the provider console.
- For each rotated credential:
  - Generate new credentials with appropriate restrictions (IP, referrer, service access).
  - Update the repo CI / GitHub Actions secrets with the new values.
  - Update your deployment environments (servers, secrets manager, etc.).
- After rotation, run a full `detect-secrets` scan and verify `.secrets.baseline` is clean.

### GitHub Actions / Updating repo secrets (examples)
- Using GitHub CLI:
  - `gh secret set MPESA_CONSUMER_KEY -b"<new-key>"`
  - `gh secret set MPESA_CONSUMER_SECRET -b"<new-secret>"`
  - `gh secret set DJANGO_SECRET_KEY -b"<new-secret>"`

- Via GitHub UI: Repository → Settings → Secrets & variables → Actions → New repository secret

---

## Collaborator announcement (draft)
Subject: URGENT: Repository history rewritten — you must re-sync

Team,

We detected sensitive data in `data_export.json` and removed it from the repository history. I have force-pushed a cleaned history to `origin/master`.

Important actions for you (do **one** of the following):

1) Re-clone (recommended and safest):
   - `git clone https://github.com/MukoyaKuya/Wakili.git`

2) If you prefer to update an existing clone (destructive; ensure no local work is lost):
   - `git fetch origin`
   - `git switch master`
   - `git reset --hard origin/master`

Notes:
- This is a destructive change to history; branches and PRs may need recreation if they diverge from new history.
- We will rotate all affected credentials (M-Pesa, Google/GEMINI, email, Django SECRET_KEY) immediately and update GitHub secrets.

If you have questions or need help re-syncing, ping me on Slack or reply to this thread.

Thanks,
Security Bot

---

## After-rotation verification
- Run `python -m detect_secrets scan --all-files` and confirm no critical findings remain.
- Ensure `.pre-commit-config.yaml` is active and team runs `pre-commit install` locally.
- Commit ` .secrets.baseline` (reviewed) so CI can fail fast on regressions.
