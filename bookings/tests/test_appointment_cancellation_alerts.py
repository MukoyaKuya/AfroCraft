from datetime import time, timedelta
from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from bookings.models import Appointment
from community.models import Notification
from profiles.models import CreatorProfile
from users.models import User


class FakeChannelLayer:
    def __init__(self):
        self.sent = []

    async def group_send(self, group, message):
        self.sent.append((group, message))


class AppointmentCancellationAlertTests(TestCase):
    def setUp(self):
        self.creator_user = User.objects.create_user(
            username="cancel_adv",
            email="cancel-adv@example.com",
            password="StrongPass123!",
            role=User.Role.CREATOR,
            first_name="Amos",
            last_name="Murungi",
            is_email_verified=True,
        )
        self.profile = CreatorProfile.objects.create(
            user=self.creator_user,
            skill_category=CreatorProfile.Skill.GRAPHIC_DESIGN,
            city=CreatorProfile.County.NAIROBI,
            is_verified=True,
            hourly_rate=Decimal("5000.00"),
        )
        self.client_user = User.objects.create_user(
            username="cancel_cli",
            email="cancel-cli@example.com",
            password="StrongPass123!",
            role=User.Role.CLIENT,
            first_name="Lorna",
            last_name="Mbarire",
            is_email_verified=True,
        )
        self.appointment = Appointment.objects.create(
            client=self.client_user,
            creator=self.profile,
            date=timezone.localdate() + timedelta(days=3),
            time=time(10, 0),
            status=Appointment.Status.CONFIRMED,
        )

    @patch("channels.layers.get_channel_layer", return_value=FakeChannelLayer())
    @patch("bookings.views_appointments.EmailService.send_appointment_cancelled")
    def test_client_cancel_notifies_creator_in_app(self, mock_email, _mock_channel):
        self.client.force_login(self.client_user)

        response = self.client.post(
            reverse("delete_appointment", args=[self.appointment.pk]),
        )

        self.assertEqual(response.status_code, 302)
        self.appointment.refresh_from_db()
        self.assertEqual(self.appointment.status, Appointment.Status.CANCELLED)

        note = Notification.objects.filter(
            recipient=self.creator_user,
            title="Appointment Cancelled",
        ).first()
        self.assertIsNotNone(note)
        self.assertIn("Lorna", note.message)
        self.assertIn(str(self.appointment.pk), note.link)
        mock_email.assert_called_once()
        self.assertEqual(mock_email.call_args.kwargs.get("cancelled_by"), "client")

    @patch("channels.layers.get_channel_layer", return_value=FakeChannelLayer())
    @patch("bookings.views_appointments.EmailService.send_appointment_cancelled")
    def test_creator_cancel_notifies_client_in_app(self, mock_email, _mock_channel):
        self.client.force_login(self.creator_user)

        response = self.client.post(
            reverse("creator_cancel_appointment", args=[self.appointment.pk]),
        )

        self.assertEqual(response.status_code, 302)
        self.appointment.refresh_from_db()
        self.assertEqual(self.appointment.status, Appointment.Status.CANCELLED)
        note = Notification.objects.filter(
            recipient=self.client_user,
            title="Appointment Cancelled",
        ).first()
        self.assertIsNotNone(note)
        self.assertIn("Amos", note.message)
        mock_email.assert_called_once()
        self.assertEqual(mock_email.call_args.kwargs.get("cancelled_by"), "creator")
