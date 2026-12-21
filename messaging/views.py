import logging

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render

from users.models import User

from .permissions import can_message_user
from .selectors import conversation_messages, get_conversations_list, mark_conversation_read
from .services import broadcast_chat_message, create_chat_message, create_message_notification

logger = logging.getLogger(__name__)


@login_required
def inbox_view(request):
    return render(
        request,
        "messaging/inbox.html",
        {"conversations": get_conversations_list(request.user)},
    )


@login_required
def conversation_view(request, user_id):
    partner = get_object_or_404(User, pk=user_id)
    user = request.user
    if not can_message_user(user, partner):
        raise PermissionDenied("You are not allowed to view this conversation.")

    chat_messages = conversation_messages(user, partner)
    mark_conversation_read(user=user, partner=partner)
    conversations = get_conversations_list(user)

    return render(
        request,
        "messaging/conversation.html",
        {
            "partner": partner,
            "chat_messages": chat_messages,
            "conversations": conversations,
        },
    )


@login_required
def send_message_view(request, user_id):
    if request.method != "POST":
        return redirect("inbox")

    recipient = get_object_or_404(User, pk=user_id)
    content = request.POST.get("content", "").strip()
    is_ajax = request.headers.get("X-Requested-With") == "XMLHttpRequest"

    if content:
        try:
            msg = create_chat_message(request.user, recipient, content)
            logger.info("Message %s sent from %s to %s", msg.id, request.user.id, recipient.id)

            def push_live_updates():
                broadcast_chat_message(msg)
                try:
                    create_message_notification(msg)
                except Exception as exc:
                    logger.error("Failed to create notification for msg %s: %s", msg.id, exc)

            transaction.on_commit(push_live_updates)

            if is_ajax:
                return JsonResponse({"success": True, "message_id": msg.id})
        except PermissionDenied:
            messages.error(request, "You are not allowed to message this user.")
            if is_ajax:
                return JsonResponse({"success": False, "error": "Permission denied"}, status=403)
        except Exception as exc:
            logger.error(
                "Failed to send message from %s to %s: %s",
                request.user.id,
                recipient.id,
                exc,
                exc_info=True,
            )
            messages.error(request, "Failed to send message. Please try again.")
            if is_ajax:
                return JsonResponse({"success": False, "error": "Failed to send message"}, status=500)
    else:
        messages.warning(request, "Message content cannot be empty.")
        if is_ajax:
            return JsonResponse({"success": False, "error": "Message content cannot be empty"}, status=400)

    return redirect("conversation", user_id=user_id)
