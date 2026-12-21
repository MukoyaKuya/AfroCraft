# Ujuzi.Space API Error Codes

Error handling for the REST API under `/api/v1/`. Source: `api/errors.py` (codes, envelope) and
the exception handlers in `api/urls.py`.

---

## Error envelope

Every API error response has the same shape:

```json
{
  "request_id": "6f1c2a7e-...",
  "error_code": "PERMISSION_CLIENT_ONLY",
  "message": "Only clients can book appointments.",
  "details": {}
}
```

- `request_id` matches the `X-Request-ID` response header (`security.middleware.RequestIDMiddleware`).
- `details` is `{}` unless the error supplies extra data; request validation errors put the
  field errors in `details.errors`.

Raise errors from routers with:

```python
from api.errors import APIHttpError, ErrorCode

raise APIHttpError(403, "Only clients can post jobs.", error_code=ErrorCode.PERMISSION_CLIENT_ONLY)
```

If `error_code` is omitted it is derived from the status code (table below).

---

## Exception handlers (`api/urls.py`)

| Exception | Status | `error_code` |
|-----------|--------|--------------|
| `APIHttpError` | as raised | as raised |
| Ninja `HttpError` (incl. failed `JWTAuth` → 401) | as raised | status default |
| Ninja `ValidationError` (bad body/query) | 422 | `VALIDATION_ERROR` |
| django-ratelimit `Ratelimited` | 429 | `TOO_MANY_REQUESTS` |
| `Http404` (e.g. `get_object_or_404`) | 404 | `NOT_FOUND` |
| Any other exception | 500 | `INTERNAL_ERROR` |

### Status → default code

| Status | Default `error_code` |
|--------|----------------------|
| 400 | `VALIDATION_ERROR` |
| 401 | `AUTH_INVALID_CREDENTIALS` |
| 403 | `PERMISSION_DENIED` |
| 404 | `NOT_FOUND` |
| 409 | `CONFLICT_SLOT_UNAVAILABLE` |
| 422 | `VALIDATION_INVALID_INPUT` |
| 429 | `TOO_MANY_REQUESTS` |
| 500 / other | `INTERNAL_ERROR` |
| 503 | `SERVICE_UNAVAILABLE` |

---

## Codes in use

| Code | Status | Raised by |
|------|--------|-----------|
| `AUTH_INVALID_CREDENTIALS` | 401 | `POST /auth/login/`, `/auth/login/legacy/` — wrong username/email or password |
| `AUTH_ACCOUNT_INACTIVE` | 401 | `POST /auth/login/` — user is inactive |
| `AUTH_TOKEN_EXPIRED` | 401 | `POST /auth/refresh/` — refresh token invalid, expired or revoked |
| `PERMISSION_CLIENT_ONLY` | 403 | `POST /bookings/`, `POST /jobs/` by a non-client |
| `PERMISSION_DENIED` | 403 | `POST /messages/send/` when messaging is not allowed |
| `VALIDATION_ERROR` | 400 / 422 | AI input rejected by the sanitizer (400); schema validation failure (422) |
| `VALIDATION_MISSING_FIELD` | 422 | `POST /bookings/` without `slot_key` or `date` + `time_slot` |
| `VALIDATION_UNAVAILABLE_SLOT` | 409 | `POST /bookings/` — requested `date`/`time_slot` is not an open slot |
| `CONFLICT_SLOT_UNAVAILABLE` | 409 | `POST /bookings/` — booking service rejected the slot (`BookingError`) |
| `CONFLICT_DUPLICATE_REQUEST` | 409 | Same `Idempotency-Key` already being processed |
| `NOT_FOUND` | 404 | Missing creator, AI session, notification, question, recipient, etc. |
| `TOO_MANY_REQUESTS` | 429 | `api_rate_limit` exceeded |
| `SERVICE_UNAVAILABLE` | 503 | `POST /ai/chat/` — AI task could not be dispatched |
| `INTERNAL_ERROR` | 500 | Unhandled exception |

### Defined but not currently raised

`AUTH_TOKEN_INVALID`, `AUTH_TOKEN_BLACKLISTED`, `PERMISSION_CREATOR_ONLY`,
`VALIDATION_INVALID_INPUT` (only as the 422 default), `NOT_FOUND_USER`, `NOT_FOUND_CREATOR`,
`NOT_FOUND_BOOKING`, `NOT_FOUND_JOB`, `NOT_FOUND_QUESTION`, `NOT_FOUND_MESSAGE`,
`NOT_FOUND_NOTIFICATION`, `NOT_FOUND_SESSION`, `INTERNAL_SERVICE_ERROR`. They are reserved in
`ErrorCode` for future use; clients should still handle them generically by HTTP status.

---

## Web (non-API) errors

Server-rendered pages use Django's handlers configured in `config/urls.py`:
`sitewide.views.errors.handler403`, `handler404`, `handler500`.

---

Related: [API_REFERENCE.md](API_REFERENCE.md), [API_ARCHITECTURE.md](API_ARCHITECTURE.md),
[MONITORING.md](MONITORING.md)
