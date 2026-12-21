import logging
from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.files.storage import default_storage
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.http import FileResponse, Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods
from django_ratelimit.decorators import ratelimit

from common.file_validators import validate_image_file
from marketplace.models import DocumentTemplate, TemplatePurchase
from marketplace.selectors import (
    approved_templates,
    get_approved_template_or_404,
    purchased_template_ids_for_user,
    purchases_for_user,
    template_is_purchased_by_user,
)
from marketplace.services import complete_asset_purchase
from marketplace.validators import validate_creator_asset_file
from payments.providers.mpesa import MpesaService
from users.models import User

logger = logging.getLogger(__name__)


def template_list_view(request):
    """Public marketplace for approved document templates."""
    templates = approved_templates()

    query = request.GET.get("q", "").strip()
    category = request.GET.get("cat", "").strip()
    sort = request.GET.get("sort", "popular")

    if query:
        templates = templates.filter(Q(title__icontains=query) | Q(description__icontains=query))
    if category:
        templates = templates.filter(category=category)

    if sort == "newest":
        templates = templates.order_by("-created_at")
    elif sort == "price_low":
        templates = templates.order_by("price")
    elif sort == "price_high":
        templates = templates.order_by("-price")
    else:
        templates = templates.order_by("-sales_count", "-created_at")

    paginator = Paginator(templates, 12)
    page_obj = paginator.get_page(request.GET.get("page"))
    purchased_ids = purchased_template_ids_for_user(
        request.user,
        [template.id for template in page_obj.object_list],
    )

    return render(
        request,
        "marketplace/list.html",
        {
            "templates": page_obj,
            "categories": DocumentTemplate.Category.choices,
            "current_cat": category,
            "search_query": query,
            "sort": sort,
            "purchased_ids": purchased_ids,
        },
    )


def template_detail_view(request, pk):
    """Preview a template and show purchase/download state."""
    template = get_approved_template_or_404(pk)

    return render(
        request,
        "marketplace/detail.html",
        {
            "template": template,
            "already_purchased": template_is_purchased_by_user(request.user, template),
        },
    )


@login_required
@require_http_methods(["GET", "POST"])
@ratelimit(key="user", rate="10/m", method="POST", block=True)
def template_purchase_view(request, pk):
    """
    Client purchases a template via M-Pesa STK push.
    Free templates are immediately available.
    """
    if request.user.role != User.Role.CLIENT:
        messages.error(request, "Only clients can purchase templates.")
        return redirect("template_list")

    template = get_approved_template_or_404(pk)

    if template_is_purchased_by_user(request.user, template):
        messages.info(request, "You already own this template.")
        return redirect("my_template_library")

    if request.method == "POST" and template.price == 0:
        with transaction.atomic():
            purchase, created = TemplatePurchase.objects.get_or_create(
                buyer=request.user,
                template=template,
                defaults={
                    "amount_paid": 0,
                    "status": TemplatePurchase.Status.PENDING,
                },
            )
            if purchase.status != TemplatePurchase.Status.COMPLETED:
                purchase.amount_paid = 0
                purchase.mpesa_reference = ""
                purchase.checkout_request_id = None
                purchase.status = TemplatePurchase.Status.PENDING
                purchase.save(update_fields=["amount_paid", "mpesa_reference", "checkout_request_id", "status"])
                complete_asset_purchase(purchase, receipt="FREE")
        messages.success(request, f"'{template.title}' added to your library for free!")
        return redirect("my_template_library")

    if request.method == "POST":
        # M-Pesa charges whole KES; reject legacy fractional prices instead of
        # silently truncating them and creating a payment amount mismatch.
        if template.price != template.price.to_integral_value():
            messages.error(request, "This asset has an invalid fractional price. Please contact support.")
            return redirect("template_detail", pk=template.pk)
        if template.price < 10 or template.price > 10_000_000:
            messages.error(request, "This asset's price is outside the supported M-Pesa range. Please contact support.")
            return redirect("template_detail", pk=template.pk)
        purchase, created = TemplatePurchase.objects.get_or_create(
            buyer=request.user,
            template=template,
            defaults={
                "amount_paid": template.price,
                "status": TemplatePurchase.Status.PENDING,
            },
        )
        if not created and purchase.status == TemplatePurchase.Status.PENDING:
            messages.info(request, "A payment prompt is already pending for this template.")
            return redirect("my_template_library")
        if not created:
            purchase.amount_paid = template.price
            purchase.mpesa_reference = ""
            purchase.checkout_request_id = None
            purchase.status = TemplatePurchase.Status.PENDING
            purchase.save(update_fields=["amount_paid", "mpesa_reference", "checkout_request_id", "status"])

        phone_number = request.POST.get("phone_number", "").strip().replace("+", "")
        if phone_number.startswith("0"):
            phone_number = "254" + phone_number[1:]

        try:
            response = MpesaService().stk_push(
                phone_number=phone_number,
                amount=template.price,
                account_reference=f"Template-{template.id}",
                transaction_desc=f"Ujuzi.Space Asset: {template.title[:20]}",
                callback_url=request.build_absolute_uri(reverse("asset_purchase_callback")),
            )

            checkout_request_id = response.get("CheckoutRequestID")
            if response.get("ResponseCode") == "0" and checkout_request_id:
                purchase.checkout_request_id = checkout_request_id
                purchase.save(update_fields=["checkout_request_id"])
                if response.get("MockMode"):
                    complete_asset_purchase(purchase, checkout_request_id)
                    messages.success(
                        request,
                        f"{response.get('ResponseDescription') or 'Development payment simulated successfully.'} "
                        f"'{template.title}' is in your library.",
                    )
                else:
                    messages.success(request, f"M-Pesa prompt sent to {phone_number}. Complete it to unlock the asset.")
                return redirect("my_template_library")

            purchase.status = TemplatePurchase.Status.FAILED
            purchase.save(update_fields=["status"])
            error = response.get("ResponseDescription") or response.get("errorMessage") or str(response)
            messages.error(request, f"M-Pesa error: {error}")

        except Exception:
            logger.exception("Marketplace purchase initiation failed: purchase_id=%s", purchase.pk)
            purchase.status = TemplatePurchase.Status.FAILED
            purchase.save(update_fields=["status"])
            messages.error(request, "Payment could not be started. Please try again or contact support.")

    return render(request, "marketplace/purchase.html", {"template": template})


@login_required
def template_download_view(request, pk):
    """Stream a purchased asset only after checking its current entitlement."""
    template = get_approved_template_or_404(pk)
    is_author = request.user.is_staff or template.author.user_id == request.user.pk
    if not is_author and not template_is_purchased_by_user(request.user, template):
        raise Http404("Asset not found")
    try:
        stream = default_storage.open(template.template_file.name, "rb")
    except (FileNotFoundError, OSError, ValueError) as exc:
        raise Http404("Asset not found") from exc
    response = FileResponse(stream, as_attachment=True, filename=template.template_file.name.rsplit("/", 1)[-1])
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    return response


@login_required
def my_template_library_view(request):
    """Client library of purchased templates."""
    return render(request, "marketplace/library.html", {"purchases": purchases_for_user(request.user)})


@login_required
def creator_asset_upload_view(request):
    """Creators upload digital assets for review before publication."""
    if not request.user.is_creator:
        messages.error(request, "Only creators can upload marketplace assets.")
        return redirect("home")

    profile = request.user.get_creator_profile()
    if profile is None:
        messages.warning(request, "Please complete your profile first.")
        return redirect("creator_profile_setup")

    if request.method == "POST":
        title = request.POST.get("title", "").strip()
        description = request.POST.get("description", "").strip()
        category = request.POST.get("category", "")
        price = request.POST.get("price", "0")
        template_file = request.FILES.get("template_file")
        preview_image = request.FILES.get("preview_image")

        if not all([title, description, category, template_file]):
            messages.error(request, "All fields are required.")
        elif category not in DocumentTemplate.Category.values:
            messages.error(request, "Choose a valid asset category.")
        else:
            try:
                price = Decimal(price)
                if not price.is_finite() or price < 0:
                    raise ValidationError("Price must be a valid non-negative amount.")
                if price != price.to_integral_value():
                    raise ValidationError("Price must be a whole number of Kenyan shillings.")
                if price != 0 and not 10 <= price <= 10_000_000:
                    raise ValidationError("Paid assets must be priced between KES 10 and KES 10,000,000.")
                validate_creator_asset_file(template_file)
                if preview_image:
                    validate_image_file(preview_image)
                DocumentTemplate.objects.create(
                    author=profile,
                    title=title,
                    description=description,
                    category=category,
                    price=price,
                    template_file=template_file,
                    preview_image=preview_image,
                    is_approved=False,
                )
                messages.success(
                    request,
                    f"Template '{title}' submitted for review. "
                    "It will appear in the marketplace once approved.",
                )
                return redirect("creator_asset_upload")
            except (ValidationError, InvalidOperation) as exc:
                if isinstance(exc, ValidationError):
                    messages.error(request, " ".join(exc.messages))
                else:
                    messages.error(request, "Enter a valid non-negative price.")
            except Exception as exc:
                logger.error("Template upload error: %s", exc, exc_info=True)
                messages.error(request, "Upload failed. Please try again.")

    my_templates = DocumentTemplate.objects.filter(author=profile).order_by("-created_at")
    return render(
        request,
        "marketplace/upload.html",
        {
            "categories": DocumentTemplate.Category.choices,
            "my_templates": my_templates,
        },
    )


# Compatibility alias for existing imports and reverse lookups.
creator_template_upload_view = creator_asset_upload_view
