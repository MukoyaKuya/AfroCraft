# Quality ROI Fixes — Design Spec

**Date:** 2026-07-16  
**Status:** Approved  
**Scope:** Docs index + `.env.example`, scoped mypy, factory-boy tests for accounts/admin_portal, coverage orphan cleanup.

## Goals

1. Restore accurate developer docs and a usable root `.env.example`.
2. Enforce mypy on `api/` and `common/` only (lenient config).
3. Add `factory-boy` factories and app-local tests for `accounts` and `admin_portal`.
4. Remove retired `core` from coverage sources; keep live `identity` / `integrations` packages.

## Non-goals

- Repo-wide mypy / strict mode  
- Cypress doc cleanup  
- Registering `identity` / `integrations` as Django apps  
- Deleting `identity` / `integrations`

## Design

### Docs + env

- Replace broken `ARCHITECTURE_OVERVIEW.md` links with `DOMAIN_MODEL.md` + `API_ARCHITECTURE.md`.
- Replace broken `SECURITY_ARCHITECTURE.md` links with `security/SECURITY_DOCUMENTATION_INDEX.md`.
- Add root `.env.example` for non-Docker local dev (localhost DB/Redis).
- Update onboarding `mypy` commands to `mypy api common`.

### mypy

- Add `mypy` to `requirements-dev.txt`.
- Lenient `[tool.mypy]` + optional Django plugin if needed.
- Quality gate step: `mypy api common`.
- Fix only errors that block that scoped run.

### Factories + tests

- Add `factory-boy` to `requirements-dev.txt`.
- Shared factories in `tests/factories.py` (User, LawyerProfile).
- `accounts/tests/` and `admin_portal/tests/` covering auth/register/verify and admin authz/actions.

### Coverage

- Drop `"core"` from `[tool.coverage.run] source`.
- Keep `"identity"` and `"integrations"`.

## Success criteria

- Docs index has no missing linked files for architecture/security entries above.
- `cp .env.example .env` works for local non-Docker setup instructions.
- `mypy api common` exits 0 in quality gate.
- `pytest accounts/tests admin_portal/tests` passes.
- Coverage config has no `core` entry.
