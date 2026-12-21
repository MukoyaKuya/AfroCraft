"""Tests for bookings models — Appointment and AvailabilitySlot."""
from django.contrib.auth import get_user_model
from django.test import TestCase

from bookings.models import Appointment, AvailabilitySlot
from profiles.models import CreatorProfile

User = get_user_model()


class TestAvailabilitySlotModel(TestCase):
    """Tests for AvailabilitySlot model."""

    def setUp(self):
        self.creator_user = User.objects.create_user(
            username="slotadv", email="slotadv@example.com",
            password="testpass123", role=User.Role.CREATOR,
        )
        self.creator = CreatorProfile.objects.create(
            user=self.creator_user,
            city=CreatorProfile.County.NAIROBI,
            skill_category=CreatorProfile.Skill.GRAPHIC_DESIGN,
            is_verified=True,
        )

    def test_create_slot(self):
        slot = AvailabilitySlot.objects.create(
            creator=self.creator,
            date="2026-07-20",
            start_time="09:00",
            end_time="09:30",
        )
        self.assertFalse(slot.is_booked)
        self.assertEqual(str(slot.date), "2026-07-20")

    def test_slot_is_booked_flag(self):
        slot = AvailabilitySlot.objects.create(
            creator=self.creator,
            date="2026-07-20",
            start_time="10:00",
            end_time="10:30",
            is_booked=True,
        )
        self.assertTrue(slot.is_booked)

    def test_unique_together_constraint(self):
        """Cannot create duplicate slots for same creator/date/time."""
        AvailabilitySlot.objects.create(
            creator=self.creator,
            date="2026-07-25",
            start_time="11:00",
            end_time="11:30",
        )
        from django.db import IntegrityError
        with self.assertRaises(IntegrityError):
            AvailabilitySlot.objects.create(
                creator=self.creator,
                date="2026-07-25",
                start_time="11:00",
                end_time="11:30",
            )


class TestAppointmentModel(TestCase):
    """Tests for Appointment model."""

    def setUp(self):
        self.client_user = User.objects.create_user(
            username="apptclient2", email="appt2@example.com",
            password="testpass123", role=User.Role.CLIENT,
        )
        self.creator_user = User.objects.create_user(
            username="apptadv2", email="apptadv2@example.com",
            password="testpass123", role=User.Role.CREATOR,
        )
        self.creator = CreatorProfile.objects.create(
            user=self.creator_user,
            city=CreatorProfile.County.NAIROBI,
            skill_category=CreatorProfile.Skill.GRAPHIC_DESIGN,
            is_verified=True,
        )

    def test_create_appointment(self):
        appt = Appointment.objects.create(
            client=self.client_user,
            creator=self.creator,
            date="2026-08-01",
            time="14:00",
        )
        self.assertEqual(appt.status, Appointment.Status.PENDING)
        self.assertEqual(appt.client, self.client_user)
        self.assertEqual(appt.creator, self.creator)

    def test_appointment_status_choices(self):
        """All TextChoices are accessible."""
        self.assertEqual(Appointment.Status.PENDING, "PENDING")
        self.assertEqual(Appointment.Status.CONFIRMED, "CONFIRMED")
        self.assertEqual(Appointment.Status.COMPLETED, "COMPLETED")
        self.assertEqual(Appointment.Status.CANCELLED, "CANCELLED")

    def test_appointment_str(self):
        appt = Appointment.objects.create(
            client=self.client_user,
            creator=self.creator,
            date="2026-08-01",
            time="14:00",
        )
        self.assertIsInstance(str(appt), str)
