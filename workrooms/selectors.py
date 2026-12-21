from django.db.models import Count, Q
from django.shortcuts import get_object_or_404

from workrooms.models import WorkRoom


def can_access_room(user, room):
    """Return whether the user is one of the workroom participants."""
    return user.is_authenticated and (user == room.client or user == room.creator)


def get_accessible_room_or_404(user, room_id):
    room = get_object_or_404(
        WorkRoom.objects.select_related(
            "client",
            "creator",
            "job",
            "appointment",
            "appointment__creator",
            "appointment__creator__user",
        ),
        pk=room_id,
    )
    if not can_access_room(user, room):
        from django.http import Http404

        raise Http404("Workroom not found.")
    return room


def rooms_for_user(user):
    return (
        WorkRoom.objects.filter(Q(client=user) | Q(creator=user))
        .select_related("client", "creator")
        .annotate(
            notes_count=Count("notes", distinct=True),
        )
        .order_by("-updated_at")
    )


def notes_for_room(room):
    return room.notes.select_related("author").order_by("created_at")


def active_workroom_for_job(job):
    return WorkRoom.objects.filter(job=job, status=WorkRoom.Status.ACTIVE).first()


def display_name(user):
    return user.get_full_name() or user.username


def other_party(user, room):
    return room.creator if user == room.client else room.client
