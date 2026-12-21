"""Background recovery for asset purchases with delayed or missing callbacks."""

import logging
from datetime import timedelta

from celery import shared_task
from django.db import transaction
from django.utils import timezone

logger = logging.getLogger(__name__)


@shared_task
def reconcile_pending_asset_purchases():
    """Use Daraja's authenticated status query to recover pending purchases."""
    from marketplace.models import TemplatePurchase
    from marketplace.services import complete_asset_purchase
    from payments.providers.mpesa import MpesaService

    now = timezone.now()
    pending = TemplatePurchase.objects.filter(
        status=TemplatePurchase.Status.PENDING,
        checkout_request_id__isnull=False,
        created_at__lte=now - timedelta(minutes=5),
        created_at__gte=now - timedelta(hours=24),
    ).only("pk", "checkout_request_id")

    service = MpesaService()
    reconciled = 0
    for candidate in pending.iterator(chunk_size=100):
        try:
            result = service.stk_push_query(candidate.checkout_request_id)
            if str(result.get("ResponseCode", "")) != "0":
                continue
            returned_id = result.get("CheckoutRequestID")
            if returned_id and returned_id != candidate.checkout_request_id:
                logger.warning("M-Pesa query returned a different checkout ID for purchase %s", candidate.pk)
                continue

            result_code = str(result.get("ResultCode", ""))
            if result_code == "0":
                if complete_asset_purchase(candidate, receipt=""):
                    reconciled += 1
            elif result_code in {"1032", "1037", "1", "2001"}:
                with transaction.atomic():
                    purchase = TemplatePurchase.objects.select_for_update().get(pk=candidate.pk)
                    if purchase.status == TemplatePurchase.Status.PENDING:
                        purchase.status = TemplatePurchase.Status.FAILED
                        purchase.save(update_fields=["status"])
                        reconciled += 1
        except Exception:
            logger.exception("Could not reconcile marketplace purchase %s", candidate.pk)

    return f"Reconciled {reconciled} marketplace purchases."
