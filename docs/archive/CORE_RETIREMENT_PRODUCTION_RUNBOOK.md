# Core App Retirement Production Runbook

Use this runbook when deploying the rebaselined migrations that remove the
historical `core` Django app and rename legacy `core_*` tables to their domain
app table names.

## Required Safety Checks

1. Take and verify a production database backup.
2. Rehearse this runbook against a fresh production restore.
3. Run the pre-rename guard against the production-shaped database:

   ```bash
   python manage.py core_retirement_deploy_preflight --settings=config.settings.prod
   ```

   This must pass before running any rename SQL. It verifies that:

   - every legacy `core_*` source table exists;
   - no target domain table already exists and would collide;
   - every current managed Django table not covered by the rename plan already exists.

4. Generate the reviewed rename SQL:

   ```bash
   python manage.py core_retirement_deploy_preflight --print-sql --settings=config.settings.prod
   ```

5. Review the generated SQL. It must contain only `ALTER TABLE ... RENAME TO ...`
   statements wrapped in a transaction. It must not delete from
   `django_migrations`.

6. Run the generated rename SQL in a controlled database session.

7. Run the post-rename guard:

   ```bash
   python manage.py core_retirement_deploy_preflight --post-rename --settings=config.settings.prod
   ```

8. Generate the scoped migration-record reset SQL:

   ```bash
   python manage.py core_retirement_deploy_preflight --print-migration-record-reset-sql --settings=config.settings.prod
   ```

   This deletes migration records only for the rebaselined current apps whose
   dependency graph changed. It intentionally preserves historical `core`
   migration rows and framework/third-party rows such as `auth`,
   `contenttypes`, `sessions`, `sites`, and `silk`.

9. Review and run the scoped migration-record reset SQL in a controlled
   database session.

10. Only after the post-rename guard passes and the scoped migration-record
   reset has run, fake-apply the rebaselined migrations:

   ```bash
   python manage.py migrate --fake --settings=config.settings.prod
   ```

11. Run the retirement audit:

   ```bash
   python manage.py core_retirement_audit --strict-runtime --settings=config.settings.prod
   ```

12. Run focused domain smoke tests against the renamed schema.

## Migration Record Strategy

Do not run `DELETE FROM django_migrations;`.

The safer rehearsed strategy is:

1. Preserve historical `core` migration rows for auditability.
2. Preserve stable framework/third-party migration rows.
3. Delete only the current app migration records that were rebaselined or depend
   on the rebaselined `users.User` graph.
4. Run `migrate --fake` so Django records the current migration graph without
   changing an already-renamed schema.

## Important Caveat

Do not run `migrate --fake` unless the database schema already matches the
current Django model state. Fake migration records do not create missing tables.
In particular, current booking runtime also expects tables such as:

- `bookings_bookingeventtype`
- `bookings_availabilityrule`
- `bookings_availabilityoverride`
- `bookings_bookinghold`

The preflight command checks for these and any other current managed model
tables that are not part of the legacy `core_*` rename plan.
