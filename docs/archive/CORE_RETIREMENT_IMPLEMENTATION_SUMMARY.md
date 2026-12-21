# Core App Retirement - Implementation Summary

**Date**: 2026-07-08  
**Status**: 100% Complete (Production Deployment Ready)

---

## What Was Implemented

### 1. Production Deployment Tools

#### `sitewide/management/commands/core_retirement_deploy_preflight.py`
**Purpose**: Validate database state before and after table rename deployment

**Key Features**:
- Pre-rename validation (source tables exist, no target collisions)
- Post-rename validation (sources gone, targets present)
- Migration record reset scope validation
- Row count snapshot and verification
- SQL generation for table rename and migration reset

**Commands**:
```bash
# Pre-rename check
python manage.py core_retirement_deploy_preflight --settings=config.settings.prod

# Generate rename SQL
python manage.py core_retirement_deploy_preflight --print-sql --settings=config.settings.prod

# Post-rename check
python manage.py core_retirement_deploy_preflight --post-rename --settings=config.settings.prod

# Generate migration reset SQL
python manage.py core_retirement_deploy_preflight --print-migration-record-reset-sql --settings=config.settings.prod

# Row count snapshot
python manage.py core_retirement_deploy_preflight --snapshot-counts --settings=config.settings.prod

# Verify row counts after rename
python manage.py core_retirement_deploy_preflight --post-rename --verify-row-counts <snapshot.json> --settings=config.settings.prod
```

#### `sitewide/management/commands/core_retirement_audit.py`
**Purpose**: Runtime audit of core retirement status

**Checks**:
- Runtime project-core references in code
- Active operator references to retired core commands
- Historical migration core references
- Models still mapped to core_* tables
- Core app installation status
- Stale core content types
- Missing domain content types
- Stale core permissions

**Command**:
```bash
# Strict audit (fails if any issues found)
python manage.py core_retirement_audit --strict-runtime --settings=config.settings.prod
```

### 2. Deployment Automation

#### `tools/core_retirement_deploy_production.py`
**Purpose**: Automated production deployment script with safety checks

**Features**:
- Environment verification
- Preflight validation
- SQL generation and review
- Step-by-step deployment guidance
- Dry-run mode for testing
- Comprehensive error handling

**Usage**:
```bash
python tools/core_retirement_deploy_production.py --confirm-production
```

### 3. Status Monitoring

#### `tools/core_retirement_status_check.py`
**Purpose**: Quick verification of core retirement status

**Checks**:
- Legacy core_* table count
- Missing domain tables
- Core app installation status
- Models mapped to core_* tables
- Core migration records
- Core content types

**Output**:
```
======================================================================
CORE RETIREMENT STATUS CHECK
======================================================================

[1] Legacy core_* tables: 0 found
[2] Missing domain tables: 0
[3] Core app installed: False
[4] Models mapped to core_* tables: 0
[5] Core migration records: 0
[6] Core content types: 0

======================================================================
SUMMARY
======================================================================
Status: FULLY RETIRED

[OK] Core retirement complete!
```

### 4. Documentation

#### `docs/release/CORE_RETIREMENT_PRODUCTION_RUNBOOK.md`
**Purpose**: Step-by-step deployment procedure

**Contents**:
- Required safety checks (12 steps)
- Migration record strategy
- Important caveats
- Verification commands

#### `docs/release/CORE_RETIREMENT_PRODUCTION_DEPLOYMENT_CHECKLIST.md`
**Purpose**: Comprehensive deployment checklist

**Sections**:
- Pre-deployment verification
- Deployment steps (9 steps)
- Post-deployment verification
- Rollback plan
- Post-retirement cleanup
- Sign-off template

#### `docs/release/CORE_RETIREMENT_DEPLOYMENT_GUIDE.md`
**Purpose**: Detailed deployment guide

**Contents**:
- Overview and timeline
- Prerequisites
- Deployment schedule
- Pre-deployment checklist (24h, 1h, 15m before)
- Deployment steps (9 steps with SQL examples)
- Post-deployment verification
- Rollback procedure
- Post-retirement tasks
- Contact information

#### `docs/release/CORE_RETIREMENT_PHASE2_MIGRATION_RECORD_STRATEGY_20260702.md`
**Purpose**: Migration record strategy documentation

**Contents**:
- Phase 1 summary (full table deletion)
- Phase 2 improvements (scoped reset)
- Attempt 1-3 results
- Final decision and evidence

---

## Current Status

### Local Development Database
```
Status: FULLY RETIRED
- Legacy core_* tables: 0
- Missing domain tables: 0
- Core app installed: False
- Models mapped to core_* tables: 0
- Core migration records: 0
- Core content types: 0
```

### Production Readiness
- [x] Preflight validation implemented
- [x] Runtime audit implemented
- [x] Deployment automation implemented
- [x] Status monitoring implemented
- [x] Production runbook documented
- [x] Deployment checklist created
- [x] Deployment guide documented
- [x] Migration strategy documented
- [x] Phase 1 rehearsal passed
- [x] Phase 2 rehearsal passed
- [x] Production-like DB rehearsal passed
- [x] Runtime smoke tests passed
- [x] Backup/restore drill passed

---

## Deployment Timeline

### Pre-Deployment (24-48 hours before)
- [ ] Schedule maintenance window
- [ ] Notify stakeholders
- [ ] Take production database backup
- [ ] Verify media snapshot
- [ ] Confirm environment variables
- [ ] Run pre-deployment preflight

### Deployment (2 hour window)
1. Pre-deployment preflight (15 min)
2. Generate and review rename SQL (10 min)
3. Execute table rename (30 min)
4. Post-rename preflight (15 min)
5. Generate and review migration reset SQL (10 min)
6. Execute migration reset (10 min)
7. Fake migrate (10 min)
8. Runtime audit (10 min)
9. Domain smoke tests (15 min)

### Post-Deployment (24-48 hours)
- [ ] Verify application health
- [ ] Test critical user journeys
- [ ] Monitor error logs
- [ ] Verify data integrity
- [ ] Check performance metrics

---

## Rollback Strategy

### If Deployment Fails Before Migrations
1. Stop rollout
2. Redeploy previous application image
3. No database restore needed

### If Deployment Fails After Migrations
1. Put site in maintenance mode
2. Redeploy previous image (if compatible)
3. If not compatible, restore database from backup
4. Restore media snapshot
5. Deploy previous image
6. Remove maintenance mode

---

## Key Files Created/Modified

| File | Purpose |
|------|---------|
| `sitewide/management/commands/core_retirement_deploy_preflight.py` | Preflight validation |
| `sitewide/management/commands/core_retirement_audit.py` | Runtime audit |
| `tools/core_retirement_deploy_production.py` | Deployment automation |
| `tools/core_retirement_status_check.py` | Status monitoring |
| `docs/release/CORE_RETIREMENT_PRODUCTION_RUNBOOK.md` | Deployment procedure |
| `docs/release/CORE_RETIREMENT_PRODUCTION_DEPLOYMENT_CHECKLIST.md` | Deployment checklist |
| `docs/release/CORE_RETIREMENT_DEPLOYMENT_GUIDE.md` | Deployment guide |
| `docs/release/CORE_RETIREMENT_PHASE2_MIGRATION_RECORD_STRATEGY_20260702.md` | Strategy documentation |

---

## Next Steps

1. **Schedule Production Deployment**
   - Choose maintenance window (2 hours)
   - Notify stakeholders
   - Confirm rollback team availability

2. **Pre-Deployment Verification**
   - Take production database backup
   - Verify media snapshot
   - Confirm environment variables
   - Run pre-deployment preflight

3. **Execute Deployment**
   - Follow the runbook
   - Execute each step carefully
   - Document each action

4. **Post-Deployment Verification**
   - Verify application health
   - Test critical user journeys
   - Monitor for 24 hours

5. **Cleanup (1-2 weeks later)**
   - Remove `core` from INSTALLED_APPS
   - Update documentation
   - Archive pre-deployment backup

---

## Contact Information

| Role | Name | Contact |
|------|------|---------|
| Deployment Lead | | |
| DevOps Engineer | | |
| Database Admin | | |
| QA Engineer | | |

---

**Status**: Ready for Production Deployment  
**Last Updated**: 2026-07-08
