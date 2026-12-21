"""
E2E browser tests covering the full booking and payment lifecycle.

Uses Playwright for browser navigation and content verification, and Django's
test client for complex form submissions (calendar booking, callbacks) to avoid
CSRF and JS interaction issues — matching the pattern established in
test_client_creator_journey.py.

Covers:
- Creator directory and profile detail pages render correctly
- Booking calendar page renders with slot and event type info
- Full lifecycle: book -> checkout -> callback -> mark complete -> review
- Payment callback simulation and wallet credit verification
- Creator completes appointment and rating recalculates
- Edge cases: duplicate booking guard, duplicate review rejection
"""

import json
from datetime import time as Time
from datetime import timedelta
from decimal import Decimal

from django.test import override_settings
from django.urls import reverse
from django.utils import timezone

from bookings.models import Appointment, AvailabilitySlot
from payments.models import Payment, Wallet, WalletTransaction
from profiles.models import CreatorProfile
from sitewide.tests.e2e.base import PlaywrightTestCase
from users.models import User


@override_settings(
    PLATFORM_COMMISSION_RATE=0.07,
    MIN_PAYOUT_AMOUNT=50,
    MPESA_MOCK_ENABLED="True",
    DEBUG=True,
)
class BookingPaymentFlowE2ETests(PlaywrightTestCase):
    """E2E browser tests for the appointment booking and payment lifecycle."""

    def setUp(self):
        super().setUp()

        # ── Creator setup ─────────────────────────────────────────────
        self.creator_user = User.objects.create_user(
            username="adv_booking_e2e",
            email="adv-booking-e2e@example.com",
            password="StrongPass123!",
            role=User.Role.CREATOR,
            is_email_verified=True,
        )
        self.profile = CreatorProfile.objects.create(
            user=self.creator_user,
            city=CreatorProfile.County.NAIROBI,
            skill_category=CreatorProfile.Skill.GRAPHIC_DESIGN,
            is_verified=True,
            hourly_rate=Decimal("5000.00"),
            phone="0712345678",
            bio="Experienced family and divorce creator with 10+ years of practice.",
        )

        # ── Client setup ───────────────────────────────────────────────
        self.client_user = User.objects.create_user(
            username="client_booking_e2e",
            email="client-booking-e2e@example.com",
            password="StrongPass123!",
            role=User.Role.CLIENT,
            is_email_verified=True,
        )

        # ── Availability slots for tomorrow ────────────────────────────
        self.tomorrow = timezone.localdate() + timedelta(days=1)
        self.slot_10am = AvailabilitySlot.objects.create(
            creator=self.profile,
            date=self.tomorrow,
            start_time=Time(10, 0),
            end_time=Time(10, 30),
            is_booked=False,
        )
        self.slot_11am = AvailabilitySlot.objects.create(
            creator=self.profile,
            date=self.tomorrow,
            start_time=Time(11, 0),
            end_time=Time(11, 30),
            is_booked=False,
        )

    # ─────────────────────────────────────────────────────────────────────
    # Flow 1: Creator directory and profile pages render
    # ─────────────────────────────────────────────────────────────────────

    def test_01_creator_directory_and_profile_pages_render(self):
        """Verify the creator directory and detail pages load correctly."""
        self.login_client(self.client_user.username, "StrongPass123!")

        # Creator directory
        directory_url = f"{self.live_server_url}{reverse('creators_directory')}"
        self.page.goto(directory_url)
        self.page.wait_for_load_state("networkidle")
        self.assertIn("Find Creators", self.page.content())

        # Creator profile detail
        detail_url = f"{self.live_server_url}{reverse('creator_detail', args=[self.profile.id])}"
        self.page.goto(detail_url)
        self.page.wait_for_load_state("networkidle")
        content = self.page.content()
        self.assertIn("Experienced family", content)
        self.assertIn("Book a Session", content)

    # ─────────────────────────────────────────────────────────────────────
    # Flow 2: Booking calendar page renders with slots
    # ─────────────────────────────────────────────────────────────────────

    def test_02_booking_calendar_page_renders(self):
        """Booking page loads with the calendar UI and event type info."""
        self.login_client(self.client_user.username, "StrongPass123!")

        book_url = f"{self.live_server_url}{reverse('book_creator', args=[self.profile.id])}"
        self.page.goto(book_url)
        self.page.wait_for_load_state("networkidle")

        content = self.page.content()
        self.assertIn("Confirm and Pay", content)
        self.assertIn("Available times", content)
        self.assertIn("KES 5,000", content)

    # ─────────────────────────────────────────────────────────────────────
    # Flow 3: Client completes checkout (Django POST + browser verify)
    # ─────────────────────────────────────────────────────────────────────

    def test_03_client_completes_checkout_initiates_payment(self):
        """
        Create a pending appointment (via Django test client), then navigate
        the browser through the checkout flow to verify the UI and payment
        creation.
        """
        # Create appointment via Django test client (calendar UI is JS-heavy)
        self.client.force_login(self.client_user)
        book_resp = self.client.post(
            reverse("book_creator", args=[self.profile.id]),
            {"slot_key": str(self.slot_10am.id), "message": "Checkout E2E test."},
        )
        self.assertEqual(book_resp.status_code, 302)
        appointment = Appointment.objects.first()
        self.assertIsNotNone(appointment)

        # Now use the browser to navigate checkout
        self.login_client(self.client_user.username, "StrongPass123!")

        checkout_url = f"{self.live_server_url}{reverse('checkout', args=[appointment.id])}"
        self.page.goto(checkout_url)
        self.page.wait_for_load_state("networkidle")

        # Fill in phone and submit
        self.page.fill('input[name="phone_number"]', "0712345678")
        self.submit_and_wait('form:has(input[name="phone_number"]) button[type="submit"]')

        self.assertIn("appointments/client", self.page.url)

        # Verify payment created
        payment = Payment.objects.last()
        self.assertIsNotNone(payment)
        self.assertEqual(payment.status, Payment.Status.PENDING)
        self.assertEqual(payment.appointment, appointment)

    # ─────────────────────────────────────────────────────────────────────
    # Flow 4: Simulate M-Pesa callback (Django POST + browser verify)
    # ─────────────────────────────────────────────────────────────────────

    def test_04_mpesa_callback_reconciles_payment_and_credits_wallet(self):
        """Simulate M-Pesa callback via Django client; verify in browser."""
        # Create appointment and pending payment
        self.client.force_login(self.client_user)
        book_resp = self.client.post(
            reverse("book_creator", args=[self.profile.id]),
            {"slot_key": str(self.slot_10am.id), "message": "Callback test."},
        )
        self.assertEqual(book_resp.status_code, 302)
        appointment = Appointment.objects.first()

        # Initiate payment via Django test client
        self.client.post(
            reverse("checkout", args=[appointment.id]),
            {"phone_number": "0712345678"},
        )
        payment = Payment.objects.get(appointment=appointment)
        self.assertEqual(payment.status, Payment.Status.PENDING)

        # Simulate callback via Django test client
        callback_payload = {
            "Body": {
                "stkCallback": {
                    "CheckoutRequestID": payment.checkout_request_id,
                    "ResultCode": 0,
                    "ResultDesc": "Success",
                    "CallbackMetadata": {
                        "Item": [
                            {"Name": "Amount", "Value": str(payment.amount)},
                            {"Name": "MpesaReceiptNumber", "Value": "MOCK123456"},
                        ]
                    },
                }
            }
        }
        callback_resp = self.client.post(
            reverse("payment_callback"),
            data=json.dumps(callback_payload),
            content_type="application/json",
        )
        self.assertEqual(callback_resp.status_code, 200)

        # Verify state in browser
        self.login_creator(self.creator_user.username, "StrongPass123!")
        appt_detail_url = f"{self.live_server_url}{reverse('appointment_detail', args=[appointment.id])}"
        self.page.goto(appt_detail_url)
        self.page.wait_for_load_state("networkidle")
        self.assertIn("Confirmed", self.page.content())

        # Verify payment and wallet in DB
        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.COMPLETED)

        appointment.refresh_from_db()
        self.assertEqual(appointment.status, Appointment.Status.CONFIRMED)
        self.assertIsNotNone(appointment.meeting_link)

        wallet = Wallet.objects.get(user=self.creator_user)
        self.assertEqual(wallet.balance, Decimal("4650.00"))

        txn = WalletTransaction.objects.get(wallet=wallet)
        self.assertEqual(txn.amount, Decimal("4650.00"))
        self.assertEqual(txn.transaction_type, WalletTransaction.TransactionType.EARNING)

    # ─────────────────────────────────────────────────────────────────────
    # Flow 5: Creator marks appointment complete
    # ─────────────────────────────────────────────────────────────────────

    def test_05_creator_marks_appointment_complete(self):
        """Creator completes appointment via detail page; verify in browser."""
        # Create confirmed appointment with completed payment
        appointment = Appointment.objects.create(
            client=self.client_user,
            creator=self.profile,
            date=self.tomorrow,
            time=self.slot_10am.start_time,
            message="Complete test.",
            status=Appointment.Status.CONFIRMED,
            slot=self.slot_10am,
            meeting_link="https://meet.jit.si/UjuziSpace-E2E-TEST",
        )
        Payment.objects.create(
            appointment=appointment,
            amount=Decimal("5000.00"),
            phone_number="254712345678",
            transaction_code="E2E_COMPLETE_TXN_001",
            receipt_number="E2ERCPT001",
            status=Payment.Status.COMPLETED,
        )

        # Complete via Django test client
        self.client.force_login(self.creator_user)
        complete_resp = self.client.post(
            reverse("mark_appointment_complete", args=[appointment.id])
        )
        self.assertEqual(complete_resp.status_code, 302)

        appointment.refresh_from_db()
        self.assertEqual(appointment.status, Appointment.Status.COMPLETED)

        # Verify in browser
        self.login_creator(self.creator_user.username, "StrongPass123!")
        detail_url = f"{self.live_server_url}{reverse('appointment_detail', args=[appointment.id])}"
        self.page.goto(detail_url)
        self.page.wait_for_load_state("networkidle")
        self.assertIn("Completed", self.page.content())

    # ─────────────────────────────────────────────────────────────────────
    # Flow 6: Client submits review and rating
    # ─────────────────────────────────────────────────────────────────────

    def test_06_client_submits_review_and_rating_updates(self):
        """Client reviews a completed appointment via browser; verify rating."""
        # Create completed appointment
        appointment = Appointment.objects.create(
            client=self.client_user,
            creator=self.profile,
            date=self.tomorrow,
            time=self.slot_10am.start_time,
            message="Review test.",
            status=Appointment.Status.COMPLETED,
            slot=self.slot_10am,
            meeting_link="https://meet.jit.si/UjuziSpace-E2E-REVIEW",
        )
        Payment.objects.create(
            appointment=appointment,
            amount=Decimal("5000.00"),
            phone_number="254712345678",
            transaction_code="E2E_REVIEW_TXN_001",
            receipt_number="E2ERCPT002",
            status=Payment.Status.COMPLETED,
        )

        # Submit review via browser
        self.login_client(self.client_user.username, "StrongPass123!")

        review_url = f"{self.live_server_url}{reverse('submit_review', args=[appointment.id])}"
        self.page.goto(review_url)
        self.page.wait_for_load_state("networkidle")

        # Set rating via JS (field may be hidden star-widget input)
        self.page.evaluate(
            "() => { const i = document.querySelector('input[name=\"rating\"]'); if (i) i.value = '5'; }"
        )
        self.page.fill(
            'textarea[name="comment"]',
            "Excellent service! The creator was very professional and helpful.",
        )
        self.submit_and_wait("form:has(textarea[name='comment']) button[type='submit']")

        self.assertIn("appointments/client", self.page.url)

        # Verify review and rating
        appointment.refresh_from_db()
        self.assertTrue(hasattr(appointment, "review"))
        self.assertEqual(appointment.review.rating, 5)
        self.assertEqual(
            appointment.review.comment,
            "Excellent service! The creator was very professional and helpful.",
        )
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.rating, 5.0)
        self.assertEqual(self.profile.review_count, 1)

    # ─────────────────────────────────────────────────────────────────────
    # Flow 7: Duplicate booking guard
    # ─────────────────────────────────────────────────────────────────────

    def test_07_duplicate_booking_rejected(self):
        """Booking an already-booked slot is rejected."""
        self.slot_10am.is_booked = True
        self.slot_10am.save()

        self.client.force_login(self.client_user)
        resp = self.client.post(
            reverse("book_creator", args=[self.profile.id]),
            {"slot_key": str(self.slot_10am.id), "message": "Should fail."},
        )

        # Should render the booking page again with error, not redirect
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(Appointment.objects.count(), 0)

    # ─────────────────────────────────────────────────────────────────────
    # Flow 8: Duplicate review rejected
    # ─────────────────────────────────────────────────────────────────────

    def test_08_duplicate_review_rejected(self):
        """Submitting a review twice is rejected."""
        appointment = Appointment.objects.create(
            client=self.client_user,
            creator=self.profile,
            date=self.tomorrow,
            time=self.slot_10am.start_time,
            message="Duplicate review test.",
            status=Appointment.Status.COMPLETED,
            slot=self.slot_10am,
        )
        from profiles.models import Review
        Review.objects.create(appointment=appointment, rating=4, comment="Good service.")
        appointment.creator.recalculate_rating()

        # Try to submit another review via browser
        self.login_client(self.client_user.username, "StrongPass123!")

        review_url = f"{self.live_server_url}{reverse('submit_review', args=[appointment.id])}"
        self.page.goto(review_url)
        self.page.wait_for_load_state("networkidle")

        # Should be redirected because already reviewed
        self.assertIn("appointments/client", self.page.url)

        # Only one review exists
        self.assertEqual(Review.objects.filter(appointment=appointment).count(), 1)
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.rating, 4.0)

    # ─────────────────────────────────────────────────────────────────────
    # Flow 9: Appointment detail page renders
    # ─────────────────────────────────────────────────────────────────────

    def test_09_appointment_detail_page_renders(self):
        """Client views their confirmed appointment detail."""
        appointment = Appointment.objects.create(
            client=self.client_user,
            creator=self.profile,
            date=self.tomorrow,
            time=self.slot_10am.start_time,
            message="Detail view test.",
            status=Appointment.Status.CONFIRMED,
            slot=self.slot_10am,
            meeting_link="https://meet.jit.si/UjuziSpace-E2E-DETAIL",
        )

        self.login_client(self.client_user.username, "StrongPass123!")

        detail_url = f"{self.live_server_url}{reverse('appointment_detail', args=[appointment.id])}"
        self.page.goto(detail_url)
        self.page.wait_for_load_state("networkidle")

        content = self.page.content()
        self.assertIn("Detail view test", content)
        self.assertIn("Confirmed", content)

    # ─────────────────────────────────────────────────────────────────────
    # Flow 10: Full end-to-end lifecycle
    # ─────────────────────────────────────────────────────────────────────

    def test_10_full_lifecycle_booking_to_review(self):
        """Complete lifecycle: book -> pay -> callback -> complete -> review."""
        # Step 1: Book (Django client)
        self.client.force_login(self.client_user)
        book_resp = self.client.post(
            reverse("book_creator", args=[self.profile.id]),
            {"slot_key": str(self.slot_11am.id), "message": "Full lifecycle E2E."},
        )
        self.assertEqual(book_resp.status_code, 302)
        appointment = Appointment.objects.first()

        # Step 2: Checkout (Django client)
        self.client.post(
            reverse("checkout", args=[appointment.id]),
            {"phone_number": "0712345678"},
        )
        payment = Payment.objects.get(appointment=appointment)
        self.assertEqual(payment.status, Payment.Status.PENDING)

        # Step 3: Simulate callback (Django client)
        callback_payload = {
            "Body": {
                "stkCallback": {
                    "CheckoutRequestID": payment.checkout_request_id,
                    "ResultCode": 0,
                    "ResultDesc": "Success",
                    "CallbackMetadata": {
                        "Item": [
                            {"Name": "Amount", "Value": str(payment.amount)},
                            {"Name": "MpesaReceiptNumber", "Value": "FULLMOCK001"},
                        ]
                    },
                }
            }
        }
        self.client.post(
            reverse("payment_callback"),
            data=json.dumps(callback_payload),
            content_type="application/json",
        )
        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.COMPLETED)
        appointment.refresh_from_db()
        self.assertEqual(appointment.status, Appointment.Status.CONFIRMED)

        # Step 4: Creator completes (Django client)
        self.client.force_login(self.creator_user)
        self.client.post(reverse("mark_appointment_complete", args=[appointment.id]))
        appointment.refresh_from_db()
        self.assertEqual(appointment.status, Appointment.Status.COMPLETED)

        # Step 5: Client reviews (Browser)
        self.login_client(self.client_user.username, "StrongPass123!")

        review_url = f"{self.live_server_url}{reverse('submit_review', args=[appointment.id])}"
        self.page.goto(review_url)
        self.page.wait_for_load_state("networkidle")

        self.page.evaluate(
            "() => { const i = document.querySelector('input[name=\"rating\"]'); if (i) i.value = '5'; }"
        )
        self.page.fill('textarea[name="comment"]', "Excellent end-to-end experience!")
        self.submit_and_wait("form:has(textarea[name='comment']) button[type='submit']")

        self.assertIn("appointments/client", self.page.url)

        # Verify
        appointment.refresh_from_db()
        self.assertTrue(hasattr(appointment, "review"))
        self.assertEqual(appointment.review.rating, 5)
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.rating, 5.0)
        self.assertEqual(self.profile.review_count, 1)

        wallet = Wallet.objects.get(user=self.creator_user)
        expected_net = Decimal("5000.00") * (Decimal("1") - Decimal("0.07"))
        self.assertEqual(wallet.balance, expected_net)
