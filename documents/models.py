from django.conf import settings
from django.db import models


class Document(models.Model):
    """
    Secure document storage for users.
    """
    class Category(models.TextChoices):
        CONTRACT = "CONTRACT", "Contract / Agreement"
        BRIEF = "BRIEF", "Project Brief / Proposal"
        ID_PROOF = "ID_PROOF", "Identity Proof"
        DELIVERABLE = "DELIVERABLE", "Deliverable / Asset"
        INVOICE = "INVOICE", "Invoice / Receipt"
        OTHER = "OTHER", "Other"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="documents",
        help_text="Owner of the document",
    )
    title = models.CharField(max_length=255)
    file = models.FileField(upload_to="secure_vault/%Y/%m/")
    category = models.CharField(
        max_length=20,
        choices=Category.choices,
        default=Category.OTHER,
    )
    description = models.TextField(blank=True)
    is_shared = models.BooleanField(default=False, help_text="Is this visible to others?")
    upload_date = models.DateTimeField(auto_now_add=True)
    ai_summary = models.TextField(
        blank=True,
        help_text="AI-generated executive summary of the document",
    )
    ai_metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text="Key dates, parties, and entities extracted by AI",
    )
    is_ai_processed = models.BooleanField(
        default=False,
        help_text="Whether AI has finished analyzing this document",
    )

    class Meta:
        ordering = ["-upload_date"]
        verbose_name = "Document"
        verbose_name_plural = "Documents"
        indexes = [
            models.Index(fields=["user", "-upload_date"], name="document_user_upload_idx"),
        ]

    def __str__(self):
        return f"{self.title} ({self.user.username})"

    def file_size(self):
        """Returns file size in readable format."""
        try:
            return f"{self.file.size / 1024:.1f} KB"
        except Exception:
            return "0 KB"


class DocumentReviewRequest(models.Model):
    """
    Track background AI document review requests.
    """
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        PROCESSING = "PROCESSING", "Processing"
        COMPLETED = "COMPLETED", "Completed"
        FAILED = "FAILED", "Failed"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="doc_reviews",
        null=True,
        blank=True,
    )
    uploaded_file = models.FileField(upload_to="temp_reviews/%Y/%m/%d/")
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )
    results = models.JSONField(null=True, blank=True)
    error_message = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Review {self.id} - {self.get_status_display()}"
