from pathlib import Path
from uuid import uuid4

from django.core.exceptions import ValidationError
from django.db import transaction

from community.gamification import check_community_badges
from community.models import Answer, Question, SavedQuestion
from community.notifications import create_notification
from community.validators import validate_image_file

from .selectors import unread_notifications_for_user


def mark_notification_read(notification):
    if not notification.is_read:
        notification.is_read = True
        notification.save(update_fields=["is_read"])
    return notification


def mark_all_notifications_read(user):
    return unread_notifications_for_user(user).update(is_read=True)


def validate_question_image(image):
    if not image:
        return None

    allowed_types = ["image/jpeg", "image/png"]
    if image.content_type not in allowed_types:
        raise ValidationError("Only JPEG and PNG images are allowed")

    validate_image_file(image)
    image.name = f"{uuid4().hex}{Path(image.name).suffix.lower()}"
    return image


def create_question_post(*, user, title, content, skill_category="", image=None, repost_id=None, on_created=None):
    question = Question.objects.create(
        author=user,
        title=title,
        content=content,
        skill_category=skill_category if skill_category else None,
        image=image if image else None,
        repost_of_id=repost_id if repost_id else None,
    )
    if on_created:
        transaction.on_commit(lambda: on_created(question))
    return question


def add_answer_to_question(*, question, user, content, parent_id=None, on_comment_count_updated=None):
    parent = None
    if parent_id:
        parent = Answer.objects.get(pk=parent_id, question=question, parent__isnull=True)

    answer = Answer.objects.create(
        question=question,
        author=user,
        content=content,
        parent=parent,
    )

    notification_recipient = parent.author if parent else question.author
    if notification_recipient != user:
        create_notification(
            recipient=notification_recipient,
            title="New Reply" if parent else "New Comment",
            message=(
                f"{user.get_full_name() or user.username} replied to your comment."
                if parent
                else f"New answer on your question: {question.title[:40]}..."
            ),
            link=f"/questions/{question.pk}/",
        )

    check_community_badges(user)
    comment_count = Answer.objects.filter(question_id=question.pk).count()
    if on_comment_count_updated:
        transaction.on_commit(lambda: on_comment_count_updated(question.pk, comment_count))

    return answer, parent, comment_count


def toggle_question_vote(*, question, user, on_like_updated=None):
    is_voted = question.votes.filter(id=user.id).exists()

    if is_voted:
        question.votes.remove(user)
        voted = False
    else:
        question.votes.add(user)
        voted = True
        if question.author_id != user.id:
            create_notification(
                recipient=question.author,
                title="New Like",
                message=f"{user.get_full_name() or user.username} liked your post: {question.title[:50]}",
                link=f"/questions/{question.pk}/",
            )

    new_count = question.votes.count()
    if on_like_updated:
        on_like_updated(question.pk, user.pk, voted, new_count)
    return voted, new_count


def toggle_saved_question(*, question, user):
    saved, created = SavedQuestion.objects.get_or_create(user=user, question=question)
    if not created:
        saved.delete()
        return False
    return True


def toggle_answer_vote(*, answer, user):
    is_voted = answer.votes.filter(id=user.id).exists()
    if is_voted:
        answer.votes.remove(user)
        return False, answer.votes.count()

    answer.votes.add(user)
    return True, answer.votes.count()


def accept_answer(*, answer, user):
    question = answer.question
    if user != question.author:
        return False, "Only the question author can accept answers"

    question.answers.filter(is_accepted=True).update(is_accepted=False)
    answer.is_accepted = True
    answer.save()

    if answer.author != question.author:
        create_notification(
            recipient=answer.author,
            title="Answer Accepted",
            message=f"Your answer was accepted on: {question.title[:50]}",
            link=f"/questions/{question.pk}/",
        )

    check_community_badges(answer.author)
    return True, None


def repost_question(*, original_question, user, on_created=None):
    spread = Question.objects.create(
        author=user,
        title=original_question.title,
        content=original_question.content,
        skill_category=original_question.skill_category,
        image=original_question.image,
        repost_of=original_question,
    )
    if on_created:
        transaction.on_commit(lambda: on_created(spread))

    if original_question.author != user:
        create_notification(
            recipient=original_question.author,
            title="Post Vumisha'd",
            message=f"{user.get_full_name() or user.username} vumisha'd your post: {original_question.title[:50]}",
            link=f"/questions/{original_question.pk}/",
        )

    return spread
