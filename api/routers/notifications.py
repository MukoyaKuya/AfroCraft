from django.shortcuts import get_object_or_404
from ninja import Router
from ninja.pagination import LimitOffsetPagination, paginate

from api.audit import NOTIFICATION_LISTED, NOTIFICATION_READ, audit
from api.auth import JWTAuth
from api.schemas import NotificationOutput
from community.models import Notification

router = Router(auth=JWTAuth())


@router.get("/", response=list[NotificationOutput])
@paginate(LimitOffsetPagination)
def list_notifications(request):
    """Retrieve all notifications for the authenticated user."""
    user = request.auth
    queryset = Notification.objects.filter(recipient=user).order_by("-created_at")

    audit(request, NOTIFICATION_LISTED, "Notification", "bulk",
          details={"total": queryset.count()})
    return queryset


@router.patch("/{int:notification_id}/read/", response=NotificationOutput)
def mark_as_read(request, notification_id: int):
    """Mark a specific notification as read."""
    user = request.auth
    notif = get_object_or_404(Notification, id=notification_id, recipient=user)
    notif.is_read = True
    notif.save(update_fields=["is_read"])

    audit(request, NOTIFICATION_READ, "Notification", notification_id,
          details={"user_id": user.id})

    return {
        "id": notif.id,
        "title": notif.title,
        "message": notif.message,
        "link": notif.link,
        "is_read": notif.is_read,
        "created_at": notif.created_at,
    }
