from datetime import date, time
from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase

from bookings.models import Appointment
from payments.callbacks import process_appointment_mpesa_callback
from payments.models import Payment, Wallet, WalletTransaction
from profiles.models import CreatorProfile
from users.models import User


class PaymentsCallbackOrchestrationTests(TestCase):
    def setUp(self):
        self.client_user = User.objects.create_user(
            username="callbacks_client",
            email="callbacks_client@example.com",
            password="testpassword123",
            role=User.Role.CLIENT,
        )
        self.creator_user = User.objects.create_user(
            username="callbacks_creator",
            email="callbacks_creator@example.com",
            password="testpassword123",
            role=User.Role.CREATOR,
        )
        self.creator_profile = CreatorProfile.objects.create(
            user=self.creator_user,
            skill_category=CreatorProfile.Skill.GRAPHIC_DESIGN,
            city=CreatorProfile.County.NAIROBI,
            is_verified=True,
            years_of_experience=5,
            hourly_rate=5000,
        )
        self.appointment = Appointment.objects.create(
            client=self.client_user,
            creator=self.creator_profile,
            date=date(2026, 7, 21),
            time=time(11, 0),
            message="Payments callback orchestration test.",
            status=Appointment.Status.PENDING,
        )
        self.payment = Payment.objects.create(
            appointment=self.appointment,
            amount=Decimal("5000.00"),
            transaction_code="PENDING-CALLBACKS-1",
            phone_number="254700000000",
            checkout_request_id="CALLBACKS_CHECKOUT_1",
            status=Payment.Status.PENDING,
        )

    def _callback_payload(self, *, amount=5000, result_code=0):
        return {
            "CheckoutRequestID": self.payment.checkout_request_id,
            "ResultCode": result_code,
            "CallbackMetadata": {
                "Item": [
                    {"Name": "Amount", "Value": amount},
                    {"Name": "MpesaReceiptNumber", "Value": "QFH123456"},
                ]
            },
        }

    @patch("payments.callbacks.EmailService.send_appointment_confirmed")
    def test_successful_callback_confirms_and_credits_wallet(self, mock_email):
        success, message, status_code = process_appointment_mpesa_callback(self._callback_payload())

        self.assertTrue(success)
        self.assertEqual(message, "ok")
        self.assertEqual(status_code, 200)

        self.payment.refresh_from_db()
        self.appointment.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.Status.COMPLETED)
        self.assertEqual(self.appointment.status, Appointment.Status.CONFIRMED)

        wallet = Wallet.objects.get(user=self.creator_user)
        self.assertEqual(wallet.balance, Decimal("4650.00"))
        self.assertEqual(WalletTransaction.objects.filter(wallet=wallet).count(), 1)
        mock_email.assert_called_once_with(self.appointment)

    @patch("payments.callbacks.EmailService.send_appointment_confirmed")
    def test_amount_mismatch_fails_closed(self, mock_email):
        success, message, status_code = process_appointment_mpesa_callback(
            self._callback_payload(amount=100)
        )

        self.assertFalse(success)
        self.assertEqual(message, "Amount mismatch; payment remains pending")
        self.assertEqual(status_code, 409)

        self.payment.refresh_from_db()
        self.appointment.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.Status.PENDING)
        self.assertEqual(self.appointment.status, Appointment.Status.PENDING)
        self.assertFalse(Wallet.objects.filter(user=self.creator_user).exists())
        mock_email.assert_not_called()

    @patch("payments.callbacks.EmailService.send_appointment_confirmed")
    def test_replayed_callback_is_idempotent(self, mock_email):
        payload = self._callback_payload()
        process_appointment_mpesa_callback(payload)
        success, message, status_code = process_appointment_mpesa_callback(payload)

        self.assertTrue(success)
        self.assertEqual(message, "already_processed")
        self.assertEqual(status_code, 200)

        wallet = Wallet.objects.get(user=self.creator_user)
        self.assertEqual(wallet.balance, Decimal("4650.00"))
        self.assertEqual(WalletTransaction.objects.filter(wallet=wallet).count(), 1)
        self.assertEqual(mock_email.call_count, 1)
