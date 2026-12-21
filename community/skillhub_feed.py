import logging

from channels.layers import get_channel_layer
from django.utils import timezone

from common.realtime import send_group_event

logger = logging.getLogger(__name__)

SKILLHUB_FEED_GROUP = "skillhub_feed"


def push_hub_post_created(question):
    """
    Broadcast a lightweight event when a SkillHub post is created.
    Clients fetch the rendered post with their own session so per-user controls stay correct.
    """
    channel_layer = get_channel_layer()
    return send_group_event(
        channel_layer=channel_layer,
        group_name=SKILLHUB_FEED_GROUP,
        event={
            "type": "hub.post.created",
            "id": question.id,
            "author_id": question.author_id,
            "skill_category": question.skill_category or "",
            "is_repost": bool(question.repost_of_id),
            "created_at": timezone.localtime(question.created_at).isoformat(),
        },
        event_name="hub.post.created",
        object_id=question.id,
    )


def push_hub_post_like_updated(question_id, voter_id, voted, like_count):
    """Broadcast the authoritative like state after a post vote changes."""
    channel_layer = get_channel_layer()
    return send_group_event(
        channel_layer=channel_layer,
        group_name=SKILLHUB_FEED_GROUP,
        event={
            "type": "hub.post.like.updated",
            "id": question_id,
            "voter_id": voter_id,
            "voted": bool(voted),
            "like_count": like_count,
        },
        event_name="hub.post.like.updated",
        object_id=question_id,
    )


def push_hub_post_comment_updated(question_id, comment_count):
    """Broadcast the authoritative comment count after comments change."""
    channel_layer = get_channel_layer()
    return send_group_event(
        channel_layer=channel_layer,
        group_name=SKILLHUB_FEED_GROUP,
        event={
            "type": "hub.post.comment.updated",
            "id": question_id,
            "comment_count": comment_count,
        },
        event_name="hub.post.comment.updated",
        object_id=question_id,
    )
