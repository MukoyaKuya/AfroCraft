import logging

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import cache_control

from bookings.models import Appointment
from workrooms.models import WorkNote, WorkRoom
from workrooms.selectors import (
    display_name,
    get_accessible_room_or_404,
    notes_for_room,
    other_party,
    rooms_for_user,
)
from workrooms.services import build_offline_snapshot
from community.models import Notification
from jobs.models import Job
from security.audit_service import AuditService
from users.models import User

logger = logging.getLogger(__name__)


def _clean_text(value, max_length):
    """Normalize posted text before storing external case metadata."""
    return (value or "").strip()[:max_length]


@login_required
def workroom_list_view(request):
    """List all workrooms the current user participates in."""
    return render(request, "workroom/list.html", {"rooms": rooms_for_user(request.user)})


@login_required
def workroom_detail_view(request, room_id):
    """View the full workroom with threaded notes and linked context."""
    room = get_accessible_room_or_404(request.user, room_id)

    return render(
        request,
        "workroom/detail.html",
        {
            "room": room,
            "notes": notes_for_room(room),
            "is_client": request.user == room.client,
            "is_creator": request.user == room.creator,
        },
    )


@login_required
def add_work_note_view(request, room_id):
    """Add a note/comment to a workroom."""
    if request.method != "POST":
        return redirect("workroom_detail", room_id=room_id)

    room = get_accessible_room_or_404(request.user, room_id)

    if room.status == WorkRoom.Status.CLOSED:
        messages.error(request, "This workroom is closed and no longer accepts notes.")
        return redirect("workroom_detail", room_id=room_id)

    content = request.POST.get("content", "").strip()
    if not content:
        messages.error(request, "Note cannot be empty.")
    elif len(content) > 10000:
        messages.error(request, "Note too long (max 10,000 characters).")
    else:
        note = WorkNote.objects.create(
            room=room,
            author=request.user,
            content=content,
        )
        AuditService.log_resource_event(
            request=request,
            event_type="work_note_added",
            resource_type="WorkRoom",
            resource_id=room.id,
            details={"note_id": note.id},
            severity="medium",
        )
        room.save(update_fields=["updated_at"])

        recipient = other_party(request.user, room)
        Notification.objects.create(
            recipient=recipient,
            title="New Case Note",
            message=f"{display_name(request.user)} added a note to '{room.title}'.",
            link=f"/workrooms/{room.pk}/",
        )

    return redirect("workroom_detail", room_id=room_id)


@login_required
def create_workroom_view(request):
    """
    Create a new workroom.

    Creators can create rooms linked to a job or appointment. Clients can
    request a room from their job/appointment view.
    """
    if request.method != "POST":
        return redirect("workroom_list")

    user = request.user
    title = request.POST.get("title", "").strip()
    other_user_id = request.POST.get("other_user_id")
    job_id = request.POST.get("job_id")
    appointment_id = request.POST.get("appointment_id")

    if not title or not other_user_id:
        messages.error(request, "Title and other participant are required.")
        return redirect("workroom_list")

    selected_user = get_object_or_404(User, pk=other_user_id)

    if user.role == User.Role.CLIENT:
        client, creator = user, selected_user
        if not creator.is_creator:
            messages.error(request, "Workrooms must be shared with a creator.")
            return redirect("workroom_list")
    elif user.is_creator and selected_user.role == User.Role.CLIENT:
        client, creator = selected_user, user
    else:
        messages.error(request, "Workrooms must include one client and one creator.")
        return redirect("workroom_list")

    job = None
    if job_id:
        job = Job.objects.select_related("client", "assigned_to").filter(pk=job_id).first()
        if not job or job.client != client or (job.assigned_to and job.assigned_to != creator):
            messages.error(request, "The selected job does not match these workroom participants.")
            return redirect("workroom_list")
        if request.user != client and job.assigned_to != creator:
            messages.error(request, "Only the assigned professional can open a room for this job.")
            return redirect("workroom_list")

    appointment = None
    if appointment_id:
        appointment = Appointment.objects.select_related("client", "creator__user").filter(pk=appointment_id).first()
        if not appointment or appointment.client != client or appointment.creator.user != creator:
            messages.error(request, "The selected appointment does not match these workroom participants.")
            return redirect("workroom_list")

    existing = WorkRoom.objects.filter(
        client=client,
        creator=creator,
        title=title,
        status=WorkRoom.Status.ACTIVE,
    ).first()
    if not existing and job:
        existing = WorkRoom.objects.filter(
            client=client,
            creator=creator,
            job=job,
            status=WorkRoom.Status.ACTIVE,
        ).first()
    if not existing and appointment:
        existing = WorkRoom.objects.filter(
            client=client,
            creator=creator,
            appointment=appointment,
            status=WorkRoom.Status.ACTIVE,
        ).first()
    if existing:
        messages.info(request, "A workroom for this matter already exists.")
        return redirect("workroom_detail", room_id=existing.pk)

    room = WorkRoom.objects.create(
        client=client,
        creator=creator,
        title=title,
        job=job,
        appointment=appointment,
    )
    AuditService.log_resource_event(
        request=request,
        event_type="workroom_created",
        resource_type="WorkRoom",
        resource_id=room.id,
        details={
            "client_id": client.id,
            "creator_id": creator.id,
            "job_id": job.id if job else None,
            "appointment_id": appointment.id if appointment else None,
        },
        severity="medium",
    )

    Notification.objects.create(
        recipient=selected_user,
        title="New WorkRoom",
        message=f"{display_name(user)} opened a workroom: '{title}'.",
        link=f"/workrooms/{room.pk}/",
    )

    messages.success(request, f"Workroom '{title}' created successfully.")
    return redirect("workroom_detail", room_id=room.pk)


@login_required
def close_workroom_view(request, room_id):
    """Close a workroom. Only the creator can close."""
    if request.method != "POST":
        return redirect("workroom_detail", room_id=room_id)

    room = get_accessible_room_or_404(request.user, room_id)

    if request.user != room.creator:
        messages.error(request, "Only the creator can close a workroom.")
        return redirect("workroom_detail", room_id=room_id)

    room.status = WorkRoom.Status.CLOSED
    room.save(update_fields=["status", "updated_at"])
    AuditService.log_resource_event(
        request=request,
        event_type="workroom_closed",
        resource_type="WorkRoom",
        resource_id=room.id,
        details={"client_id": room.client_id, "creator_id": room.creator_id},
        severity="medium",
    )
    messages.success(request, "Workroom closed and archived.")
    return redirect("workroom_list")


@login_required
def workroom_consulting_room_view(request, room_id):
    """Render the WebRTC native consultation page for a given workroom."""
    room = get_accessible_room_or_404(request.user, room_id)

    return render(
        request,
        "workroom/consulting_room.html",
        {
            "room": room,
            "other_party": other_party(request.user, room),
            "is_client": request.user == room.client,
            "is_creator": request.user == room.creator,
        },
    )


@cache_control(private=True, max_age=0, must_revalidate=True)
def workroom_offline_snapshot_view(request, room_id):
    """
    Return a permission-checked workroom snapshot for explicit offline use.

    The service worker may cache this response locally for the logged-in
    browser session; never expose raw document files through this endpoint.
    """
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Authentication required"}, status=401)

    room = get_accessible_room_or_404(request.user, room_id)
    response = JsonResponse(build_offline_snapshot(room, request.user))
    response["X-Ujuzi-Offline-Snapshot"] = "workroom"
    return response
