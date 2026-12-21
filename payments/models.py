from decimal import Decimal

from django.conf import settings
from django.db import models


class Payout(models.Model):
    """
    Withdrawal requests by creators.
    """

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        PROCESSED = "PROCESSED", "Processed"
        REJECTED = "REJECTED", "Rejected"

    creator = models.ForeignKey(
        "profiles.CreatorProfile",
        on_delete=models.CASCADE,
        related_name="payouts",
        help_text="Creator requesting the payout",
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2, help_text="Amount requested")
    mpesa_number = models.CharField(max_length=15, help_text="M-Pesa number to send funds to")
    transaction_reference = models.CharField(
        max_length=50,
        blank=True,
        null=True,
        help_text="M-Pesa transaction code after processing",
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    processed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["creator", "status"], name="payout_adv_status_idx"),
            models.Index(fields=["-created_at"], name="payout_created_idx"),
        ]

    def __str__(self):
        return f"Payout {self.id} - {self.creator.user.username} - {self.amount}"


class Payment(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        COMPLETED = "COMPLETED", "Completed"
        FAILED = "FAILED", "Failed"

    appointment = models.OneToOneField(
        "bookings.Appointment",
        on_delete=models.CASCADE,
        related_name="payment",
        help_text="The appointment being paid for",
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2, help_text="Amount paid in KES")
    transaction_code = models.CharField(
        max_length=50,
        unique=True,
        null=True,
        blank=True,
        help_text="M-Pesa Transaction ID (e.g. QFH34...)",
    )
    phone_number = models.CharField(max_length=15, help_text="Phone number used for payment")
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        help_text="Payment status",
    )
    merchant_request_id = models.CharField(max_length=100, blank=True, null=True)
    checkout_request_id = models.CharField(max_length=100, blank=True, null=True)
    receipt_number = models.CharField(max_length=50, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Payment"
        verbose_name_plural = "Payments"
        indexes = [
            models.Index(fields=["status", "-created_at"], name="payment_status_created_idx"),
            models.Index(fields=["checkout_request_id"], name="payment_checkout_id_idx"),
        ]

    def __str__(self):
        return f"Payment {self.transaction_code or '(no code)'} - {self.amount} - {self.status}"


class Wallet(models.Model):
    """
    Virtual wallet for each user to hold earnings or refunds.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="wallet",
    )
    balance = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        help_text="Current available balance",
    )
    currency = models.CharField(max_length=3, default="KES")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        pass

    def __str__(self):
        return f"{self.user.get_full_name()}'s Wallet - {self.currency} {self.balance}"


class WalletTransaction(models.Model):
    """
    Record of all money movements in/out of a wallet.
    """

    class TransactionType(models.TextChoices):
        DEPOSIT = "DEPOSIT", "Deposit"
        WITHDRAWAL = "WITHDRAWAL", "Withdrawal"
        EARNING = "EARNING", "Earning (Milestone Release)"
        REFUND = "REFUND", "Refund"
        FEE = "FEE", "Service Fee"

    wallet = models.ForeignKey(
        "payments.Wallet",
        on_delete=models.CASCADE,
        related_name="transactions",
    )
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        help_text="Positive for credit, negative for debit",
    )
    transaction_type = models.CharField(max_length=20, choices=TransactionType.choices)
    reference = models.CharField(max_length=255, help_text="Description or related object ID")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["wallet", "-created_at"], name="wallettxn_wallet_created_idx"),
            models.Index(fields=["transaction_type"], name="wallettxn_type_idx"),
        ]

    def __str__(self):
        return f"{self.transaction_type}: {self.amount}"
