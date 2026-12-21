"""
Tests for payments services — escrow, M-Pesa processing, payment lifecycle.
"""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase

from bookings.models import Appointment
from payments.models import Payment
from profiles.models import CreatorProfile

User = get_user_model()


class TestPaymentModelConstraints(TestCase):
    """Tests for Payment model validation and constraints."""

    def setUp(self):
        self.client_user = User.objects.create_user(
            username="payclient", email="payclient@example.com",
            password="testpass123", role=User.Role.CLIENT,
        )
        self.creator_user = User.objects.create_user(
            username="payadv", email="payadv@example.com",
            password="testpass123", role=User.Role.CREATOR,
        )
        self.creator = CreatorProfile.objects.create(
            user=self.creator_user,
            city=CreatorProfile.County.NAIROBI,
            skill_category=CreatorProfile.Skill.GRAPHIC_DESIGN,
            is_verified=True,
        )
        self.appointment = Appointment.objects.create(
            client=self.client_user,
            creator=self.creator,
            date="2026-07-10",
            time="10:00",
            status=Appointment.Status.PENDING,
        )

    def test_payment_creation_defaults_to_pending(self):
        payment = Payment.objects.create(
            appointment=self.appointment,
            amount=Decimal("1000.00"),
            phone_number="0712345678",
        )
        self.assertEqual(payment.status, Payment.Status.PENDING)

    def test_payment_str_representation(self):
        payment = Payment.objects.create(
            appointment=self.appointment,
            amount=Decimal("2000.00"),
            phone_number="0712345678",
        )
        self.assertIn("2000.00", str(payment))

    def test_payment_amount_is_decimal(self):
        payment = Payment.objects.create(
            appointment=self.appointment,
            amount=Decimal("1500.50"),
            phone_number="0712345678",
        )
        self.assertIsInstance(payment.amount, Decimal)
        self.assertEqual(payment.amount, Decimal("1500.50"))


class TestAppointmentStatusTransitions(TestCase):
    """Tests for Appointment model status workflow."""

    def setUp(self):
        self.client_user = User.objects.create_user(
            username="apptclient", email="apptclient@example.com",
            password="testpass123", role=User.Role.CLIENT,
        )
        self.creator_user = User.objects.create_user(
            username="apptadv", email="apptadv@example.com",
            password="testpass123", role=User.Role.CREATOR,
        )
        self.creator = CreatorProfile.objects.create(
            user=self.creator_user,
            city=CreatorProfile.County.NAIROBI,
            skill_category=CreatorProfile.Skill.GRAPHIC_DESIGN,
            is_verified=True,
        )

    def test_appointment_created_as_pending(self):
        appt = Appointment.objects.create(
            client=self.client_user,
            creator=self.creator,
            date="2026-07-15",
            time="14:00",
        )
        self.assertEqual(appt.status, Appointment.Status.PENDING)

    def test_appointment_can_be_confirmed(self):
        appt = Appointment.objects.create(
            client=self.client_user,
            creator=self.creator,
            date="2026-07-15",
            time="14:00",
        )
        appt.status = Appointment.Status.CONFIRMED
        appt.save()
        appt.refresh_from_db()
        self.assertEqual(appt.status, Appointment.Status.CONFIRMED)

    def test_appointment_can_be_cancelled(self):
        appt = Appointment.objects.create(
            client=self.client_user,
            creator=self.creator,
            date="2026-07-15",
            time="14:00",
        )
        appt.status = Appointment.Status.CANCELLED
        appt.save()
        appt.refresh_from_db()
        self.assertEqual(appt.status, Appointment.Status.CANCELLED)
