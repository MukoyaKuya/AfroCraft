from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone


class RetainerPlan(models.Model):
    """
    A monthly subscription plan created by a creator.
    Clients subscribe to get priority access and included hours.
    """
    creator = models.ForeignKey(
        "profiles.CreatorProfile",
        on_delete=models.CASCADE,
        related_name="retainer_plans",
    )
    name = models.CharField(max_length=100, help_text="e.g. 'Basic', 'Professional'")
    description = models.TextField(blank=True)
    monthly_rate = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        help_text="Monthly fee in KES",
    )
    included_hours = models.PositiveIntegerField(
        default=1,
        help_text="Consultation hours included per month",
    )
    features = models.TextField(
        blank=True,
        help_text="Comma-separated list of included features",
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["monthly_rate"]

    def __str__(self):
        return f"{self.name} - {self.creator.user.get_full_name()} (KES {self.monthly_rate}/mo)"

    @property
    def features_list(self):
        return [feature.strip() for feature in self.features.split(",") if feature.strip()]


class RetainerSubscription(models.Model):
    """
    A client's active subscription to a creator's retainer plan.
    """
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        EXPIRED = "EXPIRED", "Expired"
        CANCELLED = "CANCELLED", "Cancelled"

    client = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="retainer_subscriptions",
        limit_choices_to={"role": "CLIENT"},
    )
    plan = models.ForeignKey(
        "retainers.RetainerPlan",
        on_delete=models.PROTECT,
        related_name="subscriptions",
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
    )
    started_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(help_text="Auto-set to started_at + 30 days")
    payment_reference = models.CharField(
        max_length=100,
        blank=True,
        help_text="M-Pesa receipt or transaction reference",
    )
    amount_paid = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        ordering = ["-started_at"]
        indexes = [
            models.Index(fields=["client", "status"], name="retainer_client_status_idx"),
            models.Index(fields=["expires_at", "status"], name="retainer_expiry_idx"),
        ]

    def __str__(self):
        return f"{self.client.username} -> {self.plan.name} ({self.status})"

    def save(self, *args, **kwargs):
        if not self.expires_at:
            self.expires_at = (
                self.started_at + timedelta(days=30)
                if self.started_at
                else timezone.now() + timedelta(days=30)
            )
        super().save(*args, **kwargs)
