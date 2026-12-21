# Ujuzi.Space API Architecture

How the REST API in the `api/` app is put together. Endpoint-level details are in
[API_REFERENCE.md](API_REFERENCE.md); error codes in [ERROR_CODES.md](ERROR_CODES.md).

---

## Overview

| Aspect | Implementation |
|--------|----------------|
| Framework | Django Ninja (`django-ninja>=1.7.1,<1.8`) on Django 6.1 |
| Instance | `api.urls.api = NinjaAPI(title="Ujuzi.Space REST API", version="1.0.0", urls_namespace="api-v1")` |
| Mount point | `config/urls.py`: `path('api/v1/', ...)` |
| Docs | Swagger UI page at `/api/v1/docs/` (`api.views.api_docs_view`, template `api/docs.html`); schema at `/api/v1/openapi.json` with extras from `api/openapi_extras.py` |
| Consumers | Mobile app and partner integrations. The web UI uses server-rendered views plus session-auth JSON endpoints (`/web/...`), not this API. |

### Routers (`api/routers/`)

| Prefix | Module | Default auth | Tag |
|--------|--------|--------------|-----|
| `/auth` | `auth.py` | Public (logout, me: JWT) | Authentication |
| `/creators` | `creators.py` | Public | Creators |
| `/bookings` | `bookings.py` | JWT | Bookings |
| `/jobs` | `jobs.py` | JWT | Jobs |
| `/messages` | `messages.py` | JWT | Messages |
| `/community` | `community.py` | Public | Community |
| `/ai` | `ai.py` | JWT | AI Assistant |
| `/notifications` | `notifications.py` | JWT | Notifications |
| `/audit` | `audit.py` | JWT | Audit |

Routers stay thin: writes go through the same domain service functions as the web views
(`bookings.services.create_appointment_from_slot`, `jobs.services.create_job`,
`messaging.services.create_chat_message`, `ai_assistant.services.dispatch_ai_response`).

---

## Authentication (`api/auth.py`)

- `JWTAuth(HttpBearer)` validates `Authorization: Bearer <token>`, requires
  `token_type == "access"`, rejects blacklisted `jti`s and inactive users, and sets
  `request.auth` to the `User`.
- Tokens: PyJWT, HS256, signed with `JWT_SIGNING_KEY`. If unset, `SECRET_KEY` is used only when
  the `DEBUG` env var is truthy; otherwise signing/verifying raises `ValueError`.
- Lifetimes: access `JWT_ACCESS_TOKEN_MINUTES` (default 30), refresh `JWT_REFRESH_TOKEN_DAYS`
  (default 7).
- `POST /auth/refresh/` rotates refresh tokens (old token blacklisted); `POST /auth/logout/`
  blacklists the supplied tokens.
- Auth events are written via `security.audit_service.AuditService`.

Role checks are done in the routers using `User.Role` (`CLIENT`, `CREATOR`, `AGENCY_ADMIN`) and
`user.is_creator`; e.g. only clients may create bookings or jobs (`403 PERMISSION_CLIENT_ONLY`).

---

## Cross-cutting concerns

### Pagination

List endpoints use `@paginate(LimitOffsetPagination)`: `?limit=&offset=` in, `{"items": [...],
"count": N}` out. `api/pagination.py` keeps a legacy `paginate_queryset` helper
(default 50, max 100) for unmigrated code.

### Rate limiting

`api.ratelimit.api_rate_limit(key="ip"|"user", rate="N/m", method="POST")` wraps
django-ratelimit and raises `APIHttpError(429, TOO_MANY_REQUESTS)`. It is skipped when
`DEBUG=True`. Current limits:

| Endpoint | Limit | Key |
|----------|-------|-----|
| `POST /auth/login/`, `/auth/login/legacy/` | 5/min | IP |
| `POST /auth/refresh/` | 10/min | user (falls back to IP) |
| `POST /bookings/` | 10/min | user |
| `POST /jobs/` | 5/min | user |
| `POST /messages/send/` | 20/min | user |
| `POST /ai/chat/` | 30/min | user |
| `GET /ai/chat/{id}/status/` | 60/min (declared) | user |

Note: the decorator's `method` defaults to `"POST"`, so the limit declared on the GET status
endpoint is not actually counted. Site-wide burst protection is handled separately by
`security.middleware.AbuseThrottleMiddleware`.

### Idempotency

`api.idempotency.idempotent_api_action(scope)` (used on `POST /bookings/` and `POST /jobs/`)
caches the response for 24 h keyed by scope + user + `Idempotency-Key` header; a concurrent
duplicate gets `409 CONFLICT_DUPLICATE_REQUEST`. Requests without the header are not deduplicated.

### Auditing

`api.audit.audit(request, EVENT, resource_type, resource_id, details=...)` records API activity
(listings, bookings, jobs, messages, AI sessions, notification reads, audit-trail views) to
`security.AuditLog`. Users can read their own trail via `GET /audit/`.

### Errors

Exception handlers registered in `api/urls.py` turn `APIHttpError`, Ninja `HttpError`,
`ValidationError` (422), `Ratelimited` (429), `Http404` and any unhandled exception (500) into the
standard envelope built by `api.errors.build_error_payload`. See [ERROR_CODES.md](ERROR_CODES.md).

### Versioning and legacy paths

All routes live under `/api/v1/`. `api.middleware.APIDeprecationMiddleware` (second in
`MIDDLEWARE`, after GZip) rewrites unversioned requests for known prefixes (`/api/auth/`, `/api/creators/`,
`/api/bookings/`, `/api/jobs/`, `/api/messages/`, `/api/community/`, `/api/ai/`, `/api/audit/`,
`/api/notifications/`, `/api/openapi.json`, `/api/docs`) to `/api/v1/...` and logs a deprecation
warning; unknown `/api/...` paths are logged and left to 404.

### Request IDs

`security.middleware.RequestIDMiddleware` assigns `request.request_id` and returns it in the
`X-Request-ID` response header; the same value appears as `request_id` in error bodies.

---

## Example

```bash
# Login
curl -X POST http://127.0.0.1:8000/api/v1/auth/login/ \
  -H "Content-Type: application/json" \
  -d '{"username_or_email": "jane@example.com", "password": "..."}'

# Verified video editors in Nairobi
curl "http://127.0.0.1:8000/api/v1/creators/?skill_category=VIDEO_ANIMATION&city=NAIROBI&limit=20"

# Book a slot
curl -X POST http://127.0.0.1:8000/api/v1/bookings/ \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: $(uuidgen)" \
  -d '{"creator_id": 12, "slot_key": "<from /bookings/availability/12/?day=...>", "description": "Kickoff call"}'
```

---

## Adding an endpoint

See "Adding an endpoint" in [API_REFERENCE.md](API_REFERENCE.md#adding-an-endpoint). Tests live in
`api/tests/`.
