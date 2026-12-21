# Jobs-Only Case Rooms (Design)

**Date:** 2026-07-21  
**Status:** Approved  
**Product home:** WakiliPlus `case_rooms` + `jobs` apps

## 1. Goal

Make Case Rooms the **ongoing collaboration workspace for a hired job**. A room appears automatically when a client accepts a professional’s proposal. Appointments stay episodic (calendar, payment, meeting) and do **not** create case rooms.

## 2. Problem

`/case-rooms/` is empty for most users. Copy claims rooms come from “job or appointment pages,” but nothing creates rooms on accept/confirm, and those pages have no CTA. The create API exists; the job lifecycle never calls it.

## 3. Scope

### In scope (v1)

- Auto-create one `CaseRoom` when a job proposal is accepted (`jobs.services.accept_proposal`)
- Idempotent: reuse existing **ACTIVE** room for the same `job`
- Participants: job `client` + `assigned_to` (professional)
- Title derived from job title
- Notify both parties with a link to the new/existing room
- Job detail: show **Open case room** when a linked ACTIVE room exists
- Update `/case-rooms/` empty-state copy (jobs only; CTA toward jobs)
- Tests covering create-on-accept, idempotency, and participant access

### Out of scope (v1)

- Auto-create from appointments / booking confirm
- Standalone “Create case room” form on `/case-rooms/`
- Files, vault, or milestones inside the room (remain on Jobs)
- Closing/archiving rooms when a job completes (can follow later)
- Changing firm reassignment behavior (already supports existing rooms)

## 4. Product rules

| Rule | Detail |
|------|--------|
| Trigger | Client accepts a proposal → job `IN_PROGRESS` + `assigned_to` set |
| Cardinality | At most one **ACTIVE** room per job |
| Who | `room.client = job.client`, `room.advocate = job.assigned_to` |
| Title | Job title (truncated to 200 chars) |
| Link | `room.job = job`; `appointment` left null |
| Appointments | Unchanged; no room creation |
| Messaging | Existing “shared case room unlocks messaging” continues to work once rooms exist |

## 5. User-facing copy

**Empty list** (`/case-rooms/`):

- Title line stays: private collaborative workspaces for active cases
- Empty body: Case rooms open when you accept a job proposal (or when a client accepts yours)
- CTA: link to jobs list / my jobs (role-appropriate URL already in app)

**Job detail:** If linked ACTIVE room exists → primary/secondary button **Open case room** → `case_room_detail`.

## 6. Technical approach

```
accept_proposal(...)
  → set job IN_PROGRESS + assigned_to
  → ensure_case_room_for_job(job)   # new service in case_rooms
  → notify professional (existing) + notify both about case room
```

- Put creation in `case_rooms` service (e.g. `ensure_case_room_for_job(job) -> CaseRoom`) so jobs does not own CaseRoom domain logic beyond calling it
- Prefer `get_or_create` / select ACTIVE by `job` to avoid duplicates under concurrent accepts (accept is already single-writer in practice)
- Reuse existing notification + audit patterns (`case_room_created` if already used by `create_case_room_view`)
- Do not remove `create_case_room_view`; leave for admin/manual/edge cases; v1 UX path is accept-only

## 7. Success criteria

1. Accepting a proposal creates (or returns) an ACTIVE room both parties can open
2. Second accept-path / re-entry does not create a duplicate ACTIVE room for that job
3. Empty `/case-rooms/` no longer mentions appointments
4. Appointments flow unchanged (no new rooms)
5. Job detail links into the room when one exists

## 8. Risks / notes

- Professionals who are consultants use the same `advocate` FK on `CaseRoom` (existing model); keep that
- If `assigned_to` is missing after accept, skip room creation and log (should not happen if accept sets it first)
- Firm portal case-room panel becomes useful once jobs create rooms
