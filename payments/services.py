from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction

from jobs.models import JobMilestone
from payments.events import notify_milestone_funds_released, notify_milestone_release_requested
from payments.models import Payment, Wallet, WalletTransaction


class EscrowService:
    """
    Domain-owned escrow workflow service.

    Core keeps a compatibility import, but payment and wallet state changes live
    here so the money path is owned by the payments app.
    """

    PLATFORM_FEE_PERCENTAGE = Decimal(str(getattr(settings, "PLATFORM_COMMISSION_RATE", 0.07)))

    @staticmethod
    def platform_fee_rate():
        return Decimal(str(getattr(settings, "PLATFORM_COMMISSION_RATE", 0.07)))

    @staticmethod
    @transaction.atomic
    def create_wallet_if_missing(user):
        wallet, created = Wallet.objects.get_or_create(user=user)
        if created:
            return wallet
        return Wallet.objects.select_for_update().get(pk=wallet.pk)

    @staticmethod
    @transaction.atomic
    def fund_milestone(milestone, payment_reference):
        milestone = JobMilestone.objects.select_for_update().get(pk=milestone.pk)
        if milestone.status != JobMilestone.Status.PENDING:
            raise ValidationError(f"Milestone cannot be funded. Current status: {milestone.status}")

        milestone.status = JobMilestone.Status.FUNDED
        milestone.save(update_fields=["status"])
        return milestone

    @staticmethod
    @transaction.atomic
    def request_milestone_release(milestone, user):
        milestone = JobMilestone.objects.select_for_update().select_related("job").get(pk=milestone.pk)
        if milestone.status != JobMilestone.Status.FUNDED:
            raise ValidationError("Milestone not funded properly.")

        if milestone.job.assigned_to != user:
            raise ValidationError("Only the assigned creator can submit work.")

        milestone.status = JobMilestone.Status.SUBMITTED
        milestone.save(update_fields=["status"])
        return milestone

    @staticmethod
    @transaction.atomic
    def release_milestone(milestone, approved_by_user):
        milestone = JobMilestone.objects.select_for_update().select_related("job").get(pk=milestone.pk)
        if milestone.status not in [JobMilestone.Status.FUNDED, JobMilestone.Status.SUBMITTED]:
            raise ValidationError("Only FUNDED or SUBMITTED milestones can be released.")

        if milestone.job.client != approved_by_user:
            raise ValidationError("Only the client can release funds.")

        creator = milestone.job.assigned_to
        if not creator:
            raise ValidationError("No creator assigned to this job.")

        total_amount = milestone.amount
        fee_amount = total_amount * EscrowService.platform_fee_rate()
        payout_amount = total_amount - fee_amount

        wallet = EscrowService.create_wallet_if_missing(creator)
        wallet.balance += payout_amount
        wallet.save(update_fields=["balance", "updated_at"])

        WalletTransaction.objects.create(
            wallet=wallet,
            amount=payout_amount,
            transaction_type=WalletTransaction.TransactionType.EARNING,
            reference=f"Release for '{milestone.title}' (Job #{milestone.job.id})",
        )

        milestone.status = JobMilestone.Status.RELEASED
        milestone.save(update_fields=["status"])
        return milestone


def create_milestone(*, job, data):
    return JobMilestone.objects.create(job=job, **data)


def request_milestone_release(*, milestone, user):
    EscrowService.request_milestone_release(milestone, user)
    notify_milestone_release_requested(milestone=milestone, user=user)


def release_milestone_funds(*, milestone, user):
    EscrowService.release_milestone(milestone, user)
    net_amount = milestone.amount * (Decimal("1") - EscrowService.platform_fee_rate())
    notify_milestone_funds_released(milestone=milestone, net_amount=net_amount)
    return net_amount


class AppointmentPaymentService:
    """
    Handles wallet credit and transaction recording for appointment payments.

    Usage::

        AppointmentPaymentService.credit_creator_wallet(
            appointment=appointment,
            payment=payment,
        )
    """

    @staticmethod
    def platform_fee_rate() -> Decimal:
        return Decimal(str(getattr(settings, "PLATFORM_COMMISSION_RATE", 0.07)))

    @staticmethod
    @transaction.atomic
    def credit_creator_wallet(*, appointment, payment):
        """
        Credit the creator's wallet after a successful appointment payment.

        - Deducts the platform commission rate.
        - Uses ``select_for_update()`` to prevent race conditions from
          duplicate callbacks.

        Returns the updated ``Wallet`` instance.
        """
        payment = Payment.objects.select_for_update().get(pk=payment.pk)
        reference_prefix = f"Appointment #{appointment.id} payment #{payment.id}"

        creator_user = appointment.creator.user
        wallet, _ = Wallet.objects.get_or_create(user=creator_user)
        wallet = Wallet.objects.select_for_update().get(pk=wallet.pk)

        existing_credit = WalletTransaction.objects.filter(
            wallet=wallet,
            transaction_type=WalletTransaction.TransactionType.EARNING,
            reference__startswith=reference_prefix,
        ).first()
        if existing_credit:
            return wallet

        fee_amount = payment.amount * AppointmentPaymentService.platform_fee_rate()
        net_amount = payment.amount - fee_amount
        receipt = payment.receipt_number or payment.transaction_code or "pending-reference"

        wallet.balance += net_amount
        wallet.save(update_fields=["balance", "updated_at"])

        WalletTransaction.objects.create(
            wallet=wallet,
            amount=net_amount,
            transaction_type=WalletTransaction.TransactionType.EARNING,
            reference=f"{reference_prefix} - {receipt}",
        )

        return wallet


def wallet_for_user(user):
    return EscrowService.create_wallet_if_missing(user)
