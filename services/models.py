from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone

from profiles.models import CreatorProfile
from users.models import User

SERVICE_PROVIDER_ROLES = (User.Role.CREATOR,)
DEFAULT_SERVICE_LIMIT = 4


class DeliveryUnit(models.TextChoices):
    DAYS = "DAYS", "days"
    BUSINESS_DAYS = "BUSINESS_DAYS", "business days"
    WEEKS = "WEEKS", "weeks"


class ServiceCategory(models.Model):
    """
    Admin-editable grouping for public service catalogue items.
    """
    name = models.CharField(max_length=100)
    slug = models.SlugField(unique=True, max_length=100)
    description = models.TextField(blank=True)
    icon_svg_path = models.TextField(blank=True, help_text="Raw SVG lines inside the viewport")
    sort_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["sort_order", "name"]
        verbose_name = "Service category"
        verbose_name_plural = "Service categories"

    def __str__(self):
        return self.name


class Service(models.Model):
    """
    Types of creative/digital services available (e.g. Logo Design, Website Build).
    """
    category = models.ForeignKey(
        ServiceCategory,
        on_delete=models.SET_NULL,
        related_name="services",
        blank=True,
        null=True,
        help_text="Admin-managed category used for service grouping",
    )
    name = models.CharField(max_length=100, help_text="Name of the service (e.g., Logo Design)")
    slug = models.SlugField(unique=True, max_length=100, help_text="Unique slug for URLs")
    description = models.TextField(blank=True, help_text="Short summary of the service")
    skill_category = models.CharField(
        max_length=50,
        choices=CreatorProfile.Skill.choices,
        blank=True,
        help_text="Aligned skill category choice"
    )
    base_price_note = models.CharField(max_length=100, blank=True, help_text="e.g., 'From KSh 5,000'")
    icon_svg_path = models.TextField(blank=True, help_text="Raw SVG lines inside the viewport")
    about_text = models.TextField(blank=True, help_text="Detailed text for the 'About' sidebar box")
    common_types = models.JSONField(
        blank=True,
        default=list,
        help_text="List of common contract/service subtypes"
    )
    benefits = models.JSONField(
        blank=True,
        default=list,
        help_text="Public bullet points shown on the service detail sidebar",
    )
    sort_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name

    class Meta:
        ordering = ["sort_order", "id"]
        verbose_name = "Service"
        verbose_name_plural = "Services"


class CreatorService(models.Model):
    """
    Creator-specific offerings and pricing for a service.
    """
    creator = models.ForeignKey(
        CreatorProfile,
        on_delete=models.CASCADE,
        related_name="posted_services",
        help_text="Creator offering this service"
    )
    service = models.ForeignKey(
        Service,
        on_delete=models.CASCADE,
        related_name="creator_offerings",
        help_text="Type of service being offered"
    )
    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        help_text="Professional's pricing for this specific service"
    )
    custom_description = models.TextField(
        blank=True,
        help_text="Professional's custom description for their service offering"
    )
    delivery_time_min = models.PositiveSmallIntegerField(
        blank=True,
        null=True,
        help_text="Minimum delivery time for this professional's service offering",
    )
    delivery_time_max = models.PositiveSmallIntegerField(
        blank=True,
        null=True,
        help_text="Maximum delivery time for this professional's service offering",
    )
    delivery_time_unit = models.CharField(
        max_length=20,
        choices=DeliveryUnit.choices,
        default=DeliveryUnit.BUSINESS_DAYS,
    )
    service_tags = models.JSONField(
        blank=True,
        default=list,
        help_text="Short tags shown on public cards, e.g. Contracts, NDAs, Employment",
    )
    is_featured = models.BooleanField(default=False, help_text="Feature this offering before normal listings")
    sort_order = models.PositiveIntegerField(default=0, help_text="Lower numbers appear first within the service")
    uses_paid_slot = models.BooleanField(default=False, help_text="Marks this assignment as using a paid extra service slot")
    access_expires_at = models.DateField(
        blank=True,
        null=True,
        help_text="Optional expiry date for paid or promotional service access",
    )
    is_active = models.BooleanField(default=True, help_text="Whether this service is currently visible")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["service__name", "-is_featured", "sort_order", "creator__user__first_name", "creator__user__last_name"]
        verbose_name = "Professional service assignment"
        verbose_name_plural = "Professional service assignments"
        constraints = [
            models.UniqueConstraint(fields=["creator", "service"], name="unique_creator_service")
        ]

    def clean(self):
        super().clean()
        if self.creator_id:
            if self.creator.user.role not in SERVICE_PROVIDER_ROLES:
                raise ValidationError({"creator": "Only creator profiles can be assigned to services."})
            if not self.creator.is_verified:
                raise ValidationError({"creator": "Only verified creators can be assigned to services."})
            if self.is_active and not self._has_available_service_slot():
                raise ValidationError({
                    "is_active": (
                        "This professional has reached their active service limit. "
                        "Add paid slots or enable unlimited services in Service provider access."
                    )
                })
        if self.price is not None and self.price < 0:
            raise ValidationError({"price": "Price cannot be negative."})
        if (
            self.delivery_time_min is not None
            and self.delivery_time_max is not None
            and self.delivery_time_min > self.delivery_time_max
        ):
            raise ValidationError({"delivery_time_max": "Maximum delivery time cannot be less than the minimum."})

    def _has_available_service_slot(self):
        try:
            access = self.creator.service_access
        except ServiceProviderAccess.DoesNotExist:
            access = None
        if access and access.can_use_unlimited_services:
            return True

        limit = access.service_limit if access else DEFAULT_SERVICE_LIMIT
        active_count = CreatorService.objects.filter(
            creator=self.creator,
            is_active=True,
        ).exclude(pk=self.pk).count()
        return active_count < limit

    @property
    def delivery_time_label(self):
        if self.delivery_time_min and self.delivery_time_max:
            if self.delivery_time_min == self.delivery_time_max:
                return f"{self.delivery_time_min} {self.get_delivery_time_unit_display()}"
            return f"{self.delivery_time_min} - {self.delivery_time_max} {self.get_delivery_time_unit_display()}"
        if self.delivery_time_min:
            return f"From {self.delivery_time_min} {self.get_delivery_time_unit_display()}"
        if self.delivery_time_max:
            return f"Up to {self.delivery_time_max} {self.get_delivery_time_unit_display()}"
        return ""

    def save(self, *args, **kwargs):
        if self.is_active and self.creator_id and not self.creator.is_verified:
            raise ValidationError({"creator": "Only independently verified professionals can publish services."})
        super().save(*args, **kwargs)
        if self.is_active and self.creator_id and self.service_id:
            reqs = ServiceOnboardingRequest.objects.filter(
                creator=self.creator,
                service=self.service,
            )
            reqs.exclude(status=ServiceOnboardingRequest.Status.APPROVED).update(
                status=ServiceOnboardingRequest.Status.APPROVED
            )
            reqs.filter(status=ServiceOnboardingRequest.Status.APPROVED).update(
                requested_price=self.price,
                requested_delivery_time_min=self.delivery_time_min,
                requested_delivery_time_max=self.delivery_time_max,
                requested_delivery_time_unit=self.delivery_time_unit,
                message=self.custom_description,
            )

    def __str__(self):
        return f"{self.creator.user.get_full_name() or self.creator.user.username} - {self.service.name} (KSh {self.price:,.2f})"


class ServiceProviderAccess(models.Model):
    """
    Admin-controlled service slot allowance for a creator.
    """
    creator = models.OneToOneField(
        CreatorProfile,
        on_delete=models.CASCADE,
        related_name="service_access",
    )
    free_service_limit = models.PositiveSmallIntegerField(default=DEFAULT_SERVICE_LIMIT)
    extra_service_slots = models.PositiveSmallIntegerField(default=0)
    unlimited_services = models.BooleanField(default=False)
    paid_access_expires_at = models.DateField(blank=True, null=True)
    admin_notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["creator__user__first_name", "creator__user__last_name"]
        verbose_name = "Service provider access"
        verbose_name_plural = "Service provider access"

    @property
    def service_limit(self):
        if self.paid_access_expires_at and self.paid_access_expires_at < timezone.localdate():
            return self.free_service_limit
        return self.free_service_limit + self.extra_service_slots

    @property
    def can_use_unlimited_services(self):
        return self.unlimited_services

    @property
    def active_assignment_count(self):
        return self.creator.posted_services.filter(is_active=True).count()

    @property
    def remaining_slots(self):
        if self.can_use_unlimited_services:
            return "Unlimited"
        return max(self.service_limit - self.active_assignment_count, 0)

    def __str__(self):
        name = self.creator.user.get_full_name() or self.creator.user.username
        return f"{name} - {self.service_limit} service slot(s)"


class ServiceOnboardingRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        NEEDS_PAYMENT = "NEEDS_PAYMENT", "Needs payment"
        APPROVED = "APPROVED", "Approved"
        DECLINED = "DECLINED", "Declined"

    creator = models.ForeignKey(
        CreatorProfile,
        on_delete=models.CASCADE,
        related_name="service_onboarding_requests",
        help_text="Creator requesting to offer this service",
    )
    service = models.ForeignKey(
        Service,
        on_delete=models.CASCADE,
        related_name="onboarding_requests",
        blank=True,
        null=True,
        help_text="Service the professional wants to offer",
    )
    requested_service_name = models.CharField(
        max_length=160,
        blank=True,
        help_text="Custom service name when the professional chooses Other",
    )
    requested_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        blank=True,
        null=True,
        help_text="Optional price suggested by the creator",
    )
    requested_delivery_time_min = models.PositiveSmallIntegerField(blank=True, null=True)
    requested_delivery_time_max = models.PositiveSmallIntegerField(blank=True, null=True)
    requested_delivery_time_unit = models.CharField(
        max_length=20,
        choices=DeliveryUnit.choices,
        default=DeliveryUnit.BUSINESS_DAYS,
    )
    requested_tags = models.JSONField(
        blank=True,
        default=list,
        help_text="Requested public service tags",
    )
    message = models.TextField(blank=True, help_text="Professional's onboarding request note")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    admin_notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Service onboarding request"
        verbose_name_plural = "Service onboarding requests"
        constraints = [
            models.UniqueConstraint(
                fields=["creator", "service"],
                condition=Q(status="PENDING", service__isnull=False),
                name="unique_pending_service_onboarding_request",
            )
        ]

    def clean(self):
        super().clean()
        if self.creator_id:
            if self.creator.user.role not in SERVICE_PROVIDER_ROLES:
                raise ValidationError({"creator": "Only creator profiles can request service onboarding."})
            if not self.creator.is_verified:
                raise ValidationError({"creator": "Only verified creators can request service onboarding."})
        if not self.service_id and not self.requested_service_name.strip():
            raise ValidationError({"requested_service_name": "Choose a service or describe the service you want to offer."})
        if self.requested_price is not None and self.requested_price < 0:
            raise ValidationError({"requested_price": "Requested price cannot be negative."})
        if (
            self.requested_delivery_time_min is not None
            and self.requested_delivery_time_max is not None
            and self.requested_delivery_time_min > self.requested_delivery_time_max
        ):
            raise ValidationError({"requested_delivery_time_max": "Maximum delivery time cannot be less than the minimum."})

    def _sync_offering_fields(self, offering):
        updated_fields = []
        if not offering.is_active:
            offering.is_active = True
            updated_fields.append("is_active")
        if self.requested_price is not None and offering.price != self.requested_price:
            offering.price = self.requested_price
            updated_fields.append("price")
        if self.requested_delivery_time_min is not None and offering.delivery_time_min != self.requested_delivery_time_min:
            offering.delivery_time_min = self.requested_delivery_time_min
            updated_fields.append("delivery_time_min")
        if self.requested_delivery_time_max is not None and offering.delivery_time_max != self.requested_delivery_time_max:
            offering.delivery_time_max = self.requested_delivery_time_max
            updated_fields.append("delivery_time_max")
        if self.requested_delivery_time_unit and offering.delivery_time_unit != self.requested_delivery_time_unit:
            offering.delivery_time_unit = self.requested_delivery_time_unit
            updated_fields.append("delivery_time_unit")
        if self.message and offering.custom_description != self.message:
            offering.custom_description = self.message
            updated_fields.append("custom_description")
        if updated_fields:
            updated_fields.append("updated_at")
            offering.save(update_fields=updated_fields)

    def approve_and_publish(self):
        if self.creator_id and not self.creator.is_verified:
            raise ValidationError({"creator": "Verify this professional before approving service onboarding."})
        self.status = self.Status.APPROVED
        self.save()
        if self.service_id:
            offering, created = CreatorService.objects.get_or_create(
                creator=self.creator,
                service=self.service,
                defaults={
                    "price": self.requested_price or 0,
                    "delivery_time_min": self.requested_delivery_time_min,
                    "delivery_time_max": self.requested_delivery_time_max,
                    "delivery_time_unit": self.requested_delivery_time_unit or DeliveryUnit.BUSINESS_DAYS,
                    "service_tags": self.requested_tags or [],
                    "custom_description": self.message or "",
                    "is_active": True,
                },
            )
            if not created:
                self._sync_offering_fields(offering)
            return offering
        return None

    def save(self, *args, **kwargs):
        if self.status == self.Status.APPROVED and self.creator_id and not self.creator.is_verified:
            raise ValidationError({"creator": "Verify this professional before approving service onboarding."})
        super().save(*args, **kwargs)
        if self.status == self.Status.APPROVED and self.service_id:
            offering, created = CreatorService.objects.get_or_create(
                creator=self.creator,
                service=self.service,
                defaults={
                    "price": self.requested_price or 0,
                    "delivery_time_min": self.requested_delivery_time_min,
                    "delivery_time_max": self.requested_delivery_time_max,
                    "delivery_time_unit": self.requested_delivery_time_unit or DeliveryUnit.BUSINESS_DAYS,
                    "service_tags": self.requested_tags or [],
                    "custom_description": self.message or "",
                    "is_active": True,
                },
            )
            if not created:
                self._sync_offering_fields(offering)

    def __str__(self):
        service_name = self.service.name if self.service_id else self.requested_service_name or "Custom service"
        return f"{self.creator.user.get_full_name() or self.creator.user.username} requested {service_name}"
