# Refactoring Guide

Ujuzi.Space uses a domain-entry-point pattern: each domain app owns its routes, views, selectors and services. The legacy `core` app has been removed; domain apps include `accounts`, `profiles`, `bookings`, `jobs`, `documents`, `community`, `content`, `payments`, `messaging`, `marketplace`, `retainers`, `services`, `workrooms`, `ai_assistant`, `security` and `sitewide` (see `INSTALLED_APPS` in `config/settings/base.py`).

## Current Rule

New URL patterns go in the relevant domain app's `urls.py` (included from `config/urls.py`). Query logic belongs in the app's `selectors.py`, side effects in `services.py` (or a `services/` package), and views stay thin.

`sitewide.tests.test_domain_boundaries` fails if any domain app imports the removed `core.views.*` modules.

## Migration Order

1. Move route ownership into the domain app.
2. Add or update route regression tests in `sitewide.tests.test_routes`.
3. Move service/selector code when there is no migration impact.
4. Move or rename models only with an explicit migration plan covering table names, content types, permissions, and rollback. Prefer rename-in-place (`RenameModel` / `RenameField`, or adopting legacy tables as `workrooms/migrations/0001_initial.py` does) so data is preserved.

## Cleanup Rule

Once a domain app owns a feature, remove the obsolete module rather than keeping both layers; duplicate entry points make URL ownership ambiguous and weaken repo hygiene (`tools/check_repo_hygiene.py`).
