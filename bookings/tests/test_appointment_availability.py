from datetime import time, timedelta
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from bookings.models import Appointment, AvailabilitySlot
from community.models import Notification
from profiles.models import CreatorProfile
from users.models import User


class FakeChannelLayer:
    def __init__(self):
        self.sent = []

    async def group_send(self, group, message):
        self.sent.append((group, message))


class AppointmentAvailabilityTests(TestCase):
    def setUp(self):
        self.creator_user = User.objects.create_user(
            username="calendar_creator",
            email="calendar-creator@example.com",
            password="StrongPass123!",
            role=User.Role.CREATOR,
            is_email_verified=True,
        )
        self.creator = CreatorProfile.objects.create(user=self.creator_user)
        self.client_user = User.objects.create_user(
            username="calendar_client",
            email="calendar-client@example.com",
            password="StrongPass123!",
            role=User.Role.CLIENT,
            is_email_verified=True,
        )
        self.future_date = timezone.localdate() + timedelta(days=5)

    def test_creator_appointments_page_creates_thirty_minute_slots(self):
        self.client.force_login(self.creator_user)

        response = self.client.post(reverse("creator_appointments"), {
            "action": "add_availability",
            "date": self.future_date.isoformat(),
            "start_time": "09:00",
            "end_time": "10:30",
        })

        self.assertRedirects(response, reverse("creator_appointments"))
        slots = AvailabilitySlot.objects.filter(creator=self.creator, date=self.future_date)
        self.assertEqual(slots.count(), 3)
        self.assertEqual(list(slots.values_list("start_time", flat=True)), [
            time(9, 0),
            time(9, 30),
            time(10, 0),
        ])

    def test_creator_appointments_page_rejects_past_availability(self):
        self.client.force_login(self.creator_user)

        self.client.post(reverse("creator_appointments"), {
            "action": "add_availability",
            "date": (timezone.localdate() - timedelta(days=1)).isoformat(),
            "start_time": "09:00",
            "end_time": "10:00",
        })

        self.assertFalse(AvailabilitySlot.objects.filter(creator=self.creator).exists())

    def test_client_booking_calendar_marks_open_and_booked_dates(self):
        open_date = self.future_date
        booked_date = self.future_date + timedelta(days=1)
        AvailabilitySlot.objects.create(
            creator=self.creator,
            date=open_date,
            start_time=time(9, 0),
            end_time=time(9, 30),
        )
        AvailabilitySlot.objects.create(
            creator=self.creator,
            date=booked_date,
            start_time=time(10, 0),
            end_time=time(10, 30),
            is_booked=True,
        )
        self.client.force_login(self.client_user)

        response = self.client.get(reverse("book_creator", args=[self.creator.pk]))

        self.assertIn(open_date.isoformat(), response.context["events"])
        self.assertIn(booked_date.isoformat(), response.context["booked_dates"])
        self.assertContains(response, "Available")
        self.assertContains(response, "Fully booked")

    def test_appointment_detail_shows_client_avatar_and_creator_message_link(self):
        self.client_user.first_name = "Tony"
        self.client_user.last_name = "Client"
        self.client_user.save(update_fields=["first_name", "last_name"])
        appointment = Appointment.objects.create(
            client=self.client_user,
            creator=self.creator,
            date=self.future_date,
            time=time(10, 0),
            status=Appointment.Status.CONFIRMED,
        )
        detail_url = reverse("appointment_detail", args=[appointment.pk])
        conversation_url = reverse("conversation", args=[self.client_user.pk])

        self.client.force_login(self.creator_user)
        response = self.client.get(detail_url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'alt="Tony Client"')
        self.assertContains(response, conversation_url)
        self.assertContains(response, "Message Client")

        self.client.force_login(self.client_user)
        response = self.client.get(detail_url)

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "Message Client")

    def test_booking_notifies_creator_in_realtime(self):
        layer = FakeChannelLayer()
        self.client_user.first_name = "Tony"
        self.client_user.last_name = "Client"
        self.client_user.save(update_fields=["first_name", "last_name"])

        with patch("community.notifications.get_channel_layer", return_value=layer):
            Appointment.objects.create(
                client=self.client_user,
                creator=self.creator,
                date=self.future_date,
                time=time(10, 0),
                status=Appointment.Status.PENDING,
            )

        notification = Notification.objects.get(recipient=self.creator_user)
        self.assertEqual(notification.title, "New Appointment Booked")
        self.assertIn("Tony Client", notification.message)
        self.assertEqual(notification.link, reverse("creator_appointments"))
        self.assertEqual(layer.sent[0][0], f"notifications_{self.creator_user.pk}")
        self.assertEqual(layer.sent[0][1]["id"], notification.id)

    def test_accept_booking_notifies_client_in_realtime(self):
        layer = FakeChannelLayer()
        self.creator_user.first_name = "Alice"
        self.creator_user.last_name = "Creator"
        self.creator_user.save(update_fields=["first_name", "last_name"])
        appointment = Appointment.objects.create(
            client=self.client_user,
            creator=self.creator,
            date=self.future_date,
            time=time(10, 0),
            status=Appointment.Status.PENDING,
        )

        self.client.force_login(self.creator_user)
        with patch("community.notifications.get_channel_layer", return_value=layer), self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(reverse("creator_accept_appointment", args=[appointment.pk]))

        self.assertRedirects(response, reverse("appointment_detail", args=[appointment.pk]))
        appointment.refresh_from_db()
        self.assertEqual(appointment.status, Appointment.Status.CONFIRMED)
        notification = Notification.objects.get(recipient=self.client_user, title="Appointment Accepted")
        self.assertIn("Alice Creator", notification.message)
        self.assertEqual(notification.link, f"/appointments/{appointment.pk}/detail/")
        self.assertEqual(layer.sent[0][0], f"notifications_{self.client_user.pk}")
        self.assertEqual(layer.sent[0][1]["id"], notification.id)

    def test_mark_complete_notifies_client_in_realtime(self):
        layer = FakeChannelLayer()
        appointment = Appointment.objects.create(
            client=self.client_user,
            creator=self.creator,
            date=self.future_date,
            time=time(10, 0),
            status=Appointment.Status.CONFIRMED,
        )

        self.client.force_login(self.creator_user)
        with patch("community.notifications.get_channel_layer", return_value=layer):
            response = self.client.post(reverse("mark_appointment_complete", args=[appointment.pk]))

        self.assertRedirects(response, reverse("creator_appointments"))
        appointment.refresh_from_db()
        self.assertEqual(appointment.status, Appointment.Status.COMPLETED)
        notification = Notification.objects.get(recipient=self.client_user)
        self.assertEqual(notification.title, "Appointment Completed")
        self.assertIn("marked your appointment as complete", notification.message)
        self.assertEqual(notification.link, f"/appointments/{appointment.pk}/detail/")
        self.assertEqual(layer.sent[0][0], f"notifications_{self.client_user.pk}")
        self.assertEqual(layer.sent[0][1]["id"], notification.id)
