# Quality ROI Fixes Implementation Plan

> **For agentic workers:** Implement task-by-task. Do **not** commit unless the user asks (repo rule overrides frequent-commit plan steps).

**Goal:** Fix docs/env drift, enforce scoped mypy, add factory-boy tests for accounts/admin_portal, and drop retired `core` from coverage.

**Architecture:** Four independent workstreams; tests use shared `tests/factories.py`; mypy is lenient and scoped to `api` + `common`.

**Tech Stack:** Django 6, pytest-django, factory-boy, mypy, Ruff quality gate.

## Global Constraints

- No commits unless user requests.
- Do not enable mypy `--strict` or `disallow_untyped_defs`.
- Do not delete `identity/` or `integrations/`.
- Prefer existing URL names and view behavior; do not refactor production views unless required for mypy.

---

### Task 1: Docs index + `.env.example`

**Files:**
- Create: `.env.example`
- Modify: `docs/README.md`, `docs/DEVELOPER_ONBOARDING.md`, `docs/DEVELOPER_ONBOARDING_GUIDE.md`

- [ ] Fix architecture/security broken links
- [ ] Create localhost `.env.example`
- [ ] Point onboarding mypy to `mypy api common`

---

### Task 2: Drop `core` from coverage

**Files:**
- Modify: `pyproject.toml` (`[tool.coverage.run] source`)

- [ ] Remove `"core"` entry; keep `identity` and `integrations`

---

### Task 3: mypy tooling + gate

**Files:**
- Modify: `requirements-dev.txt`, `pyproject.toml`, `tools/run_quality_gate.py`
- Fix: only `api/` / `common/` files that fail `mypy api common`

- [ ] Add mypy + lenient config
- [ ] Add quality-gate step after Ruff
- [ ] Make scoped mypy pass

---

### Task 4: Factories + accounts/admin_portal tests

**Files:**
- Create: `tests/factories.py`, `tests/__init__.py` (if needed)
- Create: `accounts/tests/…`, `admin_portal/tests/…`
- Modify: `requirements-dev.txt` (factory-boy), `pytest.ini` if `testpaths` must include apps

- [ ] Add factory-boy
- [ ] Shared User/LawyerProfile factories
- [ ] accounts tests (register/login/verify/profile setup)
- [ ] admin_portal tests (authz + key POST actions)
- [ ] `pytest accounts/tests admin_portal/tests` passes

---

### Task 5: Verify

- [ ] `mypy api common`
- [ ] `pytest accounts/tests admin_portal/tests -q`
- [ ] Confirm docs links resolve on disk
