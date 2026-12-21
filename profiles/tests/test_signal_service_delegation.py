"""Regression tests ensuring profile signal handlers stay thin adapters."""

from unittest.mock import patch

from django.test import SimpleTestCase

from profiles import signals


class ProfileSignalDelegationTests(SimpleTestCase):
    def test_recommendation_changed_delegates_to_service(self):
        instance = object()
        with patch("profiles.signals.profile_signal_services.handle_recommendation_changed") as mocked:
            signals.on_recommendation_changed(sender=None, instance=instance)
        mocked.assert_called_once_with(recommendation=instance)

    def test_review_changed_delegates_to_service(self):
        instance = object()
        with patch("profiles.signals.profile_signal_services.handle_review_changed") as mocked:
            signals.on_review_changed(sender=None, instance=instance)
        mocked.assert_called_once_with(review=instance)

    def test_recommendation_posted_delegates_to_service(self):
        instance = object()
        with patch("profiles.signals.profile_signal_services.handle_recommendation_posted") as mocked:
            signals.on_recommendation_posted(sender=None, instance=instance, created=True)
        mocked.assert_called_once_with(recommendation=instance, created=True)

    def test_agency_cache_invalidation_delegates_to_service(self):
        with patch("profiles.signals.profile_signal_services.invalidate_agency_directory_cache") as mocked:
            signals.invalidate_agency_cache(sender=None)
        mocked.assert_called_once_with()

    def test_creator_cache_invalidation_delegates_to_service(self):
        with patch("profiles.signals.profile_signal_services.invalidate_creator_directory_cache") as mocked:
            signals.invalidate_creator_directory_cache(sender=None)
        mocked.assert_called_once_with()

    def test_profile_updated_delegates_to_service(self):
        instance = object()
        with patch("profiles.signals.profile_signal_services.handle_profile_updated") as mocked:
            signals.on_profile_updated(sender=None, instance=instance, created=False)
        mocked.assert_called_once_with(profile=instance)
