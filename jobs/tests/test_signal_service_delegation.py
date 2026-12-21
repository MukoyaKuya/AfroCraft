"""Regression tests ensuring jobs signal handlers stay thin adapters."""

from unittest.mock import patch

from django.test import SimpleTestCase

from jobs import signals


class JobsSignalDelegationTests(SimpleTestCase):
    def test_notify_client_on_proposal_delegates_to_service(self):
        instance = object()
        with patch("jobs.signals.signal_services.handle_job_proposal_created") as mocked:
            signals.notify_client_on_proposal(sender=None, instance=instance, created=True)
        mocked.assert_called_once_with(proposal=instance, created=True)
