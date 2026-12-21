"""
Signals for the profiles app.

Extracted from core/signals.py during domain decomposition.
"""

from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from profiles import services as profile_signal_services
from profiles.models import Agency, ClientRecommendation, CreatorProfile, Review


@receiver([post_save, post_delete], sender=ClientRecommendation)
def on_recommendation_changed(sender, instance, **kwargs):
    """Recalculate creator rating when a recommendation is added, updated, or removed."""
    profile_signal_services.handle_recommendation_changed(recommendation=instance)


@receiver([post_save, post_delete], sender=Review)
def on_review_changed(sender, instance, **kwargs):
    """Recalculate creator rating when an appointment review is added, updated, or removed."""
    profile_signal_services.handle_review_changed(review=instance)


@receiver(post_save, sender=ClientRecommendation)
def on_recommendation_posted(sender, instance, created, **kwargs):
    """Notify a creator and check badges when a recommendation is received."""
    profile_signal_services.handle_recommendation_posted(
        recommendation=instance,
        created=created,
    )


@receiver([post_save, post_delete], sender=Agency)
def invalidate_agency_cache(sender, **kwargs):
    """
    Invalidate the template-fragment cache for the agencies directory page.

    Increments ``AGENCY_CACHE_VERSION_KEY`` so existing ``agency:grid:*``
    cache entries become stale on the next request.
    """
    profile_signal_services.invalidate_agency_directory_cache()


@receiver([post_save, post_delete], sender=CreatorProfile)
def invalidate_creator_directory_cache(sender, **kwargs):
    """
    Invalidate the template-fragment cache for the creator directory page.

    Increments a version counter so that all existing ``creator_dir:grid:*``
    cache entries become stale on the next request (the version is part of
    the cache key computed by ``_compute_directory_cache_key``).

    Also deletes the ``get_service_discovery_counts`` result so the services
    landing page reflects the new profile state on the next load.
    """
    profile_signal_services.invalidate_creator_directory_cache()


@receiver(post_save, sender=CreatorProfile)
def on_profile_updated(sender, instance, created, **kwargs):
    """Check for experience badges when a creator profile is saved."""
    profile_signal_services.handle_profile_updated(profile=instance)
