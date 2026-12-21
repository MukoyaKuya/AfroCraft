from contextlib import suppress

from django import forms
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from profiles.models import CreatorProfile
from users.models import Badge, User, UserBadge, UserTrustLevel


class CreatorProfileInline(admin.StackedInline):
    """
    Inline admin for CreatorProfile to allow editing from User admin.
    Only shows consultation fee (hourly_rate) for creators.
    """
    model = CreatorProfile
    extra = 0
    fields = ("hourly_rate",)
    verbose_name = "Personal Info"
    verbose_name_plural = "Personal Info"

    def get_queryset(self, request):
        """Only show CreatorProfile if it exists for the user."""
        qs = super().get_queryset(request)
        return qs


class CustomUserForm(forms.ModelForm):
    """Custom form for User admin to include creator consultation fee."""

    consultation_fee = forms.IntegerField(
        required=False,
        initial=0,
        help_text="Hourly consultation rate in KES for creators",
        widget=forms.NumberInput(attrs={"min": "0"}),
    )

    class Meta:
        model = User
        fields = "__all__"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            try:
                creator_profile = CreatorProfile.objects.get(user=self.instance)
                self.fields["consultation_fee"].initial = creator_profile.hourly_rate
            except CreatorProfile.DoesNotExist:
                self.fields["consultation_fee"].initial = 0

    def save(self, commit=True):
        user = super().save(commit=commit)
        if user.pk and user.role == User.Role.CREATOR:
            consultation_fee = self.cleaned_data.get("consultation_fee", 0)
            try:
                creator_profile = CreatorProfile.objects.get(user=user)
                if consultation_fee:
                    creator_profile.hourly_rate = consultation_fee
                    creator_profile.save()
            except CreatorProfile.DoesNotExist:
                pass
        return user


with suppress(admin.sites.NotRegistered):
    admin.site.unregister(User)


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    """
    Custom User admin with role field and consultation fee editing.
    """
    form = CustomUserForm
    list_display = ("username", "email", "full_name", "role", "is_identity_verified", "is_staff", "is_active")
    list_filter = ("role", "is_identity_verified", "is_email_verified", "is_staff", "is_active")
    search_fields = ("username", "first_name", "last_name", "email")
    search_help_text = "Search by username, email, or full name"
    ordering = ("-date_joined",)
    inlines = (CreatorProfileInline,)

    def full_name(self, obj):
        return obj.get_full_name() or "-"

    full_name.short_description = "Full Name"

    fieldsets = (
        (
            "Account",
            {
                "fields": ("username", "password"),
                "description": "Login details and password management.",
            },
        ),
        (
            "Profile",
            {
                "fields": (("first_name", "last_name"), "email", "role", "profile_image"),
                "description": "Public identity and account role.",
            },
        ),
        (
            "Verification",
            {
                "fields": (("is_identity_verified", "is_email_verified"),),
                "description": "Identity verification displays a public checkmark for clients and professionals.",
            },
        ),
        (
            "Professional settings",
            {
                "fields": ("consultation_fee",),
                "description": "Consultation pricing is available for creators.",
            },
        ),
        (
            "Access and permissions",
            {
                "fields": (("is_active", "is_staff", "is_superuser"), "groups", "user_permissions"),
                "classes": ("collapse",),
                "description": "Administrative access and Django permissions.",
            },
        ),
        (
            "System metadata",
            {
                "fields": ("email_verification_token", "last_login", "date_joined"),
                "classes": ("collapse",),
            },
        ),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        (
            "Profile and verification",
            {
                "fields": (
                    "first_name",
                    "last_name",
                    "email",
                    "role",
                    "profile_image",
                    "is_identity_verified",
                    "is_email_verified",
                )
            },
        ),
    )

    class Media:
        css = {
            "all": ("admin/css/custom_admin_fixes.css", "admin/css/user_changeform_v2.css")
        }
        js = ("admin/js/cropper_setup.js",)

    def get_fieldsets(self, request, obj=None):
        """Only show professional settings for creators."""
        fieldsets = super().get_fieldsets(request, obj)
        if obj and obj.role != User.Role.CREATOR:
            fieldsets = tuple(
                (name, options)
                for name, options in fieldsets
                if name != "Professional settings"
            )
        return fieldsets

    def get_inline_instances(self, request, obj=None):
        """Keep the creator profile inline off ordinary client accounts."""
        if obj and obj.role == User.Role.CLIENT:
            return []
        return super().get_inline_instances(request, obj)


@admin.register(UserTrustLevel)
class UserTrustLevelAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "trust_level_display",
        "karma_points",
        "spam_score",
        "post_count_today",
        "last_post_date",
        "last_updated",
    )
    list_filter = ("level", "last_post_date")
    search_fields = ("user__username", "user__email", "user__first_name", "user__last_name")
    readonly_fields = ("user", "last_updated")
    list_editable = ("karma_points",)

    fieldsets = (
        ("User", {"fields": ("user",)}),
        ("Trust & Reputation", {"fields": ("level", "karma_points", "spam_score")}),
        (
            "Activity Tracking",
            {"fields": ("post_count_today", "last_post_date", "last_updated")},
        ),
    )

    def trust_level_display(self, obj):
        level_names = ["New", "Verified", "Active", "Trusted"]
        colors = ["#9ca3af", "#3b82f6", "#10b981", "#f59e0b"]
        level_name = level_names[obj.level]
        color = colors[obj.level]

        from django.utils.html import format_html

        return format_html(
            '<span style="background-color: {}; color: white; padding: 4px 12px; border-radius: 12px; font-weight: bold; font-size: 11px;">{}</span>',
            color,
            level_name,
        )

    trust_level_display.short_description = "Trust Level"


@admin.register(Badge)
class BadgeAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "color", "icon_name", "created_at")
    search_fields = ("name", "slug", "description")
    prepopulated_fields = {"slug": ("name",)}
    readonly_fields = ("created_at",)


@admin.register(UserBadge)
class UserBadgeAdmin(admin.ModelAdmin):
    list_display = ("user", "badge", "awarded_at")
    list_filter = ("badge", "awarded_at")
    search_fields = ("user__username", "user__email", "badge__name", "badge__slug")
    raw_id_fields = ("user", "badge")
    readonly_fields = ("awarded_at",)
