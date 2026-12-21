from django.db.models import Q

from messaging.models import Message
from users.models import User

PROFESSIONAL_ROLES = {User.Role.CREATOR}


def can_message_user(sender, recipient) -> bool:
    if not sender or not recipient:
        return False
    if not getattr(sender, "is_authenticated", False):
        return False
    if sender.pk == recipient.pk:
        return False
    if sender.is_staff or sender.is_superuser:
        return True

    if _has_existing_conversation(sender, recipient):
        return True

    if sender.role == User.Role.CLIENT and recipient.role in PROFESSIONAL_ROLES:
        return _is_public_verified_professional(recipient)

    return (
        _has_shared_appointment(sender, recipient)
        or _has_shared_workroom(sender, recipient)
        or _has_shared_job_relationship(sender, recipient)
    )


def _has_existing_conversation(sender, recipient) -> bool:
    return Message.objects.filter(
        Q(sender=sender, recipient=recipient) | Q(sender=recipient, recipient=sender)
    ).exists()


def _is_public_verified_professional(user) -> bool:
    profile = getattr(user, "creator_profile", None)
    return bool(profile and profile.is_verified)


def _has_shared_appointment(sender, recipient) -> bool:
    from bookings.models import Appointment

    return Appointment.objects.filter(
        Q(client=sender, creator__user=recipient) | Q(client=recipient, creator__user=sender)
    ).exists()


def _has_shared_workroom(sender, recipient) -> bool:
    from workrooms.models import WorkRoom

    return WorkRoom.objects.filter(
        Q(client=sender, creator=recipient) | Q(client=recipient, creator=sender)
    ).exists()


def _has_shared_job_relationship(sender, recipient) -> bool:
    from jobs.models import JobProposal, Job

    assigned_job = Job.objects.filter(
        Q(client=sender, assigned_to=recipient) | Q(client=recipient, assigned_to=sender)
    ).exists()
    if assigned_job:
        return True

    return JobProposal.objects.filter(
        Q(job__client=sender, professional=recipient) | Q(job__client=recipient, professional=sender)
    ).exists()
