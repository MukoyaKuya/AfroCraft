from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.db.models import Q
from django.shortcuts import get_object_or_404
from ninja import Router
from ninja.pagination import LimitOffsetPagination, paginate

from api.audit import MESSAGE_LISTED, MESSAGE_SENT, audit
from api.auth import JWTAuth
from api.errors import APIHttpError, ErrorCode
from api.ratelimit import api_rate_limit
from api.schemas import MessageInput, MessageOutput
from messaging.services import create_chat_message

User = get_user_model()
router = Router(auth=JWTAuth())


@router.get("/", response=list[MessageOutput])
@paginate(LimitOffsetPagination)
def list_messages(request, partner_id: int):
    """Retrieve conversation history with a specific partner."""
    from messaging.models import Message

    user = request.auth
    queryset = Message.objects.filter(
        Q(sender=user, recipient_id=partner_id) | Q(sender_id=partner_id, recipient=user)
    ).select_related("sender", "recipient").order_by("created_at")

    # Mark incoming messages as read
    Message.objects.filter(sender_id=partner_id, recipient=user, is_read=False).update(is_read=True)

    audit(request, MESSAGE_LISTED, "Message", "conversation",
          details={"partner_id": partner_id, "count": queryset.count()})
    return queryset


@router.post("/send/", response=MessageOutput)
@api_rate_limit(key="user", rate="20/m")
def send_message(request, payload: MessageInput):
    """Send a private message to another user.

    Authorization is enforced by ``messaging.services.create_chat_message``
    which calls ``can_message_user()``.  Direct ``Message.objects.create``
    calls are intentionally forbidden here — always go through the service.
    """
    user = request.auth
    recipient = get_object_or_404(User, id=payload.recipient_id)

    try:
        msg = create_chat_message(
            sender=user,
            recipient=recipient,
            content=payload.content,
        )
    except DjangoPermissionDenied as exc:
        raise APIHttpError(403, str(exc), error_code=ErrorCode.PERMISSION_DENIED) from exc

    # Re-fetch with select_related so schema resolvers (e.g. resolve_sender_name)
    # can access msg.sender and msg.recipient without extra queries.
    from messaging.models import Message
    msg = Message.objects.select_related("sender", "recipient").get(pk=msg.pk)

    audit(request, MESSAGE_SENT, "Message", msg.id,
          details={"recipient_id": recipient.id, "msg_len": len(payload.content)})
    return msg
