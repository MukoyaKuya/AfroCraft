# Ujuzi.Space Feature Catalog

Ujuzi.Space is a marketplace connecting clients with African creators
(designers, developers, video editors, writers, marketers, musicians...) and
agencies/studios. This catalog lists the features implemented in the codebase,
grouped by Django app.

---

## Accounts and Users (`accounts`, `users`)

- Three roles: `CLIENT`, `CREATOR`, `AGENCY_ADMIN` (see [USER_ROLES.md](USER_ROLES.md)).
- Separate client and creator registration/login (`/client/...`, `/creator/...`), creator onboarding at `/creator/profile-setup/`.
- Email verification (`/verify-email/<token>/`), password reset, allauth MFA, Google and Microsoft social login.
- Badges (`users.Badge`, `UserBadge`) and trust levels (`UserTrustLevel`: level, karma, spam score, daily post limits).

## Creator and Agency Directory (`profiles`)

- Creator profiles (`CreatorProfile`): bio, skill category, skills list, hourly rate, years of experience, portfolio/GitHub/LinkedIn/website links, projects completed, languages, education, city/county, rating and review count.
- Skill categories (`CreatorProfile.Skill`): Web & App Development, UI/UX & Product Design, Graphic & Brand Identity, Content & Copywriting, Digital Marketing & SEO, Video Editing & Animation, AI/ML & Data, Audio & Music Production, Business & Growth Consulting, E-Commerce, Virtual Assistance, Cybersecurity & Cloud, Other.
- Directory with search/filters at `/creators/`; detail pages, saved creators, client recommendations, likes.
- Staff verification (`is_verified`, `background_check_status`), optional `qualification_certificate` upload.
- Agencies (`Agency`) with logo, banner, gallery (`AgencyImage`), skill categories and creator count; public listing at `/agencies/`, listing request form at `/agencies/request/`.
- Agency portal (`/dashboard/agency/`): team overview, reassign workrooms between agency creators, manage agency profile.
- Creator analytics (`/dashboard/analytics/`) based on `ProfileView` tracking.
- Paid profile promotion (`Sponsorship`: weekly / monthly boost via M-Pesa) and testimonials.

## Services (`services`)

- Admin-managed service catalogue (`ServiceCategory`, `Service`) at `/services/`.
- Creator offerings (`CreatorService`) with price, delivery time range and tags; managed at `/services/manage/`.
- Free listing limit with paid extra slots (`ServiceProviderAccess`) and onboarding requests for new services (`ServiceOnboardingRequest`).

## Bookings (`bookings`)

- Creators publish availability slots and bookable event types (`BookingEventType` with weekly rules, date overrides, buffers, notice and daily limits).
- Clients book at `/creators/<id>/book/`; short-lived `BookingHold` reservations prevent double booking.
- M-Pesa STK checkout for paid sessions, video sessions via Jitsi, post-session reviews.
- Creator tools: `/creator/availability/`, `/appointments/creator/`, `/appointments/calendar/`, iCal feed (`/calendar/export.ics`), `/creator/earnings/`, payout requests.

## Jobs and Projects (`jobs`)

- Clients post jobs/projects (`Job`) with skill category, job type (fixed project, hourly contract, web/app, design, writing, marketing, video/audio, AI/data, consulting, other), budget type and range, deadline, urgency.
- Creators submit proposals (`JobProposal`), withdraw them, or hide jobs (`JobRejection`); clients accept/reject proposals, complete jobs and leave a `JobReview`.
- Escrow milestones (`JobMilestone`): fund, request release, release (see [PAYMENT_SYSTEM.md](PAYMENT_SYSTEM.md)).
- Live job board updates over WebSocket (`ws/jobboard/`).
- Careers page for platform vacancies (`PlatformJob`, `JobApplication`) and an `ExternalJob` listing model.

## WorkRooms (`workrooms`)

- Private collaboration room shared by one client and one creator (`WorkRoom`), optionally linked to a job or appointment, with notes (`WorkNote`).
- In-room video call (`/workrooms/<id>/call/`, signalling via `ws/video-consult/<id>/`) and an offline JSON snapshot.

## Retainers (`retainers`)

- Creators define monthly retainer plans (rate, included hours, features); clients subscribe and manage them at `/dashboard/my-retainers/`.

## Marketplace (`marketplace`)

- Creators sell digital assets (`DocumentTemplate`): UI kits, code templates, graphics/branding kits, marketing decks, freelance contracts, e-books, audio presets.
- Staff approval, M-Pesa purchase (`TemplatePurchase`), buyer library at `/marketplace/library/`.

## Payments (`payments`)

- M-Pesa (Daraja) STK push for appointments, sponsorships and asset purchases, with callback webhooks under `/webhooks/mpesa/...`.
- Creator wallet (`Wallet`, `WalletTransaction`), payouts (`Payout`), payment history, escrow dashboard for staff.

## Community (`community`)

- **SkillHub** feed (`/skill-hub/`) with live updates (`ws/skillhub/`), likes and reposts.
- Q&A (`/qa/`, `/questions/`): questions tagged with a skill category, threaded answers, votes, accepted answers, saved questions.
- In-app and real-time notifications (`ws/notifications/`).

## Messaging (`messaging`)

- One-to-one direct messages with read state and WebSocket delivery (`ws/messages/<user_id>/`).

## Documents (`documents`)

- Personal document vault (`/secure/vault/`) with categories CONTRACT, BRIEF, ID_PROOF, DELIVERABLE, INVOICE, OTHER; token-based sharing and revocation.
- AI review of creative contracts and briefs (`/ai/document-review/`), processed asynchronously.
- See [DOCUMENT_MANAGEMENT.md](DOCUMENT_MANAGEMENT.md).

## AI Assistant (`ai_assistant`)

- Project-scoping assistant (`/ai/chat/`): helps clients and creators scope digital/creative projects, classifies the request into a skill category and recommends matching creators.
- Gemini primary with Groq fallback (`AI_PROVIDER_STRATEGY`); responses processed asynchronously and polled by session id.
- Replies in English or Kiswahili/Sheng following the user.

## Content (`content`)

- Articles (`/articles/`) in categories Creator Guides, Industry Insights, Case Studies, Platform Updates, Other.
- Advertisements, platform policy pages (`/legal/terms/`, `/legal/privacy/`, `/legal/creator-agreement/`, ...), info guides, `robots.txt`, `sitemap.xml`.

## Security (`security`)

- User reports (`/report/user/<id>/`), spam reports, duplicate-content hashing, IP blocking, abuse throttling, audit log, request IDs.
- Staff MFA enforcement, sensitive-action re-authentication, CSP, ClamAV upload scanning, protected media (`/media/creators/documents/...`, `/media/reports/...`).

## Admin Portal (`admin_portal`)

- Staff portal at `/portal/admin/`: dashboard, users, agencies, creator verifications, appointments, payouts, escrow, analytics, reports.

## API (`api`)

- Versioned REST API at `/api/v1/` (django-ninja, JWT) for auth, creators, bookings, jobs, messages, community, AI, notifications and audit. Legacy `/api/...` paths are rewritten to `/api/v1/`. See [API_REFERENCE.md](API_REFERENCE.md).

## Sitewide / PWA (`sitewide`)

- Home page, PWA manifest and service worker, offline page, Android asset links, `/health/` and `/ready/` probes.

---

## Related Documentation

- [Architecture](ARCHITECTURE.md)
- [Domain Model](DOMAIN_MODEL.md)
- [API Reference](API_REFERENCE.md)
