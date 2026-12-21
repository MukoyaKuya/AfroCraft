# Ujuzi.Space Database Schema

Reference for the tables behind the Ujuzi.Space creator marketplace. The Django models (`<app>/models.py`) are authoritative; this page summarizes them.

---

## Overview

- **Engine:** PostgreSQL in production (`DATABASE_URL`, optional read replica via `DATABASE_URL_REPLICA`); SQLite (`db.sqlite3`) is the local default.
- **ORM / migrations:** Django ORM and Django migrations. Table names follow Django's default `<app_label>_<modelname>` convention; the only explicit `db_table` is `audit_log` (`security.AuditLog`).
- **Money:** `DecimalField(max_digits=10, decimal_places=2)`, KES. M-Pesa STK push identifiers (`merchant_request_id`, `checkout_request_id`) are stored on payment-bearing tables.

### Legacy rename note

The legal → creative migration renamed models and columns in place (`RenameModel` / `RenameField`), so existing rows were preserved:

| Legacy table | Current table |
|---|---|
| `profiles_lawyerprofile` | `profiles_creatorprofile` |
| `profiles_lawfirm` | `profiles_agency` |
| `profiles_lawfirmimage` | `profiles_agencyimage` |
| `profiles_practicearea` | `profiles_skillcategory` |
| `profiles_savedlawyer` | `profiles_savedcreator` |
| `jobs_legaljob` | `jobs_job` |
| `services_lawyerservice` | `services_creatorservice` |
| `case_rooms_caseroom` / `case_rooms_casenote` | `workrooms_workroom` / `workrooms_worknote` |

`advocate_id` / `lawyer_id` columns became `creator_id`. `workrooms/migrations/0001_initial.py` adopts the legacy `case_rooms_*` tables when they exist (and drops `case_rooms_caseroomprecedent`); fresh databases get new tables. Removed legal columns (`law_society_number`, `cases_handled`, `cases_won`, `police_clearance_certificate`) were dropped. Legacy legal category values were remapped to `OTHER` (documents, AI sessions) and the article `RIGHTS` category to `INSIGHTS`. See the `*_creative_marketplace_rename.py` / `*_creative_marketplace_cleanup.py` migrations.

Some index names still carry legacy wording (e.g. `appt_adv_stat_date_idx`, `payout_adv_status_idx`, `job_practice_status_idx`, `question_practice_idx`, `creator_city_practice_idx`); they index the renamed `creator` / `skill_category` columns.

---

## users

### `users_user` (custom `AUTH_USER_MODEL`)

| Field | Notes |
|---|---|
| `username`, `email` | both unique |
| `first_name`, `last_name` | |
| `role` | `CLIENT`, `CREATOR`, `AGENCY_ADMIN` |
| `profile_image` | optional avatar |
| `is_email_verified`, `is_identity_verified` | booleans |
| `email_verification_token` | |
| `last_activity` | drives `is_online` (active within 5 min) |
| `profile_update_count` | |

Properties: `is_creator`, `is_agency_admin`, `get_creator_profile()`, `has_verified_badge`, `avatar_url`.

| Table | Purpose / key fields |
|---|---|
| `users_badge` | `name`, `slug` (unique), `description`, `icon_name`, `color` |
| `users_userbadge` | `user` → User (`achievements`), `badge`; unique (`user`, `badge`) |
| `users_usertrustlevel` | one-to-one `user` (`trust_level`); `level`, `karma_points`, `spam_score`, `post_count_today`, `last_post_date` |

---

## profiles

### `profiles_creatorprofile`

One-to-one with a `CREATOR` user (`user.creator_profile`).

| Field | Notes |
|---|---|
| `user` | OneToOne → User |
| `skill_category` | `CreatorProfile.Skill`: `WEB_DEV`, `UI_UX`, `GRAPHIC_DESIGN`, `CONTENT_WRITING`, `DIGITAL_MARKETING`, `VIDEO_ANIMATION`, `AI_DATA`, `AUDIO_MUSIC`, `BUSINESS_CONSULTING`, `COMMERCIAL`, `VIRTUAL_ASSISTANCE`, `CYBERSECURITY`, `OTHER` |
| `agency` | FK → Agency (`creators`), nullable |
| `qualification_certificate` | private upload under `creators/documents/qualifications/` |
| `background_check_status`, `background_check_notes` | `PENDING`, `IN_PROGRESS`, `VERIFIED`, `FAILED` |
| `bio`, `skills_list`, `education`, `languages`, `years_of_experience`, `projects_completed` | |
| `hourly_rate`, `phone`, `city` | `city` uses the Kenyan `County` choices |
| `profile_image`, `website_url`, `portfolio_url`, `github_url`, `linkedin_url` | |
| `is_verified`, `rating` (0–5), `review_count` | |
| `is_featured`, `is_sponsored`, `is_promoted`, `sponsorship_tier`, `sponsorship_expiry` | |
| `likes_count`, `liked_by` (M2M User, `liked_creators`) | |

Constraints: `rating_between_zero_and_five`, `years_of_experience_non_negative`. Indexes on (`city`, `skill_category`), (`is_verified`, `-rating`), (`city`, `is_verified`, `-rating`), (`skill_category`, `is_verified`, `-rating`), (`is_sponsored`, `sponsorship_expiry`), `-created_at`, `user`.

### `profiles_agency`

| Field | Notes |
|---|---|
| `name` | unique |
| `admin` | OneToOne → User (`managed_agency`), nullable |
| `logo`, `banner_image`, `description`, `website`, `portfolio_url`, `linkedin_url`, `twitter_url`, `github_url` | |
| `location`, `city`, `full_address`, `phone`, `email` | |
| `skill_categories` | free-text list |
| `skill_categories_rel` | M2M → SkillCategory (`agencies`) |
| `creator_count`, `is_verified` | |

### Other profile tables

| Table | Key fields |
|---|---|
| `profiles_skillcategory` | `name` (unique), `slug` (unique), `description`, `icon` |
| `profiles_agencyimage` | `agency` FK (`images`), `image`, `caption` |
| `profiles_savedcreator` | `client` → User (`saved_creators`), `creator` → CreatorProfile (`saved_by`); unique (`client`, `creator`) |
| `profiles_profileview` | `creator` → CreatorProfile (`profile_views`), `viewer` → User (nullable), `ip_address`, `viewed_at` |
| `profiles_review` | OneToOne `appointment` (`review`), `rating`, `comment` |
| `profiles_clientrecommendation` | `creator` → CreatorProfile, `client` → User, `rating`, `comment`; unique (`creator`, `client`) |
| `profiles_sponsorship` | `creator` → CreatorProfile, `tier` (`WEEKLY`, `MONTHLY`), `amount`, `transaction_code` (unique), `phone_number`, `status` (`PENDING`/`COMPLETED`/`FAILED`), `start_date`, `end_date`, M-Pesa request IDs |
| `profiles_testimonial` | `client_name`, `client_location`, `client_photo`, `rating`, `testimonial_text`, `creator` → **User** (nullable, `testimonials_received`), `service_type`, `is_approved`, `is_featured`, `display_order` |

---

## bookings

| Table | Key fields |
|---|---|
| `bookings_availabilityslot` | `creator` → CreatorProfile (`availability_slots`), `date`, `start_time`, `end_time`, `is_booked`; unique (`creator`, `date`, `start_time`) |
| `bookings_appointment` | `client` → User (`client_appointments`), `creator` → CreatorProfile (`creator_appointments`), `date`, `time`, `message`, `status` (`PENDING`, `CONFIRMED`, `COMPLETED`, `CANCELLED`), `cancellation_reason`, `meeting_link`, `slot` OneToOne (nullable) |
| `bookings_bookingeventtype` | `creator` → CreatorProfile, `name`, `slug`, `description`, `duration_minutes`, `price`, `location_type`, `location_label`, buffers, `minimum_notice_minutes`, `booking_window_days`, `daily_booking_limit`, `is_active`; unique (`creator`, `slug`) |
| `bookings_availabilityrule` | `event_type` FK, `weekday` (0–6), `start_time`, `end_time`, `is_active` |
| `bookings_availabilityoverride` | `event_type` FK, `date`, `is_available`, `start_time`, `end_time`, `note` |
| `bookings_bookinghold` | `event_type`, `client`, `appointment` (OneToOne, nullable), `token` (UUID, unique), `start_at`, `end_at`, `status` (`HELD`, `BOOKED`, `EXPIRED`, `RELEASED`), `expires_at` |

---

## payments

| Table | Key fields |
|---|---|
| `payments_payment` | OneToOne `appointment` (`payment`), `amount`, `transaction_code`, `phone_number`, `status` (`PENDING`/`COMPLETED`/`FAILED`), `merchant_request_id`, `checkout_request_id`, `receipt_number` |
| `payments_wallet` | OneToOne `user` (`wallet`), `balance`, `currency` |
| `payments_wallettransaction` | `wallet` FK (`transactions`), `amount`, `transaction_type` (`DEPOSIT`, `WITHDRAWAL`, `EARNING`, `REFUND`, `FEE`), `reference` |
| `payments_payout` | `creator` → CreatorProfile (`payouts`), `amount`, `mpesa_number`, `transaction_reference`, `status` (`PENDING`, `PROCESSED`, `REJECTED`), `processed_at` |

---

## jobs

### `jobs_job`

| Field | Notes |
|---|---|
| `client` | FK → User (`posted_jobs`), limited to `CLIENT` |
| `title`, `description` | |
| `job_type` | `PROJECT`, `HOURLY_CONTRACT`, `WEB_APP`, `DESIGN_CREATIVE`, `CONTENT_WRITING`, `MARKETING_SALES`, `VIDEO_AUDIO`, `AI_DATA`, `CONSULTING`, `OTHER` |
| `skill_category` | `CreatorProfile.Skill` choices |
| `county` | |
| `budget_type`, `budget_min`, `budget_max` | `FIXED`, `HOURLY`, `NEGOTIABLE` |
| `deadline`, `urgency` | |
| `status` | `OPEN`, `IN_PROGRESS`, `COMPLETED`, `CANCELLED`, `EXPIRED` |
| `assigned_to` | FK → User (`assigned_jobs`), nullable |

### Other job tables

| Table | Key fields |
|---|---|
| `jobs_jobproposal` | `job` FK (`proposals`), `professional` → User (`job_proposals`; the submitting creator), `cover_letter`, `proposed_rate`, `rate_type`, `estimated_duration`, `status` (`PENDING`, `SHORTLISTED`, `ACCEPTED`, `REJECTED`, `WITHDRAWN`), `client_notes`, `viewed_by_client`; unique (`job`, `professional`) |
| `jobs_jobrejection` | `job`, `professional` → User, `rejected_at`; unique (`job`, `professional`) — jobs a creator has dismissed |
| `jobs_jobreview` | OneToOne `job` (`review`), `rating`, `comment` |
| `jobs_jobmilestone` | `job` FK (`milestones`), `title`, `description`, `amount`, `due_date`, `status` (`PENDING`, `FUNDED`, `SUBMITTED`, `RELEASED`, `DISPUTED`) — escrow milestones |
| `jobs_externaljob` | aggregated listings: `title`, `company`, `location`, `url`, `source`, `posted_at`, `deadline`; unique (`title`, `company`, `source`) |
| `jobs_platformjob` | careers at Ujuzi.Space: `title`, `description`, `requirements`, `location`, `job_type`, `is_active`, `deadline` |
| `jobs_jobapplication` | `job` → PlatformJob (`applications`), applicant name/email/phone, `cv`, `cover_letter` |

---

## services

| Table | Key fields |
|---|---|
| `services_servicecategory` | `name`, `slug` (unique), `description`, `icon_svg_path`, `sort_order`, `is_active` |
| `services_service` | `category` FK (`services`), `name`, `slug` (unique), `description`, `skill_category` (`CreatorProfile.Skill`), `base_price_note`, `about_text`, `common_types` (JSON), `benefits` (JSON), `sort_order`, `is_active` |
| `services_creatorservice` | `creator` → CreatorProfile (`posted_services`), `service` FK (`creator_offerings`), `price`, `custom_description`, `delivery_time_min/max/unit` (`DAYS`, `BUSINESS_DAYS`, `WEEKS`), `service_tags` (JSON), `is_featured`, `sort_order`, `uses_paid_slot`, `access_expires_at`, `is_active`; unique (`creator`, `service`) |
| `services_serviceprovideraccess` | OneToOne `creator` (`service_access`), `free_service_limit`, `extra_service_slots`, `unlimited_services`, `paid_access_expires_at`, `admin_notes` |
| `services_serviceonboardingrequest` | `creator`, `service` (nullable), `requested_service_name`, `requested_price`, requested delivery fields/tags, `message`, `status` (`PENDING`, `NEEDS_PAYMENT`, `APPROVED`, `DECLINED`), `admin_notes`; one pending request per (`creator`, `service`) |

---

## retainers

| Table | Key fields |
|---|---|
| `retainers_retainerplan` | `creator` → CreatorProfile (`retainer_plans`), `name`, `description`, `monthly_rate`, `included_hours`, `features`, `is_active` |
| `retainers_retainersubscription` | `client` → User, `plan` FK (`subscriptions`), `status` (`ACTIVE`, `EXPIRED`, `CANCELLED`), `started_at`, `expires_at`, `payment_reference`, `amount_paid` |

---

## workrooms

| Table | Key fields |
|---|---|
| `workrooms_workroom` | `client` → User (`client_workrooms`), `creator` → **User** (`creator_workrooms`), `title`, `status` (`ACTIVE`, `CLOSED`), `job` → Job (nullable), `appointment` → Appointment (nullable) |
| `workrooms_worknote` | `room` FK (`notes`), `author` → User (`work_notes`), `content` |

---

## messaging and community

| Table | Key fields |
|---|---|
| `messaging_message` | `sender`, `recipient` (both → User), `content`, `is_read`, `created_at`. There is no separate conversation table; conversations are derived from sender/recipient pairs. |
| `community_notification` | `recipient` → User (`notifications`), `title`, `message`, `link`, `is_read` |
| `community_question` | SkillHub / Q&A posts: `title`, `content`, `image`, `author`, `repost_of` (self FK, `reposts`), `skill_category`, `votes` (M2M User), `views` |
| `community_savedquestion` | `user`, `question`; unique (`user`, `question`) |
| `community_answer` | `question` FK (`answers`), `author`, `content`, `is_accepted`, `votes` (M2M), `parent` (self FK, `replies`) |

---

## content

| Table | Key fields |
|---|---|
| `content_article` | `title`, `slug`, `content`, `image`, `author` → CreatorProfile (`articles`), author display fields, `views`, `category` (`GUIDE`, `INSIGHTS`, `CASE_STUDY`, `NEWS`, `OTHER`), `meta_description`, `is_published` |
| `content_advertisement` | `advertiser` → User (`ads`), `advertiser_name`, `title`, `media_file`, `media_type`, `link_url`, `start_time`, `end_time`, `is_active`, `views`, `clicks` |

---

## documents and AI

| Table | Key fields |
|---|---|
| `documents_document` | Secure vault: `user` FK (`documents`), `title`, `file`, `category` (`CONTRACT`, `BRIEF`, `ID_PROOF`, `DELIVERABLE`, `INVOICE`, `OTHER`), `description`, `is_shared`, `upload_date`, `ai_summary`, `ai_metadata` (JSON), `is_ai_processed` |
| `documents_documentreviewrequest` | AI contract/brief review job: `user` (`doc_reviews`), `uploaded_file`, `status`, `results` (JSON), `error_message` |
| `ai_assistant_aichatsession` | `user` (nullable for guests), `session_id` (UUID, unique), `status` (`WAITING`, `PROCESSING`, `COMPLETE`, `ERROR`), `summary`, `suggested_category` (`CreatorProfile.Skill`), `error_message` |
| `ai_assistant_aichatmessage` | `session` FK (`messages`), `role`, `content` |

---

## marketplace

| Table | Key fields |
|---|---|
| `marketplace_documenttemplate` | Digital assets: `author` → CreatorProfile (`document_templates`), `title`, `description`, `category` (`UI_KIT`, `CODE_TEMPLATE`, `DESIGN_GRAPHIC`, `MARKETING_ASSET`, `CONTRACT_DOC`, `EBOOK_GUIDE`, `AUDIO_PRESET`, `OTHER`, plus legacy values kept for old rows), `template_file`, `preview_image`, `price`, `sales_count`, `is_approved`, `is_active` |
| `marketplace_templatepurchase` | `buyer` → User, `template` FK (`purchases`), `amount_paid`, `mpesa_reference`, `checkout_request_id` (unique), `status`; unique (`buyer`, `template`) |

---

## security

| Table | Key fields |
|---|---|
| `audit_log` | `security.AuditLog`: `user` (nullable), `action` (login, payment, profile, admin, file upload, role/permission change, security event…), `resource_type`, `resource_id`, `details` (JSON), `ip_address`, `timestamp` |
| `security_userreport` | `reporter`, `reported_user`, `category` (`SCAM`, `SLOW_PROGRESS`, `UNPROFESSIONAL`, `OFFENSIVE`, `OTHER`), `description`, `evidence_file`, `status` (`PENDING`, `INVESTIGATING`, `RESOLVED`, `DISMISSED`), `admin_notes` |
| `security_blockedip` | `ip_address`, `reason`, `blocked_until`, `is_active`, `blocked_by` |
| `security_spamreport` | generic FK (`content_type`, `object_id`), `reporter`, `reason`, `status`, `reviewed_by`, `reviewed_at` |
| `security_contenthash` | `content_hash`, `user` — duplicate-content detection |

---

## Key relationships

```
User 1─1 CreatorProfile ─* Appointment *─1 User (client)
                        ─* AvailabilitySlot / BookingEventType / Payout / RetainerPlan / CreatorService / Sponsorship
     1─1 Agency (admin)   Agency 1─* CreatorProfile
User 1─* Job ─* JobProposal *─1 User (professional)
          Job ─* JobMilestone, Job 1─1 JobReview
Appointment 1─1 Payment, Appointment 1─1 Review
User 1─1 Wallet ─* WalletTransaction
WorkRoom *─1 User (client), *─1 User (creator), ─* WorkNote
```

---

## Migrations

```bash
python manage.py makemigrations
python manage.py migrate
python manage.py showmigrations
python manage.py migrate <app> <migration_name>   # roll back an app
```

Write data migrations with `RunPython` and a reverse function where practical (see `content/migrations/0004_rename_rights_category.py`). Backup and restore procedures are covered in [DISASTER_RECOVERY.md](DISASTER_RECOVERY.md).

## Related documentation

- [DOMAIN_MODEL.md](DOMAIN_MODEL.md)
- [ARCHITECTURE.md](ARCHITECTURE.md)
- [PERFORMANCE_TUNING.md](PERFORMANCE_TUNING.md)
