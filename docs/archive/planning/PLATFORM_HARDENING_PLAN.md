# WakiliPlus Platform Hardening Plan

Date: 2026-06-25

Payment readiness is intentionally out of scope for this plan.

## Current Score

Overall platform foundation: 8.4/10 after this hardening pass.

- Product surface: 8.5/10. Strong legal marketplace breadth across directory, bookings, jobs, Q&A, case rooms, document vault, templates, research, messaging, and admin workflows.
- Code organization: 8/10. Views are modular and routing is now split by domain, but some app boundaries still mix platform, marketplace, and admin concerns inside `core`.
- Security posture: 8.5/10. Secret scanning, tracked static cleanup, document ownership lookups, and production checks are in place. Next gains come from broader object-level permission tests.
- Reliability: 8/10. Smoke, route, access-control, migration drift, Django checks, and scanner gates are now repeatable locally and in CI.
- Operability: 7.5/10. Health checks exist, but deeper observability, structured audit events, and runbook coverage should be the next operational layer.

## Completed In This Pass

- Removed real-looking secret values from tracked configuration, scripts, and docs.
- Added a tracked-file secrets scanner with focused tests.
- Ignored generated deployment/static artifacts and de-indexed `staticfiles/`.
- Replaced wildcard view re-exports with explicit exports.
- Split the large `core/urls.py` route table into domain route modules under `core/routes/`.
- Added route regression tests for representative public paths and legacy route aliases.
- Tightened document vault ownership lookups so unauthorized users do not load documents before permission failure.
- Added document vault access-control tests.
- Tightened job/proposal mutation lookups so only object owners can load protected actions.
- Added object-level permission tests for jobs, proposals, template libraries, and retainers.
- Added structured audit events for document vault, case room, job, and proposal state changes.
- Added audit regression tests for document, proposal, and case room workflows.
- Added request ID propagation with `X-Request-ID` response headers for trace correlation.
- Split `/health/` liveness from `/ready/` dependency readiness checks.
- Added observability regression tests for request IDs and health/readiness endpoints.
- Added query-count performance budgets for jobs, document vault, marketplace, case room list, lawyer directory, lawyer profile, dashboard, Q&A list, and WakiliHub feed pages.
- Optimized job proposal counts, proposal list relationships, document vault stats, marketplace purchased-template lookups, dashboard answer counts, Q&A answer counts, and feed author relationship loading.
- Added CI gates for Django checks and migration drift.
- Added object-level permission coverage for appointments, video rooms, availability slot deletion, and notification read isolation.
- Extended query-count performance budgets to appointment detail/calendar views, notification polling, search-heavy lawyer directory filters, and custom admin dashboards.
- Optimized admin payout relationship loading to avoid advocate/user N+1 queries.
- Added configurable Sentry release/environment/trace sampling defaults and production validation for trace sample rates.
- Tightened CI production validation with Django deployment checks at error fail level.
- Split route/view entry-point ownership for jobs, documents, case rooms, research, messaging, payments, admin portal, marketplace, community, and retainers into dedicated Django apps.
- Added route ownership regression coverage so representative large-domain URLs continue resolving through their dedicated apps.
- Documented the staged migration path for moving services and models out of `core` without destabilizing existing database tables.

## Remaining 10/10 Work

1. Move service implementations and model ownership out of `core` one domain at a time after table/content-type migration plans are proven in staging.
2. Extend object-level permission tests to admin actions, wallet/escrow views, and remaining case room mutations.
3. Extend audit logging to admin decisions, login risk events, profile verification, and non-payment wallet/escrow state changes.
4. Extend observability with structured JSON logging, Sentry release tags, and dashboard-ready metrics.
5. Add seed fixtures and deterministic factories so full regression tests can run quickly and consistently.
6. Add deployment runbooks for environment setup, secret rotation, backups, rollback, and incident response.
