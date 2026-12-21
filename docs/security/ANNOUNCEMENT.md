# URGENT: Repository history rewritten — action required

We removed sensitive PII and secrets from the repository history (specifically `data_export.json`) and pushed a cleaned history to `origin/master`.

Please take one of the following actions immediately:

1) **Re-clone (recommended)**
   - `git clone https://github.com/MukoyaKuya/Wakili.git`

2) **Update your existing clone (destructive)**
   - `git fetch origin`
   - `git switch master`
   - `git reset --hard origin/master`

Rotation & verification tasks already planned:
- M-Pesa, Google/GEMINI, email app password, Django SECRET_KEY to be rotated now (owners: ops/security).
- After rotation, update GitHub Actions secrets and verify CI.

If you have unmerged local work, stash it or create a local branch and save patches before running the reset commands.

Contact: @[owner] for help re-syncing or if you need assistance.
