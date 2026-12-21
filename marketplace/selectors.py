from django.shortcuts import get_object_or_404

from marketplace.models import DocumentTemplate, TemplatePurchase


def approved_templates():
    return DocumentTemplate.objects.filter(is_approved=True, is_active=True).select_related("author", "author__user")


def get_approved_template_or_404(pk):
    return get_object_or_404(DocumentTemplate, pk=pk, is_approved=True, is_active=True)


def purchased_template_ids_for_user(user, template_ids):
    if not user.is_authenticated:
        return []
    return list(
        TemplatePurchase.objects.filter(
            buyer=user,
            template_id__in=template_ids,
            status=TemplatePurchase.Status.COMPLETED,
        ).values_list("template_id", flat=True)
    )


def template_is_purchased_by_user(user, template):
    if not user.is_authenticated:
        return False
    return TemplatePurchase.objects.filter(
        buyer=user,
        template=template,
        status=TemplatePurchase.Status.COMPLETED,
    ).exists()


def purchases_for_user(user):
    return (
        TemplatePurchase.objects.filter(buyer=user, status=TemplatePurchase.Status.COMPLETED)
        .select_related("template", "template__author", "template__author__user")
        .order_by("-created_at")
    )
