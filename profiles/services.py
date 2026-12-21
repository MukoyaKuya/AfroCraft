"""Profiles domain services for signal-triggered side effects."""

import logging

from django.core.cache import cache
from django.urls import reverse

from community.gamification import check_experience_badges, check_reputation_badges
from community.notifications import create_notification
from profiles.selectors import (
    DIRECTORY_CACHE_VERSION_KEY,
    AGENCY_CACHE_VERSION_KEY,
    SERVICE_DISCOVERY_COUNTS_CACHE_KEY,
)

logger = logging.getLogger(__name__)


def handle_recommendation_changed(*, recommendation):
    """Recalculate rating when a recommendation is changed."""
    if recommendation.creator:
        recommendation.creator.recalculate_rating()


def handle_review_changed(*, review):
    """Recalculate rating when an appointment review is changed."""
    if review.appointment and review.appointment.creator:
        review.appointment.creator.recalculate_rating()


def handle_recommendation_posted(*, recommendation, created):
    """Notify creator and evaluate badges for new recommendations."""
    if not created:
        return

    creator_user = recommendation.creator.user
    client_name = recommendation.client.get_full_name() or recommendation.client.username

    if recommendation.client_id != creator_user.id:
        create_notification(
            recipient=creator_user,
            title="New Recommendation",
            message=f"{client_name} recommended your creator profile.",
            link=reverse("creator_detail", args=[recommendation.creator.pk]),
        )

    check_reputation_badges(creator_user)


def invalidate_agency_directory_cache():
    """Invalidate agency directory cache via monotonic version bump."""
    try:
        cache.incr(AGENCY_CACHE_VERSION_KEY)
    except ValueError:
        cache.set(AGENCY_CACHE_VERSION_KEY, 2, timeout=None)
    logger.debug("Invalidated agency cache after Agency change")


def invalidate_creator_directory_cache():
    """Invalidate creator directory and discovery-count caches."""
    try:
        cache.incr(DIRECTORY_CACHE_VERSION_KEY)
    except ValueError:
        cache.set(DIRECTORY_CACHE_VERSION_KEY, 2, timeout=None)
    cache.delete(SERVICE_DISCOVERY_COUNTS_CACHE_KEY)
    logger.debug("Invalidated creator directory cache after CreatorProfile change")


def handle_profile_updated(*, profile):
    """Evaluate profile-derived badges after a creator profile changes."""
    check_experience_badges(profile.user)
