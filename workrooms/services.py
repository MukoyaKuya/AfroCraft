import logging

from django.db import transaction
from django.utils import timezone

from community.models import Notification
from jobs.models import Job
from security.audit_service import AuditService
from workrooms.models import WorkRoom
from workrooms.selectors import display_name, notes_for_room

logger = logging.getLogger(__name__)

OFFLINE_SNAPSHOT_SCHEMA_VERSION = 1


def _iso(value):
    return value.isoformat() if value else None


def build_offline_snapshot(room, user):
    """
    Build the minimal workroom payload that can be cached by a logged-in
    participant. Raw document files are intentionally excluded.
    """
    notes = [
        {
            "id": note.id,
            "author": {
                "id": note.author_id,
                "name": display_name(note.author),
            },
            "content": note.content,
            "created_at": _iso(note.created_at),
            "updated_at": _iso(note.updated_at),
        }
        for note in notes_for_room(room)
    ]

    appointment = None
    if room.appointment_id:
        appointment = {
            "id": room.appointment_id,
            "date": _iso(room.appointment.date),
            "time": _iso(room.appointment.time),
            "status": room.appointment.status,
        }

    job = None
    if room.job_id:
        job = {
            "id": room.job_id,
            "title": room.job.title,
            "status": room.job.status,
        }

    return {
        "schema_version": OFFLINE_SNAPSHOT_SCHEMA_VERSION,
        "generated_at": timezone.now().isoformat(),
        "viewer": {
            "id": user.id,
            "role": user.role,
        },
        "room": {
            "id": room.id,
            "title": room.title,
            "status": room.status,
            "created_at": _iso(room.created_at),
            "updated_at": _iso(room.updated_at),
            "client": {
                "id": room.client_id,
                "name": display_name(room.client),
            },
            "creator": {
                "id": room.creator_id,
                "name": display_name(room.creator),
            },
            "job": job,
            "appointment": appointment,
        },
        "notes": notes,
    }


def ensure_workroom_for_job(job, *, request=None, notify: bool = True):
    """
    Ensure an ACTIVE WorkRoom exists for a hired job.
    Returns the room, or None if the job has no assigned professional.
    """
    if not job.assigned_to_id:
        logger.warning("ensure_workroom_for_job skipped job_id=%s (no assigned_to)", job.pk)
        return None

    with transaction.atomic():
        locked_job = Job.objects.select_for_update().filter(pk=job.pk).first()
        if not locked_job or not locked_job.assigned_to_id:
            logger.warning("ensure_workroom_for_job skipped job_id=%s (no assigned_to)", job.pk)
            return None

        existing = WorkRoom.objects.filter(
            job=locked_job, status=WorkRoom.Status.ACTIVE
        ).first()
        if existing:
            return existing

        title = (locked_job.title or "Workroom")[:200]
        room = WorkRoom.objects.create(
            client=locked_job.client,
            creator=locked_job.assigned_to,
            title=title,
            job=locked_job,
            status=WorkRoom.Status.ACTIVE,
        )

    if request is not None:
        AuditService.log_resource_event(
            request=request,
            event_type="workroom_created",
            resource_type="WorkRoom",
            resource_id=room.id,
            details={
                "client_id": room.client_id,
                "creator_id": room.creator_id,
                "job_id": job.id,
                "source": "job_accept",
            },
            severity="medium",
        )

    if notify:
        link = f"/workrooms/{room.pk}/"
        for recipient in (room.client, room.creator):
            Notification.objects.create(
                recipient=recipient,
                title="WorkRoom Opened",
                message=f'A workroom is ready for "{room.title}".',
                link=link,
            )

    return room
