"""
End-to-end integration tests for the appointment booking and payment workflow.
Covers:
- Discovery & Booking initiation (creating PENDING appointment)
- Checkout & M-Pesa STK Push simulation
- Signed M-Pesa Webhook Callback processing & Wallet credit (net of 7% platform fee)
- Creator marking appointment as COMPLETED
- Client submitting rating & review
"""

import json
from datetime import time, timedelta
from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from bookings.models import Appointment, AvailabilitySlot
from payments.models import Payment, Wallet, WalletTransaction
from profiles.models import CreatorProfile
from users.models import User


class FakeChannelLayer:
    def __init__(self):
        self.sent = []

    async def group_send(self, group, message):
        self.sent.append((group, message))


@override_settings(
    PLATFORM_COMMISSION_RATE=0.07,
    MPESA_MOCK_ENABLED="True",
    DEBUG=True,  # Allow M-Pesa callback verification without secret in test mode
)
class BookingPaymentWorkflowIntegrationTests(TestCase):
    """
    Full end-to-end integration test suite for Ujuzi.Space appointment marketplace.
    """

    def setUp(self):
        # 1. Create Creator & Profile
        self.creator_user = User.objects.create_user(
            username="workflow_creator",
            email="workflow-adv@example.com",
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

        # 2. Create Client
        self.client_user = User.objects.create_user(
            username="workflow_client",
            email="workflow-client@example.com",
            password="StrongPass123!",
            role=User.Role.CLIENT,
            is_email_verified=True,
        )

        # 3. Create Availability Slot for tomorrow
        self.tomorrow = timezone.localdate() + timedelta(days=1)
        self.slot = AvailabilitySlot.objects.create(
            creator=self.profile,
            date=self.tomorrow,
            start_time=time(10, 0),
            end_time=time(10, 30),
            is_booked=False,
        )

    @patch("channels.layers.get_channel_layer", return_value=FakeChannelLayer())
    @patch("bookings.services.appointments.EmailService.send_appointment_confirmed")
    def test_end_to_end_booking_payment_and_review_workflow(self, mock_email, mock_channel):
        """
        Executes the complete marketplace lifecycle from client booking through
        payment reconciliation, creator completion, and client review.
        """
        # ── Step 1: Client books appointment ──────────────────────────────────
        self.client.force_login(self.client_user)
        book_url = reverse("book_creator", args=[self.profile.id])

        response = self.client.post(book_url, {
            "slot_key": str(self.slot.id),
            "message": "Need consultation on estate planning and family law.",
            "service": "consultation",
        })

        # Should create appointment and redirect to checkout
        self.assertEqual(Appointment.objects.count(), 1)
        appointment = Appointment.objects.first()
        self.assertEqual(appointment.status, Appointment.Status.PENDING)
        self.assertEqual(appointment.client, self.client_user)
        self.assertEqual(appointment.creator, self.profile)
        self.assertRedirects(response, reverse("checkout", args=[appointment.id]))

        # Verify slot is marked as booked
        self.slot.refresh_from_db()
        self.assertTrue(self.slot.is_booked)

        # ── Step 2: Client initiates M-Pesa Checkout ──────────────────────────
        checkout_url = reverse("checkout", args=[appointment.id])
        response = self.client.post(checkout_url, {
            "phone_number": "0712345678",
        })

        self.assertRedirects(response, reverse("client_appointments"))
        self.assertEqual(Payment.objects.count(), 1)
        payment = Payment.objects.first()
        self.assertEqual(payment.status, Payment.Status.PENDING)
        self.assertEqual(payment.amount, Decimal("5000.00"))
        self.assertIsNotNone(payment.checkout_request_id)
        self.assertEqual(payment.phone_number, "254712345678")

        # ── Step 3: Safaricom M-Pesa Webhook Callback arrives ─────────────────
        callback_payload = {
            "Body": {
                "stkCallback": {
                    "CheckoutRequestID": payment.checkout_request_id,
                    "ResultCode": 0,
                    "ResultDesc": "The service request is processed successfully.",
                    "CallbackMetadata": {
                        "Item": [
                            {"Name": "Amount", "Value": str(payment.amount)},
                            {"Name": "MpesaReceiptNumber", "Value": "WF98765432"},
                            {"Name": "PhoneNumber", "Value": 254712345678},
                        ]
                    },
                }
            }
        }

        callback_url = reverse("payment_callback")
        response = self.client.post(
            callback_url,
            data=json.dumps(callback_payload),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(json.loads(response.content), {"status": "ok"})

        # Verify Payment is COMPLETED
        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.COMPLETED)
        self.assertEqual(payment.receipt_number, "")

        # Verify Appointment transitioned to CONFIRMED
        appointment.refresh_from_db()
        self.assertEqual(appointment.status, Appointment.Status.CONFIRMED)
        self.assertIsNotNone(appointment.meeting_link)

        # Verify Creator Wallet credited net of 7% fee (5000 - 350 = 4650)
        wallet = Wallet.objects.get(user=self.creator_user)
        self.assertEqual(wallet.balance, Decimal("4650.00"))
        txn = WalletTransaction.objects.get(wallet=wallet)
        self.assertEqual(txn.amount, Decimal("4650.00"))
        self.assertEqual(txn.transaction_type, WalletTransaction.TransactionType.EARNING)
        self.assertIn(payment.transaction_code, txn.reference)

        # ── Step 4: Creator marks appointment as COMPLETED ───────────────────
        self.client.force_login(self.creator_user)
        complete_url = reverse("mark_appointment_complete", args=[appointment.id])
        response = self.client.post(complete_url)

        self.assertRedirects(response, reverse("creator_appointments"))
        appointment.refresh_from_db()
        self.assertEqual(appointment.status, Appointment.Status.COMPLETED)

        # ── Step 5: Client submits review & rating ────────────────────────────
        self.client.force_login(self.client_user)
        review_url = reverse("submit_review", args=[appointment.id])
        response = self.client.post(review_url, {
            "rating": "5",
            "comment": "Outstanding consultation! Clear, professional, and very helpful.",
        })

        self.assertRedirects(response, reverse("client_appointments"))
        appointment.refresh_from_db()
        self.assertTrue(hasattr(appointment, "review"))
        self.assertEqual(appointment.review.rating, 5)
        self.assertEqual(appointment.review.comment, "Outstanding consultation! Clear, professional, and very helpful.")

        # Verify creator rating was recalculated
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.rating, 5.0)
        self.assertEqual(self.profile.review_count, 1)
