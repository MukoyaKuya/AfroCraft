# Core Retirement Phase 1 Rehearsal - 2026-07-02

## Scope

Phase 1 only: prove the current core-retirement path against disposable restored databases.

This rehearsal did not touch production. All destructive actions were limited to disposable local
PostgreSQL databases prefixed with `wakiliplus_core_retirement_drill_20260702_`.

## Source Backup

- Database dump restored: `backups/wakili_db_pre_cleanup_20260701_002926.dump`
- Dump size: 38,840,922 bytes
- Postgres service: local Docker Compose `db` service
- Dump copied into container as: `/tmp/core_retirement_latest.dump`

The timestamped `backups/20260701_140044` and `backups/20260701_140150` folders contained media
archives only, not database dumps.

## Rehearsal A

- Disposable database: `wakiliplus_core_retirement_drill_20260702_a`
- Restore result: passed
- Restore duration observed by command wall time: 113.2s
- Pre-rename guard: passed
- Rename SQL generated: passed
- Rename SQL applied to clone only: passed
- `django_migrations` rows deleted by SQL: 193
- Post-rename guard: passed
- `migrate --fake`: passed
- Strict runtime audit: passed
- Focused domain smoke: 29 tests passed

Strict runtime audit output:

- Runtime project-core references: none
- Historical migration core references: none
- Models still mapped to `core_*` tables: none
- Core app installed: no

Final integrity snapshot:

| Metric | Value |
|---|---:|
| Public base tables | 90 |
| `core_*` tables | 0 |
| `django_migrations` rows after fake migrate | 73 |
| Public indexes | 349 |
| Foreign-key constraints | 119 |
| Invalid constraints | 0 |

Key row counts after rename:

| Table | Rows |
|---|---:|
| `users_user` | 87 |
| `profiles_lawyerprofile` | 9 |
| `bookings_appointment` | 8 |
| `payments_payment` | 3 |
| `payments_wallet` | 0 |
| `jobs_legaljob` | 4 |
| `jobs_jobproposal` | 3 |
| `documents_document` | 0 |
| `messaging_message` | 246 |
| `community_question` | 2 |
| `community_notification` | 2115 |
| `security_userreport` | 1 |

## Rehearsal B

- Disposable database: `wakiliplus_core_retirement_drill_20260702_b`
- Restore result: passed
- Restore duration observed by command wall time: 59.0s
- Pre-rename guard: passed
- Rename SQL applied to clone only: passed
- `django_migrations` rows deleted by SQL: 193
- Post-rename guard: passed
- `migrate --fake`: passed
- Strict runtime audit: passed
- Focused domain smoke: 29 tests passed

Strict runtime audit output:

- Runtime project-core references: none
- Historical migration core references: none
- Models still mapped to `core_*` tables: none
- Core app installed: no

Final integrity snapshot:

| Metric | Value |
|---|---:|
| Public base tables | 90 |
| `core_*` tables | 0 |
| `django_migrations` rows after fake migrate | 73 |
| Public indexes | 349 |
| Foreign-key constraints | 119 |
| Invalid constraints | 0 |

Key row counts after rename:

| Table | Rows |
|---|---:|
| `users_user` | 87 |
| `profiles_lawyerprofile` | 9 |
| `bookings_appointment` | 8 |
| `payments_payment` | 3 |
| `payments_wallet` | 0 |
| `jobs_legaljob` | 4 |
| `jobs_jobproposal` | 3 |
| `documents_document` | 0 |
| `messaging_message` | 246 |
| `community_question` | 2 |
| `community_notification` | 2115 |
| `security_userreport` | 1 |

## Smoke Test Set

Both rehearsals ran this focused smoke set successfully:

- `payments.tests.test_mpesa_callback_reconciliation`
- `bookings.tests.test_routing_and_availability`
- `documents.tests.test_document_access`
- `jobs.tests.test_jobs_lifecycle`
- `services.tests.ServicesTestCase.test_services_index_view`
- `community.tests.test_community_notifications`
- `profiles.tests.test_media_filters`

Results:

- Rehearsal A: 29 tests passed in 56.620s
- Rehearsal B: 29 tests passed in 64.876s

Expected security warnings appeared during tests for deliberately malformed or mismatched M-Pesa
callback payloads.

## SQL Review Finding

The generated SQL still includes:

```sql
DELETE FROM django_migrations;
```

This was exercised only on disposable restored clones. The two rehearsals prove the current path can
work on the tested backup shape, but this remains a high-risk deployment mechanic. The production
runbook must continue to treat this as an exceptional, manually approved operation with full restore
rollback, not as a normal Django migration pattern.

Phase 2 update: `docs/release/CORE_RETIREMENT_PHASE2_MIGRATION_RECORD_STRATEGY_20260702.md`
replaced this full-table deletion with a scoped migration-record reset that preserves historical
`core` rows and stable framework migration history. Use the Phase 2 strategy for subsequent
rehearsals and release planning.

## Initial Failure

The first preflight attempt did not reach the database because `config.settings.prod` correctly
blocked startup without production-required environment variables:

- `EMAIL_HOST_USER`
- `SENTRY_DSN`
- `GS_BUCKET_NAME`

Dummy rehearsal values were supplied for the disposable clone runs. This is a useful guardrail, not
a migration failure.

## Exit Criteria

| Criterion | Status | Evidence |
|---|---|---|
| Full rehearsal passes twice from a clean restore | Passed | Rehearsal A and B both restored from the dump and completed the sequence |
| No missing tables | Passed | Post-rename preflight passed twice |
| No duplicate/colliding target tables | Passed | Pre-rename preflight passed twice |
| No orphaned `core_*` tables | Passed | Final integrity snapshots show `core_*` table count = 0 |
| No broken/invalid constraints | Passed | Final integrity snapshots show invalid constraints = 0 |
| Rollback via restore timed and documented | Passed | Restore timings: 113.2s and 59.0s |

## Release Interpretation

Phase 1 is satisfied for the tested local production-like backup dump. This improves the release
posture materially, but it does not remove the need for:

- the same rehearsal against the actual latest production backup before production release;
- verified media restore/snapshot evidence;
- explicit approval of the `DELETE FROM django_migrations` mechanic;
- a documented maintenance-window rollback owner.
