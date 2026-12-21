# Core Retirement Phase 2 Migration Record Strategy - 2026-07-02

## Scope

Phase 2 tested whether the core-retirement deployment can avoid the previous
full-table migration history reset:

```sql
DELETE FROM django_migrations;
```

The goal was to preserve as much migration history as possible while still
allowing Django to fake-apply the current rebaselined migration graph after
legacy `core_*` tables have been renamed.

## Disposable Clone

- Database: `wakiliplus_core_retirement_drill_20260702_c`
- Source dump: `backups/wakili_db_pre_cleanup_20260701_002926.dump`
- Restore result: passed
- Pre-rename guard: passed
- Rename-only SQL: passed
- Post-rename guard: passed

## Strategy Attempts

### Attempt 1: Preserve All Migration Rows

Result: failed safely.

After rename-only SQL, `django_migrations` still contained 193 rows:

- total rows: 193
- historical `core` rows: 87
- current domain rows: 49

Running `migrate --fake` failed with:

```text
django.db.migrations.exceptions.InconsistentMigrationHistory:
Migration retainers.0001_initial is applied before its dependency profiles.0001_initial
```

Interpretation: preserving every row is not viable because old transitional
current-app records no longer match the current rebaselined dependency graph.

### Attempt 2: Delete Only Local Rebaselined App Rows

Result: failed safely.

Deleting only local domain rows still preserved `account`, `admin`, and
`socialaccount`. Running `migrate --fake` then failed with:

```text
django.db.migrations.exceptions.InconsistentMigrationHistory:
Migration account.0001_initial is applied before its dependency users.0001_initial
```

Interpretation: third-party/admin rows that depend on the custom user model must
also be reset because `users.0001_initial` is part of the rebaselined graph.

### Attempt 3: Scoped Migration-Record Reset

Result: passed.

The passing reset deletes migration records for:

- rebaselined/current project apps;
- `account`, `admin`, and `socialaccount`, which depend on the rebaselined
  custom user graph.

It preserves:

- historical `core` migration rows;
- framework/base rows such as `auth`, `contenttypes`, `sessions`, `sites`;
- unrelated third-party rows such as `silk`.

Command support was added:

```bash
python manage.py core_retirement_deploy_preflight --print-migration-record-reset-sql --settings=config.settings.prod
```

Generated SQL:

```sql
BEGIN;
DELETE FROM django_migrations
WHERE app IN ('account', 'admin', 'ai_assistant', 'bookings', 'case_rooms', 'community', 'content', 'documents', 'itinerary', 'jobs', 'marketplace', 'messaging', 'payments', 'profiles', 'research', 'retainers', 'security', 'services', 'shop', 'socialaccount', 'users');
COMMIT;
```

After the scoped reset, `migrate --fake` passed.

## Final Evidence

Strict runtime audit after scoped reset and fake migrate:

- Runtime project-core references: none
- Historical migration core references: none
- Models still mapped to `core_*` tables: none
- Core app installed: no

Final integrity snapshot:

| Metric | Value |
|---|---:|
| Public base tables | 90 |
| `core_*` tables | 0 |
| `django_migrations` rows | 168 |
| Historical `core` migration rows retained | 87 |
| Public indexes | 349 |
| Foreign-key constraints | 119 |
| Invalid constraints | 0 |

Focused domain smoke:

- 29 tests passed in 54.854s

## Decision

Use the scoped migration-record reset strategy. Do not delete the full
`django_migrations` table.

This is safer and more auditable than the Phase 1 path because it preserves
historical `core` records and stable framework migration history while removing
only records that conflict with the current rebaselined dependency graph.

## Updated Files

- `sitewide/management/commands/core_retirement_deploy_preflight.py`
- `sitewide/tests/test_core_retirement_deploy_preflight.py`
- `docs/release/CORE_RETIREMENT_PRODUCTION_RUNBOOK.md`

