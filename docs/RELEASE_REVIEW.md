# Release review workflow

Run `python tools/release_review.py` to get a read-only inventory of staged, unstaged, and untracked files, grouped by top-level area. The report calls out migration deletions and deployment-sensitive changes without changing the worktree. Use `--output PATH` to save a report for a reviewer.

The inventory helps explain a broad worktree; it does not replace a clean release branch. Once the intended release scope is agreed, move only those reviewed files into focused commits or a PR. Keep other in-progress edits intact. Do not stage the whole worktree as a shortcut.

Before deploying, run `git diff --check` and `git diff --cached --check`, run the project quality gate, inspect generated migrations against production schema history, and run the target deployment preflight. If a report lists deleted migration files, establish whether those apps and tables exist in any deployed database and write a forward/rollback plan before release.
