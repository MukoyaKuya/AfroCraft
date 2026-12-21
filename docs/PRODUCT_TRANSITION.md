# Ujuzi.Space product transition

This is the record of the transition from the former WakiliPlus/WakiliHub
legal-services marketplace (Kenya) to **Ujuzi.Space**, a marketplace connecting
clients with African creators (designers, developers, video editors, writers,
marketers, musicians...) and agencies/studios.

The code migration is complete: models, fields, URLs, templates, the API, and
the AI prompts use creator/agency language only. Data was preserved by renaming
in place.

## Product identity

Branding and contact details come from settings (`PLATFORM_NAME`,
`PLATFORM_TAGLINE`, `PLATFORM_DESCRIPTION`, `PLATFORM_URL`, `PLATFORM_EMAIL`,
...). Deployment-specific origins and contact channels belong in environment
configuration, not in templates or Python modules.

## What changed

### Roles

`User.Role` is now `CLIENT`, `CREATOR`, `AGENCY_ADMIN`.
`users/migrations/0004_creative_marketplace_cleanup.py` maps `ADVOCATE` and
`CONSULTANT` to `CREATOR`, and `FIRM_ADMIN` to `AGENCY_ADMIN`. Helpers:
`user.is_creator`, `user.is_agency_admin`.

### Models and fields (renamed in place)

| Legacy | Current |
|---|---|
| `profiles.LawyerProfile` (`user.lawyer_profile`) | `profiles.CreatorProfile` (`user.creator_profile`) |
| `LawyerProfile.practice_area` | `CreatorProfile.skill_category` (choices `CreatorProfile.Skill`) |
| `LawyerProfile.law_degree_certificate` | `CreatorProfile.qualification_certificate` |
| `LawyerProfile.firm` | `CreatorProfile.agency` |
| `profiles.LawFirm` | `profiles.Agency` (`skill_categories`, `skill_categories_rel`, `creator_count`; `admin` related name `managed_agency`) |
| `profiles.LawFirmImage` (`firm`) | `profiles.AgencyImage` (`agency`) |
| `profiles.PracticeArea` | `profiles.SkillCategory` |
| `profiles.SavedLawyer` | `profiles.SavedCreator` |
| `jobs.LegalJob` (`practice_area`) | `jobs.Job` (`skill_category`) |
| `services.LawyerService` | `services.CreatorService` |
| `case_rooms.CaseRoom` / `CaseNote` | `workrooms.WorkRoom` / `WorkNote` |
| `advocate` / `lawyer` FKs on `Appointment`, `AvailabilitySlot`, `BookingEventType`, `Payout`, `RetainerPlan`, `Sponsorship`, `Testimonial`, `ProfileView`, `ClientRecommendation`, `SavedCreator`, services models | `creator` |

Migrations: `*/migrations/*_creative_marketplace_rename.py` (renames) and
`*/migrations/*_creative_marketplace_cleanup.py` (field/choice updates and
deletions). `workrooms/migrations/0001_initial.py` adopts existing
`case_rooms_*` tables (renames tables, the `advocate_id` column, indexes, and
content types) or creates fresh tables on new databases.

### Choice values

- Legacy legal skill values on creator profiles, jobs, services, Q&A and AI
  chat sessions were mapped to `OTHER`
  (`ai_assistant/migrations/0005_map_legacy_categories.py` and the rename
  migrations).
- Legal job types: `CONSULT` -> `CONSULTING`; `COURT`, `DOCS`, `RESEARCH`,
  `COMPLIANCE` -> `OTHER`.
- Document vault categories are now `CONTRACT`, `BRIEF`, `ID_PROOF`,
  `DELIVERABLE`, `INVOICE`, `OTHER`; legacy `COURT_ORDER` and `EVIDENCE` ->
  `OTHER` (`documents/migrations/0003_map_legacy_categories.py`).
- Article category `RIGHTS` -> `INSIGHTS`
  (`content/migrations/0004_rename_rights_category.py`).

### Removed

- LSK/bar number, `cases_handled`, `cases_won`, and police clearance
  certificate fields on creator profiles.
- Consultant role and flows.
- Panic button (`security.PanicAlert`), legal trivia / Daily Verdict
  (`LegalTrivia`, `TriviaAttempt`), case-law precedents on workrooms.
- The `revision` (KSL bar-exam revision) and `research` (Kenya Law judgments)
  apps, the KSL exams dataset, and the Tausi API integration.
- The legal knowledge base used by the AI assistant; it is now a creative
  project-scoping assistant, and AI document review targets creative
  contracts and briefs.

### URLs

| Legacy | Current |
|---|---|
| `/lawyers/...`, `/advocates/...` | `/creators/...` (no aliases kept) |
| `/law-firms/...` | `/agencies/...` (no redirects kept) |
| `/advocate/register|login|profile-setup/` | `/creator/register|login|profile-setup/` |
| advocate availability / earnings | `/creator/availability/`, `/creator/earnings/` |
| `/case-rooms/...` | `/workrooms/...` |
| WakiliHub feed | SkillHub `/skill-hub/` |
| `/media/lawyers/documents/...` | `/media/creators/documents/...` (also serves files stored under the legacy `lawyers/documents/` prefix) |

### Platform

Python 3.14 (Docker `python:3.14-slim-bookworm`, CI 3.14) and Django 6.1.

## Infrastructure renames

Infrastructure identifiers were also moved off the WakiliPlus names:

| Before | After |
|---|---|
| GHCR image `ghcr.io/<owner>/wakiliplus` | `ghcr.io/<owner>/ujuzi-space` |
| `WAKILIPLUS_IMAGE` (compose.vps.yml) | `UJUZI_IMAGE` |
| Local/CI Postgres `wakili` / `wakili_pass` / `wakili_db` | `ujuzi` / `ujuzi_pass` / `ujuzi_db` |
| Docker container/network names `wakili_*` | `ujuzi_*` |
| Backup files `wakiliplus_db.dump`, `wakiliplus_db.json`, `wakiliplus_media.tar.gz` | `ujuzi_db.dump`, `ujuzi_db.json`, `ujuzi_media.tar.gz` |
| Default backup dir `/var/backups/wakiliplus`, deploy paths `/srv/wakiliplus`, `/opt/wakiliplus` | `/var/backups/ujuzi-space`, `/srv/ujuzi-space`, `/opt/ujuzi-space` |
| `wakiliplus.com` in `.env.production.example` | `ujuzi.space` |

Compatibility notes for existing deployments:

- The deploy workflow exports both `UJUZI_IMAGE` and `WAKILIPLUS_IMAGE`, so a VPS
  still holding the previous `compose.vps.yml` keeps deploying. Copy the new
  `compose.vps.yml` to the server when convenient.
- Images pushed before the rename remain under the old GHCR package name; roll
  back to those with `UJUZI_IMAGE=ghcr.io/<owner>/wakiliplus`.
- Do **not** change `POSTGRES_DB` / `POSTGRES_USER` / `POSTGRES_PASSWORD` in an
  existing server's `.env.vps`: Postgres only creates them on an empty volume.
  The new values in `.env.vps.example` are for new installs.
- `deploy/restore.sh` still restores older `wakiliplus_*` backup files.
- Local Docker volumes created with the old `wakili` credentials must be
  recreated (`docker compose down -v`), which deletes local Docker data only.
- The GitHub repository name used by `scripts/set_github_secrets_*` is unchanged.

## Product rules

- Use creator, client, agency, service, project, skill, and digital asset
  language everywhere.
- Verification copy must describe the actual manual staff review; do not claim
  external registry checks or professional licensing.
- Payment and payout copy must describe the provider callback, platform ledger,
  wallet, and request states. Do not claim independent escrow custody,
  guaranteed refunds, or fixed processing times unless operations and
  contracts support those claims.
- Asset purchase completion must lock the purchase and commit the entitlement,
  sales counter, and seller notification in one transaction. Every payment
  entry point must use that same transition.
- Callback requests must be checked against Daraja using the merchant's API
  credentials; a provider-status outage must leave the payment retryable.
