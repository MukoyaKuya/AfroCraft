# Core App Retirement - Production Deployment Guide

## Overview

This guide provides step-by-step instructions for deploying the Core App Retirement changes to production. The deployment involves renaming legacy `core_*` database tables to their domain app equivalents and updating Django's migration records.

**Timeline**: 2-3 hours maintenance window
**Risk Level**: Medium-High (database schema changes)
**Rollback Strategy**: Full database restore from pre-deployment backup

---

## Prerequisites

### 1. Pre-Deployment Verification (Complete Before Scheduling)

- [x] Phase 1 rehearsal completed (2026-07-02)
- [x] Phase 2 rehearsal completed (2026-07-02)
- [x] Production-like database rehearsal passed
- [x] Runtime smoke tests passed
- [x] Backup/restore drill passed
- [x] Core retirement audit command implemented
- [x] Preflight validation commands implemented

### 2. Production Requirements

#### Environment Variables (Required)
```bash
# Database
DATABASE_URL=postgres://user:password@host:5432/wakiliplus

# Cloud Storage
GS_BUCKET_NAME=wakiliplus-production

# Monitoring
SENTRY_DSN=https://key@sentry.io/project
SENTRY_RELEASE=wakiliplus@<git-sha>
SENTRY_ENVIRONMENT=production

# Email
EMAIL_HOST_USER=smtp-user
EMAIL_HOST_PASSWORD=smtp-password

# M-Pesa (Production)
MPESA_ENVIRONMENT=production
MPESA_CONSUMER_KEY=<production-key>
MPESA_CONSUMER_SECRET=<production-secret>
MPESA_PASSKEY=<production-passkey>
MPESA_SHORTCODE=<production-shortcode>
MPESA_CALLBACK_SECRET=<production-callback-secret>

# Security
ALLOWED_HOSTS=wakiliplus.co.ke,www.wakiliplus.co.ke
CSRF_TRUSTED_ORIGINS=https://wakiliplus.co.ke,https://www.wakiliplus.co.ke
```

#### Database Requirements
- PostgreSQL 14+ (production version)
- Minimum 10GB free space
- Read replicas available (for verification)

---

## Deployment Schedule

### Recommended Window
- **Day**: Tuesday-Thursday
- **Time**: 02:00-04:00 EAT (low traffic period)
- **Duration**: 2 hours maximum
- **Notification**: 48-hour advance notice to stakeholders

### Rollback Window
- **Time**: 30 minutes (if database restore needed)
- **Authority**: DevOps Lead + Engineering Manager

---

## Pre-Deployment Checklist

### 24 Hours Before

- [ ] Schedule maintenance window with stakeholders
- [ ] Notify users via email/website banner
- [ ] Confirm production database backup exists
- [ ] Verify media/object storage snapshot available
- [ ] Confirm rollback team availability
- [ ] Prepare deployment runbook (this document)

### 1 Hour Before

- [ ] Take production database backup
  ```bash
  pg_dump -h <host> -U <user> -d wakiliplus > backups/wakili_db_pre_retirement_$(date +%Y%m%d_%H%M%S).dump
  ```
  
- [ ] Verify backup integrity
  ```bash
  pg_restore --list backups/wakili_db_pre_retirement_*.dump | head -100
  ```

- [ ] Snapshot GCS bucket (if applicable)
- [ ] Set website to maintenance mode
- [ ] Disable non-critical background jobs

### 15 Minutes Before

- [ ] Verify all preflight checks pass
- [ ] Confirm SQL review completed
- [ ] Prepare rollback commands
- [ ] Notify team deployment starting

---

## Deployment Steps

### Step 1: Pre-Deployment Preflight

```bash
# SSH to production server
ssh <production-server>

# Navigate to project directory
cd /var/www/wakiliplus

# Activate virtual environment
source venv/bin/activate

# Run pre-deployment preflight
python manage.py core_retirement_deploy_preflight --settings=config.settings.prod
```

**Expected Output**: `Core retirement deployment preflight passed.`

**If Failed**: Stop deployment and investigate errors before proceeding.

---

### Step 2: Generate Table Rename SQL

```bash
# Generate the rename SQL
python manage.py core_retirement_deploy_preflight --print-sql --settings=config.settings.prod
```

**Review the SQL**:
- Should contain only `ALTER TABLE ... RENAME TO ...` statements
- Should be wrapped in `BEGIN; ... COMMIT;`
- Should NOT contain any `DELETE` statements
- Should have 65 rename pairs

**Save for Audit**:
```bash
python manage.py core_retirement_deploy_preflight --print-sql --settings=config.settings.prod > scratch/core_retirement_rename_$(date +%Y%m%d_%H%M%S).sql
```

---

### Step 3: Execute Table Rename

**WARNING**: This step modifies production database tables. Execute with extreme caution.

#### Option A: Manual SQL Execution (Recommended)

```bash
# Connect to production database
psql -h <host> -U <user> -d wakiliplus

# Execute the rename SQL (copy from the generated file)
BEGIN;
ALTER TABLE "core_user" RENAME TO "users_user";
ALTER TABLE "core_user_groups" RENAME TO "users_user_groups";
-- ... (all 65 rename statements)
COMMIT;

# Verify
\dt core_*  # Should show no tables
\dt users_* \dt bookings_* \dt profiles_*  # Should show renamed tables
```

#### Option B: Automated Execution

```bash
# Execute SQL directly (less safe, use only if manual execution not possible)
python manage.py core_retirement_deploy_preflight --print-sql --settings=config.settings.prod | psql -h <host> -U <user> -d wakiliplus
```

---

### Step 4: Post-Rename Preflight

```bash
# Verify tables were renamed correctly
python manage.py core_retirement_deploy_preflight --post-rename --settings=config.settings.prod
```

**Expected Output**: `Core retirement deployment post-rename preflight passed.`

**Verify Key Tables**:
```bash
# Check table counts
python manage.py shell --settings=config.settings.prod

>>> from django.db import connection
>>> cursor = connection.cursor()
>>> cursor.execute("SELECT COUNT(*) FROM users_user")
>>> print(cursor.fetchone()[0])
>>> cursor.execute("SELECT COUNT(*) FROM bookings_appointment")
>>> print(cursor.fetchone()[0])
>>> cursor.execute("SELECT COUNT(*) FROM profiles_lawyerprofile")
>>> print(cursor.fetchone()[0])
```

---

### Step 5: Generate Migration Record Reset SQL

```bash
# Generate the scoped migration reset SQL
python manage.py core_retirement_deploy_preflight --print-migration-record-reset-sql --settings=config.settings.prod
```

**Review the SQL**:
- Should delete only from `django_migrations` table
- Should only delete for rebaselined apps (21 apps listed)
- Should NOT delete for `core`, `auth`, `contenttypes`, `sessions`, `sites`

**Save for Audit**:
```bash
python manage.py core_retirement_deploy_preflight --print-migration-record-reset-sql --settings=config.settings.prod > scratch/core_retirement_reset_$(date +%Y%m%d_%H%M%S).sql
```

---

### Step 6: Execute Migration Record Reset

```bash
# Connect to database
psql -h <host> -U <user> -d wakiliplus

# Execute the reset SQL
BEGIN;
DELETE FROM django_migrations
WHERE app IN ('account', 'admin', 'ai_assistant', 'bookings', 'case_rooms', 'community', 'content', 'documents', 'itinerary', 'jobs', 'marketplace', 'messaging', 'payments', 'profiles', 'research', 'retainers', 'security', 'services', 'shop', 'socialaccount', 'users');
COMMIT;

# Verify
SELECT COUNT(*) FROM django_migrations;  # Should be ~168 rows
SELECT app, COUNT(*) FROM django_migrations GROUP BY app ORDER BY app;  # Verify distribution
```

---

### Step 7: Fake Migrate

```bash
# Apply migration records without changing schema
python manage.py migrate --fake --settings=config.settings.prod
```

**Expected Output**: All migrations marked as applied, no errors.

**Verify**:
```bash
python manage.py showmigrations --settings=config.settings.prod
```

All migrations should show as `[X]` (applied).

---

### Step 8: Runtime Audit

```bash
# Run strict runtime audit
python manage.py core_retirement_audit --strict-runtime --settings=config.settings.prod
```

**Expected Output**:
```
Runtime project-core references: none
Active operator references to retired core commands: none
Historical migration core references: none
Models still mapped to core_* tables: none
Core app installed: no
Stale core content types for moved models: none
Missing domain content types for moved models: none
Permissions still attached to core content types: none
```

**If Any Errors Found**: Investigate and fix before proceeding.

---

### Step 9: Domain Smoke Tests

```bash
# Run focused domain tests
python manage.py test \
  sitewide.tests.test_routes \
  sitewide.tests.test_production_security_config \
  profiles.tests \
  payments.tests \
  bookings.tests \
  community.tests \
  documents.tests \
  jobs.tests \
  --settings=config.settings.prod \
  --keepdb \
  --verbosity=1
```

**Expected**: All tests pass.

**If Tests Fail**: Investigate failures. May need to rollback.

---

## Post-Deployment Verification

### Immediate (Within 1 Hour)

#### 1. Application Health
```bash
# Check health endpoints
curl -s -o /dev/null -w "%{http_code}" https://wakiliplus.co.ke/health/
curl -s -o /dev/null -w "%{http_code}" https://wakiliplus.co.ke/ready/
curl -s -o /dev/null -w "%{http_code}" https://wakiliplus.co.ke/api/v1/openapi.json
```

**Expected**: All return HTTP 200.

#### 2. Admin Access
- [ ] Admin login page accessible
- [ ] Superuser login successful
- [ ] Admin dashboard loads
- [ ] Model lists accessible

#### 3. User Journeys
- [ ] Client registration/login
- [ ] Advocate profile view
- [ ] Appointment booking flow
- [ ] Payment callback processing

#### 4. Data Integrity
```bash
# Verify key counts
python manage.py shell --settings=config.settings.prod

>>> from users.models import User
>>> print(f"Users: {User.objects.count()}")
>>> from bookings.models import Appointment
>>> print(f"Appointments: {Appointment.objects.count()}")
>>> from profiles.models import LawyerProfile
>>> print(f"Lawyer Profiles: {LawyerProfile.objects.count()}")
>>> from messaging.models import Message
>>> print(f"Messages: {Message.objects.count()}")
```

Compare with pre-deployment snapshot.

---

### Short-Term (24 Hours)

#### 1. Error Monitoring
- [ ] Sentry error rate normal
- [ ] No migration-related errors
- [ ] No database connection errors
- [ ] No 500 errors on critical paths

#### 2. Performance Monitoring
- [ ] Page load times normal
- [ ] Database query performance acceptable
- [ ] No timeout errors
- [ ] Cache hit rates normal

#### 3. Background Jobs
- [ ] Celery workers running
- [ ] Scheduled tasks executing
- [ ] Email delivery working
- [ ] Payment reconciliation running

---

### Long-Term (1 Week)

#### 1. Monitoring
- [ ] No regression in performance
- [ ] No data integrity issues detected
- [ ] User feedback positive

#### 2. Cleanup Tasks
- [ ] Remove `core` from `INSTALLED_APPS`
- [ ] Update documentation
- [ ] Archive pre-deployment backup (after 30 days)

---

## Rollback Procedure

### If Deployment Fails Before Migrations

1. **Stop rollout** (if using rolling deployment)
2. **Redeploy previous application image**
3. **No database restore needed**

### If Deployment Fails After Migrations

1. **Put site in maintenance mode**
   ```bash
   # Create maintenance file
   echo "Maintenance in progress" > /var/www/wakiliplus/maintenance.html
   ```

2. **Redeploy previous application image** (if schema-compatible)
   ```bash
   # Deploy previous image
   docker-compose pull web
   docker-compose up -d web
   ```

3. **If not compatible, restore database**
   ```bash
   # Drop and restore database
   dropdb -h <host> -U <user> wakiliplus
   createdb -h <host> -U <user> wakiliplus
   pg_restore -h <host> -U <user> -d wakiliplus backups/wakili_db_pre_retirement_<timestamp>.dump
   ```

4. **Restore media** (if needed)
   ```bash
   # Restore from GCS snapshot
   gsutil -m rsync -r gs://wakiliplus-production/media/ /var/www/wakiliplus/media/
   ```

5. **Deploy previous application image**
   ```bash
   docker-compose pull web
   docker-compose up -d web
   ```

6. **Remove maintenance mode**
   ```bash
   rm /var/www/wakiliplus/maintenance.html
   ```

### Rollback Verification

- [ ] `/health/` returns HTTP 200
- [ ] Admin login functional
- [ ] Critical user journeys working
- [ ] Database schema matches previous version
- [ ] All data intact

---

## Post-Retirement Tasks

### Week 1

- [ ] Monitor error logs daily
- [ ] Verify all domain apps functioning
- [ ] Check for any migration-related issues

### Week 2

- [ ] Update developer onboarding guide
- [ ] Update deployment runbooks
- [ ] Update API documentation

### Month 1

- [ ] Remove `core` from `INSTALLED_APPS` in settings
- [ ] Remove `core` URL includes
- [ ] Archive pre-deployment backup (keep for 30 days)

---

## Contact Information

### Deployment Team

| Role | Name | Contact |
|------|------|---------|
| Deployment Lead | | |
| DevOps Engineer | | |
| Database Admin | | |
| QA Engineer | | |

### Emergency Contacts

| Scenario | Contact |
|----------|---------|
| Deployment Issues | |
| Database Problems | |
| Infrastructure Issues | |
| Production Incident | |

---

## Documentation References

- [Core Retirement Production Runbook](CORE_RETIREMENT_PRODUCTION_RUNBOOK.md)
- [Migration Record Strategy](CORE_RETIREMENT_PHASE2_MIGRATION_RECORD_STRATEGY_20260702.md)
- [Phase 1 Rehearsal](CORE_RETIREMENT_PHASE1_REHEARSAL_20260702.md)
- [Production-Like DB Rehearsal](PRODUCTION_LIKE_DB_REHEARSAL.md)
- [Runtime Smoke Report](RUNTIME_SMOKE_REPORT.md)

---

## Change Log

| Date | Version | Author | Changes |
|------|---------|--------|---------|
| 2026-07-05 | 1.0 | Dev Team | Initial deployment guide |
