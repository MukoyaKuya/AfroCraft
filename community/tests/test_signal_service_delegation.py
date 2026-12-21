"""Regression tests ensuring community signal handlers stay thin adapters."""

from unittest.mock import patch

from django.test import SimpleTestCase

from community import signals


class CommunitySignalDelegationTests(SimpleTestCase):
    def test_on_answer_posted_delegates_to_service(self):
        instance = object()
        with patch("community.signals.signal_services.handle_answer_posted") as mocked:
            signals.on_answer_posted(sender=None, instance=instance, created=True)
        mocked.assert_called_once_with(answer=instance, created=True)

    def test_on_notification_created_delegates_to_service(self):
        instance = object()
        with patch("community.signals.signal_services.handle_notification_created") as mocked:
            signals.on_notification_created(sender=None, instance=instance, created=True)
        mocked.assert_called_once_with(notification=instance, created=True)
