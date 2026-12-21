# Core App Retirement - Production Deployment Checklist

**Target Deployment Date**: [To be scheduled]
**Deployment Window**: [Maintenance window: 2 hours]
**Rollback Owner**: [Name/Team]
**Approval Authority**: [Name/Team]

---

## Pre-Deployment Verification

- [ ] **Production Database Backup**
  - [ ] Full production database dump created
  - [ ] Backup verified with `pg_restore --list`
  - [ ] Backup stored in secure, accessible location
  - [ ] Backup checksum documented: `sha256sum <backup_file>`
  - [ ] Backup size recorded: `<size> bytes`

- [ ] **Media/Object Storage Snapshot**
  - [ ] GCS bucket snapshot created
  - [ ] Media files integrity verified
  - [ ] Snapshot location documented

- [ ] **Environment Configuration**
  - [ ] All production secrets configured in secret manager
  - [ ] `DATABASE_URL` points to production
  - [ ] `GS_BUCKET_NAME` set for GCS
  - [ ] `SENTRY_DSN`, `SENTRY_RELEASE`, `SENTRY_ENVIRONMENT` configured
  - [ ] `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` configured
  - [ ] Live M-Pesa credentials configured (`MPESA_ENVIRONMENT=production`)
  - [ ] `ALLOWED_HOSTS` includes production domain
  - [ ] `CSRF_TRUSTED_ORIGINS` includes production domain

- [ ] **Pre-Deployment Preflight**
  ```bash
  python manage.py core_retirement_deploy_preflight --settings=config.settings.prod
  ```
  - [ ] All legacy `core_*` source tables exist
  - [ ] No target domain tables exist (no collision)
  - [ ] All current managed model tables exist
  - [ ] Migration record scope is valid

- [ ] **SQL Review**
  ```bash
  python manage.py core_retirement_deploy_preflight --print-sql --settings=config.settings.prod
  ```
  - [ ] SQL contains only `ALTER TABLE ... RENAME TO ...` statements
  - [ ] SQL wrapped in `BEGIN; ... COMMIT;`
  - [ ] No `DELETE FROM django_migrations` in rename SQL
  - [ ] SQL reviewed by at least 2 team members

---

## Deployment Steps

### Step 1: Database Rename
**Time Estimate**: 15-30 minutes (depending on table sizes)

```bash
# Execute the reviewed rename SQL in a controlled session
# Copy SQL from: python manage.py core_retirement_deploy_preflight --print-sql --settings=config.settings.prod
```

**Verification**:
```bash
python manage.py core_retirement_deploy_preflight --post-rename --settings=config.settings.prod
```
- [ ] No legacy `core_*` tables remain
- [ ] All target domain tables exist
- [ ] All model tables present

### Step 2: Migration Record Reset
**Time Estimate**: 5 minutes

```bash
# Generate scoped reset SQL
python manage.py core_retirement_deploy_preflight --print-migration-record-reset-sql --settings=config.settings.prod

# Execute the reviewed reset SQL
```

**Verification**:
- [ ] Migration records deleted only for rebaselined apps
- [ ] Historical `core` migration rows preserved
- [ ] Framework/third-party rows preserved

### Step 3: Fake Migrate
**Time Estimate**: 10 minutes

```bash
python manage.py migrate --fake --settings=config.settings.prod
```

**Verification**:
- [ ] No pending migrations
- [ ] No migration conflicts
- [ ] Django migration graph consistent

### Step 4: Runtime Audit
**Time Estimate**: 5 minutes

```bash
python manage.py core_retirement_audit --strict-runtime --settings=config.settings.prod
```

**Pass Criteria**:
- [ ] Runtime project-core references: none
- [ ] Historical migration core references: none
- [ ] Models still mapped to `core_*` tables: none
- [ ] Core app installed: no
- [ ] Stale core content types: none
- [ ] Missing domain content types: none
- [ ] Stale core permissions: none

### Step 5: Domain Smoke Tests
**Time Estimate**: 5-10 minutes

```bash
python manage.py test --settings=config.settings.prod \
  sitewide.tests.test_routes \
  sitewide.tests.test_production_security_config \
  profiles.tests --keepdb --verbosity 1
```

**Pass Criteria**:
- [ ] All critical routes accessible
- [ ] Security configuration valid
- [ ] Domain tests pass

---

## Post-Deployment Verification

### Application Health
- [ ] `/health/` returns HTTP 200
- [ ] `/ready/` returns HTTP 200
- [ ] Admin login accessible
- [ ] Client login functional
- [ ] Advocate login functional
- [ ] API endpoints responding (`/api/v1/openapi.json`)

### Data Integrity
- [ ] User counts match pre-deployment snapshot
- [ ] Key table row counts verified (users, appointments, messages, etc.)
- [ ] No orphaned records
- [ ] Foreign key constraints valid

### Critical Workflows
- [ ] Appointment booking flow
- [ ] Payment callback processing
- [ ] Document upload and review
- [ ] Job posting and proposals
- [ ] Community Q&A functionality

---

## Rollback Plan

### If Deployment Fails Before Migrations
1. Stop rollout
2. Redeploy previous application image
3. No database restore needed

### If Deployment Fails After Migrations
1. Put site in maintenance mode
2. Redeploy previous application image (if schema-compatible)
3. If not compatible, restore pre-deployment database dump
4. Restore media snapshot
5. Deploy previous application image

### Rollback Verification
- [ ] `/health/` returns HTTP 200
- [ ] Admin login functional
- [ ] Critical user journeys working
- [ ] Database schema matches previous version

---

## Post-Retirement Cleanup (Schedule: 1-2 weeks after deployment)

### Code Cleanup
- [ ] Remove `core` from `INSTALLED_APPS` in all settings files
- [ ] Remove `core` URL includes from main `urls.py`
- [ ] Remove `core` from `requirements.txt` if present
- [ ] Update documentation references to retired core app

### Documentation Updates
- [ ] Update developer onboarding guide
- [ ] Update deployment runbooks
- [ ] Update database schema documentation
- [ ] Update API documentation

### Monitoring
- [ ] Monitor error logs for 24 hours
- [ ] Monitor performance metrics for 48 hours
- [ ] Check for any migration-related errors
- [ ] Verify all domain apps functioning correctly

---

## Sign-Off

| Role | Name | Date | Status |
|------|------|------|--------|
| Developer | | | |
| DevOps | | | |
| QA Lead | | | |
| Product Owner | | | |
| Security | | | |

---

## Emergency Contacts

| Role | Name | Contact |
|------|------|---------|
| On-Call Engineer | | |
| Database Admin | | |
| DevOps Lead | | |
| Product Manager | | |
