"""M-Pesa callback handling for creator marketplace asset purchases."""

import json
import logging

from django.db import transaction
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from marketplace.models import TemplatePurchase
from marketplace.services import complete_asset_purchase
from payments.providers.mpesa import (
    callback_amount_matches,
    callback_metadata_value,
    callback_succeeded,
    parse_stk_callback,
    verify_mpesa_callback,
)

logger = logging.getLogger(__name__)


@csrf_exempt
@require_POST
def asset_purchase_callback(request):
    """Confirm or reject a purchase after checking its status with Daraja."""
    if not verify_mpesa_callback(request):
        if getattr(request, "mpesa_verification_unavailable", False):
            return JsonResponse({"error": "Payment status could not be verified; retry callback"}, status=503)
        return JsonResponse({"error": "Payment status could not be verified"}, status=403)

    try:
        body = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"error": "Invalid JSON"}, status=400)

    callback = parse_stk_callback(body)
    checkout_request_id = callback.get("CheckoutRequestID")
    if not checkout_request_id:
        return JsonResponse({"error": "Missing CheckoutRequestID"}, status=400)

    try:
        with transaction.atomic():
            purchase = (
                TemplatePurchase.objects.select_for_update()
                .select_related("template", "template__author__user", "buyer")
                .filter(checkout_request_id=checkout_request_id)
                .first()
            )
            if purchase is None:
                return JsonResponse({"error": "Purchase not found"}, status=404)

            if purchase.status in (TemplatePurchase.Status.COMPLETED, TemplatePurchase.Status.FAILED):
                return JsonResponse({"status": "already_processed"})

            if not callback_succeeded(callback):
                purchase.status = TemplatePurchase.Status.FAILED
                purchase.save(update_fields=["status"])
                return JsonResponse({"status": "payment_failed"})

            amount = callback_metadata_value(callback, "Amount")
            if not callback_amount_matches(callback, purchase.amount_paid):
                logger.warning(
                    "Asset purchase amount mismatch for purchase_id=%s: expected=%s received=%s",
                    purchase.pk,
                    purchase.amount_paid,
                    amount,
                )
                return JsonResponse({"error": "Payment amount mismatch; purchase remains pending"}, status=409)

            # The STK status query authenticates the checkout and result, but
            # does not authenticate callback metadata such as receipt numbers.
            complete_asset_purchase(purchase, receipt="")

    except Exception:
        logger.exception("Asset purchase callback processing failed")
        return JsonResponse({"error": "Callback processing failed"}, status=500)

    return JsonResponse({"status": "ok"})
