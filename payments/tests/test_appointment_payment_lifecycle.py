"""
Full lifecycle regression tests for appointment payment → wallet credit.

Expected behavior (once wallet credit is implemented in process_mpesa_callback):
- Successful callback → Payment.COMPLETED → Appointment.CONFIRMED → Wallet credited (net of fee)
- Replayed callback → idempotent (wallet NOT double-credited)
- Amount mismatch → Payment.FAILED, wallet NOT credited
- Failed callback → Payment.FAILED, wallet NOT credited
- Multiple appointments → each credit accumulates correctly
- Platform commission (7%) deducted from each credit
"""

from datetime import date, time
from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase, override_settings

from bookings.models import Appointment
from bookings.services.appointments import process_mpesa_callback
from payments.models import Payment, Wallet, WalletTransaction
from payments.services import AppointmentPaymentService
from profiles.models import CreatorProfile
from users.models import User


@override_settings(PLATFORM_COMMISSION_RATE=0.07)
class AppointmentPaymentLifecycleTests(TestCase):
    """
    Tests the full lifecycle of an appointment payment from callback through
    payment confirmation and wallet credit.
    """

    def setUp(self):
        self.client_user = User.objects.create_user(
            username="lifecycle_client",
            email="lifecycle-client@example.com",
            password="testpass123",
            role=User.Role.CLIENT,
        )
        self.creator_user = User.objects.create_user(
            username="lifecycle_adv",
            email="lifecycle-adv@example.com",
            password="testpass123",
            role=User.Role.CREATOR,
        )
        self.profile = CreatorProfile.objects.create(
            user=self.creator_user,
            skill_category=CreatorProfile.Skill.GRAPHIC_DESIGN,
            city=CreatorProfile.County.NAIROBI,
            is_verified=True,
            hourly_rate=5000,
        )
        self.appointment = Appointment.objects.create(
            client=self.client_user,
            creator=self.profile,
            date=date(2026, 8, 10),
            time=time(10, 0),
            message="Lifecycle test appointment.",
            status=Appointment.Status.PENDING,
        )
        self.payment = Payment.objects.create(
            appointment=self.appointment,
            amount=Decimal("5000.00"),
            transaction_code="PENDING-LIFECYCLE-TXN",
            phone_number="254700000001",
            checkout_request_id="LIFECYCLE_CHECKOUT_001",
            status=Payment.Status.PENDING,
        )

    def _callback_payload(self, *, amount=5000, result_code=0, receipt="LIFECYCLERCPT001"):
        """Helper to build a minimal callback payload."""
        return {
            "CheckoutRequestID": self.payment.checkout_request_id,
            "ResultCode": result_code,
            "CallbackMetadata": {
                "Item": [
                    {"Name": "Amount", "Value": amount},
                    {"Name": "MpesaReceiptNumber", "Value": receipt},
                ]
            },
        }

    # ── Success Path ───────────────────────────────────────────────────────

    @patch("bookings.services.appointments.EmailService.send_appointment_confirmed")
    def test_successful_callback_credits_wallet_with_net_amount(self, mock_email):
        """
        A successful M-Pesa callback should:
        1. Mark Payment as COMPLETED
        2. Mark Appointment as CONFIRMED
        3. Credit the creator's Wallet (amount minus 7% platform fee)
        4. Create a WalletTransaction with EARNING type
        """
        success, message, status_code = process_mpesa_callback(self._callback_payload())

        # Callback result
        self.assertTrue(success)
        self.assertEqual(message, "ok")
        self.assertEqual(status_code, 200)

        # Payment state
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.Status.COMPLETED)
        self.assertEqual(self.payment.receipt_number, "")

        # Appointment state
        self.appointment.refresh_from_db()
        self.assertEqual(self.appointment.status, Appointment.Status.CONFIRMED)
        self.assertIsNotNone(self.appointment.meeting_link)

        # Wallet credited (5000 - 7% = 4650)
        wallet = Wallet.objects.get(user=self.creator_user)
        self.assertEqual(wallet.balance, Decimal("4650.00"))

        # WalletTransaction created
        txn = WalletTransaction.objects.get(wallet=wallet)
        self.assertEqual(txn.amount, Decimal("4650.00"))
        self.assertEqual(txn.transaction_type, WalletTransaction.TransactionType.EARNING)
        self.assertIn(self.payment.transaction_code, txn.reference)
        self.assertIn(str(self.appointment.id), txn.reference)
        self.assertIn(str(self.payment.id), txn.reference)

        # Email sent once
        mock_email.assert_called_once_with(self.appointment)

    # ── Idempotency ────────────────────────────────────────────────────────

    @patch("bookings.services.appointments.EmailService.send_appointment_confirmed")
    def test_replayed_callback_does_not_double_credit_wallet(self, mock_email):
        """
        If the same callback arrives twice, the second attempt should be
        rejected as 'already_processed' and the wallet must NOT be
        double-credited.
        """
        payload = self._callback_payload()

        # First call
        process_mpesa_callback(payload)

        # Second (replayed) call
        success, message, status_code = process_mpesa_callback(payload)

        self.assertTrue(success)
        self.assertEqual(message, "already_processed")
        self.assertEqual(status_code, 200)

        # Wallet: only one credit
        wallet = Wallet.objects.get(user=self.creator_user)
        self.assertEqual(wallet.balance, Decimal("4650.00"))

        # Only one WalletTransaction
        self.assertEqual(
            WalletTransaction.objects.filter(wallet=wallet).count(),
            1,
        )

        # Email only sent once
        mock_email.assert_called_once()

    # ── Amount Mismatch ────────────────────────────────────────────────────

    @patch("bookings.services.appointments.EmailService.send_appointment_confirmed")
    def test_amount_mismatch_does_not_credit_wallet(self, mock_email):
        """
        If the callback reports an amount that differs from the expected
        payment amount, the payment should be marked FAILED and the wallet
        must NOT be credited.
        """
        # Callback reports 100 KES instead of 5000 KES
        success, message, status_code = process_mpesa_callback(
            self._callback_payload(amount=100)
        )

        self.assertFalse(success)
        self.assertEqual(message, "Amount mismatch; payment remains pending")
        self.assertEqual(status_code, 409)

        # Payment remains PENDING so malformed/spoofed callback does not consume attempt
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.Status.PENDING)

        # Appointment remains PENDING
        self.appointment.refresh_from_db()
        self.assertEqual(self.appointment.status, Appointment.Status.PENDING)

        # No wallet created (no credit)
        self.assertFalse(
            Wallet.objects.filter(user=self.creator_user).exists()
        )

        # No email sent
        mock_email.assert_not_called()

    # ── Failed Callback ────────────────────────────────────────────────────

    @patch("bookings.services.appointments.EmailService.send_appointment_confirmed")
    def test_failed_callback_does_not_credit_wallet(self, mock_email):
        """
        If M-Pesa reports a failed transaction (ResultCode != 0), the
        payment should be marked FAILED and the wallet must NOT be credited.
        """
        # ResultCode 1032 = Request cancelled by user
        success, message, status_code = process_mpesa_callback(
            self._callback_payload(result_code=1032)
        )

        self.assertTrue(success)
        self.assertEqual(message, "failed_recorded")
        self.assertEqual(status_code, 200)

        # Payment is FAILED
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.Status.FAILED)

        # Appointment remains PENDING
        self.appointment.refresh_from_db()
        self.assertEqual(self.appointment.status, Appointment.Status.PENDING)

        # No wallet created
        self.assertFalse(
            Wallet.objects.filter(user=self.creator_user).exists()
        )

        # No email sent
        mock_email.assert_not_called()

    # ── Multiple Appointments ──────────────────────────────────────────────

    @patch("bookings.services.appointments.EmailService.send_appointment_confirmed")
    def test_multiple_appointments_accumulate_wallet_balance_correctly(self, mock_email):
        """
        When a creator receives multiple appointment payments, each payment
        should independently credit their wallet with the correct net amount.
        """
        # Pay for first appointment
        process_mpesa_callback(self._callback_payload())

        # Create a second appointment + payment for the same creator
        apt2 = Appointment.objects.create(
            client=self.client_user,
            creator=self.profile,
            date=date(2026, 8, 11),
            time=time(14, 0),
            message="Second lifecycle test appointment.",
            status=Appointment.Status.PENDING,
        )
        pmt2 = Payment.objects.create(
            appointment=apt2,
            amount=Decimal("3000.00"),
            transaction_code="PENDING-LIFECYCLE-TXN-2",
            phone_number="254700000002",
            checkout_request_id="LIFECYCLE_CHECKOUT_002",
            status=Payment.Status.PENDING,
        )

        callback2 = {
            "CheckoutRequestID": pmt2.checkout_request_id,
            "ResultCode": 0,
            "CallbackMetadata": {
                "Item": [
                    {"Name": "Amount", "Value": 3000},
                    {"Name": "MpesaReceiptNumber", "Value": "LIFECYCLERCPT002"},
                ]
            },
        }

        # Pay for second appointment
        process_mpesa_callback(callback2)

        # Wallet should have accumulated both net amounts
        # 5000 - 7% = 4650, 3000 - 7% = 2790, total = 7440
        wallet = Wallet.objects.get(user=self.creator_user)
        self.assertEqual(wallet.balance, Decimal("7440.00"))

        # Two WalletTransactions
        txns = WalletTransaction.objects.filter(wallet=wallet).order_by("created_at")
        self.assertEqual(txns.count(), 2)
        self.assertEqual(txns[0].amount, Decimal("4650.00"))
        self.assertEqual(txns[1].amount, Decimal("2790.00"))

    # ── Platform Fee Verification ──────────────────────────────────────────

    @patch("bookings.services.appointments.EmailService.send_appointment_confirmed")
    @override_settings(PLATFORM_COMMISSION_RATE=0.10)
    def test_platform_fee_ten_percent_deducted_correctly(self, mock_email):
        """
        With a 10% platform fee, a 5000 KES payment should credit
        4500 KES to the wallet.
        """
        # Use a separate checkout for the overridden fee rate
        # (need a separate payment to avoid colliding with setUp's checkout_id)
        apt2 = Appointment.objects.create(
            client=self.client_user,
            creator=self.profile,
            date=date(2026, 8, 12),
            time=time(9, 0),
            message="Fee verification test.",
            status=Appointment.Status.PENDING,
        )
        pmt2 = Payment.objects.create(
            appointment=apt2,
            amount=Decimal("5000.00"),
            transaction_code="PENDING-FEE-TEST",
            phone_number="254700000003",
            checkout_request_id="FEE_CHECKOUT_001",
            status=Payment.Status.PENDING,
        )

        callback = {
            "CheckoutRequestID": pmt2.checkout_request_id,
            "ResultCode": 0,
            "CallbackMetadata": {
                "Item": [
                    {"Name": "Amount", "Value": 5000},
                    {"Name": "MpesaReceiptNumber", "Value": "FEERCPT001"},
                ]
            },
        }

        process_mpesa_callback(callback)

        wallet = Wallet.objects.get(user=self.creator_user)
        # 5000 - 10% = 4500
        self.assertEqual(wallet.balance, Decimal("4500.00"))

        txn = WalletTransaction.objects.get(wallet=wallet)
        self.assertEqual(txn.amount, Decimal("4500.00"))
        self.assertEqual(txn.transaction_type, WalletTransaction.TransactionType.EARNING)

    # ── Service-Level Idempotency ──────────────────────────────────────────

    def test_credit_service_is_idempotent_when_called_directly(self):
        """
        The wallet-credit service must protect itself even outside the
        callback handler's payment-status guard.
        """
        self.payment.status = Payment.Status.COMPLETED
        self.payment.receipt_number = "DIRECTRCPT001"
        self.payment.save(update_fields=["status", "receipt_number"])

        AppointmentPaymentService.credit_creator_wallet(
            appointment=self.appointment,
            payment=self.payment,
        )
        AppointmentPaymentService.credit_creator_wallet(
            appointment=self.appointment,
            payment=self.payment,
        )

        wallet = Wallet.objects.get(user=self.creator_user)
        self.assertEqual(wallet.balance, Decimal("4650.00"))
        self.assertEqual(WalletTransaction.objects.filter(wallet=wallet).count(), 1)

    # ── Wallet Created Lazily ──────────────────────────────────────────────

    @patch("bookings.services.appointments.EmailService.send_appointment_confirmed")
    def test_wallet_created_if_not_preexisting(self, mock_email):
        """
        If the creator does not yet have a Wallet, one should be
        created automatically when the first payment is processed.
        """
        # Verify no wallet exists before callback
        self.assertFalse(
            Wallet.objects.filter(user=self.creator_user).exists()
        )

        process_mpesa_callback(self._callback_payload())

        # Wallet should now exist
        wallet = Wallet.objects.get(user=self.creator_user)
        self.assertIsNotNone(wallet)
        self.assertEqual(wallet.balance, Decimal("4650.00"))

    # ── Replayed Failed Callback ───────────────────────────────────────────

    @patch("bookings.services.appointments.EmailService.send_appointment_confirmed")
    def test_replayed_failed_callback_is_idempotent(self, mock_email):
        """
        A failed callback replayed should be handled gracefully without
        creating a wallet or wallet transaction.
        """
        payload = self._callback_payload(result_code=1032)

        process_mpesa_callback(payload)
        success, message, status_code = process_mpesa_callback(payload)

        self.assertTrue(success)
        self.assertEqual(message, "already_processed")
        self.assertEqual(status_code, 200)

        # Payment is FAILED (not double-processed)
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.Status.FAILED)

        # No wallet created
        self.assertFalse(
            Wallet.objects.filter(user=self.creator_user).exists()
        )

        mock_email.assert_not_called()
