# WakiliPlus Production Readiness and Security Status

Date: 2026-06-28
Status: Current working status, replacing stale audit conclusions for go-live planning.

## Executive Summary

WakiliPlus has moved materially beyond the older security-audit snapshot. Several findings that were once critical are now addressed in code: production `SECRET_KEY` and `ALLOWED_HOSTS` are required, CSP no longer depends on broad unsafe script execution, uploaded files have validators, M-Pesa mock mode is debug-only, production HTTPS settings are enabled, and tracked source/config currently passes the local secret scanner.

The platform is not yet a "no caveats" production launch. The main remaining risks are consistency and transaction integrity: every public entry point must use the same domain service layer, payment callbacks need continued idempotency/replay scrutiny, and the current domain extraction from `core` must keep moving without changing production table names casually.

## Current Source Of Truth

Use this document for current production-readiness status. Older documents in this folder remain useful as historical audit context, but their severity labels should not be treated as current without checking the code.

Historical documents include:

- `SECURITY_EXECUTIVE_SUMMARY.md`
- `SECURITY_AUDIT_REPORT.md`
- `SECURITY_QUICK_FIX_GUIDE.md`
- `SECURITY_CODE_PATCHES.md`

## Latest Local Verification

Most recent read-only checks from this workspace:

- `python manage.py check`: passed.
- `python tools/check_repo_hygiene.py`: passed.
- `python tools/scan_secrets.py`: passed, no probable secrets found in tracked source/config.

One broader targeted test bundle timed out during analysis, so full test-suite health is not claimed here.

## Production-Ready Areas

- Environment-driven `SECRET_KEY`, `ALLOWED_HOSTS`, CSRF origins, email, M-Pesa, Redis, GCS, Sentry, and AI provider settings.
- Production security headers and HTTPS defaults in `config/settings.py`.
- Debug-only M-Pesa mock behavior in `core/mpesa.py`.
- M-Pesa amount verification in appointment payment callbacks.
- File upload validation for common image/document/CV/media paths.
- Domain apps now own many route/view/service/model boundaries while preserving original `core_*` table names.
- Audit logging exists for sensitive document-vault operations.
- Secret scanning and repo hygiene tools exist and currently pass.

## Partially Ready Areas

- API parity: API routes must consistently call the same domain services as web routes. Bookings are the first high-priority target because arbitrary appointment creation can bypass availability if not routed through booking services.
- Payments: appointment payment callback processing is idempotent for completed payments, but replay protection, callback signature enforcement in production, and duplicate checkout handling should remain explicit go-live checklist items.
- Core extraction: many domains are extracted, but compatibility modules under `core` still exist. This is acceptable during migration, but new code should depend on domain apps directly.
- Documentation: older reports overstate some resolved issues and should be clearly marked historical once this status doc is adopted.
- API authentication: JWT auth exists, but refresh/revocation/device-session behavior is still basic.

## Current Blockers Before Public Production Launch

- Finish API/web parity for bookings and payments.
- Add focused tests proving API clients cannot bypass availability, ownership, payment, or escrow rules.
- Confirm M-Pesa production credentials, callback URL, and `MPESA_CALLBACK_SECRET` are configured in production.
- Run `python manage.py check --deploy --fail-level ERROR` with production-like environment variables.
- Run the selected critical-domain tests without timeout.
- Review all public upload endpoints for validator coverage and authenticated download behavior.
- Confirm production media storage is private or signed for sensitive legal documents.

## Commercial Focus

Primary commercial loop:

1. Client chooses a legal service.
2. Client compares verified advocates offering that service.
3. Client books an available consultation or service slot.
4. Client pays via M-Pesa.
5. Advocate delivers the consultation/service.
6. Client reviews the advocate.
7. Platform recommends a next step: related service, retainer, document review, or larger job/escrow flow.

This makes `services`, `profiles`, `bookings`, `payments`, notifications, and reviews the core money path. Jobs/escrow should be the higher-value expansion loop. Document marketplace and research/community should support acquisition, trust, and retention.

## Go-Live Checklist

- `DEBUG=False` in production.
- `SECRET_KEY`, `ALLOWED_HOSTS`, and `CSRF_TRUSTED_ORIGINS` explicitly set.
- `DATABASE_URL` points to production PostgreSQL with backups configured.
- `REDIS_URL` configured for Channels, cache, Celery, and rate-limit support.
- `GS_BUCKET_NAME` configured for production media storage.
- Sensitive media uses private/signed access unless deliberately public.
- `MPESA_ENVIRONMENT=production`.
- `MPESA_CONSUMER_KEY`, `MPESA_CONSUMER_SECRET`, `MPESA_PASSKEY`, `MPESA_SHORTCODE`, `MPESA_CALLBACK_URL`, and `MPESA_CALLBACK_SECRET` set.
- `SENTRY_DSN` set for production error tracking.
- `python manage.py check --deploy --fail-level ERROR` passes.
- Critical tests for bookings, payments, object permissions, audit logging, production security config, and routes pass.
- Stale pending appointments and booking holds expire through scheduled maintenance/Celery.

## Architecture Rule Going Forward

Views and API routers orchestrate. Domain services own business rules. Selectors own query construction. Forms and API schemas validate request shape. Models keep constraints and simple properties. `core` compatibility modules must not receive new domain behavior.
