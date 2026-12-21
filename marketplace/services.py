"""Marketplace purchase use cases."""

from django.db import transaction
from django.db.models import F

from community.models import Notification
from marketplace.models import DocumentTemplate, TemplatePurchase


@transaction.atomic
def complete_asset_purchase(purchase, receipt=""):
    """Settle one pending purchase exactly once, including its database side effects.

    The row lock and terminal-state check live here so every caller (webhook,
    development mock, or future payment adapter) gets identical idempotency.
    The sale counter and seller notification commit with the entitlement.
    Returns True only for the call that performs the transition.
    """
    purchase = (
        TemplatePurchase.objects.select_for_update()
        .select_related("template__author__user", "buyer")
        .get(pk=purchase.pk)
    )
    if purchase.status == TemplatePurchase.Status.COMPLETED:
        return False
    if purchase.status != TemplatePurchase.Status.PENDING:
        raise ValueError(f"Cannot complete a purchase in {purchase.status!r} state.")

    purchase.status = TemplatePurchase.Status.COMPLETED
    purchase.mpesa_reference = str(receipt or "")
    purchase.save(update_fields=["status", "mpesa_reference"])
    DocumentTemplate.objects.filter(pk=purchase.template_id).update(sales_count=F("sales_count") + 1)
    Notification.objects.create(
        recipient=purchase.template.author.user,
        title="Asset sold",
        message=(
            f"'{purchase.template.title}' was purchased by "
            f"{purchase.buyer.get_full_name() or purchase.buyer.username}."
        ),
        link=f"/marketplace/{purchase.template_id}/",
    )
    return True
