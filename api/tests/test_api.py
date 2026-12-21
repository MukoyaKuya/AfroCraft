import json
from datetime import date, time, timedelta
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.utils import timezone

from ai_assistant.models import AIChatMessage, AIChatSession
from bookings.models import Appointment, AvailabilitySlot, BookingHold
from community.models import Notification, Question
from jobs.models import Job
from messaging.models import Message
from profiles.models import CreatorProfile
from security.models import AuditLog

User = get_user_model()


class ErrorEnvelopeTests(TestCase):
    """
    Verify that every API error response follows the standardized envelope:
    {request_id, error_code, message, details}.
    """

    def setUp(self):
        self.client_user = User.objects.create_user(
            username="envelope_client",
            email="envelope@test.com",
            password="testpass123",
            role=User.Role.CLIENT,
        )
        self.creator_user = User.objects.create_user(
            username="envelope_creator",
            email="envelope-adv@test.com",
            password="testpass123",
            role=User.Role.CREATOR,
        )
        self.creator_profile = CreatorProfile.objects.create(
            user=self.creator_user,
            skill_category="GRAPHIC_DESIGN",
            city="NAIROBI",
            is_verified=True,
            years_of_experience=5,
            hourly_rate=5000,
        )

    def _assert_envelope(self, response, expected_status, expected_error_code):
        """Assert the error response has the standard envelope shape."""
        self.assertEqual(response.status_code, expected_status)
        data = response.json()

        # Check all four envelope fields exist
        self.assertIn("request_id", data,
                      f"Missing request_id in {expected_status} error")
        self.assertIn("error_code", data,
                      f"Missing error_code in {expected_status} error")
        self.assertIn("message", data,
                      f"Missing message in {expected_status} error")
        self.assertIn("details", data,
                      f"Missing details in {expected_status} error")

        # request_id must be a non-empty hex string (32 chars from uuid.hex)
        self.assertIsInstance(data["request_id"], str)
        self.assertEqual(len(data["request_id"]), 32,
                         f"request_id should be 32 hex chars, got {len(data['request_id'])}")
        self.assertTrue(
            all(c in "0123456789abcdef" for c in data["request_id"]),
            f"request_id contains non-hex characters: {data['request_id']}",
        )

        # error_code must match the expected value
        self.assertEqual(data["error_code"], expected_error_code,
                         f"Expected error_code={expected_error_code}, got {data['error_code']}")

        # message must be a non-empty string
        self.assertIsInstance(data["message"], str)
        self.assertGreater(len(data["message"]), 0,
                           "error message must not be empty")

        # details must be a dict
        self.assertIsInstance(data["details"], dict)

    # ── 401 Unauthorized ──────────────────────────────────────────────────

    def test_envelope_auth_invalid_credentials(self):
        """Invalid login returns 401 with AUTH_INVALID_CREDENTIALS."""
        response = self.client.post(
            "/api/auth/login/",
            data=json.dumps({
                "username_or_email": "envelope_client",
                "password": "wrongpassword",
            }),
            content_type="application/json",
        )
        self._assert_envelope(response, 401, "AUTH_INVALID_CREDENTIALS")

    def test_envelope_auth_unauthorized_no_token(self):
        """Accessing protected endpoint without token returns 401."""
        response = self.client.get("/api/auth/me/")
        self._assert_envelope(response, 401, "AUTH_INVALID_CREDENTIALS")

    def test_envelope_auth_invalid_refresh_token(self):
        """Using an invalid refresh token returns 401 with AUTH_TOKEN_EXPIRED."""
        response = self.client.post(
            "/api/auth/refresh/",
            data=json.dumps({"refresh_token": "invalid.jwt.token"}),
            content_type="application/json",
        )
        self._assert_envelope(response, 401, "AUTH_TOKEN_EXPIRED")

    def test_envelope_auth_refresh_reuse(self):
        """Reusing a consumed refresh token returns 401 with AUTH_TOKEN_EXPIRED."""
        # Login to get a refresh token
        login_resp = self.client.post(
            "/api/auth/login/",
            data=json.dumps({
                "username_or_email": "envelope_client",
                "password": "testpass123",
            }),
            content_type="application/json",
        )
        refresh_token = login_resp.json()["refresh_token"]

        # First use succeeds
        self.client.post(
            "/api/auth/refresh/",
            data=json.dumps({"refresh_token": refresh_token}),
            content_type="application/json",
        )

        # Second use must fail — token rotated
        response = self.client.post(
            "/api/auth/refresh/",
            data=json.dumps({"refresh_token": refresh_token}),
            content_type="application/json",
        )
        self._assert_envelope(response, 401, "AUTH_TOKEN_EXPIRED")

    # ── 403 Forbidden ─────────────────────────────────────────────────────

    def test_envelope_job_permission_denied(self):
        """Non-client creating a job returns 403 with PERMISSION_CLIENT_ONLY."""
        login_resp = self.client.post(
            "/api/auth/login/",
            data=json.dumps({
                "username_or_email": "envelope_creator",
                "password": "testpass123",
            }),
            content_type="application/json",
        )
        token = login_resp.json()["access_token"]

        response = self.client.post(
            "/api/jobs/",
            data=json.dumps({
                "title": "Test job",
                "description": "Should be forbidden.",
                "skill_category": CreatorProfile.Skill.COMMERCIAL,
                "budget": 10000,
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {token}",
        )
        self._assert_envelope(response, 403, "PERMISSION_CLIENT_ONLY")

    def test_envelope_booking_permission_denied(self):
        """Non-client creating a booking returns 403 with PERMISSION_CLIENT_ONLY."""
        login_resp = self.client.post(
            "/api/auth/login/",
            data=json.dumps({
                "username_or_email": "envelope_creator",
                "password": "testpass123",
            }),
            content_type="application/json",
        )
        token = login_resp.json()["access_token"]

        response = self.client.post(
            "/api/bookings/",
            data=json.dumps({
                "creator_id": self.creator_profile.id,
                "date": date(2026, 7, 10).isoformat(),
                "time_slot": time(10, 0).isoformat(),
                "description": "Should be forbidden.",
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {token}",
        )
        self._assert_envelope(response, 403, "PERMISSION_CLIENT_ONLY")

    # ── 404 Not Found ─────────────────────────────────────────────────────

    def test_envelope_question_not_found(self):
        """Non-existent question returns 404 with NOT_FOUND."""
        response = self.client.get("/api/community/99999/")
        self._assert_envelope(response, 404, "NOT_FOUND")

    # ── 409 Conflict ──────────────────────────────────────────────────────

    def test_envelope_booking_unavailable_slot(self):
        """Booking with no availability returns 409 with VALIDATION_UNAVAILABLE_SLOT."""
        login_resp = self.client.post(
            "/api/auth/login/",
            data=json.dumps({
                "username_or_email": "envelope_client",
                "password": "testpass123",
            }),
            content_type="application/json",
        )
        token = login_resp.json()["access_token"]

        response = self.client.post(
            "/api/bookings/",
            data=json.dumps({
                "creator_id": self.creator_profile.id,
                "date": date(2026, 7, 10).isoformat(),
                "time_slot": time(10, 0).isoformat(),
                "description": "Try to book without availability.",
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {token}",
        )
        self._assert_envelope(response, 409, "VALIDATION_UNAVAILABLE_SLOT")

    # ── 422 Validation Error ──────────────────────────────────────────────

    def test_envelope_validation_error_missing_fields(self):
        """Request with missing required fields returns 422 with VALIDATION_ERROR."""
        login_resp = self.client.post(
            "/api/auth/login/",
            data=json.dumps({
                "username_or_email": "envelope_client",
                "password": "testpass123",
            }),
            content_type="application/json",
        )
        token = login_resp.json()["access_token"]

        # POST to /api/jobs/ with empty body (missing required fields)
        response = self.client.post(
            "/api/jobs/",
            data=json.dumps({"title": "Only title"}),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {token}",
        )
        self._assert_envelope(response, 422, "VALIDATION_ERROR")

        # Verify the details.errors field contains field-level info
        data = response.json()
        self.assertIn("errors", data["details"],
                      "Validation error should include field-level details")


class NinjaAPITests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="testuser",
            email="testuser@example.com",
            password="testpassword123",
            role=User.Role.CLIENT,
        )
        self.creator_user = User.objects.create_user(
            username="testcreator",
            email="testcreator@example.com",
            password="testpassword123",
            role=User.Role.CREATOR,
        )
        self.creator_profile = CreatorProfile.objects.create(
            user=self.creator_user,
            skill_category="GRAPHIC_DESIGN",
            city="NAIROBI",
            is_verified=True,
            years_of_experience=5,
            hourly_rate=5000,
        )

    def _login_token(self, username="testuser", password="testpassword123"):
        response = self.client.post(
            "/api/auth/login/",
            data=json.dumps({
                "username_or_email": username,
                "password": password,
            }),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        return response.json()["access_token"]

    def test_openapi_schema_loads(self):
        """Verify OpenAPI documentation endpoint works."""
        response = self.client.get("/api/openapi.json")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Ujuzi.Space REST API", response.json()["info"]["title"])

    def test_versioned_api_route_preserves_existing_auth_behavior(self):
        """The new /api/v1/ prefix serves the same API without breaking /api/."""
        token = self._login_token()
        response = self.client.get(
            "/api/v1/auth/me/",
            HTTP_AUTHORIZATION=f"Bearer {token}",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["username"], "testuser")

    def test_list_creators(self):
        """Test creator list API returns verified creators in paginated format."""
        response = self.client.get("/api/creators/")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("items", data)
        self.assertIn("count", data)
        self.assertEqual(data["count"], 1)
        self.assertEqual(len(data["items"]), 1)
        self.assertEqual(data["items"][0]["name"], self.creator_user.get_full_name() or self.creator_user.username)

    def test_list_creators_supports_limit_offset(self):
        """Creator list paginates with limit/offset query params."""
        for idx in range(2):
            user = User.objects.create_user(
                username=f"creator_page_{idx}",
                email=f"creator_page_{idx}@example.com",
                password="testpassword123",
                role=User.Role.CREATOR,
            )
            CreatorProfile.objects.create(
                user=user,
                skill_category="GRAPHIC_DESIGN",
                city="NAIROBI",
                is_verified=True,
                years_of_experience=idx + 1,
                hourly_rate=5000,
            )

        response = self.client.get("/api/creators/?limit=1&offset=1")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("items", data)
        self.assertEqual(len(data["items"]), 1)
        self.assertEqual(data["count"], 3)

    # ── Login Tests ────────────────────────────────────────────────────────

    def test_auth_login_success(self):
        """Test login returns a token pair with standard claims."""
        response = self.client.post(
            "/api/auth/login/",
            data=json.dumps({
                "username_or_email": "testuser",
                "password": "testpassword123",
            }),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("access_token", data)
        self.assertIn("refresh_token", data)
        self.assertEqual(data["token_type"], "Bearer")
        self.assertIsInstance(data["expires_in"], int)
        self.assertEqual(data["username"], "testuser")
        self.assertEqual(data["role"], "CLIENT")

    def test_auth_login_legacy_still_works(self):
        """Test legacy login endpoint returns a single token."""
        response = self.client.post(
            "/api/auth/login/legacy/",
            data=json.dumps({
                "username_or_email": "testuser",
                "password": "testpassword123",
            }),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("token", data)
        self.assertEqual(data["username"], "testuser")
        self.assertEqual(data["role"], "CLIENT")

    def test_auth_login_invalid(self):
        """Test invalid credentials login fails."""
        response = self.client.post(
            "/api/auth/login/",
            data=json.dumps({
                "username_or_email": "testuser",
                "password": "wrongpassword",
            }),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 401)

    # ── JWT Standard Claims Verification ───────────────────────────────────

    def test_jwt_contains_standard_claims(self):
        """Token payload includes standard JWT claims (iat, jti, sub, exp)."""
        import jwt as pyjwt

        from api.auth import JWT_ALGORITHM, JWT_SECRET

        response = self.client.post(
            "/api/auth/login/",
            data=json.dumps({
                "username_or_email": "testuser",
                "password": "testpassword123",
            }),
            content_type="application/json",
        )
        access_token = response.json()["access_token"]
        payload = pyjwt.decode(access_token, JWT_SECRET, algorithms=[JWT_ALGORITHM])

        self.assertIn("jti", payload, "Missing jti (JWT ID) claim")
        self.assertIn("iat", payload, "Missing iat (issued-at) claim")
        self.assertIn("sub", payload, "Missing sub (subject) claim")
        self.assertIn("token_type", payload, "Missing token_type claim")
        self.assertEqual(payload["token_type"], "access")
        self.assertEqual(int(payload["sub"]), self.user.id)

    def test_refresh_token_has_different_type(self):
        """Refresh token has token_type=refresh."""
        import jwt as pyjwt

        from api.auth import JWT_ALGORITHM, JWT_SECRET

        response = self.client.post(
            "/api/auth/login/",
            data=json.dumps({
                "username_or_email": "testuser",
                "password": "testpassword123",
            }),
            content_type="application/json",
        )
        refresh_token = response.json()["refresh_token"]
        payload = pyjwt.decode(refresh_token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        self.assertEqual(payload["token_type"], "refresh")

    # ── Refresh Token Flow ─────────────────────────────────────────────────

    def test_refresh_token_exchange(self):
        """A valid refresh token returns a new access token."""
        login_resp = self.client.post(
            "/api/auth/login/",
            data=json.dumps({
                "username_or_email": "testuser",
                "password": "testpassword123",
            }),
            content_type="application/json",
        )
        refresh_token = login_resp.json()["refresh_token"]

        refresh_resp = self.client.post(
            "/api/auth/refresh/",
            data=json.dumps({"refresh_token": refresh_token}),
            content_type="application/json",
        )
        self.assertEqual(refresh_resp.status_code, 200)
        data = refresh_resp.json()
        self.assertIn("access_token", data)
        self.assertIn("refresh_token", data)
        self.assertEqual(data["token_type"], "Bearer")
        self.assertIsInstance(data["expires_in"], int)

        # The new access token should work for authenticated requests
        me_resp = self.client.get(
            "/api/auth/me/",
            HTTP_AUTHORIZATION=f"Bearer {data['access_token']}",
        )
        self.assertEqual(me_resp.status_code, 200)

    def test_refresh_token_reuse_blocked(self):
        """A refresh token can only be used once (rotation)."""
        login_resp = self.client.post(
            "/api/auth/login/",
            data=json.dumps({
                "username_or_email": "testuser",
                "password": "testpassword123",
            }),
            content_type="application/json",
        )
        refresh_token = login_resp.json()["refresh_token"]

        # First use succeeds
        self.client.post(
            "/api/auth/refresh/",
            data=json.dumps({"refresh_token": refresh_token}),
            content_type="application/json",
        )

        # Second use must fail (rotated/blacklisted)
        second_resp = self.client.post(
            "/api/auth/refresh/",
            data=json.dumps({"refresh_token": refresh_token}),
            content_type="application/json",
        )
        self.assertEqual(second_resp.status_code, 401)

    def test_refresh_with_invalid_token(self):
        """An invalid refresh token is rejected."""
        response = self.client.post(
            "/api/auth/refresh/",
            data=json.dumps({"refresh_token": "invalid.jwt.token"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 401)

    # ── Logout / Token Blacklisting ────────────────────────────────────────

    def test_logout_blacklists_access_token(self):
        """Access token is rejected after logout."""
        login_resp = self.client.post(
            "/api/auth/login/",
            data=json.dumps({
                "username_or_email": "testuser",
                "password": "testpassword123",
            }),
            content_type="application/json",
        )
        access_token = login_resp.json()["access_token"]

        # Logout
        logout_resp = self.client.post(
            "/api/auth/logout/",
            data=json.dumps({"access_token": access_token}),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {access_token}",
        )
        self.assertEqual(logout_resp.status_code, 200)
        self.assertIn("revoked", logout_resp.json()["message"])

        # The blacklisted token should be rejected
        me_resp = self.client.get(
            "/api/auth/me/",
            HTTP_AUTHORIZATION=f"Bearer {access_token}",
        )
        self.assertEqual(me_resp.status_code, 401)

    def test_get_me_unauthorized(self):
        """Test protected routes without authorization fail."""
        response = self.client.get("/api/auth/me/")
        self.assertEqual(response.status_code, 401)

    def test_get_me_authorized(self):
        """Test protected routes with JWT authorization work."""
        response = self.client.post(
            "/api/auth/login/",
            data=json.dumps({
                "username_or_email": "testuser",
                "password": "testpassword123",
            }),
            content_type="application/json",
        )
        access_token = response.json()["access_token"]

        response = self.client.get(
            "/api/auth/me/",
            HTTP_AUTHORIZATION=f"Bearer {access_token}",
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["username"], "testuser")

    def test_create_booking_maps_description_to_appointment_message(self):
        """Booking API uses booking services while keeping the public description field."""
        booking_day = timezone.localdate() + timedelta(days=3)
        slot = AvailabilitySlot.objects.create(
            creator=self.creator_profile,
            date=booking_day,
            start_time=time(10, 30),
            end_time=time(11, 0),
        )
        login_response = self.client.post(
            "/api/auth/login/",
            data=json.dumps({
                "username_or_email": "testuser",
                "password": "testpassword123",
            }),
            content_type="application/json",
        )
        token = login_response.json()["access_token"]

        response = self.client.post(
            "/api/bookings/",
            data=json.dumps({
                "creator_id": self.creator_profile.id,
                "date": booking_day.isoformat(),
                "time_slot": time(10, 30).isoformat(),
                "description": "Need help with a succession matter.",
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {token}",
        )

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["description"], "Need help with a succession matter.")

        appointment = Appointment.objects.get(id=data["id"])
        self.assertEqual(appointment.message, "Need help with a succession matter.")
        self.assertFalse(hasattr(appointment, "description"))
        slot.refresh_from_db()
        self.assertTrue(slot.is_booked)
        self.assertTrue(BookingHold.objects.filter(appointment=appointment, status=BookingHold.Status.BOOKED).exists())

    def test_create_booking_rejects_unavailable_time(self):
        """Booking API cannot bypass availability by posting arbitrary date/time values."""
        booking_day = timezone.localdate() + timedelta(days=3)
        login_response = self.client.post(
            "/api/auth/login/",
            data=json.dumps({
                "username_or_email": "testuser",
                "password": "testpassword123",
            }),
            content_type="application/json",
        )
        token = login_response.json()["access_token"]

        response = self.client.post(
            "/api/bookings/",
            data=json.dumps({
                "creator_id": self.creator_profile.id,
                "date": booking_day.isoformat(),
                "time_slot": time(10, 30).isoformat(),
                "description": "Try to bypass availability.",
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {token}",
        )

        self.assertEqual(response.status_code, 409)
        self.assertFalse(Appointment.objects.exists())

    def test_list_bookings_returns_message_as_description(self):
        """Booking list response exposes appointment message through API description."""
        appointment = Appointment.objects.create(
            client=self.user,
            creator=self.creator_profile,
            date=date(2026, 7, 2),
            time=time(11, 0),
            message="Review sale agreement.",
            status=Appointment.Status.PENDING,
        )
        login_response = self.client.post(
            "/api/auth/login/",
            data=json.dumps({
                "username_or_email": "testuser",
                "password": "testpassword123",
            }),
            content_type="application/json",
        )
        token = login_response.json()["access_token"]

        response = self.client.get("/api/bookings/", HTTP_AUTHORIZATION=f"Bearer {token}")

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("items", data)
        self.assertEqual(data["items"][0]["id"], appointment.id)
        self.assertEqual(data["items"][0]["description"], "Review sale agreement.")

    def test_list_bookings_supports_limit_offset(self):
        """Booking list endpoint paginates through limit/offset."""
        for idx in range(3):
            Appointment.objects.create(
                client=self.user,
                creator=self.creator_profile,
                date=date(2026, 7, idx + 3),
                time=time(9, 0),
                message=f"Paged appointment {idx}",
                status=Appointment.Status.PENDING,
            )
        token = self._login_token()

        response = self.client.get(
            "/api/bookings/?limit=2&offset=1",
            HTTP_AUTHORIZATION=f"Bearer {token}",
        )

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("items", data)
        self.assertEqual(len(data["items"]), 2)
        self.assertEqual(data["count"], 3)

    def test_create_job_maps_legacy_budget_to_real_budget_fields(self):
        """Jobs API accepts legacy budget while storing model-native budget fields."""
        login_response = self.client.post(
            "/api/auth/login/",
            data=json.dumps({
                "username_or_email": "testuser",
                "password": "testpassword123",
            }),
            content_type="application/json",
        )
        token = login_response.json()["access_token"]

        response = self.client.post(
            "/api/jobs/",
            data=json.dumps({
                "title": "Review lease agreement",
                "description": "Need a creator to review a commercial lease.",
                "skill_category": CreatorProfile.Skill.COMMERCIAL,
                "budget": 25000,
                "deadline": date(2026, 7, 10).isoformat(),
                "urgency": True,
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {token}",
        )

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["budget"], 25000)
        self.assertEqual(data["budget_type"], Job.BudgetType.FIXED)
        self.assertEqual(data["budget_min"], "25000.00")
        self.assertEqual(data["budget_max"], "25000.00")
        self.assertEqual(data["job_type"], Job.JobType.CONSULTING)
        self.assertEqual(data["county"], "Nairobi")

        job = Job.objects.get(id=data["id"])
        self.assertEqual(job.budget_min, Decimal("25000.00"))
        self.assertEqual(job.budget_max, Decimal("25000.00"))
        self.assertFalse(hasattr(job, "budget"))

    def test_list_jobs_serializes_model_budget_fields(self):
        """Jobs API list endpoint serializes model-native budget fields."""
        job = Job.objects.create(
            client=self.user,
            title="Draft demand letter",
            description="Prepare demand letter for unpaid invoice.",
            job_type=Job.JobType.CONTENT_WRITING,
            skill_category=CreatorProfile.Skill.COMMERCIAL,
            county=CreatorProfile.County.NAIROBI,
            budget_type=Job.BudgetType.FIXED,
            budget_min=Decimal("12000.00"),
            budget_max=Decimal("15000.00"),
        )
        login_response = self.client.post(
            "/api/auth/login/",
            data=json.dumps({
                "username_or_email": "testuser",
                "password": "testpassword123",
            }),
            content_type="application/json",
        )
        token = login_response.json()["access_token"]

        response = self.client.get("/api/jobs/", HTTP_AUTHORIZATION=f"Bearer {token}")

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("items", data)
        self.assertEqual(data["items"][0]["id"], job.id)
        self.assertEqual(data["items"][0]["budget"], 15000)
        self.assertEqual(data["items"][0]["budget_min"], "12000.00")
        self.assertEqual(data["items"][0]["budget_max"], "15000.00")
        self.assertIn("KES", data["items"][0]["budget_display"])

    def test_list_jobs_supports_limit_offset(self):
        """Jobs list endpoint paginates through limit/offset."""
        for idx in range(3):
            Job.objects.create(
                client=self.user,
                title=f"Paged job {idx}",
                description="Pagination test job.",
                job_type=Job.JobType.CONTENT_WRITING,
                skill_category=CreatorProfile.Skill.COMMERCIAL,
                county=CreatorProfile.County.NAIROBI,
                budget_type=Job.BudgetType.FIXED,
                budget_min=Decimal("12000.00"),
                budget_max=Decimal("15000.00"),
            )
        token = self._login_token()

        response = self.client.get(
            "/api/jobs/?limit=2&offset=1",
            HTTP_AUTHORIZATION=f"Bearer {token}",
        )

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("items", data)
        self.assertEqual(len(data["items"]), 2)
        self.assertEqual(data["count"], 3)

    def test_list_messages_supports_limit_offset(self):
        """Messages list endpoint paginates conversation history."""
        for idx in range(3):
            Message.objects.create(
                sender=self.user,
                recipient=self.creator_user,
                content=f"Paged message {idx}",
            )
        token = self._login_token()

        response = self.client.get(
            f"/api/messages/?partner_id={self.creator_user.id}&limit=2&offset=1",
            HTTP_AUTHORIZATION=f"Bearer {token}",
        )

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("items", data)
        self.assertEqual(len(data["items"]), 2)
        self.assertEqual(data["count"], 3)

    def test_list_notifications_supports_limit_offset(self):
        """Notifications list endpoint paginates authenticated user notifications."""
        for idx in range(3):
            Notification.objects.create(
                recipient=self.user,
                title=f"Paged notification {idx}",
                message="Pagination test notification.",
            )
        token = self._login_token()

        response = self.client.get(
            "/api/v1/notifications/?limit=2&offset=1",
            HTTP_AUTHORIZATION=f"Bearer {token}",
        )

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("items", data)
        self.assertEqual(len(data["items"]), 2)
        self.assertEqual(data["count"], 3)

    def test_list_questions_supports_limit_offset(self):
        """Community question list paginates public questions."""
        for idx in range(3):
            Question.objects.create(
                author=self.user,
                title=f"Paged question {idx}",
                content="Pagination test question.",
                skill_category=CreatorProfile.Skill.GRAPHIC_DESIGN,
            )

        response = self.client.get("/api/community/?limit=2&offset=1")

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("items", data)
        self.assertEqual(len(data["items"]), 2)
        self.assertEqual(data["count"], 3)

    def test_non_client_cannot_create_job(self):
        """Only client accounts can post jobs via the API."""
        login_response = self.client.post(
            "/api/auth/login/",
            data=json.dumps({
                "username_or_email": "testcreator",
                "password": "testpassword123",
            }),
            content_type="application/json",
        )
        token = login_response.json()["access_token"]

        response = self.client.post(
            "/api/jobs/",
            data=json.dumps({
                "title": "Invalid creator job",
                "description": "Should not be accepted.",
                "skill_category": CreatorProfile.Skill.COMMERCIAL,
                "budget": 10000,
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {token}",
        )

        self.assertEqual(response.status_code, 403)

    @override_settings(LOAD_TEST_AI_MOCK=True)
    @patch("ai_assistant.services.AIService.get_response")
    def test_ai_chat_uses_role_enum_messages(self, mock_get_response):
        """AI chat API stores messages using AIChatMessage.role, not a removed is_user flag."""
        mock_get_response.return_value = {
            "message": "You may need help with land law.",
            "category": CreatorProfile.Skill.UI_UX,
            "is_in_scope": True,
        }
        login_response = self.client.post(
            "/api/auth/login/",
            data=json.dumps({
                "username_or_email": "testuser",
                "password": "testpassword123",
            }),
            content_type="application/json",
        )
        token = login_response.json()["access_token"]

        response = self.client.post(
            "/api/ai/chat/",
            data=json.dumps({"message": "I have a title deed dispute."}),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {token}",
        )

        self.assertEqual(response.status_code, 200)
        data = response.json()
        session = AIChatSession.objects.get(session_id=data["session_id"])
        messages = list(session.messages.order_by("created_at"))
        self.assertEqual([message.role for message in messages], [
            AIChatMessage.Role.USER,
            AIChatMessage.Role.AI,
        ])
        self.assertFalse(hasattr(messages[0], "is_user"))


class AuditLoggingAPITests(TestCase):
    """Verify audit logs are created by API operations."""

    def setUp(self):
        self.user = User.objects.create_user(
            username="audittest",
            email="audittest@example.com",
            password="testpassword123",
            role=User.Role.CLIENT,
        )
        self.creator_user = User.objects.create_user(
            username="auditcreator",
            email="auditcreator@example.com",
            password="testpassword123",
            role=User.Role.CREATOR,
        )
        self.creator_profile = CreatorProfile.objects.create(
            user=self.creator_user,
            skill_category="GRAPHIC_DESIGN",
            city="NAIROBI",
            is_verified=True,
            years_of_experience=5,
            hourly_rate=5000,
        )

    def _login(self):
        resp = self.client.post(
            "/api/auth/login/",
            data=json.dumps({"username_or_email": "audittest", "password": "testpassword123"}),
            content_type="application/json",
        )
        return resp.json()["access_token"]

    def test_audit_log_login_creates_entry(self):
        """Login generates a login audit log entry."""
        self._login()
        self.assertTrue(
            AuditLog.objects.filter(user=self.user, action="login").exists(),
            "Login should create an audit log entry",
        )

    def test_audit_log_job_creation(self):
        """Creating a job via the API generates an audit log entry."""
        token = self._login()
        self.client.post(
            "/api/jobs/",
            data=json.dumps({
                "title": "Audited job",
                "description": "Test audit logging.",
                "skill_category": CreatorProfile.Skill.COMMERCIAL,
                "budget": 10000,
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {token}",
        )

        self.assertTrue(
            AuditLog.objects.filter(
                action="security_event",
                resource_type="Job",
                user=self.user,
                details__event_type="job_created",
            ).exists(),
            "Job creation should create an audit log entry",
        )

    def test_audit_log_booking_creation(self):
        """Creating a booking via the API generates an audit log entry."""
        from datetime import timedelta

        from django.utils import timezone

        from bookings.models import AvailabilitySlot
        slot_date = timezone.localdate() + timedelta(days=3)
        AvailabilitySlot.objects.create(
            creator=self.creator_profile,
            date=slot_date,
            start_time=time(9, 0),
            end_time=time(10, 0),
        )
        token = self._login()

        self.client.post(
            "/api/bookings/",
            data=json.dumps({
                "creator_id": self.creator_profile.id,
                "date": slot_date.isoformat(),
                "time_slot": time(9, 0).isoformat(),
                "description": "Audited booking.",
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {token}",
        )

        self.assertTrue(
            AuditLog.objects.filter(
                action="security_event",
                resource_type="Appointment",
                user=self.user,
                details__event_type="booking_created",
            ).exists(),
            "Booking creation should create an audit log entry",
        )

    @override_settings(LOAD_TEST_AI_MOCK=True)
    def test_audit_log_ai_chat(self):
        """AI chat generates an audit log entry."""
        token = self._login()

        with patch("ai_assistant.services.AIService.get_response") as mock:
            mock.return_value = {
                "message": "Legal advice.",
                "category": CreatorProfile.Skill.GRAPHIC_DESIGN,
                "is_in_scope": True,
            }
            self.client.post(
                "/api/ai/chat/",
                data=json.dumps({"message": "I need legal help."}),
                content_type="application/json",
                HTTP_AUTHORIZATION=f"Bearer {token}",
            )

        self.assertTrue(
            AuditLog.objects.filter(
                action="security_event",
                resource_type="AIChatSession",
                user=self.user,
                details__event_type="ai_session_created",
            ).exists(),
            "AI chat should create an audit log entry",
        )

    def test_audit_log_notification_listed(self):
        """Listing notifications via the API generates an audit log entry.

        Uses ``/api/v1/notifications/`` (the versioned Ninja API path)
        instead of ``/api/notifications/`` because the latter is intercepted
        by ``community.urls`` before reaching the Ninja router.
        """
        Notification.objects.create(
            recipient=self.user,
            title="Audit test notification",
            message="Verify audit logging on list.",
        )
        token = self._login()

        response = self.client.get(
            "/api/v1/notifications/",
            HTTP_AUTHORIZATION=f"Bearer {token}",
        )
        self.assertEqual(response.status_code, 200)

        self.assertTrue(
            AuditLog.objects.filter(
                action="security_event",
                resource_type="Notification",
                user=self.user,
                details__event_type="notification_listed",
            ).exists(),
            "Notification list should create an audit log entry",
        )

    def test_audit_log_notification_marked_read(self):
        """Marking a notification as read via the API generates an audit log entry.

        Uses ``/api/v1/notifications/`` (the versioned Ninja API path)
        to match the same pattern as the list test.
        """
        notif = Notification.objects.create(
            recipient=self.user,
            title="Mark-read audit test",
            message="Verify audit logging on mark-as-read.",
        )
        token = self._login()

        response = self.client.patch(
            f"/api/v1/notifications/{notif.id}/read/",
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {token}",
        )
        self.assertEqual(response.status_code, 200)

        self.assertTrue(
            AuditLog.objects.filter(
                action="security_event",
                resource_type="Notification",
                user=self.user,
                resource_id=str(notif.id),
                details__event_type="notification_marked_read",
            ).exists(),
            "Marking a notification as read should create an audit log entry",
        )

    def test_audit_trail_endpoint(self):
        """Authenticated user can view their own audit log via /api/audit/."""
        token = self._login()

        # Perform an action that generates an audit entry
        self.client.post(
            "/api/jobs/",
            data=json.dumps({
                "title": "Audit trail test",
                "description": "Verify endpoint.",
                "skill_category": CreatorProfile.Skill.COMMERCIAL,
                "budget": 10000,
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {token}",
        )

        response = self.client.get(
            "/api/audit/",
            HTTP_AUTHORIZATION=f"Bearer {token}",
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("items", data)
        self.assertIn("count", data)
        self.assertGreater(len(data["items"]), 0)
        # Verify the entry shape
        entry = data["items"][0]
        self.assertIn("action", entry)
        self.assertIn("resource_type", entry)
        self.assertIn("resource_id", entry)
        self.assertIn("ip_address", entry)
        self.assertIn("timestamp", entry)

        # Verify this user's job creation event is visible
        job_events = [e for e in data["items"] if e["details"].get("event_type") == "job_created"]
        self.assertGreater(len(job_events), 0)

    def test_audit_trail_supports_limit_offset(self):
        """Audit trail endpoint paginates the current user's audit records."""
        for idx in range(3):
            AuditLog.objects.create(
                user=self.user,
                action="login",
                resource_type="User",
                resource_id=str(self.user.id),
                details={"idx": idx},
                ip_address="127.0.0.1",
            )
        token = self._login()

        response = self.client.get(
            "/api/audit/?limit=2&offset=1",
            HTTP_AUTHORIZATION=f"Bearer {token}",
        )

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("items", data)
        self.assertEqual(len(data["items"]), 2)
        self.assertEqual(data["count"], 4)

    def test_audit_trail_requires_auth(self):
        """Audit trail endpoint rejects unauthenticated requests."""
        response = self.client.get("/api/audit/")
        self.assertEqual(response.status_code, 401)

    def test_audit_trail_isolated_per_user(self):
        """Each user only sees their own audit log entries."""
        # Create an audit entry for another user
        other_user = User.objects.create_user(
            username="otheruser",
            email="other@example.com",
            password="testpassword123",
            role=User.Role.CLIENT,
        )
        AuditLog.objects.create(
            user=other_user,
            action="login",
            resource_type="User",
            resource_id=str(other_user.id),
            details={},
            ip_address="127.0.0.1",
        )

        token = self._login()
        response = self.client.get(
            "/api/audit/",
            HTTP_AUTHORIZATION=f"Bearer {token}",
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        # Should not include the other user's entry
        other_entries = [e for e in data["items"] if e["resource_id"] == str(other_user.id)]
        self.assertEqual(len(other_entries), 0)
