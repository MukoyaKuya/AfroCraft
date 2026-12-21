from datetime import time, timedelta

from django.test import TestCase, override_settings
from django.urls import resolve, reverse
from django.utils import timezone

from bookings.models import Appointment, AvailabilityRule, AvailabilitySlot, BookingHold
from bookings.services.availability import (
    available_slots_for_date,
    create_availability_slots,
    get_or_create_default_event_type,
)
from profiles.models import CreatorProfile
from users.models import User


class BookingAppRoutingTests(TestCase):
    def test_existing_booking_route_resolves_to_bookings_app(self):
        match = resolve(reverse("book_creator", args=[1]))

        self.assertEqual(match.func.__module__, "bookings.views_appointments")
        self.assertEqual(match.url_name, "book_creator")

    def test_payment_callback_stays_csrf_exempt_after_delegation(self):
        match = resolve(reverse("payment_callback"))

        self.assertEqual(match.func.__module__, "bookings.views_payments")
        self.assertTrue(getattr(match.func, "csrf_exempt", False))

    def test_payment_callback_rejects_non_post_methods(self):
        response = self.client.get(reverse("payment_callback"))

        self.assertEqual(response.status_code, 405)

    @override_settings(DEBUG=False)
    def test_payment_callback_rejects_invalid_json(self):
        body = b"{"

        response = self.client.post(
            reverse("payment_callback"),
            data=body,
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 403)


class AvailabilityServiceTests(TestCase):
    def setUp(self):
        self.creator_user = User.objects.create_user(
            username="booking_service_creator",
            email="booking-service-creator@example.com",
            password="StrongPass123!",
            role=User.Role.CREATOR,
            is_email_verified=True,
        )
        self.profile = CreatorProfile.objects.create(user=self.creator_user, is_verified=True)
        self.future_date = timezone.localdate() + timedelta(days=3)

    def test_create_availability_slots_generates_thirty_minute_slots(self):
        date_obj, created_count = create_availability_slots(
            self.profile,
            self.future_date.isoformat(),
            "09:00",
            "10:30",
        )

        slots = AvailabilitySlot.objects.filter(
            creator=self.profile,
            date=self.future_date,
        )
        self.assertEqual(date_obj, self.future_date)
        self.assertEqual(created_count, 3)
        self.assertEqual(
            list(slots.values_list("start_time", flat=True)),
            [time(9, 0), time(9, 30), time(10, 0)],
        )

    def test_rule_based_slots_exclude_existing_appointments(self):
        event_type = get_or_create_default_event_type(self.profile)
        event_type.minimum_notice_minutes = 0
        event_type.save(update_fields=["minimum_notice_minutes"])
        AvailabilityRule.objects.create(
            event_type=event_type,
            weekday=self.future_date.weekday(),
            start_time=time(9, 0),
            end_time=time(10, 30),
        )
        Appointment.objects.create(
            client=User.objects.create_user(
                username="busy_client",
                email="busy-client@example.com",
                password="StrongPass123!",
                role=User.Role.CLIENT,
                is_email_verified=True,
            ),
            creator=self.profile,
            date=self.future_date,
            time=time(9, 30),
            status=Appointment.Status.CONFIRMED,
        )

        slots = available_slots_for_date(event_type, self.future_date, include_legacy=False)

        self.assertEqual(
            [slot["display_time"] for slot in slots],
            ["09:00 AM", "10:00 AM"],
        )

    def test_booking_generated_slot_creates_pending_appointment_and_hold(self):
        client_user = User.objects.create_user(
            username="booking_client",
            email="booking-client@example.com",
            password="StrongPass123!",
            role=User.Role.CLIENT,
            is_email_verified=True,
        )
        event_type = get_or_create_default_event_type(self.profile)
        event_type.minimum_notice_minutes = 0
        event_type.save(update_fields=["minimum_notice_minutes"])
        AvailabilityRule.objects.create(
            event_type=event_type,
            weekday=self.future_date.weekday(),
            start_time=time(9, 0),
            end_time=time(9, 30),
        )
        slot = available_slots_for_date(event_type, self.future_date, include_legacy=False)[0]
        self.client.force_login(client_user)

        response = self.client.post(
            reverse("book_creator", args=[self.profile.pk]),
            {"slot_key": slot["slot_key"], "message": "Need advice"},
        )

        appointment = Appointment.objects.get(client=client_user, creator=self.profile)
        self.assertRedirects(response, reverse("checkout", args=[appointment.pk]))
        self.assertEqual(appointment.status, Appointment.Status.PENDING)
        self.assertEqual(appointment.time, time(9, 0))
        self.assertTrue(
            BookingHold.objects.filter(
                appointment=appointment,
                status=BookingHold.Status.BOOKED,
            ).exists()
        )

    def test_service_specific_booking_pricing(self):
        from decimal import Decimal

        from bookings.services.availability import get_or_create_service_event_type
        from services.models import CreatorService, Service, ServiceCategory

        category, _ = ServiceCategory.objects.get_or_create(name="Business", slug="business")
        service, _ = Service.objects.get_or_create(slug="web-app-development", defaults={"category": category, "name": "Website & App Development", "base_price_note": "From KSh 30,000"})
        CreatorService.objects.get_or_create(creator=self.profile, service=service, defaults={"price": 30000, "is_active": True})

        event_type = get_or_create_service_event_type(self.profile, "web-app-development")
        self.assertEqual(event_type.price, Decimal("30000"))
        self.assertEqual(event_type.name, "Website & App Development")

        client_user = User.objects.create_user(
            username="service_client",
            email="service-client@example.com",
            password="StrongPass123!",
            role=User.Role.CLIENT,
            is_email_verified=True,
        )
        event_type.minimum_notice_minutes = 0
        event_type.save(update_fields=["minimum_notice_minutes"])
        AvailabilityRule.objects.create(
            event_type=event_type,
            weekday=self.future_date.weekday(),
            start_time=time(10, 0),
            end_time=time(11, 0),
        )
        slot = available_slots_for_date(event_type, self.future_date, include_legacy=False)[0]
        self.client.force_login(client_user)

        response = self.client.post(
            reverse("book_creator", args=[self.profile.pk]) + "?service=web-app-development",
            {"slot_key": slot["slot_key"], "service": "web-app-development", "message": "Building our website"},
        )

        appointment = Appointment.objects.get(client=client_user, creator=self.profile)
        self.assertRedirects(response, reverse("checkout", args=[appointment.pk]))
        self.assertEqual(appointment.amount_due, Decimal("30000"))
        self.assertEqual(appointment.service_title, "Website & App Development")
