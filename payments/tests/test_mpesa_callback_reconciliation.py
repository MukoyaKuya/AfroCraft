from datetime import date, time
from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase

from bookings.models import Appointment
from bookings.services.appointments import process_mpesa_callback
from payments.models import Payment, Wallet, WalletTransaction
from profiles.models import CreatorProfile
from users.models import User


class MpesaCallbackReconciliationTests(TestCase):
    def setUp(self):
        self.client_user = User.objects.create_user(
            username="callback_client",
            email="callback_client@example.com",
            password="testpassword123",
            role=User.Role.CLIENT,
        )
        self.creator_user = User.objects.create_user(
            username="callback_creator",
            email="callback_creator@example.com",
            password="testpassword123",
            role=User.Role.CREATOR,
        )
        self.creator_profile = CreatorProfile.objects.create(
            user=self.creator_user,
            skill_category=CreatorProfile.Skill.GRAPHIC_DESIGN,
            city=CreatorProfile.County.NAIROBI,
            is_verified=True,
            years_of_experience=6,
            hourly_rate=5000,
        )
        self.appointment = Appointment.objects.create(
            client=self.client_user,
            creator=self.creator_profile,
            date=date(2026, 7, 20),
            time=time(10, 0),
            message="Callback reconciliation test.",
            status=Appointment.Status.PENDING,
        )
        self.payment = Payment.objects.create(
            appointment=self.appointment,
            amount=Decimal("5000.00"),
            transaction_code="PENDING-CALLBACK-1",
            phone_number="254700000000",
            checkout_request_id="CALLBACK_CHECKOUT_1",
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

    @patch("bookings.services.appointments.EmailService.send_appointment_confirmed")
    def test_successful_callback_confirms_payment_and_appointment(self, mock_email):
        success, message, status_code = process_mpesa_callback(self._callback_payload())

        self.assertTrue(success)
        self.assertEqual(message, "ok")
        self.assertEqual(status_code, 200)
        self.payment.refresh_from_db()
        self.appointment.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.Status.COMPLETED)
        self.assertEqual(self.payment.receipt_number, "")
        self.assertEqual(self.appointment.status, Appointment.Status.CONFIRMED)
        self.assertTrue(self.appointment.meeting_link)
        mock_email.assert_called_once_with(self.appointment)

    @patch("bookings.services.appointments.EmailService.send_appointment_confirmed")
    def test_successful_callback_is_idempotent(self, mock_email):
        process_mpesa_callback(self._callback_payload())
        success, message, status_code = process_mpesa_callback(self._callback_payload())

        self.assertTrue(success)
        self.assertEqual(message, "already_processed")
        self.assertEqual(status_code, 200)
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.Status.COMPLETED)
        self.assertEqual(mock_email.call_count, 1)

    @patch("bookings.services.appointments.EmailService.send_appointment_confirmed")
    def test_amount_mismatch_fails_payment_without_confirming_appointment(self, mock_email):
        success, message, status_code = process_mpesa_callback(self._callback_payload(amount=100))

        self.assertFalse(success)
        self.assertEqual(message, "Amount mismatch; payment remains pending")
        self.assertEqual(status_code, 409)
        self.payment.refresh_from_db()
        self.appointment.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.Status.PENDING)
        self.assertEqual(self.appointment.status, Appointment.Status.PENDING)
        mock_email.assert_not_called()

    @patch("bookings.services.appointments.EmailService.send_appointment_confirmed")
    def test_malformed_callback_amount_fails_closed(self, mock_email):
        payload = self._callback_payload()
        payload["CallbackMetadata"]["Item"] = [
            {"Value": "5000.00"},
            {"Name": "MpesaReceiptNumber", "Value": "QFH123456"},
        ]

        success, message, status_code = process_mpesa_callback(payload)

        self.assertFalse(success)
        self.assertEqual(message, "Amount mismatch; payment remains pending")
        self.assertEqual(status_code, 409)
        self.payment.refresh_from_db()
        self.appointment.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.Status.PENDING)
        self.assertEqual(self.appointment.status, Appointment.Status.PENDING)
        mock_email.assert_not_called()

    @patch("bookings.services.appointments.EmailService.send_appointment_confirmed")
    def test_failed_callback_records_failed_payment(self, mock_email):
        success, message, status_code = process_mpesa_callback(self._callback_payload(result_code=1032))

        self.assertTrue(success)
        self.assertEqual(message, "failed_recorded")
        self.assertEqual(status_code, 200)
        self.payment.refresh_from_db()
        self.appointment.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.Status.FAILED)
        self.assertEqual(self.appointment.status, Appointment.Status.PENDING)
        mock_email.assert_not_called()

    @patch("bookings.services.appointments.EmailService.send_appointment_confirmed")
    def test_failed_callback_is_idempotent(self, mock_email):
        process_mpesa_callback(self._callback_payload(result_code=1032))
        success, message, status_code = process_mpesa_callback(self._callback_payload(result_code=1032))

        self.assertTrue(success)
        self.assertEqual(message, "already_processed")
        self.assertEqual(status_code, 200)
        self.payment.refresh_from_db()
        self.appointment.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.Status.FAILED)
        self.assertEqual(self.appointment.status, Appointment.Status.PENDING)
        mock_email.assert_not_called()

    @patch("bookings.services.appointments.EmailService.send_appointment_confirmed")
    @patch("payments.providers.mpesa.MpesaService")
    def test_reconcile_pending_mpesa_payments_success(self, mock_mpesa_class, mock_email):
        from datetime import timedelta

        from django.utils import timezone

        from payments.tasks import reconcile_pending_mpesa_payments

        Payment.objects.filter(id=self.payment.id).update(created_at=timezone.now() - timedelta(minutes=10))
        mock_mpesa_class.return_value.stk_push_query.return_value = {
            "ResponseCode": "0",
            "ResultCode": "0",
            "ResultDesc": "The service request is processed successfully.",
        }

        res = reconcile_pending_mpesa_payments()
        self.assertIn("Reconciled 1 payments", res)
        self.payment.refresh_from_db()
        self.appointment.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.Status.COMPLETED)
        self.assertEqual(self.appointment.status, Appointment.Status.CONFIRMED)
        mock_mpesa_class.return_value.stk_push_query.assert_called_once_with(self.payment.checkout_request_id)

    @patch("payments.providers.mpesa.MpesaService")
    def test_reconcile_pending_mpesa_payments_failure(self, mock_mpesa_class):
        from datetime import timedelta

        from django.utils import timezone

        from payments.tasks import reconcile_pending_mpesa_payments

        Payment.objects.filter(id=self.payment.id).update(created_at=timezone.now() - timedelta(minutes=10))
        mock_mpesa_class.return_value.stk_push_query.return_value = {
            "ResponseCode": "0",
            "ResultCode": "1032",
            "ResultDesc": "Request cancelled by user.",
        }

        res = reconcile_pending_mpesa_payments()
        self.assertIn("Reconciled 1 payments", res)
        self.payment.refresh_from_db()
        self.appointment.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.Status.FAILED)
        self.assertEqual(self.appointment.status, Appointment.Status.CANCELLED)
        mock_mpesa_class.return_value.stk_push_query.assert_called_once_with(self.payment.checkout_request_id)

    @patch("bookings.services.appointments.EmailService.send_appointment_confirmed")
    @patch("payments.providers.mpesa.MpesaService")
    def test_legacy_process_payment_callback_uses_canonical_flow(self, mock_mpesa_class, mock_email):
        from payments.tasks import process_payment_callback

        mock_mpesa_class.return_value.stk_push_query.return_value = {
            "ResponseCode": "0",
            "ResultCode": "0",
            "ResultDesc": "The service request is processed successfully.",
            "CheckoutRequestID": self.payment.checkout_request_id,
        }

        result = process_payment_callback(self.payment.id)

        self.assertIn("canonical callback", result)
        self.payment.refresh_from_db()
        self.appointment.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.Status.COMPLETED)
        self.assertEqual(self.appointment.status, Appointment.Status.CONFIRMED)
        self.assertTrue(self.appointment.meeting_link)
        wallet = Wallet.objects.get(user=self.creator_user)
        self.assertEqual(WalletTransaction.objects.filter(wallet=wallet).count(), 1)
        mock_email.assert_called_once_with(self.appointment)
