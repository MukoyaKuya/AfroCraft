from django.conf import settings
from django.db import models

from common.file_validators import validate_image_file
from marketplace.validators import validate_creator_asset_file


class DocumentTemplate(models.Model):
    """
    Digital marketplace asset published by a creator and purchased by a client.
    """
    class Category(models.TextChoices):
        # Digital Marketplace Assets
        UI_KIT = "UI_KIT", "UI Kit & Figma Assets"
        CODE_TEMPLATE = "CODE_TEMPLATE", "Code Template & Boilerplate"
        DESIGN_GRAPHIC = "DESIGN_GRAPHIC", "Graphics & Branding Kit"
        MARKETING_ASSET = "MARKETING_ASSET", "Marketing & Pitch Deck"
        CONTRACT_DOC = "CONTRACT_DOC", "Freelance & Client Contract"
        EBOOK_GUIDE = "EBOOK_GUIDE", "E-Book & Guide"
        AUDIO_PRESET = "AUDIO_PRESET", "Audio & Music Preset"
        OTHER = "OTHER", "Other Digital Asset"

    author = models.ForeignKey(
        "profiles.CreatorProfile",
        on_delete=models.CASCADE,
        related_name="document_templates",
    )
    title = models.CharField(max_length=200)
    description = models.TextField()
    category = models.CharField(max_length=20, choices=Category.choices)
    template_file = models.FileField(
        upload_to="templates/documents/",
        validators=[validate_creator_asset_file],
        help_text="Upload a supported asset (maximum 50 MB).",
    )
    preview_image = models.ImageField(
        upload_to="templates/previews/",
        blank=True,
        null=True,
        validators=[validate_image_file],
        help_text="Optional preview thumbnail",
    )
    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        help_text="Price in KES (0 = free)",
    )
    sales_count = models.PositiveIntegerField(default=0)
    is_approved = models.BooleanField(
        default=False,
        help_text="Admin must approve before listing",
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-sales_count", "-created_at"]
        indexes = [
            models.Index(fields=["category", "is_approved", "is_active"], name="template_cat_idx"),
        ]

    def __str__(self):
        return f"{self.title} by {self.author.user.get_full_name()} (KES {self.price})"


class TemplatePurchase(models.Model):
    """
    Records the payment and download entitlement for a digital asset.
    """
    buyer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="template_purchases",
    )
    template = models.ForeignKey(
        "marketplace.DocumentTemplate",
        on_delete=models.PROTECT,
        related_name="purchases",
    )
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        COMPLETED = "COMPLETED", "Completed"
        FAILED = "FAILED", "Failed"

    amount_paid = models.DecimalField(max_digits=10, decimal_places=2)
    mpesa_reference = models.CharField(max_length=100, blank=True)
    checkout_request_id = models.CharField(max_length=100, blank=True, null=True, unique=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        unique_together = ("buyer", "template")

    def __str__(self):
        return f"{self.buyer.username} purchased '{self.template.title}'"


# ===========================================================================
# DIGITAL MARKETPLACE DOMAIN ALIASES (AfroCraft)
# ===========================================================================
DigitalAsset = DocumentTemplate
AssetPurchase = TemplatePurchase
