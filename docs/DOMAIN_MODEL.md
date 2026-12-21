# Ujuzi.Space Domain Model

Ujuzi.Space connects **clients** with African **creators** (designers, developers, video editors, writers, marketers, musicians…) and **agencies/studios**. This page describes the domain entities, their lifecycles and the main business rules. Field-level detail lives in [DATABASE_SCHEMA.md](DATABASE_SCHEMA.md); the Django models are authoritative.

---

## Actors

| Role (`User.Role`) | Description | Helpers |
|---|---|---|
| `CLIENT` | Hires creators: books sessions, posts jobs, funds milestones, subscribes to retainers, buys assets | — |
| `CREATOR` | Freelancer with a `CreatorProfile` (`user.creator_profile`) | `user.is_creator`, `user.get_creator_profile()` |
| `AGENCY_ADMIN` | Manages one `Agency` (`user.managed_agency`) and its creators | `user.is_agency_admin` |

Staff/superusers use Django admin and the custom admin portal (`/portal/admin/`).

---

## Bounded contexts (Django apps)

| App | Core entities | Responsibility |
|---|---|---|
| `users` | User, Badge, UserBadge, UserTrustLevel | Identity, roles, reputation/anti-spam trust levels |
| `accounts` | — | Client/creator registration, login, email verification, creator profile setup |
| `profiles` | CreatorProfile, Agency, AgencyImage, SkillCategory, SavedCreator, ProfileView, Review, ClientRecommendation, Sponsorship, Testimonial | Creator and agency directory, discovery, reputation, paid profile boosts |
| `bookings` | AvailabilitySlot, Appointment, BookingEventType, AvailabilityRule, AvailabilityOverride, BookingHold | Scheduling and paid sessions with creators |
| `payments` | Payment, Wallet, WalletTransaction, Payout | M-Pesa payments, escrow release into wallets, creator payouts |
| `jobs` | Job, JobProposal, JobRejection, JobReview, JobMilestone, ExternalJob, PlatformJob, JobApplication | Project postings, proposals, milestones; external listings; Ujuzi.Space careers |
| `services` | ServiceCategory, Service, CreatorService, ServiceProviderAccess, ServiceOnboardingRequest | Catalogue of services and each creator's priced offerings |
| `retainers` | RetainerPlan, RetainerSubscription | Monthly retainer plans offered by creators |
| `workrooms` | WorkRoom, WorkNote | Shared client/creator project space with notes and a call room |
| `messaging` | Message | Direct messages between users |
| `community` | Question, Answer, SavedQuestion, Notification | SkillHub feed / Q&A and in-app notifications |
| `content` | Article, Advertisement | Articles (guides, insights, case studies, news) and ads |
| `documents` | Document, DocumentReviewRequest | Secure document vault and AI contract/brief review |
| `ai_assistant` | AIChatSession, AIChatMessage | Creative project-scoping assistant that suggests a skill category |
| `marketplace` | DocumentTemplate, TemplatePurchase | Sale of digital assets (UI kits, code templates, contracts, presets…) |
| `security` | AuditLog, UserReport, BlockedIP, SpamReport, ContentHash | Auditing, abuse reports, IP blocking, spam/duplicate detection |
| `api` | — | Versioned REST API (`/api/v1/`, django-ninja) |

---

## Core entities

### CreatorProfile
- One-to-one with a `CREATOR` user; optional FK to an `Agency` (`agency.creators`).
- Classified by `skill_category` (`CreatorProfile.Skill`: web/app dev, UI/UX, graphic design, content writing, digital marketing, video/animation, AI/data, audio/music, business consulting, e-commerce, virtual assistance, cybersecurity, other). The same choices are reused by `Job`, `Service`, `community.Question` and `AIChatSession.suggested_category`.
- Trust signals: `is_verified`, `background_check_status`, `qualification_certificate` (private file), `rating`/`review_count`, `projects_completed`, `years_of_experience`.
- Visibility boosts: `is_featured`, `is_promoted`, and sponsorship (`is_sponsored`, `sponsorship_tier`, `sponsorship_expiry`; `is_currently_sponsored` property).

### Agency
- A studio/agency managed by one `AGENCY_ADMIN` user (`Agency.admin`, reverse `managed_agency`).
- Groups creators (`creators`), declares skill categories (`skill_categories` text and `skill_categories_rel` M2M to `SkillCategory`), tracks `creator_count`, has a gallery (`AgencyImage`).

### Appointment (booking)
- Between a client (`User`) and a creator (`CreatorProfile`), optionally tied to an `AvailabilitySlot` or a `BookingHold` on a `BookingEventType`.
- Lifecycle: `PENDING` (awaiting payment) → `CONFIRMED` → `COMPLETED`, or `CANCELLED`.
- One `Payment` and at most one `Review` per appointment.

### Job and proposals
- Posted by a client; typed by `job_type` and `skill_category`; budget is `FIXED`, `HOURLY` or `NEGOTIABLE`.
- Lifecycle: `OPEN` → `IN_PROGRESS` (creator set in `assigned_to`) → `COMPLETED`; or `CANCELLED` / `EXPIRED`.
- `JobProposal` (creator is the `professional` field): `PENDING` → `SHORTLISTED` → `ACCEPTED` / `REJECTED`, or `WITHDRAWN`. One proposal per job per creator.
- `JobRejection` records jobs a creator dismissed from their feed. `JobReview` is the client's rating after completion.

### JobMilestone (escrow)
`PENDING` → `FUNDED` → `SUBMITTED` → `RELEASED` (or `DISPUTED`). See rules below.

### Wallet and payouts
- Each user has at most one `Wallet`; every balance change is a `WalletTransaction` (`DEPOSIT`, `WITHDRAWAL`, `EARNING`, `REFUND`, `FEE`).
- Creators request `Payout`s to an M-Pesa number: `PENDING` → `PROCESSED` / `REJECTED`.

### Services and retainers
- `Service` is a platform-curated catalogue entry under a `ServiceCategory`; `CreatorService` is a creator's priced offering of it (one per creator per service) with delivery time and tags.
- `ServiceProviderAccess` caps how many services a creator can list (free limit, paid extra slots, unlimited flag); `ServiceOnboardingRequest` is the admin-reviewed request to list a new or extra service.
- `RetainerPlan` (creator) → `RetainerSubscription` (client): `ACTIVE`, `EXPIRED`, `CANCELLED`.

### WorkRoom
- Shared space between a client and a creator (both `User` FKs), optionally linked to a `Job` or `Appointment`; `ACTIVE` or `CLOSED`; holds `WorkNote`s and offers a video call room and offline JSON snapshot.

### Documents and AI
- `Document` vault categories: `CONTRACT`, `BRIEF`, `ID_PROOF`, `DELIVERABLE`, `INVOICE`, `OTHER`; documents can be shared via token links.
- `DocumentReviewRequest`: asynchronous AI review of an uploaded contract or brief (`PENDING` → `PROCESSING` → `COMPLETED` / `FAILED`).
- `AIChatSession`: asynchronous project-scoping chat (`WAITING` → `PROCESSING` → `COMPLETE` / `ERROR`) that produces a `summary` and `suggested_category` to route the client to suitable creators.

---

## Business rules

- **Roles:** `CreatorProfile.user` is limited to `CREATOR` users; `Job.client` to `CLIENT` users.
- **Ratings:** `CreatorProfile.rating` must be 0–5 and `years_of_experience` ≥ 0 (DB check constraints).
- **Uniqueness:** one `SavedCreator` and one `ClientRecommendation` per client/creator pair; one `AvailabilitySlot` per creator/date/start time; one `JobProposal` per job/creator; one `TemplatePurchase` per buyer/template; one pending `ServiceOnboardingRequest` per creator/service.
- **Appointment payment:** a successful M-Pesa callback whose amount matches marks the `Payment` `COMPLETED`, sets the appointment `CONFIRMED` with a Jitsi meeting link, marks any `BookingHold` `BOOKED`, and publishes an `appointment.payment.completed` domain event. Amount mismatches leave the payment pending.
- **Escrow:** only `PENDING` milestones can be funded; only the job's `assigned_to` creator can submit a `FUNDED` milestone; only the job's client can release a `FUNDED`/`SUBMITTED` milestone. Release credits the creator's wallet with the amount minus the platform fee (`PLATFORM_COMMISSION_RATE`, default 0.07) as an `EARNING` transaction. State changes use `select_for_update()` inside a transaction.
- **Private files:** creator qualification documents are served only through `/media/creators/documents/<path>` (authorization-checked; also serves files stored under the legacy `lawyers/documents/` prefix). User report evidence is served via `/media/reports/<path>`.

---

## Related documentation

- [DATABASE_SCHEMA.md](DATABASE_SCHEMA.md)
- [ARCHITECTURE.md](ARCHITECTURE.md)
- [API_ARCHITECTURE.md](API_ARCHITECTURE.md)
- [USER_ROLES.md](USER_ROLES.md)
