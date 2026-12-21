from django import forms
from django.contrib import admin
from django.db import models
from django.urls import reverse
from django.utils.html import format_html

from profiles.models import (
    Agency,
    AgencyImage,
    ClientRecommendation,
    CreatorProfile,
    ProfileView,
    Review,
    SavedCreator,
    SkillCategory,
    Sponsorship,
    Testimonial,
)
from users.models import User


class AgencyAdminForm(forms.ModelForm):
    professionals = forms.ModelMultipleChoiceField(
        queryset=CreatorProfile.objects.select_related('user').order_by(
            'user__first_name', 'user__last_name', 'user__username'
        ),
        required=False,
        help_text="Select the creator profiles that belong to this agency.",
        widget=admin.widgets.FilteredSelectMultiple("professionals", is_stacked=False),
    )

    class Meta:
        model = Agency
        fields = "__all__"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.fields["professionals"].initial = self.instance.creators.all()


class AgencyImageAdminForm(forms.ModelForm):
    class Meta:
        model = AgencyImage
        fields = "__all__"
        widgets = {
            "image": forms.ClearableFileInput(attrs={
                "accept": "image/*",
                "data-crop-aspect": "1.3333333333",
                "data-crop-width": "1600",
                "data-crop-height": "1200",
                "data-crop-label": "Office gallery photo",
            }),
        }


@admin.register(Agency)
class AgencyAdmin(admin.ModelAdmin):
    class AgencyImageInline(admin.StackedInline):
        model = AgencyImage
        form = AgencyImageAdminForm
        extra = 1
        fields = ('gallery_preview', 'image', 'caption')
        readonly_fields = ('gallery_preview',)
        verbose_name = "Gallery photo"
        verbose_name_plural = "Office Gallery Photos"

        @admin.display(description="Preview")
        def gallery_preview(self, obj):
            if obj and obj.image:
                return format_html(
                    '<img src="{}" alt="" style="width:180px;height:135px;object-fit:cover;border-radius:8px;border:1px solid #e2e8f0;">',
                    obj.image.url,
                )
            return format_html(
                '<span style="color:#94a3b8;font-size:12px;">{}</span>',
                "Select an image to open the 4:3 crop editor.",
            )

    form = AgencyAdminForm
    list_display = ('name', 'location', 'phone', 'professional_count', 'is_verified', 'delete_action')
    list_filter = ('is_verified', 'location')
    search_fields = ('name', 'description', 'skill_categories', 'email', 'phone', 'city', 'full_address')
    search_help_text = "Search by agency name, location, skill category, phone, or email"
    list_editable = ('is_verified',)
    inlines = [AgencyImageInline]

    class Media:
        css = {
            'all': ('admin/css/custom_admin_fixes.css',)
        }
        js = ('admin/js/cropper_setup.js',)

    fieldsets = (
        ('Basic Information', {
            'fields': ('name', 'description', 'logo', 'is_verified'),
            'classes': ('agency-section', 'agency-basic'),
        }),
        ('Contact Details', {
            'fields': ('email', 'phone', 'website', 'location', 'city', 'full_address'),
            'classes': ('agency-section', 'agency-contact'),
        }),
        ('Professional Snapshot', {
            'fields': ('skill_categories', 'professionals'),
            'classes': ('agency-section', 'agency-professionals'),
        }),
        ('Branding & Social', {
            'fields': ('banner_image', 'linkedin_url', 'twitter_url'),
            'description': 'Elevate the agency profile with a banner and social links.',
            'classes': ('agency-section', 'agency-branding'),
        }),
    )

    @admin.display(description="Professionals")
    def professional_count(self, obj):
        count = obj.creators.count()
        return format_html('<span class="admin-count-badge">{}</span>', count)

    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)
        professionals = form.cleaned_data.get("professionals")
        if professionals is None:
            return

        selected_ids = list(professionals.values_list("pk", flat=True))
        CreatorProfile.objects.filter(agency=form.instance).exclude(pk__in=selected_ids).update(agency=None)
        CreatorProfile.objects.filter(pk__in=selected_ids).update(agency=form.instance)
        Agency.objects.filter(pk=form.instance.pk).update(creator_count=len(selected_ids))

    def delete_action(self, obj):
        url = reverse('admin:profiles_agency_delete', args=[obj.pk])
        return format_html(
            '<a class="admin-delete-link" href="{}" title="Delete {}" aria-label="Delete {}">'
            '<i class="fas fa-trash-alt" aria-hidden="true"></i><span>Delete</span></a>',
            url,
            obj.name,
            obj.name,
        )
    delete_action.short_description = 'Actions'


class CreatorProfileForm(forms.ModelForm):
    first_name = forms.CharField(
        max_length=150, required=False,
        help_text="Creator's first name (edits existing user or creates new one)"
    )
    last_name = forms.CharField(
        max_length=150, required=False,
        help_text="Creator's last name"
    )
    email = forms.EmailField(
        required=False,
        help_text="Creator's email address"
    )

    class Meta:
        model = CreatorProfile
        fields = '__all__'

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['user'].required = False
        if self.instance and self.instance.pk and self.instance.user:
            user = self.instance.user
            self.fields['first_name'].initial = user.first_name
            self.fields['last_name'].initial = user.last_name
            self.fields['email'].initial = user.email

    def clean(self):
        cleaned_data = super().clean()
        user = cleaned_data.get('user')
        first_name = cleaned_data.get('first_name', '').strip()

        if not user and not first_name and not (self.instance and self.instance.pk):
            raise forms.ValidationError(
                'Either select an existing user OR type a first name to create a new one.'
            )
        return cleaned_data

    def save(self, commit=True):
        user = self.cleaned_data.get('user')
        first_name = self.cleaned_data.get('first_name', '').strip()
        last_name = self.cleaned_data.get('last_name', '').strip()
        email = self.cleaned_data.get('email', '').strip()

        if self.instance.pk and self.instance.user:
            existing_user = self.instance.user
            if first_name:
                existing_user.first_name = first_name
            if last_name:
                existing_user.last_name = last_name
            if email:
                existing_user.email = email
            existing_user.save()
        elif not user and first_name:
            import secrets
            username = f"{first_name.lower()}_{last_name.lower()}".replace(' ', '_') if last_name else first_name.lower().replace(' ', '_')
            base = username
            counter = 1
            while User.objects.filter(username=username).exists():
                username = f"{base}_{counter}"
                counter += 1
            new_user = User.objects.create_user(
                username=username,
                first_name=first_name,
                last_name=last_name,
                email=email or f"{username}@placeholder.local",
                password=secrets.token_urlsafe(16),
                role=User.Role.CREATOR,
            )
            self.instance.user = new_user
        return super().save(commit=commit)


@admin.register(CreatorProfile)
class CreatorProfileAdmin(admin.ModelAdmin):
    """
    Admin for CreatorProfile with custom columns and filters.
    """
    form = CreatorProfileForm
    list_display = ('creator_info', 'city', 'skill_category', 'rating_pill', 'likes_count', 'is_verified', 'is_featured', 'is_promoted')
    list_filter = ('is_verified', 'is_featured', 'is_promoted', 'city', 'skill_category')
    search_fields = ('user__username', 'user__first_name', 'user__last_name', 'bio', 'city', 'skill_category')
    autocomplete_fields = ('user',)
    list_editable = ('is_verified', 'is_featured', 'is_promoted')
    readonly_fields = ('created_at', 'updated_at', 'profile_image_preview')

    class Media:
        css = {
            'all': (
                'admin/css/custom_admin_fixes.css',
                'admin/css/creatorprofile_changeform.css',
            )
        }
        js = ('admin/js/cropper_setup.js', 'admin/js/custom_delete_confirm.js')

    def get_urls(self):
        from django.urls import path
        urls = super().get_urls()
        custom_urls = [
            path('confirm-delete-ajax/', self.admin_site.admin_view(self.confirm_delete_ajax), name='profiles_creatorprofile_confirm_delete_ajax'),
        ]
        return custom_urls + urls

    def confirm_delete_ajax(self, request):
        if not self.has_delete_permission(request):
            from django.core.exceptions import PermissionDenied
            raise PermissionDenied

        import json

        from django.http import JsonResponse

        ids = request.POST.getlist('ids[]') or request.POST.getlist('ids')
        if not ids and request.body:
            try:
                data = json.loads(request.body)
                ids = data.get('ids', [])
            except json.JSONDecodeError:
                pass

        if not ids:
            return JsonResponse({'error': 'No profiles selected'}, status=400)

        queryset = self.get_queryset(request).filter(pk__in=ids)
        (
            deletable_objects,
            model_count,
            perms_needed,
            protected,
        ) = self.get_deleted_objects(queryset, request)

        from html import unescape

        from django.template.defaultfilters import unordered_list
        from django.utils.html import strip_tags
        html_list = f"<ul>{unordered_list(deletable_objects)}</ul>" if deletable_objects else ""

        formatted_model_count = []
        for model_meta, count in model_count.items():
            formatted_model_count.append({
                'name': str(model_meta),
                'count': count
            })

        return JsonResponse({
            'html': html_list,
            'count': queryset.count(),
            'model_count': formatted_model_count,
            'perms_needed': list(perms_needed),
            # Django formats protected objects as HTML links. This endpoint
            # returns JSON and the client renders these labels as text, so
            # strip the markup and decode entities before sending them.
            'protected': [unescape(strip_tags(str(item))) for item in protected]
        })

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == 'user':
            existing_profile_users = CreatorProfile.objects.values_list('user_id', flat=True)
            obj_id = request.resolver_match.kwargs.get('object_id')
            if obj_id:
                current_user_id = CreatorProfile.objects.filter(pk=obj_id).values_list('user_id', flat=True).first()
                kwargs['queryset'] = User.objects.filter(
                    models.Q(role=User.Role.CREATOR) &
                    (models.Q(id=current_user_id) | ~models.Q(id__in=existing_profile_users))
                )
            else:
                kwargs['queryset'] = User.objects.filter(
                    role=User.Role.CREATOR
                ).exclude(id__in=existing_profile_users)
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

    def creator_info(self, obj):
        name = obj.user.get_full_name() or obj.user.username
        role = obj.user.get_role_display()
        return format_html(
            '<div style="line-height:1.2"><strong>{}</strong><br><small style="color:#64748b; font-weight:700">{}</small></div>',
            name, role
        )
    creator_info.short_description = 'Creator'

    def rating_pill(self, obj):
        color = "#f59e0b" if obj.rating >= 4.0 else "#64748b"
        return format_html(
            '<span style="background:{}; color:white; padding:2px 8px; border-radius:12px; font-weight:bold; font-size:10px">★ {}</span>',
            color, obj.rating
        )
    rating_pill.short_description = 'Rating'

    @admin.display(description='Current profile image')
    def profile_image_preview(self, obj):
        if not obj or not obj.profile_image:
            return format_html('<span class="profile-image-empty">No profile image uploaded yet.</span>')
        return format_html(
            '<img class="profile-image-preview" src="{}" alt="Current profile image">',
            obj.profile_image.url,
        )

    fieldsets = (
        ('Link to Existing User (Optional)', {
            'fields': ('user',),
            'description': 'Choose an account to link, or leave this blank to create an account from the details below.',
            'classes': ('creator-section', 'creator-account-section'),
        }),
        ('Creator Details', {
            'fields': ('first_name', 'last_name', 'email'),
            'description': 'Update the linked account details, or enter these details when creating a new account.',
            'classes': ('creator-section', 'creator-details-section'),
        }),
        ('Profile', {
            'fields': ('profile_image_preview', 'profile_image', 'bio', 'is_featured'),
            'classes': ('creator-section', 'creator-profile-section'),
        }),
        ('Professional Details', {
            'fields': ('city', 'skill_category', 'is_verified', 'rating', 'hourly_rate'),
            'classes': ('creator-section', 'creator-professional-section'),
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse', 'creator-section')
        }),
    )


@admin.register(Testimonial)
class TestimonialAdmin(admin.ModelAdmin):
    list_display = ('client_name', 'rating_display', 'service_type', 'is_approved', 'is_featured', 'created_at', 'approval_actions')
    list_filter = ('is_approved', 'is_featured', 'rating', 'created_at')
    search_fields = ('client_name', 'client_location', 'testimonial_text', 'service_type')
    readonly_fields = ('created_at', 'updated_at', 'star_display')
    list_editable = ('is_approved', 'is_featured')
    actions = ['approve_testimonials', 'feature_testimonials', 'remove_featured']

    fieldsets = (
        ('Client Information', {
            'fields': ('client_name', 'client_location', 'client_photo')
        }),
        ('Testimonial', {
            'fields': ('testimonial_text', 'rating', 'star_display', 'service_type', 'creator')
        }),
        ('Moderation', {
            'fields': ('is_approved', 'is_featured', 'display_order')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

    def rating_display(self, obj):
        color = '#f59e0b' if obj.rating >= 4 else '#6b7280'
        return format_html(
            '<span style="color: {}; font-size: 16px; font-weight: bold;">{}</span>',
            color,
            obj.star_display
        )
    rating_display.short_description = 'Rating'

    def approval_actions(self, obj):
        if not obj.is_approved:
            from django.utils.safestring import mark_safe
            return mark_safe(
                '<a class="button" style="background-color: #10b981; color: white; padding: 4px 10px; border-radius: 4px; text-decoration: none;" href="#" onclick="return confirm(\'Approve this testimonial?\');">Approve</a>'
            )
        from django.utils.safestring import mark_safe
        return mark_safe('<span style="color: #10b981;">✓ Approved</span>')
    approval_actions.short_description = 'Actions'

    @admin.action(description='Approve selected testimonials')
    def approve_testimonials(self, request, queryset):
        count = queryset.update(is_approved=True)
        self.message_user(request, f'{count} testimonial(s) approved.')

    @admin.action(description='Feature on homepage')
    def feature_testimonials(self, request, queryset):
        count = queryset.update(is_featured=True, is_approved=True)
        self.message_user(request, f'{count} testimonial(s) featured on homepage.')

    @admin.action(description='Remove from featured')
    def remove_featured(self, request, queryset):
        count = queryset.update(is_featured=False)
        self.message_user(request, f'{count} testimonial(s) removed from featured.')


@admin.register(ClientRecommendation)
class ClientRecommendationAdmin(admin.ModelAdmin):
    list_display = ('client_name', 'creator_name', 'rating_display', 'comment_preview', 'created_at')
    list_filter = ('rating', 'created_at')
    list_editable = ()
    search_fields = ('client__first_name', 'client__last_name', 'creator__user__first_name', 'creator__user__last_name', 'comment')
    readonly_fields = ('created_at', 'updated_at')
    raw_id_fields = ('creator', 'client')

    fieldsets = (
        ('Recommendation', {
            'fields': ('creator', 'client', 'rating', 'comment'),
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',),
        }),
    )

    def client_name(self, obj):
        return obj.client.get_full_name() or obj.client.username
    client_name.short_description = 'Client'

    def creator_name(self, obj):
        return obj.creator.user.get_full_name() or obj.creator.user.username
    creator_name.short_description = 'Creator'

    def rating_display(self, obj):
        color = '#f59e0b' if obj.rating >= 4 else '#6b7280'
        stars = '★' * obj.rating + '☆' * (5 - obj.rating)
        return format_html(
            '<span style="color: {}; font-weight: bold;">{}</span>',
            color, stars
        )
    rating_display.short_description = 'Rating'

    def comment_preview(self, obj):
        if obj.comment:
            return obj.comment[:60] + '...' if len(obj.comment) > 60 else obj.comment
        return '-'
    comment_preview.short_description = 'Comment'

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        obj.creator.recalculate_rating()
        obj.creator.save(update_fields=['rating', 'review_count'])

    def delete_model(self, request, obj):
        creator = obj.creator
        super().delete_model(request, obj)
        creator.recalculate_rating()
        creator.save(update_fields=['rating', 'review_count'])


@admin.register(AgencyImage)
class AgencyImageAdmin(admin.ModelAdmin):
    form = AgencyImageAdminForm
    list_display = ("agency", "caption", "created_at")
    search_fields = ("agency__name", "caption")
    raw_id_fields = ("agency",)
    readonly_fields = ("created_at",)


@admin.register(SavedCreator)
class SavedCreatorAdmin(admin.ModelAdmin):
    list_display = ("client", "creator", "saved_at")
    search_fields = ("client__username", "client__email", "creator__user__username", "creator__user__email")
    raw_id_fields = ("client", "creator")
    readonly_fields = ("saved_at",)


@admin.register(ProfileView)
class ProfileViewAdmin(admin.ModelAdmin):
    list_display = ("creator", "viewer", "ip_address", "viewed_at")
    list_filter = ("viewed_at",)
    search_fields = ("creator__user__username", "viewer__username", "ip_address")
    raw_id_fields = ("creator", "viewer")
    readonly_fields = ("viewed_at",)


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ("appointment", "rating", "created_at")
    list_filter = ("rating", "created_at")
    search_fields = ("appointment__client__username", "comment")
    raw_id_fields = ("appointment",)
    readonly_fields = ("created_at",)


@admin.register(Sponsorship)
class SponsorshipAdmin(admin.ModelAdmin):
    list_display = ("creator", "tier", "amount", "status", "start_date", "end_date", "created_at")
    list_filter = ("tier", "status", "start_date", "end_date")
    search_fields = (
        "creator__user__username",
        "creator__user__email",
        "transaction_code",
        "phone_number",
        "merchant_request_id",
        "checkout_request_id",
    )
    raw_id_fields = ("creator",)
    readonly_fields = ("created_at", "updated_at")


@admin.register(SkillCategory)
class SkillCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug")
    search_fields = ("name", "description")
    prepopulated_fields = {"slug": ("name",)}
