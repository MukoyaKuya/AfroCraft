import json
from datetime import time, timedelta
from decimal import Decimal
from unittest.mock import patch

from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from api.auth import create_access_token
from bookings.models import Appointment, AvailabilitySlot
from jobs.models import Job
from payments.models import Payment
from profiles.models import CreatorProfile
from users.models import User


@override_settings(MPESA_MOCK_ENABLED="True")
class CriticalActionIdempotencyTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client_user = User.objects.create_user(
            username="idempotent_client",
            email="idempotent-client@example.com",
            password="StrongPass123!",
            role=User.Role.CLIENT,
            is_email_verified=True,
        )
        self.creator_user = User.objects.create_user(
            username="idempotent_creator",
            email="idempotent-creator@example.com",
            password="StrongPass123!",
            role=User.Role.CREATOR,
            is_email_verified=True,
        )
        self.profile = CreatorProfile.objects.create(
            user=self.creator_user,
            skill_category=CreatorProfile.Skill.GRAPHIC_DESIGN,
            city=CreatorProfile.County.NAIROBI,
            is_verified=True,
            hourly_rate=Decimal("5000.00"),
        )
        self.tomorrow = timezone.localdate() + timedelta(days=1)
        self.slot = AvailabilitySlot.objects.create(
            creator=self.profile,
            date=self.tomorrow,
            start_time=time(10, 0),
            end_time=time(10, 30),
            is_booked=False,
        )

    def auth_header(self):
        return {"HTTP_AUTHORIZATION": f"Bearer {create_access_token(self.client_user)}"}

    def test_api_job_create_replays_same_idempotency_key(self):
        payload = {
            "title": "Idempotent land matter",
            "description": "Need help reviewing a sale agreement.",
            "skill_category": CreatorProfile.Skill.UI_UX,
            "job_type": Job.JobType.CONTENT_WRITING,
            "county": CreatorProfile.County.NAIROBI,
            "budget": 10000,
        }
        headers = {
            **self.auth_header(),
            "HTTP_IDEMPOTENCY_KEY": "job-create-key-1",
        }

        first = self.client.post("/api/v1/jobs/", data=json.dumps(payload), content_type="application/json", **headers)
        second = self.client.post("/api/v1/jobs/", data=json.dumps(payload), content_type="application/json", **headers)

        self.assertEqual(first.status_code, 200, first.content)
        self.assertEqual(second.status_code, 200, second.content)
        self.assertEqual(first.json()["id"], second.json()["id"])
        self.assertEqual(Job.objects.filter(title=payload["title"]).count(), 1)

    def test_api_booking_create_replays_same_idempotency_key(self):
        payload = {
            "creator_id": self.profile.pk,
            "slot_key": str(self.slot.pk),
            "description": "Need a consultation.",
        }
        headers = {
            **self.auth_header(),
            "HTTP_IDEMPOTENCY_KEY": "booking-create-key-1",
        }

        first = self.client.post("/api/v1/bookings/", data=json.dumps(payload), content_type="application/json", **headers)
        second = self.client.post("/api/v1/bookings/", data=json.dumps(payload), content_type="application/json", **headers)

        self.assertEqual(first.status_code, 200, first.content)
        self.assertEqual(second.status_code, 200, second.content)
        self.assertEqual(first.json()["id"], second.json()["id"])
        self.assertEqual(Appointment.objects.filter(client=self.client_user, creator=self.profile).count(), 1)

    def test_checkout_duplicate_post_does_not_send_second_stk_prompt(self):
        appointment = Appointment.objects.create(
            client=self.client_user,
            creator=self.profile,
            date=self.tomorrow,
            time=time(10, 0),
            status=Appointment.Status.PENDING,
        )
        self.client.force_login(self.client_user)

        with patch("payments.providers.mpesa.MpesaService") as mock_mpesa:
            mock_mpesa.return_value.stk_push.return_value = {
                "ResponseCode": "0",
                "CheckoutRequestID": "IDEMPOTENT_CHECKOUT_1",
            }
            url = reverse("checkout", args=[appointment.pk])
            first = self.client.post(url, {"phone_number": "0712345678"})
            second = self.client.post(url, {"phone_number": "0712345678"})

        self.assertRedirects(first, reverse("client_appointments"))
        self.assertRedirects(second, url)
        mock_mpesa.return_value.stk_push.assert_called_once()
        self.assertEqual(Payment.objects.filter(appointment=appointment).count(), 1)
