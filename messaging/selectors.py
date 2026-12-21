from django.db.models import Q

from messaging.models import Message
from users.models import User


def get_conversations_list(user):
    sent_to = Message.objects.filter(sender=user).values_list("recipient", flat=True).distinct()
    received_from = Message.objects.filter(recipient=user).values_list("sender", flat=True).distinct()
    partner_ids = set(sent_to) | set(received_from)

    if not partner_ids:
        return []

    partners = {partner.id: partner for partner in User.objects.filter(id__in=partner_ids)}
    conversations = []
    for partner_id in partner_ids:
        partner = partners.get(partner_id)
        if not partner:
            continue

        last_message = (
            Message.objects.filter(Q(sender=user, recipient=partner) | Q(sender=partner, recipient=user))
            .order_by("-created_at")
            .first()
        )
        unread_count = Message.objects.filter(
            sender=partner,
            recipient=user,
            is_read=False,
        ).count()
        conversations.append(
            {
                "partner": partner,
                "last_message": last_message,
                "unread_count": unread_count,
            }
        )

    return sorted(
        conversations,
        key=lambda conversation: (
            conversation["last_message"].created_at
            if conversation["last_message"]
            else conversation["partner"].date_joined
        ),
        reverse=True,
    )


def conversation_messages(user, partner):
    return Message.objects.filter(
        Q(sender=user, recipient=partner) | Q(sender=partner, recipient=user)
    ).order_by("created_at")


def mark_conversation_read(*, user, partner):
    return Message.objects.filter(sender=partner, recipient=user, is_read=False).update(is_read=True)
