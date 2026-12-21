# Ujuzi.Space API Reference

Reference for the Ujuzi.Space REST API (`api/` app, Django Ninja). The source of truth is
`api/urls.py`, `api/routers/*.py` and `api/schemas.py`; the live OpenAPI schema is served
at `/api/v1/openapi.json` and rendered at `/api/v1/docs/`.

---

## Conventions

| Item | Value |
|------|-------|
| Base path | `/api/v1/` (namespace `api-v1`) |
| Auth | `Authorization: Bearer <access_token>` (JWT, HS256). Endpoints marked *Public* need no token. |
| Pagination | List endpoints use Ninja `LimitOffsetPagination`: query `?limit=&offset=`, response `{"items": [...], "count": N}` |
| Idempotency | `POST /bookings/` and `POST /jobs/` honour an optional `Idempotency-Key` header (cached 24 h per user + key; a concurrent duplicate returns `409 CONFLICT_DUPLICATE_REQUEST`) |
| Rate limits | Per-endpoint via `api.ratelimit.api_rate_limit` (django-ratelimit); disabled when `DEBUG=True` |
| Errors | `{"request_id", "error_code", "message", "details"}` — see [ERROR_CODES.md](ERROR_CODES.md) |
| Legacy paths | Unversioned `/api/<router>/...` requests for known routers are rewritten to `/api/v1/...` by `api.middleware.APIDeprecationMiddleware` (with a deprecation log warning) |

Successful responses return the schema object directly (no `success`/`data` wrapper).

---

## Authentication — `/api/v1/auth/`

| Method | Path | Auth | Rate | Description |
|--------|------|------|------|-------------|
| POST | `/auth/login/` | Public | 5/min per IP | Returns an access + refresh token pair |
| POST | `/auth/login/legacy/` | Public | 5/min per IP | Returns a single access token (backward compatibility) |
| POST | `/auth/refresh/` | Public | 10/min | Rotates the refresh token (old one is blacklisted) |
| POST | `/auth/logout/` | JWT | — | Blacklists the access token and, optionally, the refresh token |
| GET | `/auth/me/` | JWT | — | Current user |

Registration and password reset are web-only flows (`/client/register/`, `/creator/register/`,
`/password-reset/`); there are no API endpoints for them.

**Login** — request:

```json
{"username_or_email": "jane@example.com", "password": "..."}
```

Response (`TokenPairOutput`):

```json
{
  "access_token": "eyJ...",
  "refresh_token": "eyJ...",
  "token_type": "Bearer",
  "expires_in": 1800,
  "username": "jane",
  "role": "CLIENT"
}
```

`role` is one of `CLIENT`, `CREATOR`, `AGENCY_ADMIN`. Errors: `401 AUTH_INVALID_CREDENTIALS`,
`401 AUTH_ACCOUNT_INACTIVE`.

`/auth/login/legacy/` returns `{"token", "username", "role"}`.

**Refresh** — request `{"refresh_token": "..."}`; response `{"access_token", "refresh_token",
"token_type", "expires_in"}`. Error: `401 AUTH_TOKEN_EXPIRED`.

**Logout** — request `{"access_token": "...", "refresh_token": "..." (optional)}`; response
`{"message": "Logged out successfully (N token(s) revoked)"}`.

**Me** — response (`UserProfileOutput`): `id`, `username`, `email`, `first_name`, `last_name`,
`role`, `is_email_verified`, `is_identity_verified`.

Token lifetimes: access `JWT_ACCESS_TOKEN_MINUTES` (default 30), refresh
`JWT_REFRESH_TOKEN_DAYS` (default 7). Signing key: `JWT_SIGNING_KEY` (required in production;
falls back to `SECRET_KEY` only when `DEBUG` is on).

---

## Creators — `/api/v1/creators/` (Public)

| Method | Path | Description |
|--------|------|-------------|
| GET | `/creators/` | Paginated list of **verified** creators, newest first |
| GET | `/creators/{creator_id}/` | Creator profile detail (`CreatorProfile.id`) |

List query params: `skill_category` (a `CreatorProfile.Skill` value, e.g. `WEB_DEV`, `UI_UX`,
`GRAPHIC_DESIGN`, `VIDEO_ANIMATION`, `OTHER`), `city`, `limit`, `offset`.

List item (`CreatorListOutput`): `id`, `name`, `skill_category` (display label), `city`
(display label), `rating`, `review_count`, `years_of_experience`, `hourly_rate`, `avatar_url`,
`is_verified`.

Detail (`CreatorDetailOutput`) adds: `username`, `bio`, `website_url`, `linkedin_url`,
`languages`, `education`, `is_currently_sponsored`.

---

## Bookings — `/api/v1/bookings/` (JWT)

| Method | Path | Rate | Description |
|--------|------|------|-------------|
| GET | `/bookings/` | — | Appointments for the caller (as client, or as creator via `user.creator_profile`) |
| GET | `/bookings/availability/{creator_id}/?day=YYYY-MM-DD` | — | Available slots for a creator's default event type on a date |
| POST | `/bookings/` | 10/min | Book an appointment (clients only) |

Booking object (`BookingOutput`): `id`, `client_name`, `creator_name`, `date`, `time`, `status`,
`description`, `created_at`.

Slot object (`BookingSlotOutput`): `slot_key`, `source`, `date`, `start`, `end`, `display_time`.

**Create** — request (`BookingInput`):

```json
{
  "creator_id": 12,
  "slot_key": "...",
  "event_type_id": null,
  "date": null,
  "time_slot": null,
  "description": "Logo refresh kickoff call"
}
```

Provide either `slot_key` (from the availability endpoint) or both `date` and `time_slot`
(`HH:MM`). If `event_type_id` is omitted the creator's default event type is used. Booking goes
through `bookings.services.create_appointment_from_slot` (same path as the web flow).

Errors: `403 PERMISSION_CLIENT_ONLY`, `422 VALIDATION_MISSING_FIELD`,
`409 VALIDATION_UNAVAILABLE_SLOT`, `409 CONFLICT_SLOT_UNAVAILABLE`.

---

## Jobs — `/api/v1/jobs/` (JWT)

| Method | Path | Rate | Description |
|--------|------|------|-------------|
| GET | `/jobs/` | — | Clients: their own jobs plus all `OPEN` jobs. Creators: `OPEN` jobs. Other roles: empty list |
| POST | `/jobs/` | 5/min | Post a job (clients only) |

**Create** — request (`JobInput`):

```json
{
  "title": "Brand identity for a coffee startup",
  "description": "Logo, palette and social templates",
  "skill_category": "GRAPHIC_DESIGN",
  "job_type": "DESIGN_CREATIVE",
  "county": "NAIROBI",
  "budget_type": "FIXED",
  "budget_min": "40000.00",
  "budget_max": "60000.00",
  "deadline": "2027-02-01",
  "urgency": false
}
```

Defaults: `job_type="CONSULTING"`, `county="NAIROBI"`, `budget_type="FIXED"`, `urgency=false`.
`budget` (int) is a legacy single-value field; if sent without `budget_min`/`budget_max` it sets
both. `job_type` values: `PROJECT`, `HOURLY_CONTRACT`, `WEB_APP`, `DESIGN_CREATIVE`,
`CONTENT_WRITING`, `MARKETING_SALES`, `VIDEO_AUDIO`, `AI_DATA`, `CONSULTING`, `OTHER`.
`budget_type`: `FIXED`, `HOURLY`, `NEGOTIABLE`.

Job object (`JobOutput`): `id`, `title`, `description`, `job_type`, `skill_category` (display),
`county` (display), `budget`, `budget_type`, `budget_min`, `budget_max` (decimal strings),
`budget_display`, `deadline`, `urgency`, `status`, `client_name`, `created_at`.

Error: `403 PERMISSION_CLIENT_ONLY`. Proposals, milestones and reviews are web-only
(`/jobs/<id>/propose/`, `/jobs/<id>/milestones/`, ...).

---

## Messages — `/api/v1/messages/` (JWT)

| Method | Path | Rate | Description |
|--------|------|------|-------------|
| GET | `/messages/?partner_id=<user_id>` | — | Conversation with one user (oldest first); marks incoming messages read |
| POST | `/messages/send/` | 20/min | Send a direct message |

Send request: `{"recipient_id": 5, "content": "..."}`. Authorization is enforced by
`messaging.services.create_chat_message` (`can_message_user`); a refusal returns
`403 PERMISSION_DENIED`.

Message object (`MessageOutput`): `id`, `sender_id`, `sender_name`, `recipient_id`, `content`,
`created_at`, `is_read`.

---

## Community Q&A — `/api/v1/community/` (Public)

| Method | Path | Description |
|--------|------|-------------|
| GET | `/community/?skill_category=<value>` | Paginated questions, newest first |
| GET | `/community/{question_id}/` | Question detail (increments view count) |

List item (`QuestionListOutput`): `id`, `title`, `author_name`, `skill_category` (display or
null), `created_at`, `answers_count`, `views_count`. Detail adds `content`.

Posting questions/answers and the SkillHub feed are web-only (`/questions/ask/`, `/skill-hub/`).

---

## AI Assistant — `/api/v1/ai/` (JWT)

Creative project-scoping assistant (Gemini, Groq fallback). Responses are generated
asynchronously by a Celery task.

| Method | Path | Rate | Description |
|--------|------|------|-------------|
| POST | `/ai/chat/` | 30/min | Send a message; returns immediately |
| GET | `/ai/chat/{session_id}/status/` | 60/min* | Poll for the reply |

Chat request (`AIChatInput`): `{"message": "...", "session_id": "<uuid>" | null}` — omit
`session_id` to start a new session. Input is sanitized (`ai_assistant.security.sanitize_ai_input`);
rejected input returns `400 VALIDATION_ERROR`.

Chat response (`AIChatDispatchOutput`): `{"session_id": "...", "status": "PROCESSING"}`. If the
task cannot be dispatched: `503 SERVICE_UNAVAILABLE`. With `LOAD_TEST_AI_MOCK=True` the reply is
generated synchronously and `message`, `category`, `is_in_scope` are filled in.

Status response (`AIChatStatusOutput`): `status` (`WAITING` / `PROCESSING` / `COMPLETE` /
`ERROR`), `session_id`, `message`, `category` (a suggested `CreatorProfile.Skill` value),
`is_in_scope`.

\* See the note on GET rate limits in [API_ARCHITECTURE.md](API_ARCHITECTURE.md#rate-limiting).

---

## Notifications — `/api/v1/notifications/` (JWT)

| Method | Path | Description |
|--------|------|-------------|
| GET | `/notifications/` | Caller's notifications, newest first |
| PATCH | `/notifications/{notification_id}/read/` | Mark one notification read |

Notification object: `id`, `title`, `message`, `link`, `is_read`, `created_at`.

---

## Audit — `/api/v1/audit/` (JWT)

| Method | Path | Description |
|--------|------|-------------|
| GET | `/audit/` | Caller's own `security.AuditLog` entries, newest first |

Entry: `id`, `action`, `resource_type`, `resource_id`, `details`, `ip_address`, `timestamp`.

---

## Web JSON endpoints (session auth, not part of `/api/v1/`)

These serve the server-rendered UI (HTMX/fetch) and use Django session auth + CSRF. They are not
versioned or covered by the OpenAPI schema.

| Path | App | Purpose |
|------|-----|---------|
| `POST /web/ai/chat/`, `GET /web/ai/chat/status/<uuid>/` | ai_assistant | AI assistant widget |
| `GET /ai/document-review/status/<id>/` | documents | Poll AI contract/brief review |
| `/web/creators/slots/`, `/web/creators/slots/<slot_id>/delete/` | bookings | Creator availability-slot management |
| `GET /calendar/export.ics` | bookings | Creator iCal feed |
| `GET /web/notifications/`, `/web/notifications/badge/`, `/web/notifications/unread/`, `POST /web/notifications/mark-all-read/` | community | Notification bell |
| `GET /web/jobs/count/` | community | New-jobs badge |
| `GET /web/user/status/` | community | Online status |
| `GET /web/skill-hub/updates/`, `/web/skill-hub/posts/<pk>/`, `/web/skill-hub/like-counts/` | community | SkillHub feed partials |
| `GET /web/user-card/<username>/` | profiles | Hover user card |
| `GET /workrooms/<id>/offline-snapshot.json` | workrooms | Offline WorkRoom snapshot |
| `POST /webhooks/mpesa/appointment/`, `/webhooks/mpesa/sponsorship/`, `/webhooks/mpesa/asset-purchase/` | bookings, payments | M-Pesa STK callbacks (public) |
| `GET /health/`, `GET /ready/` | sitewide | Liveness / readiness probes |

---

## Adding an endpoint

1. Add input/output schemas to `api/schemas.py`.
2. Add or extend a router in `api/routers/` (use `JWTAuth()`, `api_rate_limit`, `@paginate(LimitOffsetPagination)`,
   `idempotent_api_action` and `api.audit.audit` as the existing routers do; raise `APIHttpError` with an `ErrorCode`).
3. Register new routers in `api/urls.py` with `api.add_router(...)`, and add the prefix to
   `LEGACY_PATHS` in `api/middleware.py` only if an unversioned alias is genuinely needed.

---

Related: [API_ARCHITECTURE.md](API_ARCHITECTURE.md), [ERROR_CODES.md](ERROR_CODES.md)
