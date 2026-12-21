# Ujuzi.Space application architecture

## Current shape

Ujuzi.Space is a Django modular monolith. The web application, REST API, WebSocket consumers, and Celery workers share one codebase and relational database. Domain apps are the primary unit of ownership; splitting services out of process is not required to keep those boundaries clear.

The active application set is configured in `config/settings/base.py`. The principal ownership boundaries are:

| App | Owns |
|---|---|
| `users` and `accounts` | User identity, authentication, registration, and account lifecycle |
| `profiles` | Creator profiles, agencies/studios, skill categories, reputation, and profile discovery |
| `services` | Service catalogue and creator service offerings |
| `marketplace` | Digital assets, approval, purchases, and download entitlements |
| `jobs` | Work requests, proposals, milestones, and hiring workflow |
| `bookings` | Availability, booking holds, and appointments |
| `payments` | M-Pesa integration, payment callbacks, wallets, and payment records |
| `messaging`, `community`, and `workrooms` | Direct messages, notifications, SkillHub feed and Q&A, client-creator WorkRooms |
| `retainers` | Monthly creator retainer plans and client subscriptions |
| `content` | Articles, advertisements, and platform policy/info pages |
| `ai_assistant` | Project-scoping AI chat (Gemini with Groq fallback) and creator recommendations |
| `admin_portal` | Staff portal for verification, payouts, escrow, analytics, and reports |
| `documents`, `identity`, and `security` | Document vault and AI contract/brief review, registration forms and background checks (`identity` is a plain package, not an installed app), abuse controls, and audit records |
| `api` | HTTP API schemas, authentication, routing, and error envelopes |
| `sitewide` and `common` | Cross-cutting web behavior and small shared primitives |

The legacy legal-marketplace names (`LawyerProfile`, `LawFirm`, `LegalJob`, `PracticeArea`, `case_rooms`, and `advocate`/`lawyer` fields) were renamed in place by migrations; see [PRODUCT_TRANSITION.md](PRODUCT_TRANSITION.md). Code, routes, and the API use creator/agency naming only. A few infrastructure identifiers (container image `wakiliplus`, `UJUZI_IMAGE`, database names, server paths) are intentionally retained for deployment compatibility.

Real-time features run over Django Channels (`config/routing.py`): `ws/messages/<user_id>/`, `ws/notifications/`, `ws/skillhub/`, `ws/jobboard/`, and `ws/video-consult/<workroom_id>/`.

## Dependency rules

1. A domain app owns its models and state transitions. Other apps may query its public selectors or invoke its service functions, but should not duplicate those transitions in views.
2. Views and API routers validate transport input, enforce access, call a use case, and format the response. They should not contain payment settlement or entitlement logic.
3. `payments` owns provider-specific behavior and the interpretation of provider callbacks. Webhook endpoints should use the shared callback parsing and amount-validation helpers.
4. Cross-domain notifications and external side effects should have explicit transaction semantics. Money and entitlement changes must remain atomic and idempotent; asynchronous effects that need guaranteed delivery require a durable outbox or reconciliation path.
5. `common` is for infrastructure primitives, not a second home for domain models or business workflows.
6. Add an app to `INSTALLED_APPS` only when it is active. Retired or experimental apps should be removed from runtime routing/configuration and documented as such.

## Consistency conventions

- Keep one canonical function for each state transition and call it from both HTML and API entry points.
- Use `Decimal` for money. Never round or truncate a provider amount during validation.
- Apply object ownership checks in the queryset or service that loads the object; use 404 responses when existence itself should not be disclosed.
- Keep production defaults fail-closed for secrets, private media, rate limiting, and malware scanning.
- Keep environment variable names and supported values in sync across settings, deployment files, and `docs/ENVIRONMENT_CONFIGURATION.md`.
- For each domain change, update its app-level tests, relevant API or operations documentation, and any model migration in the same change.

## Known architecture work

- Audit app-to-app imports and move repeated view-level workflows behind domain services/selectors.
- Production callbacks are checked against Daraja's merchant-authenticated STK status query before local settlement. Keep provider failures retryable and retain reconciliation for callbacks that never arrive.
- Add durable delivery for events whose failure after database commit would leave money, notifications, or entitlements inconsistent.
