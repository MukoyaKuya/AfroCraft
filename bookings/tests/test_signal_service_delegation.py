"""Regression tests ensuring bookings signal handlers stay thin adapters."""

from unittest.mock import patch

from django.test import SimpleTestCase

from bookings import signals


class BookingSignalDelegationTests(SimpleTestCase):
    def test_notify_creator_on_booking_delegates_to_service(self):
        instance = object()
        with patch("bookings.signals.signal_handlers.handle_appointment_created") as mocked:
            signals.notify_creator_on_booking(sender=None, instance=instance, created=True)
        mocked.assert_called_once_with(appointment=instance, created=True)
