from urllib.parse import urlencode

from django import forms
from django.contrib import admin
from django.db.models import Count, Q
from django.urls import reverse
from django.utils.html import format_html

from profiles.models import CreatorProfile

from .models import (
    SERVICE_PROVIDER_ROLES,
    CreatorService,
    Service,
    ServiceCategory,
    ServiceOnboardingRequest,
    ServiceProviderAccess,
)


def creator_label(creator):
    name = creator.user.get_full_name() or creator.user.username
    bits = [
        name,
        creator.user.get_role_display(),
        creator.get_city_display(),
        creator.get_skill_category_display(),
        f"{creator.years_of_experience}+ yrs",
    ]
    return " - ".join(str(bit) for bit in bits if bit)


class CreatorChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        return creator_label(obj)


class ServiceChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        count = getattr(obj, "active_assignment_count", None)
        if count is None:
            count = obj.creator_offerings.filter(is_active=True).count()
        return f"{obj.name} - {obj.get_skill_category_display() or 'General'} - {count} active professional(s)"


class CreatorServiceAdminForm(forms.ModelForm):
    service = ServiceChoiceField(
        queryset=Service.objects.none(),
        help_text="Select the service this professional will appear under.",
    )
    creator = CreatorChoiceField(
        queryset=CreatorProfile.objects.none(),
        label="Professional",
        help_text="Select a verified registered creator. Use the panels below to prefill this field.",
    )

    class Meta:
        model = CreatorService
        fields = "__all__"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["service"].queryset = Service.objects.annotate(
            active_assignment_count=Count(
                "creator_offerings",
                filter=Q(creator_offerings__is_active=True),
                distinct=True,
            )
        )
        self.fields["creator"].queryset = CreatorProfile.objects.select_related("user").filter(
            is_verified=True,
            user__role__in=SERVICE_PROVIDER_ROLES,
        ).order_by("user__first_name", "user__last_name")
        self.fields["price"].widget.attrs.update({
            "placeholder": "Example: 6000",
            "min": "0",
        })
        self.fields["custom_description"].widget.attrs.update({
            "placeholder": "Describe what this professional offers for this service, timelines, deliverables, and client fit.",
            "rows": 5,
        })
        self.fields["service_tags"].widget.attrs.update({
            "placeholder": 'Example: ["Contracts", "NDAs", "Employment"]',
            "rows": 3,
        })


class VerifiedCreatorForeignKeyMixin:
    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "creator":
            kwargs["queryset"] = CreatorProfile.objects.select_related("user").filter(
                is_verified=True,
                user__role__in=SERVICE_PROVIDER_ROLES,
            ).order_by("user__first_name", "user__last_name")
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


class CreatorServiceInline(VerifiedCreatorForeignKeyMixin, admin.TabularInline):
    model = CreatorService
    extra = 0
    autocomplete_fields = ("creator",)
    fields = (
        "creator",
        "price",
        "delivery_time_min",
        "delivery_time_max",
        "delivery_time_unit",
        "is_featured",
        "sort_order",
        "is_active",
        "updated_at",
    )
    readonly_fields = ("updated_at",)
    show_change_link = True


@admin.register(ServiceCategory)
class ServiceCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "sort_order", "is_active", "service_count")
    list_filter = ("is_active",)
    search_fields = ("name", "slug", "description")
    prepopulated_fields = {"slug": ("name",)}
    ordering = ("sort_order", "name")

    @admin.display(description="Services")
    def service_count(self, obj):
        return obj.services.count()


@admin.register(Service)
class ServiceAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "category",
        "skill_category",
        "base_price_note",
        "sort_order",
        "is_active",
        "active_creators",
        "total_assignments",
        "assignment_actions",
    )
    list_filter = ("is_active", "category", "skill_category")
    search_fields = ("name", "slug", "description", "about_text")
    prepopulated_fields = {"slug": ("name",)}
    readonly_fields = ("active_creators", "total_assignments", "assignment_shortcut")
    save_on_top = True
    inlines = (CreatorServiceInline,)
    fieldsets = (
        ("Service Catalog", {
            "fields": ("category", "name", "slug", "skill_category", "base_price_note", "sort_order", "is_active"),
        }),
        ("Public Page Copy", {
            "fields": ("description", "about_text", "benefits", "common_types", "icon_svg_path"),
            "description": "This content is shown on the public services pages.",
        }),
        ("Assignment Summary", {
            "fields": ("active_creators", "total_assignments", "assignment_shortcut"),
            "description": "Use this section to onboard verified creators to this service.",
        }),
    )

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(
            active_assignment_count=Count(
                "creator_offerings",
                filter=Q(
                    creator_offerings__is_active=True,
                    creator_offerings__creator__is_verified=True,
                    creator_offerings__creator__user__role__in=SERVICE_PROVIDER_ROLES,
                ),
                distinct=True,
            ),
            assignment_count=Count("creator_offerings", distinct=True),
        )

    @admin.display(description="Active professionals", ordering="active_assignment_count")
    def active_creators(self, obj):
        return getattr(obj, "active_assignment_count", obj.creator_offerings.filter(is_active=True).count())

    @admin.display(description="Total assignments", ordering="assignment_count")
    def total_assignments(self, obj):
        return getattr(obj, "assignment_count", obj.creator_offerings.count())

    @admin.display(description="Onboarding")
    def assignment_actions(self, obj):
        return self._assignment_links(obj)

    @admin.display(description="Professional onboarding")
    def assignment_shortcut(self, obj):
        if not obj.pk:
            return "Save this service before assigning professionals."
        return self._assignment_links(obj)

    def _assignment_links(self, obj):
        add_url = reverse("admin:services_creatorservice_add")
        add_url = f"{add_url}?{urlencode({'service': obj.pk})}"
        list_url = reverse("admin:services_creatorservice_changelist")
        list_url = f"{list_url}?{urlencode({'service__id__exact': obj.pk})}"
        return format_html(
            '<a class="button" href="{}">Assign professional</a> '
            '<a class="button" href="{}">View assignments</a>',
            add_url,
            list_url,
        )


@admin.register(CreatorService)
class CreatorServiceAdmin(VerifiedCreatorForeignKeyMixin, admin.ModelAdmin):
    form = CreatorServiceAdminForm
    change_list_template = "admin/services/creatorservice/change_list.html"
    change_form_template = "admin/services/creatorservice/change_form.html"
    list_display = (
        "service",
        "creator_name",
        "creator_city",
        "creator_skill_category",
        "price",
        "delivery_time",
        "is_featured",
        "is_active",
        "updated_at",
    )
    list_filter = (
        "is_active",
        "is_featured",
        "uses_paid_slot",
        "service",
        "creator__skill_category",
        "creator__city",
    )
    search_fields = (
        "service__name",
        "creator__user__first_name",
        "creator__user__last_name",
        "creator__user__email",
        "custom_description",
    )
    list_select_related = ("service", "creator", "creator__user")
    readonly_fields = ("created_at", "updated_at", "onboarding_request_hint")
    save_on_top = True
    list_per_page = 50
    actions = ("activate_assignments", "deactivate_assignments")
    fieldsets = (
        ("Admin Assignment", {
            "fields": ("service", "creator", "is_active", "is_featured", "sort_order", "onboarding_request_hint"),
            "description": "Only admins assign creators to services. Active assignments appear on the public service pages.",
        }),
        ("Public Offering Details", {
            "fields": (
                "price",
                ("delivery_time_min", "delivery_time_max", "delivery_time_unit"),
                "service_tags",
                "custom_description",
            ),
        }),
        ("Revenue Access", {
            "fields": ("uses_paid_slot", "access_expires_at"),
            "description": "Use these fields when this assignment depends on a paid or promotional extra service slot.",
        }),
        ("Timestamps", {
            "fields": ("created_at", "updated_at"),
        }),
    )

    def changelist_view(self, request, extra_context=None):
        extra_context = extra_context or {}
        pending_requests = ServiceOnboardingRequest.objects.filter(
            status=ServiceOnboardingRequest.Status.PENDING,
        )
        payment_requests = ServiceOnboardingRequest.objects.filter(
            status=ServiceOnboardingRequest.Status.NEEDS_PAYMENT,
        )
        extra_context.update({
            "pending_service_requests_count": pending_requests.count(),
            "payment_service_requests_count": payment_requests.count(),
            "active_service_assignments_count": CreatorService.objects.filter(is_active=True).count(),
            "service_access_count": ServiceProviderAccess.objects.count(),
            "service_catalog_count": Service.objects.filter(is_active=True).count(),
        })
        return super().changelist_view(request, extra_context=extra_context)

    @admin.display(description="Professional", ordering="creator__user__first_name")
    def creator_name(self, obj):
        return obj.creator.user.get_full_name() or obj.creator.user.username

    @admin.display(description="City", ordering="creator__city")
    def creator_city(self, obj):
        return obj.creator.get_city_display()

    @admin.display(description="Practice area", ordering="creator__skill_category")
    def creator_skill_category(self, obj):
        return obj.creator.get_skill_category_display()

    @admin.display(description="Delivery")
    def delivery_time(self, obj):
        return obj.delivery_time_label or "-"

    def get_changeform_initial_data(self, request):
        initial = super().get_changeform_initial_data(request)
        if service_id := request.GET.get("service"):
            initial["service"] = service_id
        if creator_id := request.GET.get("creator"):
            initial["creator"] = creator_id
        if price := request.GET.get("price"):
            initial["price"] = price
        if delivery_min := request.GET.get("delivery_min"):
            initial["delivery_time_min"] = delivery_min
        if delivery_max := request.GET.get("delivery_max"):
            initial["delivery_time_max"] = delivery_max
        if delivery_unit := request.GET.get("delivery_unit"):
            initial["delivery_time_unit"] = delivery_unit
        return initial

    def changeform_view(self, request, object_id=None, form_url="", extra_context=None):
        extra_context = extra_context or {}
        service_id = request.GET.get("service")
        creator_id = request.GET.get("creator")

        if object_id:
            try:
                assignment = CreatorService.objects.select_related("service", "creator").get(pk=object_id)
                service_id = service_id or assignment.service_id
                creator_id = creator_id or assignment.creator_id
            except CreatorService.DoesNotExist:
                pass

        registered_creators = CreatorProfile.objects.select_related("user").filter(
            is_verified=True,
            user__role__in=SERVICE_PROVIDER_ROLES,
        ).order_by("user__first_name", "user__last_name")[:12]

        pending_requests = ServiceOnboardingRequest.objects.select_related(
            "creator",
            "creator__user",
            "service",
        ).filter(status__in=[
            ServiceOnboardingRequest.Status.PENDING,
            ServiceOnboardingRequest.Status.NEEDS_PAYMENT,
        ])

        if service_id:
            pending_requests = pending_requests.filter(service_id=service_id)
        if creator_id:
            pending_requests = pending_requests.filter(creator_id=creator_id)

        extra_context.update({
            "registered_creators": registered_creators,
            "pending_service_requests": pending_requests[:10],
            "selected_service_id": service_id,
        })
        return super().changeform_view(request, object_id, form_url, extra_context)

    @admin.display(description="Request context")
    def onboarding_request_hint(self, obj):
        if not obj or not obj.pk:
            return "Use the panels below to choose a registered professional or a pending service request."

        pending_requests = ServiceOnboardingRequest.objects.filter(
            creator=obj.creator,
            status__in=[
                ServiceOnboardingRequest.Status.PENDING,
                ServiceOnboardingRequest.Status.NEEDS_PAYMENT,
            ],
        )
        request = pending_requests.filter(service=obj.service).first()

        if not request:
            return "No pending request is attached to this assignment."

        return format_html(
            "Pending request from <strong>{}</strong> on {}.",
            request.creator.user.get_full_name() or request.creator.user.username,
            request.created_at.strftime("%b %d, %Y"),
        )

    @admin.action(description="Mark selected assignments active")
    def activate_assignments(self, request, queryset):
        updated = queryset.update(is_active=True)
        self.message_user(request, f"{updated} service assignment(s) activated.")

    @admin.action(description="Mark selected assignments inactive")
    def deactivate_assignments(self, request, queryset):
        updated = queryset.update(is_active=False)
        self.message_user(request, f"{updated} service assignment(s) deactivated.")


@admin.register(ServiceOnboardingRequest)
class ServiceOnboardingRequestAdmin(VerifiedCreatorForeignKeyMixin, admin.ModelAdmin):
    list_display = (
        "requested_service_display",
        "creator_name",
        "creator_city",
        "requested_price",
        "requested_delivery_time",
        "status",
        "created_at",
        "assignment_action",
    )
    list_filter = ("status", "service", "creator__city", "creator__skill_category")
    search_fields = (
        "service__name",
        "requested_service_name",
        "creator__user__first_name",
        "creator__user__last_name",
        "creator__user__email",
        "message",
        "admin_notes",
    )
    autocomplete_fields = ("service", "creator")
    list_select_related = ("service", "creator", "creator__user")
    readonly_fields = ("created_at", "updated_at", "assignment_action")
    fieldsets = (
        ("Request", {
            "fields": ("creator", "service", "requested_service_name", "status", "assignment_action"),
        }),
        ("Suggested Public Offering", {
            "fields": (
                "requested_price",
                ("requested_delivery_time_min", "requested_delivery_time_max", "requested_delivery_time_unit"),
                "requested_tags",
                "message",
            ),
        }),
        ("Admin Review", {
            "fields": ("admin_notes", "created_at", "updated_at"),
        }),
    )
    actions = ("mark_approved", "mark_declined")

    @admin.display(description="Professional", ordering="creator__user__first_name")
    def creator_name(self, obj):
        return obj.creator.user.get_full_name() or obj.creator.user.username

    @admin.display(description="City", ordering="creator__city")
    def creator_city(self, obj):
        return obj.creator.get_city_display()

    @admin.display(description="Requested service", ordering="service__name")
    def requested_service_display(self, obj):
        if obj.service_id:
            return obj.service.name
        return format_html('<span style="font-weight: 700;">Other:</span> {}', obj.requested_service_name)

    @admin.display(description="Requested delivery")
    def requested_delivery_time(self, obj):
        if obj.requested_delivery_time_min and obj.requested_delivery_time_max:
            if obj.requested_delivery_time_min == obj.requested_delivery_time_max:
                return f"{obj.requested_delivery_time_min} {obj.get_requested_delivery_time_unit_display()}"
            return f"{obj.requested_delivery_time_min} - {obj.requested_delivery_time_max} {obj.get_requested_delivery_time_unit_display()}"
        return "-"

    def get_urls(self):
        from django.urls import path
        urls = super().get_urls()
        custom_urls = [
            path(
                "<int:request_id>/approve-publish/",
                self.admin_site.admin_view(self.approve_publish_view),
                name="services_serviceonboardingrequest_approve_publish",
            ),
        ]
        return custom_urls + urls

    def approve_publish_view(self, request, request_id):
        from django.contrib import messages
        from django.shortcuts import get_object_or_404, redirect
        obj = get_object_or_404(ServiceOnboardingRequest, pk=request_id)
        if not obj.service_id:
            self.message_user(request, f"Please create the service for '{obj.requested_service_name}' first.", level=messages.WARNING)
            return redirect("admin:services_serviceonboardingrequest_changelist")
        obj.approve_and_publish()
        self.message_user(request, f"Successfully approved and published {obj.creator.user.get_full_name() or obj.creator.user.username} for {obj.service.name}.", level=messages.SUCCESS)
        return redirect("admin:services_serviceonboardingrequest_changelist")

    @admin.display(description="Assign")
    def assignment_action(self, obj):
        if not obj.service_id:
            add_service_url = reverse("admin:services_service_add")
            query = {"name": obj.requested_service_name}
            return format_html(
                '<a class="button" href="{}?{}">Create service first</a>',
                add_service_url,
                urlencode(query),
            )

        approve_url = reverse("admin:services_serviceonboardingrequest_approve_publish", args=[obj.pk])
        add_url = reverse("admin:services_creatorservice_add")
        query = {"service": obj.service_id, "creator": obj.creator_id}
        if obj.requested_price is not None:
            query["price"] = obj.requested_price
        if obj.requested_delivery_time_min is not None:
            query["delivery_min"] = obj.requested_delivery_time_min
        if obj.requested_delivery_time_max is not None:
            query["delivery_max"] = obj.requested_delivery_time_max
        if obj.requested_delivery_time_unit:
            query["delivery_unit"] = obj.requested_delivery_time_unit
        if obj.status == ServiceOnboardingRequest.Status.APPROVED:
            return format_html('<a class="button" href="{}?{}">Edit Assignment</a>', add_url, urlencode(query))
        return format_html(
            '<a class="button default" style="background: #16a34a !important; color: white !important; margin-right: 6px;" href="{}">✓ Approve & Publish</a>'
            '<a class="button" href="{}?{}">Customize</a>',
            approve_url,
            add_url,
            urlencode(query),
        )

    @admin.action(description="Mark selected requests approved & publish offerings")
    def mark_approved(self, request, queryset):
        count = 0
        for obj in queryset:
            if obj.service_id:
                obj.approve_and_publish()
                count += 1
            else:
                obj.status = ServiceOnboardingRequest.Status.APPROVED
                obj.save()
                count += 1
        self.message_user(request, f"{count} onboarding request(s) approved and published.")

    @admin.action(description="Mark selected requests declined")
    def mark_declined(self, request, queryset):
        updated = queryset.update(status=ServiceOnboardingRequest.Status.DECLINED)
        self.message_user(request, f"{updated} onboarding request(s) declined.")


@admin.register(ServiceProviderAccess)
class ServiceProviderAccessAdmin(VerifiedCreatorForeignKeyMixin, admin.ModelAdmin):
    list_display = (
        "professional_name",
        "free_service_limit",
        "extra_service_slots",
        "service_limit_display",
        "active_assignment_count",
        "remaining_slots",
        "unlimited_services",
        "paid_access_expires_at",
    )
    list_filter = ("unlimited_services", "paid_access_expires_at")
    search_fields = (
        "creator__user__first_name",
        "creator__user__last_name",
        "creator__user__email",
        "admin_notes",
    )
    autocomplete_fields = ("creator",)
    readonly_fields = ("active_assignment_count", "remaining_slots", "created_at", "updated_at")
    fieldsets = (
        ("Professional", {
            "fields": ("creator",),
        }),
        ("Service Slot Access", {
            "fields": (
                "free_service_limit",
                "extra_service_slots",
                "unlimited_services",
                "paid_access_expires_at",
                "active_assignment_count",
                "remaining_slots",
            ),
            "description": "Default marketplace access is 4 active services. Add extra slots or unlimited access after payment or admin approval.",
        }),
        ("Admin Notes", {
            "fields": ("admin_notes", "created_at", "updated_at"),
        }),
    )

    @admin.display(description="Professional", ordering="creator__user__first_name")
    def professional_name(self, obj):
        return obj.creator.user.get_full_name() or obj.creator.user.username

    @admin.display(description="Limit")
    def service_limit_display(self, obj):
        if obj.can_use_unlimited_services:
            return "Unlimited"
        return obj.service_limit
