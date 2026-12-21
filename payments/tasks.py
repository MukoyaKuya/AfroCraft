"""
Celery tasks for the payments app.

Extracted from core/tasks.py during domain decomposition.
"""

import logging

from celery import shared_task

logger = logging.getLogger(__name__)


# ==========================================
# PAYMENT CALLBACK PROCESSING
# ==========================================

@shared_task(bind=True, max_retries=5, default_retry_delay=30)
def process_payment_callback(self, payment_id):
    """
    Process a legacy queued appointment payment through the canonical callback service.

    Args:
        payment_id: ID of the Payment object to process
    """
    try:
        from payments.callbacks import process_appointment_mpesa_callback
        from payments.models import Payment
        from payments.providers.mpesa import MpesaService

        payment = Payment.objects.select_related('appointment').get(id=payment_id)
        if not payment.checkout_request_id:
            logger.warning("Payment %s has no CheckoutRequestID; cannot process callback.", payment_id)
            return f"Payment {payment_id} missing CheckoutRequestID"

        # A queued task is not evidence of payment. Query Daraja before
        # constructing the canonical state-transition input.
        provider_result = MpesaService().stk_push_query(payment.checkout_request_id)
        if str(provider_result.get("ResponseCode", "")) != "0":
            return f"Payment {payment_id} status is not available yet"
        returned_checkout_id = provider_result.get("CheckoutRequestID")
        if returned_checkout_id and returned_checkout_id != payment.checkout_request_id:
            logger.error("Daraja returned a different checkout ID for payment %s", payment_id)
            return f"Payment {payment_id} checkout ID did not match"
        result_code = str(provider_result.get("ResultCode", ""))
        if result_code != "0" and result_code not in {"1032", "1037", "1", "2001"}:
            return f"Payment {payment_id} is not in a final provider state"

        payload = {
            "CheckoutRequestID": payment.checkout_request_id,
            "ResultCode": int(result_code),
            "ResultDesc": provider_result.get("ResultDesc", "Provider status reconciliation"),
        }
        if result_code == "0":
            payload["CallbackMetadata"] = {"Item": [{"Name": "Amount", "Value": str(payment.amount)}]}
        success, message, status_code = process_appointment_mpesa_callback(payload)
        if not success:
            raise ValueError(f"Canonical callback rejected payment {payment_id}: {message} ({status_code})")

        logger.info("Payment %s processed through canonical callback path: %s", payment_id, message)
        return f"Payment {payment_id} processed via canonical callback: {message}"

    except Exception as exc:
        logger.error("Payment processing failed: %s", exc)
        raise self.retry(exc=exc) from exc


@shared_task
def reconcile_pending_mpesa_payments():
    """
    Query Safaricom Daraja API for pending M-Pesa STK push transactions older than 5 minutes
    and reconcile their status in the database.
    """
    from datetime import timedelta

    from django.utils import timezone

    from payments.callbacks import process_appointment_mpesa_callback
    from payments.models import Payment
    from payments.providers.mpesa import MpesaService

    now = timezone.now()
    cutoff_start = now - timedelta(minutes=5)
    cutoff_end = now - timedelta(hours=24)

    pending_payments = Payment.objects.filter(
        status=Payment.Status.PENDING,
        checkout_request_id__isnull=False,
        created_at__lte=cutoff_start,
        created_at__gte=cutoff_end,
    )

    if not pending_payments.exists():
        return "No pending payments to reconcile."

    service = MpesaService()
    reconciled_count = 0

    for payment in pending_payments:
        try:
            res = service.stk_push_query(payment.checkout_request_id)
            result_code = str(res.get("ResultCode", ""))

            if result_code == "0":
                payload = {
                    "CheckoutRequestID": payment.checkout_request_id,
                    "ResultCode": 0,
                    "ResultDesc": res.get("ResultDesc", "Reconciled Success"),
                    "CallbackMetadata": {
                        "Item": [
                            {"Name": "Amount", "Value": float(payment.amount)},
                            # The STK query confirms the status but does not
                            # return a receipt number; never invent one.
                            {"Name": "MpesaReceiptNumber", "Value": ""},
                        ]
                    },
                }
                process_appointment_mpesa_callback(payload)
                reconciled_count += 1
                logger.info("Reconciled payment %s to COMPLETED via STK query.", payment.id)
            elif result_code in ["1032", "1037", "1", "2001"]:
                payload = {
                    "CheckoutRequestID": payment.checkout_request_id,
                    "ResultCode": int(result_code) if result_code.isdigit() else result_code,
                    "ResultDesc": res.get("ResultDesc", "Reconciled Failure"),
                }
                process_appointment_mpesa_callback(payload, cancel_appointment_on_failure=True)
                reconciled_count += 1
                logger.info("Reconciled payment %s to FAILED (ResultCode %s).", payment.id, result_code)
        except Exception as exc:
            logger.error("Failed to reconcile payment %s: %s", payment.id, exc)

    return f"Reconciled {reconciled_count} payments."
