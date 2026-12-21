# Jobs-Only Case Rooms Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Auto-create a Case Room when a client accepts a job proposal, surface it on job detail and case-rooms list, and stop promising appointment-based creation.

**Architecture:** Add `ensure_case_room_for_job(job, *, request=None)` in `case_rooms.services`. Call it from `jobs.services.accept_proposal` after the job is set `IN_PROGRESS` with `assigned_to`. Pass the ACTIVE room into job detail context for an **Open case room** CTA. Update empty-state copy only (no appointment wiring).

**Tech Stack:** Django models/services, existing `Notification` + `AuditService`, templates under `templates/case_room/` and `templates/jobs/`.

**Spec:** `docs/superpowers/specs/2026-07-21-jobs-only-case-rooms-design.md`

## Global Constraints

- Case rooms are created from **jobs only** (proposal accept); never from appointments in this work.
- At most one **ACTIVE** `CaseRoom` per `LegalJob`.
- `room.client = job.client`, `room.advocate = job.assigned_to` (consultants use the same FK).
- Title = job title truncated to 200 characters.
- Prefer `case_rooms` domain service; jobs only calls it.
- Do not remove `create_case_room_view`; leave for edge/manual use.
- Follow existing notification style (`Notification.objects.create` with `title`, `message`, `link`).
- Commits only when the user asks (do not auto-commit unless instructed).

---

### Task 1: `ensure_case_room_for_job` service + unit tests

**Files:**
- Modify: `case_rooms/services.py`
- Create: `case_rooms/tests/test_ensure_case_room_for_job.py`
- Modify: (none other)

**Interfaces:**
- Consumes: `jobs.models.LegalJob` with `client`, `assigned_to`, `title`; `case_rooms.models.CaseRoom`
- Produces: `ensure_case_room_for_job(job, *, request=None, notify: bool = True) -> CaseRoom | None`

- [ ] **Step 1: Write the failing tests**

Create `case_rooms/tests/test_ensure_case_room_for_job.py`:

```python
from django.test import TestCase, RequestFactory

from case_rooms.models import CaseRoom
from case_rooms.services import ensure_case_room_for_job
from community.models import Notification
from jobs.models import LegalJob
from profiles.models import LawyerProfile
from users.models import User


class EnsureCaseRoomForJobTests(TestCase):
    def setUp(self):
        self.client_user = User.objects.create_user(
            username="cr_job_client",
            email="cr-job-client@example.com",
            password="StrongPass123!",
            role=User.Role.CLIENT,
            is_email_verified=True,
            first_name="Lorna",
        )
        self.advocate_user = User.objects.create_user(
            username="cr_job_adv",
            email="cr-job-adv@example.com",
            password="StrongPass123!",
            role=User.Role.ADVOCATE,
            is_email_verified=True,
            first_name="Amos",
        )
        LawyerProfile.objects.create(
            user=self.advocate_user,
            city=LawyerProfile.County.NAIROBI,
            practice_area=LawyerProfile.PracticeArea.CORPORATE,
        )
        self.job = LegalJob.objects.create(
            client=self.client_user,
            title="Draft shareholder agreement",
            description="Need corporate counsel.",
            job_type=LegalJob.JobType.DOCUMENT_DRAFTING,
            practice_area=LawyerProfile.PracticeArea.CORPORATE,
            county=LawyerProfile.County.NAIROBI,
            status=LegalJob.Status.IN_PROGRESS,
            assigned_to=self.advocate_user,
        )
        self.request = RequestFactory().post("/jobs/")
        self.request.user = self.client_user

    def test_creates_active_room_linked_to_job(self):
        room = ensure_case_room_for_job(self.job, request=self.request)
        self.assertIsNotNone(room)
        self.assertEqual(room.client_id, self.client_user.id)
        self.assertEqual(room.advocate_id, self.advocate_user.id)
        self.assertEqual(room.job_id, self.job.id)
        self.assertEqual(room.status, CaseRoom.Status.ACTIVE)
        self.assertEqual(room.title, self.job.title)
        self.assertIsNone(room.appointment_id)

    def test_idempotent_for_same_job(self):
        first = ensure_case_room_for_job(self.job, request=self.request)
        second = ensure_case_room_for_job(self.job, request=self.request)
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(CaseRoom.objects.filter(job=self.job, status=CaseRoom.Status.ACTIVE).count(), 1)

    def test_skips_when_no_assignee(self):
        self.job.assigned_to = None
        self.job.save(update_fields=["assigned_to"])
        self.assertIsNone(ensure_case_room_for_job(self.job, request=self.request))
        self.assertFalse(CaseRoom.objects.exists())

    def test_notifies_both_parties_on_create(self):
        room = ensure_case_room_for_job(self.job, request=self.request)
        link = f"/case-rooms/{room.pk}/"
        self.assertTrue(
            Notification.objects.filter(recipient=self.client_user, title="Case Room Opened", link=link).exists()
        )
        self.assertTrue(
            Notification.objects.filter(recipient=self.advocate_user, title="Case Room Opened", link=link).exists()
        )
```

- [ ] **Step 2: Run tests to verify they fail**

Run:

```bash
python manage.py test case_rooms.tests.test_ensure_case_room_for_job -v 2 --keepdb
```

Expected: FAIL (import / `ensure_case_room_for_job` missing).

- [ ] **Step 3: Implement `ensure_case_room_for_job`**

Append to `case_rooms/services.py` (keep existing offline snapshot helpers):

```python
import logging

from django.db import transaction

from case_rooms.models import CaseRoom
from community.models import Notification
from security.audit_service import AuditService

logger = logging.getLogger(__name__)


def ensure_case_room_for_job(job, *, request=None, notify: bool = True):
    """
    Ensure an ACTIVE CaseRoom exists for a hired job.
    Returns the room, or None if the job has no assigned professional.
    """
    if not job.assigned_to_id:
        logger.warning("ensure_case_room_for_job skipped job_id=%s (no assigned_to)", job.pk)
        return None

    title = (job.title or "Case room")[:200]

    with transaction.atomic():
        existing = (
            CaseRoom.objects.select_for_update()
            .filter(job=job, status=CaseRoom.Status.ACTIVE)
            .first()
        )
        if existing:
            return existing

        room = CaseRoom.objects.create(
            client=job.client,
            advocate=job.assigned_to,
            title=title,
            job=job,
            status=CaseRoom.Status.ACTIVE,
        )

    if request is not None:
        AuditService.log_resource_event(
            request=request,
            event_type="case_room_created",
            resource_type="CaseRoom",
            resource_id=room.id,
            details={
                "client_id": room.client_id,
                "advocate_id": room.advocate_id,
                "job_id": job.id,
                "source": "job_accept",
            },
            severity="medium",
        )

    if notify:
        link = f"/case-rooms/{room.pk}/"
        for recipient in (room.client, room.advocate):
            Notification.objects.create(
                recipient=recipient,
                title="Case Room Opened",
                message=f'A case room is ready for "{room.title}".',
                link=link,
            )

    return room
```

Place imports at top of file cleanly (merge with existing imports; do not duplicate `timezone` / selector imports).

- [ ] **Step 4: Run tests to verify they pass**

```bash
python manage.py test case_rooms.tests.test_ensure_case_room_for_job -v 2 --keepdb
```

Expected: OK (4 tests).

---

### Task 2: Wire `accept_proposal` + integration test

**Files:**
- Modify: `jobs/services.py` (`accept_proposal`)
- Modify: `jobs/tests/test_jobs_proposals.py`

**Interfaces:**
- Consumes: `case_rooms.services.ensure_case_room_for_job`
- Produces: accepting a proposal always yields an ACTIVE room for that job when `assigned_to` is set

- [ ] **Step 1: Write the failing accept integration test**

Add to `JobProposalFlowTests` in `jobs/tests/test_jobs_proposals.py`:

```python
from case_rooms.models import CaseRoom


@patch("jobs.services.EmailService.send_proposal_accepted")
def test_accept_proposal_opens_case_room(self, send_email):
    proposal = self.create_proposal(self.advocate_user)
    self.client.force_login(self.client_user)

    response = self.client.post(reverse("manage_proposal", args=[proposal.pk, "accept"]))

    proposal.refresh_from_db()
    self.job.refresh_from_db()
    self.assertRedirects(response, reverse("job_detail", args=[self.job.pk]))
    self.assertEqual(proposal.status, JobProposal.Status.ACCEPTED)
    self.assertEqual(self.job.status, LegalJob.Status.IN_PROGRESS)
    self.assertEqual(self.job.assigned_to_id, self.advocate_user.id)

    room = CaseRoom.objects.get(job=self.job, status=CaseRoom.Status.ACTIVE)
    self.assertEqual(room.client_id, self.client_user.id)
    self.assertEqual(room.advocate_id, self.advocate_user.id)
    send_email.assert_called_once_with(proposal)

    # Idempotent if accept path somehow re-enters ensure
    from case_rooms.services import ensure_case_room_for_job
    again = ensure_case_room_for_job(self.job)
    self.assertEqual(again.pk, room.pk)
```

Also add `LawyerProfile` for `advocate_user` in `setUp` if missing (proposal tests currently omit profile — create one like lifecycle tests if accept/room path needs it; room FK is User so profile is optional for this test).

- [ ] **Step 2: Run test to verify it fails**

```bash
python manage.py test jobs.tests.test_jobs_proposals.JobProposalFlowTests.test_accept_proposal_opens_case_room -v 2 --keepdb
```

Expected: FAIL (no CaseRoom created).

- [ ] **Step 3: Call ensure from `accept_proposal`**

In `jobs/services.py`, inside `accept_proposal`, after `job.save()` (and after other proposals rejected), add:

```python
from case_rooms.services import ensure_case_room_for_job

ensure_case_room_for_job(job, request=request)
```

Prefer a top-level import if the project avoids inline imports in services; match local style in `jobs/services.py`.

Keep existing proposal-accepted notification and email unchanged.

- [ ] **Step 4: Run tests**

```bash
python manage.py test jobs.tests.test_jobs_proposals -v 2 --keepdb
```

Expected: OK (including new accept/room test).

---

### Task 3: Job detail “Open case room” CTA

**Files:**
- Modify: `jobs/views/listings.py` (`job_detail_view`)
- Modify: `templates/jobs/detail.html`
- Optionally add selector helper in `case_rooms/selectors.py`: `active_case_room_for_job(job)`

**Interfaces:**
- Consumes: ACTIVE `CaseRoom` for `job`
- Produces: context key `case_room` (or `None`); template button when present and viewer is client or `assigned_to`

- [ ] **Step 1: Add selector**

In `case_rooms/selectors.py`:

```python
def active_case_room_for_job(job):
    return CaseRoom.objects.filter(job=job, status=CaseRoom.Status.ACTIVE).first()
```

(Import `CaseRoom` if not already imported.)

- [ ] **Step 2: Pass into job detail context**

In `jobs/views/listings.py` `job_detail_view`, after loading `job`:

```python
from case_rooms.selectors import active_case_room_for_job

case_room = None
if request.user == job.client or request.user == job.assigned_to:
    case_room = active_case_room_for_job(job)
```

Add `"case_room": case_room` to the context dict.

- [ ] **Step 3: Template CTA**

In `templates/jobs/detail.html`, place the button where **both** client and assigned professional can see it — immediately above the Financials / Milestones card (~line 366). Do **not** nest this only inside `{% if is_owner %}` Actions (advocates would never see it):

```django
{% if case_room %}
    {% if is_owner or user == job.assigned_to %}
    <a href="{% url 'case_room_detail' case_room.pk %}"
       class="flex items-center justify-center gap-2 w-full bg-[#0A66C2] hover:bg-[#004182] text-white font-medium py-3 rounded-xl transition-colors mb-4">
        Open case room
    </a>
    {% endif %}
{% endif %}
```

- [ ] **Step 4: Smoke-test via Django test client (optional thin test)**

Add to `jobs/tests/test_jobs_proposals.py` or a small new test:

```python
def test_job_detail_shows_case_room_link_after_accept(self):
    # accept via service or prior helper, then GET job_detail as client
    # assertContains response, "Open case room"
```

Implement with the same accept POST as Task 2, then:

```python
detail = self.client.get(reverse("job_detail", args=[self.job.pk]))
self.assertContains(detail, "Open case room")
self.assertContains(detail, reverse("case_room_detail", args=[CaseRoom.objects.get(job=self.job).pk]))
```

Run:

```bash
python manage.py test jobs.tests.test_jobs_proposals -v 2 --keepdb
```

---

### Task 4: Empty-state copy on `/case-rooms/`

**Files:**
- Modify: `templates/case_room/list.html`

- [ ] **Step 1: Replace appointment wording**

Change empty state (~lines 58–65) to:

```django
{% else %}
<div class="text-center py-24 text-gray-400">
    <div class="w-20 h-20 bg-gray-100 rounded-full flex items-center justify-center mx-auto mb-5">
        <svg class="w-10 h-10" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 21V5a2 2 0 00-2-2H7a2 2 0 00-2 2v16m14 0h2m-2 0h-5m-9 0H3m2 0h5M9 7h1m-1 4h1m4-4h1m-1 4h1m-5 10v-5a1 1 0 011-1h2a1 1 0 011 1v5m-4 0h4"/></svg>
    </div>
    <p class="font-semibold text-gray-600">No case rooms yet</p>
    <p class="text-sm text-gray-400 mt-1 max-w-sm mx-auto">
        Case rooms open when a job proposal is accepted — one private workspace per hired matter.
    </p>
    <a href="{% url 'jobs_list' %}"
       class="inline-flex mt-5 px-4 py-2 rounded-xl bg-[#0A66C2] text-white text-sm font-semibold hover:bg-[#004182] transition-colors">
        Go to Jobs
    </a>
</div>
{% endif %}
```

- [ ] **Step 2: Manual check**

Open `/case-rooms/` logged in as a client with no rooms → copy mentions jobs only, CTA works.

---

### Task 5: Regression pass

- [ ] **Step 1: Run focused suites**

```bash
python manage.py test case_rooms.tests jobs.tests.test_jobs_proposals -v 2 --keepdb
```

Expected: OK.

- [ ] **Step 2: Manual happy path**

1. Client posts job → advocate submits proposal → client accepts  
2. Both users see Case Room Opened notification  
3. `/case-rooms/` lists the room  
4. Job detail shows **Open case room**  
5. Confirm an appointment — no new case room appears

---

## Spec coverage checklist

| Spec requirement | Task |
|------------------|------|
| Auto-create on proposal accept | 2 |
| Idempotent ACTIVE room per job | 1, 2 |
| Participants client + assigned_to | 1 |
| Title from job; no appointment link | 1 |
| Notify both parties | 1 |
| Job detail Open case room | 3 |
| Empty-state jobs-only copy + CTA | 4 |
| Appointments unchanged | 4 + Task 5 manual |
| Tests | 1, 2, 3 |
