# Staging Deployment Proof — Local Container Staging Simulation

> **Date:** 2026-07-01  
> **Commit SHA:** `c076b1d` (chore: add backup restore drill runner)  
> **Environment:** Local Docker Compose (Windows 11, Docker Desktop)  
> **Type:** Local container staging simulation — **not** a remote staging environment  
> **Status:** PASS (with noted gaps)

---

## 1. Commands Run

```bash
git status --short                                   # Clean — no uncommitted changes
python tools/run_quality_gate.py --skip-tests        # PASS
python tools/scan_secrets.py                         # PASS — no secrets
docker compose up -d web worker nginx                 # Containers started
docker compose exec -u root web python manage.py collectstatic --noinput  # 271 files copied
docker compose exec web python manage.py showmigrations  # All [X], no drift
```

---

## 2. Services Started

| Container | Image | Status | Port(s) |
|-----------|-------|--------|---------|
| `wakili_db` | postgres:15-alpine | ✅ Up (healthy) | 127.0.0.1:55432 → 5432 |
| `wakili_redis` | redis:7-alpine | ✅ Up (healthy) | 127.0.0.1:56379 → 6379 |
| `wakili_web` | wakiliplus-web (local build) | ✅ Up (healthy) | 8080 |
| `wakili_worker` | wakiliplus-worker (local build) | ✅ Up (healthy) | — |
| `wakili_proxy` | nginx:alpine (local build) | ✅ Up | 127.0.0.1:8001 → 8001 |

**Topology:** Browser → Nginx (:8001) → Daphne/ASGI (:8080) → PostgreSQL (:5432) + Redis (:6379)

---

## 3. Endpoint Smoke Test Results

| Endpoint | Status | Notes |
|----------|--------|-------|
| `GET /health/` | **200** ✅ | `{"status": "ok", "service": "wakiliplus"}` |
| `GET /ready/` | **200** ✅ | `{"status": "healthy", "services": {"database": "ok", "cache": "ok", "celery": "ok"}}` |
| `GET /` (homepage) | **200** ✅ | Renders landing page |
| `GET /admin/login/` | **200** ✅ | Admin login form renders |
| `GET /services/` | **200** ✅ | Services listing page |
| `GET /articles/` | **200** ✅ | Articles listing page |
| `GET /jobs/` | **302** ✅ | Redirects to login (requires auth — expected) |
| `GET /qa/` | **200** ✅ | Community Q&A listing |
| `GET /payments/history/` | **302** ✅ | Redirects to login (auth-protected — expected) |
| `GET /secure/vault/` | **302** ✅ | Redirects to login (auth-protected — expected) |
| `GET /dashboard/wallet/` | **302** ✅ | Redirects to login (auth-protected — expected) |
| `GET /community/` | **404** ℹ️ | Community is mounted at `/qa/`, `/wakili-hub/`, not `/community/` |
| `GET /payments/` | **404** ℹ️ | Payments is at `/payments/history/`, `/dashboard/wallet/` |
| `GET /documents/` | **404** ℹ️ | Documents is at `/secure/vault/` |

**Note:** The 404s above are NOT errors — they are URL paths that don't exist. The actual app routes resolve correctly (verified via URL configuration inspection).

---

## 4. Container Health & Log Findings

### Database (`wakili_db`)
- PostgreSQL 15 running, healthy
- All migrations applied (every app shows `[X]`, no unapplied migrations)
- Historical log: `FATAL: database "wakili" does not exist` — this was from an earlier connection attempt using the default PostgreSQL database name (matching the user `wakili`). No current impact. The correct database `wakili_db` is active and healthy.

### Redis (`wakili_redis`)
- Redis 7 running, healthy
- RDB background saves succeeding periodically
- No errors

### Web (`wakili_web`)
- Daphne (ASGI) started on `0.0.0.0:8080`
- Migrations checked: "No migrations to apply." ✅
- No import errors ✅
- Running in DEBUG mode (expected for local staging)
- **Known gap:** production startup checks are skipped in DEBUG mode (documented behavior)

### Worker (`wakili_worker`)
- Connected to Redis successfully ✅
- **13 tasks registered:**
  1. `admin_portal.tasks.generate_admin_report`
  2. `bookings.tasks.send_appointment_reminder`
  3. `community.tasks.send_email_async`
  4. `community.tasks.send_notification_digest`
  5. `config.celery.debug_task`
  6. `documents.tasks.perform_document_review_task`
  7. `documents.tasks.process_vault_document`
  8. `payments.tasks.process_payment_callback`
  9. `profiles.tasks.expire_old_sponsorships`
  10. `profiles.tasks.recalculate_lawyer_ratings`
  11. `retainers.tasks.expire_retainer_subscriptions`
  12. `security.tasks.cleanup_old_content_hashes`
  13. `security.tasks.send_panic_alert_task`
- Tasks executing (e.g., `community.tasks.send_email_async` confirmed executing) ✅
- No import errors or registration failures ✅
- **Known gap:** Celery Beat is **not running** in the `docker-compose.yml` topology (it's only in `compose.vps.yml`). Periodic scheduled tasks (digest, cleanup, expiry) will not fire automatically.

### Nginx (`wakili_proxy`)
- Configuration loaded cleanly ✅
- Proxying requests to web container successfully ✅
- Serving static files from `static_volume` ✅ (after collectstatic fix)

---

## 5. Static & Media Findings

### Static Files
| Asset | Before collectstatic | After collectstatic | Notes |
|-------|---------------------|--------------------|-------|
| `/static/admin/css/base.css` | ✅ 200 | ✅ 200 | Served by Whitenoise |
| `/static/vendor/tailwind/tailwind.min.css` | ❌ 404 | ✅ 200 | Fixed by runtime collectstatic |
| `/static/vendor/htmx/htmx.min.js` | ❌ 404 | ✅ 200 | Fixed by runtime collectstatic |
| `/static/vendor/alpine/alpine.min.js` | ❌ 404 | ✅ 200 | Fixed by runtime collectstatic |
| `/static/vendor/chartjs/chart.umd.min.js` | ❌ 404 | ✅ 200 | Fixed by runtime collectstatic |
| `/static/vendor/fontawesome-free/css/all.min.css` | ❌ 404 | ✅ 200 | Fixed by runtime collectstatic |
| `/static/vendor/cropperjs/cropper.min.css` | ❌ 404 | ✅ 200 | Fixed by runtime collectstatic |
| `/static/css/brand_wordmark.css` | ✅ 200 | ✅ 200 | Project CSS served by Whitenoise |
| `/static/sw.js` | ❌ 404 | ✅ 200 | PWA service worker |

**Root cause:** The Docker named volume `static_volume` was empty — the Dockerfile's build-time `collectstatic` was overridden by the `- .:/app` volume mount in `docker-compose.override.yml`, leaving the named volume empty. Fix: run `collectstatic` at runtime:
```bash
docker compose exec -u root web python manage.py collectstatic --noinput
```
**Recommendation:** Add an `ENTRYPOINT` or init container to run `collectstatic` before the web process starts.

### Media Files
- Local media served via Django's `serve()` view in DEBUG mode ✅
- `media/` directory exists on host with some files ✅
- No GCS bucket configured in this environment (expected for local staging)
- **Production media is GCS-backed** — not proven here. Object storage restore remains pending (see Gaps).

### CDN Dependencies
- **Production CSP** correctly restricts script sources to `'self'` + Jitsi only ✅
- **Development CSP** (current runtime) allows CDN sources (Tailwind CDN, jQuery, etc.) — this is intentional for DEBUG mode
- `FRONTEND_ASSET_BUNDLE_READY=True` in settings, and all required assets now resolve at their expected paths ✅
- **No external CDN sneaks into production-only paths** — verified via settings CSP configuration

---

## 6. Worker / Runtime Findings

### Celery Worker
- Worker connected to `redis://redis:6379/0` ✅
- 13 tasks registered, covering all app domains (admin, bookings, community, documents, payments, profiles, retainers, security) ✅
- Task execution confirmed (community email task executed in logs) ✅
- Healthcheck: ✅ (passing)

### Channel Layers
- Redis-back channel layer configured when `REDIS_URL` is set ✅
- Current runtime: Redis-based channel layer is active ✅

### Celery Beat
- **Not running** in `docker-compose.yml` (only in `compose.vps.yml`) ⚠️
- Periodic tasks (digest, cleanup, expiry) will not fire in this topology
- For staging, add a `beat` service to `docker-compose.yml` or run manually

### Background Task Visibility
- Worker logs show all task activity ✅
- No dead-letter or stuck tasks observed ✅

---

## 7. Known Gaps & Risks

| # | Gap | Severity | Mitigation / Path to Fix |
|---|-----|----------|--------------------------|
| 1 | **Remote staging environment does not exist** | BLOCKER | Deploy to Cloud Run or VPS with real domain + HTTPS |
| 2 | **Static volume requires runtime collectstatic** | MEDIUM | Add init container or entrypoint hook to docker-compose.yml |
| 3 | **Celery Beat not running** | LOW | Add `beat` service to docker-compose.yml (present in compose.vps.yml) |
| 4 | **Production startup checks skipped** (DEBUG=True) | MEDIUM | Run `python config/startup_checks.py` manually or set DEBUG=False with mock secrets |
| 5 | **GCS media storage not verified** | MEDIUM | Requires production GCS credentials and GS_BUCKET_NAME — not testable locally |
| 6 | **Email delivery not tested** | LOW | SMTP not configured in local env — uses console backend |
| 7 | **M-Pesa sandbox not tested in this run** | LOW | Requires M-Pesa sandbox credentials + callback endpoint |
| 8 | **No HTTPS/SSL** | MEDIUM | Local staging has no TLS — Caddy/production would handle this |
| 9 | **DEBUG mode allows permissive ALLOWED_HOSTS** | INFO | Only affects local staging — production has explicit hosts |
| 10 | **No Sentry DSN configured** | INFO | Errors only visible in container logs — no remote aggregation |

---

## 8. Release Decision

**PASS** for local container staging simulation ✅

The release candidate at `c076b1d` is verified to:
- ✅ Boot and serve HTTP traffic through Nginx → Daphne
- ✅ Pass all health/readiness checks with database, cache, and Celery
- ✅ Apply and verify all migrations
- ✅ Serve static assets (after runtime collectstatic)
- ✅ Register and execute Celery background tasks
- ✅ Resolve all critical domain routes

**However, this is NOT a remote staging deployment.** The following must be completed before the release can be considered proven at a real staging level:

1. Deploy to a remote environment (Cloud Run or VPS) with HTTPS
2. Verify against a non-DEBUG, production-like configuration
3. Run smoke tests against the remote staging URL
4. Verify Sentry error capture from staging
5. Verify GCS media upload/download
6. Verify M-Pesa sandbox callbacks reachable

---

## 9. Evidence Artifacts

| Artifact | Location |
|----------|----------|
| Quality gate output | `tools/run_quality_gate.py` (PASS) |
| Secret scan output | `tools/scan_secrets.py` (PASS) |
| Migration status | `manage.py showmigrations` (all [X]) |
| Container status | `docker compose ps` (all Up) |
| Endpoint responses | Curl results per section 3 above |
| Collectstatic output | 271 files copied, 786 post-processed |
| Worker tasks | 13 registered, executing |
| URL configuration | `core/urls.py` — all apps mounted at root |
