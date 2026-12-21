from datetime import datetime

from django.utils import timezone
from ninja import Router, Schema
from ninja.pagination import LimitOffsetPagination, paginate

from api.audit import AUDIT_TRAIL_VIEWED, audit
from api.auth import JWTAuth
from security.models import AuditLog

router = Router(auth=JWTAuth())

class AuditLogEntryOut(Schema):
    id: int
    action: str
    resource_type: str
    resource_id: str
    details: dict
    ip_address: str
    timestamp: datetime


# ── Endpoints ─────────────────────────────────────────────────────────────


@router.get("/", response=list[AuditLogEntryOut])
@paginate(LimitOffsetPagination)
def list_audit_log(request):
    """Return the most recent audit log entries for the authenticated user."""
    user = request.auth
    requested_at = timezone.now()
    qs = AuditLog.objects.filter(user=user, timestamp__lt=requested_at).order_by("-timestamp", "-id")

    audit(request, AUDIT_TRAIL_VIEWED, "AuditLog", user.id,
          details={"entries_count": qs.count()})

    return qs
