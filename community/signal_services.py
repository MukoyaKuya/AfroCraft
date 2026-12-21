"""Community domain services for signal-triggered side effects."""

from django.urls import reverse

from community.gamification import check_community_badges
from community.models import Notification
from community.notifications import push_notification


def handle_answer_posted(*, answer, created):
    """Notify question author and evaluate community badges for new answers."""
    if not created:
        return

    question = answer.question
    if answer.author != question.author:
        Notification.objects.create(
            recipient=question.author,
            title="New Answer",
            message=f"{answer.author.get_full_name() or answer.author.username} answered your question: {question.title}",
            link=reverse("question_detail", args=[question.pk]),
        )
    check_community_badges(answer.author)


def handle_notification_created(*, notification, created):
    """Push newly-created notifications through the realtime path."""
    if not created:
        return
    push_notification(notification)
