# Rotation Steps (detailed)

This document lists the concrete commands and checks to rotate exposed credentials and update the repository CI secrets.

## High-level order (do not skip):
1. Rotate provider credentials (M-Pesa, Google/GEMINI, Email, etc.)
2. Update repo CI / GitHub Secrets
3. Update live environments and deployment secrets
4. Run tests and detect-secrets scan
5. Notify collaborators and require re-clone or reset

---

## M-Pesa (Safaricom)
1. Login to the M-Pesa developer portal and revoke old keys (consumer secret and passkey). Create new **sandbox** and **production** keys if needed.
2. Restrict callbacks to your `MPESA_CALLBACK_URL` and update any required whitelisted IPs.
3. Update GitHub secrets: `MPESA_CONSUMER_KEY`, `MPESA_CONSUMER_SECRET`, `MPESA_PASSKEY`.

## Google / GEMINI API keys
1. In Google Cloud Console → APIs & Services → Credentials, find the exposed key and **Delete** it.
2. Create a new API key and add application restrictions (HTTP referrers or IPs) and API restrictions to the relevant APIs.
3. Update GitHub secret: `GEMINI_API_KEY`.

## Email app password(s)
1. Revoke any app-specific passwords (e.g., Gmail app password) and create new ones.
2. Update GitHub secret: `EMAIL_HOST_PASSWORD`.

## Django SECRET_KEY
1. Generate a new secret locally: `python scripts/generate_secret.py`.
2. Update production environment secret (e.g., `DJANGO_SECRET_KEY` or `SECRET_KEY`) via your secret manager.
3. Update GitHub secret: `DJANGO_SECRET_KEY`.

## Verifications
- After rotation and updates, run the following locally:
  - `python tools/scan_secrets.py` (current tracked tree should show no findings)
  - `python tools/scan_secret_history.py` (expected to fail until reachable history is rewritten)
  - `python -m detect_secrets scan --all-files`  (should show no current-tree findings after review)
  - `pre-commit run --all-files`
  - `python manage.py test` (run whatever test suite you have)

## If you need to use a script
- `scripts/update_github_secrets.sh` (requires `gh` CLI or a GITHUB_TOKEN env var)

---

## Post-rotation checklist (complete and sign off)
- [ ] M-Pesa rotated
- [ ] Google/GEMINI rotated
- [ ] Email app password rotated
- [ ] Django SECRET_KEY rotated
- [ ] GitHub secrets updated
- [ ] CI verify (detect-secrets, pre-commit, tests) passes
- [ ] Collaborators notified
- [ ] History rewrite decision recorded
