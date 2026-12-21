"""
User authentication models.

The auth models live in the ``users`` app at the Django model-label and database
table level after retiring the historical ``core`` app.
"""

import logging
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.models import AbstractUser, Group, Permission
from django.contrib.auth.validators import UnicodeUsernameValidator
from django.core.exceptions import ObjectDoesNotExist
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from common.file_validators import validate_image_file

logger = logging.getLogger(__name__)


class User(AbstractUser):
    """
    Custom User model with role-based authentication.
    """

    class Role(models.TextChoices):
        CLIENT = "CLIENT", "Client"
        CREATOR = "CREATOR", "Creator"
        AGENCY_ADMIN = "AGENCY_ADMIN", "Agency Administrator"

    username_validator = UnicodeUsernameValidator()

    username = models.CharField(
        _("username"),
        max_length=150,
        unique=True,
        help_text=_("Required. 150 characters or fewer. Letters, digits and @/./+/-/_ only."),
        validators=[username_validator],
        error_messages={
            "unique": _("A user with that username already exists."),
        },
    )
    first_name = models.CharField(_("first name"), max_length=150, blank=True)
    last_name = models.CharField(_("last name"), max_length=150, blank=True)
    email = models.EmailField(_("email address"), unique=True)

    groups = models.ManyToManyField(
        Group,
        verbose_name=_("groups"),
        blank=True,
        help_text=_(
            "The groups this user belongs to. A user will get all permissions "
            "granted to each of their groups."
        ),
        related_name="user_set",
        related_query_name="user",
    )
    user_permissions = models.ManyToManyField(
        Permission,
        verbose_name=_("user permissions"),
        blank=True,
        help_text=_("Specific permissions for this user."),
        related_name="user_set",
        related_query_name="user",
    )

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.CLIENT,
        help_text="User role: Client, Creator or Agency Admin",
    )
    profile_image = models.ImageField(
        upload_to="users/profiles/",
        blank=True,
        null=True,
        validators=[validate_image_file],
        help_text="User profile picture",
    )
    is_email_verified = models.BooleanField(
        default=False,
        help_text="Whether the user's email has been verified",
    )
    is_identity_verified = models.BooleanField(
        default=False,
        help_text="Display a verified checkmark for this user's identity",
    )
    email_verification_token = models.CharField(
        max_length=64,
        blank=True,
        null=True,
        help_text="Token for email verification",
    )
    last_activity = models.DateTimeField(null=True, blank=True, help_text="Last activity timestamp")
    profile_update_count = models.PositiveIntegerField(
        default=0,
        help_text="Number of times the user has updated their profile details",
    )

    class Meta:
        verbose_name = "user"
        verbose_name_plural = "users"

    def clean(self):
        super().clean()
        if self.email:
            self.email = self.email.strip().lower()

    def save(self, *args, **kwargs):
        if self.email:
            self.email = self.email.strip().lower()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.display_name} ({self.role})"

    @property
    def display_name(self):
        return self.get_full_name() or self.username

    @property
    def is_creator(self):
        return self.role == self.Role.CREATOR

    @property
    def is_agency_admin(self):
        return self.role == self.Role.AGENCY_ADMIN

    def get_creator_profile(self):
        """Return the user's CreatorProfile, or None if they don't have one."""
        try:
            return self.creator_profile
        except ObjectDoesNotExist:
            return None

    @property
    def has_verified_badge(self):
        if self.is_identity_verified:
            return True
        if self.role == self.Role.CLIENT:
            return False
        profile = self.get_creator_profile()
        return profile.is_verified if profile else False

    @property
    def verified_badge_color(self):
        return "blue" if self.role == self.Role.CLIENT else "orange"

    @property
    def is_online(self):
        from community.realtime import is_user_online

        if self.pk and is_user_online(self.pk):
            return True

        if self.last_activity:
            return timezone.now() - self.last_activity < timedelta(minutes=5)
        return False

    @property
    def has_unread_notifications(self):
        return self.notifications.filter(is_read=False).exists()

    @property
    def avatar_url(self):
        try:
            if self.profile_image:
                return self.profile_image.url
        except (AttributeError, ValueError):
            pass

        if self.role == self.Role.CLIENT:
            return None

        profile = self.get_creator_profile()
        try:
            if profile and profile.profile_image:
                return profile.profile_image.url
        except (AttributeError, ValueError):
            pass

        return None


class Badge(models.Model):
    name = models.CharField(max_length=50)
    slug = models.SlugField(unique=True)
    description = models.TextField()
    icon_name = models.CharField(max_length=50, help_text="Material Icon name or image path", default="military_tech")
    color = models.CharField(max_length=20, default="blue", help_text="Color theme (blue, gold, green)")
    created_at = models.DateTimeField(auto_now_add=True)


    def __str__(self):
        return self.name


class UserBadge(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="achievements")
    badge = models.ForeignKey("users.Badge", on_delete=models.CASCADE)
    awarded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ["user", "badge"]
        ordering = ["-awarded_at"]

    def __str__(self):
        return f"{self.user.username} - {self.badge.name}"


class UserTrustLevel(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="trust_level",
        help_text="User being tracked",
    )
    level = models.PositiveIntegerField(
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(3)],
        help_text="Trust level: 0=New, 1=Verified, 2=Active, 3=Trusted",
    )
    karma_points = models.IntegerField(
        default=0,
        help_text="Reputation score from activities",
    )
    spam_score = models.FloatField(
        default=0.0,
        help_text="Calculated spam likelihood (0-100)",
    )
    post_count_today = models.PositiveIntegerField(
        default=0,
        help_text="Number of posts made today (resets daily)",
    )
    last_post_date = models.DateField(
        null=True,
        blank=True,
        help_text="Last date user posted content",
    )
    last_updated = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "User Trust Level"
        verbose_name_plural = "User Trust Levels"

    def __str__(self):
        level_names = ["New", "Verified", "Active", "Trusted"]
        return f"{self.user.username} - Level {self.level} ({level_names[self.level]})"

    def can_post_today(self):
        today = timezone.now().date()
        if self.last_post_date != today:
            self.post_count_today = 0
            self.last_post_date = today
            self.save()

        limits = {
            0: 0,
            1: 5,
            2: 20,
            3: 100,
        }
        return self.post_count_today < limits.get(self.level, 0)

    def increment_post_count(self):
        today = timezone.now().date()
        if self.last_post_date != today:
            self.post_count_today = 1
            self.last_post_date = today
        else:
            self.post_count_today += 1
        self.save()
