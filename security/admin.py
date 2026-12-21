from django.contrib import admin
from django.core.cache import cache
from django.urls import reverse
from django.utils.html import format_html
from django.utils.safestring import mark_safe

from profiles.models import CreatorProfile
from security.models import AuditLog, BlockedIP, ContentHash, SpamReport, UserReport


@admin.register(UserReport)
class UserReportAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'reported_user_link',
        'reporter_link',
        'category',
        'complaint_preview',
        'evidence_status',
        'status_badge',
        'created_at',
        'updated_at',
        'view_report_link',
    )
    list_display_links = ('id', 'reported_user_link', 'complaint_preview')
    list_filter = ('status', 'category', 'created_at', 'updated_at', 'reported_user__role')
    search_fields = (
        'reporter__username',
        'reporter__email',
        'reporter__first_name',
        'reporter__last_name',
        'reported_user__username',
        'reported_user__email',
        'reported_user__first_name',
        'reported_user__last_name',
        'description',
        'admin_notes',
    )
    readonly_fields = (
        'report_overview',
        'reporter_card',
        'reported_user_card',
        'category_badge',
        'complaint_detail',
        'evidence_link',
        'created_at',
        'updated_at',
    )
    date_hierarchy = 'created_at'
    actions = ['mark_investigating', 'mark_resolved', 'mark_dismissed']
    list_per_page = 50

    fieldsets = (
        ('Report Summary', {
            'fields': ('report_overview',),
            'classes': ('userreport-summary-section',),
        }),
        ('People Involved', {
            'fields': ('reported_user_card', 'reporter_card'),
            'classes': ('userreport-people-section',),
        }),
        ('Complaint & Evidence', {
            'fields': ('category_badge', 'complaint_detail', 'evidence_link'),
            'classes': ('userreport-complaint-section',),
        }),
        ('Admin Review', {
            'fields': ('status', 'admin_notes'),
            'description': 'Update the report status and record internal notes for the moderation trail.',
            'classes': ('userreport-review-section',),
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',),
        }),
    )

    class Media:
        css = {
            'all': ('admin/css/custom_admin_fixes.css', 'admin/css/userreport_changeform.css')
        }

    def changelist_view(self, request, extra_context=None):
        extra_context = extra_context or {}
        extra_context['title'] = 'Violation Reports'
        return super().changelist_view(request, extra_context=extra_context)

    def change_view(self, request, object_id, form_url='', extra_context=None):
        extra_context = extra_context or {}
        extra_context['title'] = 'Violation Report'
        return super().change_view(request, object_id, form_url, extra_context=extra_context)

    @admin.display(description='Report at a glance')
    def report_overview(self, obj):
        return format_html(
            '<div class="userreport-hero">'
            '<div><span class="userreport-kicker">Report #{}</span>'
            '<h3>{}</h3>'
            '<p>Submitted {} · Last updated {}</p></div>'
            '<div class="userreport-hero-status">{}</div>'
            '</div>',
            obj.pk,
            obj.get_category_display(),
            obj.created_at.strftime('%d %b %Y, %I:%M %p'),
            obj.updated_at.strftime('%d %b %Y, %I:%M %p'),
            self.status_badge(obj),
        )

    @admin.display(description='Reporter')
    def reporter_card(self, obj):
        user_url = reverse('admin:users_user_change', args=[obj.reporter_id])
        name = obj.reporter.get_full_name() or obj.reporter.username
        return format_html(
            '<div class="userreport-person-card">'
            '<div class="userreport-avatar">{}</div>'
            '<div class="userreport-person-main">'
            '<span class="userreport-label">Reporter</span>'
            '<strong>{}</strong>'
            '<span>{}</span>'
            '<span>{}</span>'
            '</div>'
            '<a class="userreport-secondary-link" href="{}">Open user</a>'
            '</div>',
            name[:1].upper(),
            name,
            obj.reporter.get_role_display(),
            obj.reporter.email or obj.reporter.username,
            user_url,
        )

    @admin.display(description='Reported creator')
    def reported_user_card(self, obj):
        user_url = reverse('admin:users_user_change', args=[obj.reported_user_id])
        name = obj.reported_user.get_full_name() or obj.reported_user.username
        profile_link = ''
        try:
            profile_url = reverse('admin:profiles_creatorprofile_change', args=[obj.reported_user.creator_profile.pk])
            profile_link = format_html('<a class="userreport-primary-link" href="{}">Open creator profile</a>', profile_url)
        except CreatorProfile.DoesNotExist:
            profile_link = format_html('<span class="userreport-muted">No creator profile found</span>')

        return format_html(
            '<div class="userreport-person-card userreport-person-card--reported">'
            '<div class="userreport-avatar userreport-avatar--reported">{}</div>'
            '<div class="userreport-person-main">'
            '<span class="userreport-label">Reported account</span>'
            '<strong>{}</strong>'
            '<span>{}</span>'
            '<span>{}</span>'
            '</div>'
            '<div class="userreport-link-stack">{}<a class="userreport-secondary-link" href="{}">Open user</a></div>'
            '</div>',
            name[:1].upper(),
            name,
            obj.reported_user.get_role_display(),
            obj.reported_user.email or obj.reported_user.username,
            profile_link,
            user_url,
        )

    @admin.display(description='Category')
    def category_badge(self, obj):
        return format_html(
            '<span class="userreport-category">{}</span>',
            obj.get_category_display(),
        )

    @admin.display(description='Complaint')
    def complaint_detail(self, obj):
        return format_html(
            '<div class="userreport-complaint">{}</div>',
            obj.description,
        )

    @admin.display(description='Reported creator', ordering='reported_user__first_name')
    def reported_user_link(self, obj):
        name = obj.reported_user.get_full_name() or obj.reported_user.username
        return format_html(
            '<span style="font-weight:700;color:#0A66C2;">{}</span><br><small style="color:#64748b;">{}</small>',
            name,
            obj.reported_user.get_role_display(),
        )

    @admin.display(description='Reporter', ordering='reporter__first_name')
    def reporter_link(self, obj):
        url = reverse('admin:users_user_change', args=[obj.reporter_id])
        name = obj.reporter.get_full_name() or obj.reporter.username
        return format_html(
            '<a href="{}" style="font-weight:700;color:#334155;">{}</a><br><small style="color:#64748b;">{}</small>',
            url,
            name,
            obj.reporter.email,
        )

    @admin.display(description='Complaint')
    def complaint_preview(self, obj):
        description = obj.description.strip()
        if len(description) > 90:
            description = f'{description[:90]}...'
        return format_html(
            '<span title="{}" style="display:block;max-width:320px;white-space:normal;line-height:1.35;color:#334155;font-weight:600;">{}</span>',
            obj.description,
            description,
        )

    @admin.display(description='Evidence')
    def evidence_status(self, obj):
        if obj.evidence_file:
            return format_html(
                '<a href="{}" target="_blank" style="display:inline-flex;align-items:center;gap:6px;padding:4px 10px;border-radius:999px;background:#eff6ff;color:#1d4ed8;font-size:11px;font-weight:800;text-decoration:none;">View file</a>',
                obj.evidence_file.url,
            )
        return format_html(
            '<span style="display:inline-flex;padding:4px 10px;border-radius:999px;background:#f1f5f9;color:#64748b;font-size:11px;font-weight:800;">None</span>'
        )

    @admin.display(description='Status', ordering='status')
    def status_badge(self, obj):
        styles = {
            UserReport.Status.PENDING: ('#fee2e2', '#991b1b'),
            UserReport.Status.INVESTIGATING: ('#fef3c7', '#92400e'),
            UserReport.Status.RESOLVED: ('#dcfce7', '#166534'),
            UserReport.Status.DISMISSED: ('#f1f5f9', '#475569'),
        }
        background, color = styles.get(obj.status, ('#f1f5f9', '#475569'))
        return format_html(
            '<span style="display:inline-flex;align-items:center;padding:3px 10px;border-radius:999px;background:{};color:{};font-size:11px;font-weight:800;">{}</span>',
            background,
            color,
            obj.get_status_display(),
        )

    @admin.display(description='Evidence')
    def evidence_link(self, obj):
        if obj.evidence_file:
            return format_html(
                '<div class="userreport-evidence userreport-evidence--present">'
                '<span>Evidence uploaded</span>'
                '<a href="{}" target="_blank">Open evidence file</a>'
                '</div>',
                obj.evidence_file.url,
            )
        return format_html(
            '<div class="userreport-evidence"><span>No evidence uploaded</span></div>'
        )

    @admin.display(description='Details')
    def view_report_link(self, obj):
        url = reverse('admin:security_userreport_change', args=[obj.pk])
        return format_html(
            '<a href="{}" style="display:inline-flex;align-items:center;justify-content:center;padding:7px 12px;border-radius:10px;background:#0f172a;color:#ffffff;font-size:11px;font-weight:800;text-decoration:none;white-space:nowrap;">View Details</a>',
            url,
        )

    @admin.action(description='Mark selected reports as under investigation')
    def mark_investigating(self, request, queryset):
        updated = queryset.update(status=UserReport.Status.INVESTIGATING)
        self.message_user(request, f'{updated} violation report(s) marked as under investigation.')

    @admin.action(description='Mark selected reports as resolved')
    def mark_resolved(self, request, queryset):
        updated = queryset.update(status=UserReport.Status.RESOLVED)
        self.message_user(request, f'{updated} violation report(s) marked as resolved.')

    @admin.action(description='Dismiss selected reports')
    def mark_dismissed(self, request, queryset):
        updated = queryset.update(status=UserReport.Status.DISMISSED)
        self.message_user(request, f'{updated} violation report(s) dismissed.')


@admin.register(BlockedIP)
class BlockedIPAdmin(admin.ModelAdmin):
    list_display = ('ip_address', 'reason', 'is_active', 'is_currently_blocked', 'blocked_at', 'blocked_until', 'blocked_by')
    list_filter = ('is_active', 'blocked_at','blocked_until')
    search_fields = ('ip_address', 'reason')
    readonly_fields = ('blocked_at', 'is_currently_blocked')
    list_editable = ('is_active',)
    date_hierarchy = 'blocked_at'
    
    fieldsets = (
        ('IP Information', {
            'fields': ('ip_address', 'reason')
        }),
        ('Block Settings', {
            'fields': ('is_active', 'blocked_until', 'blocked_by')
        }),
        ('Timestamps', {
            'fields': ('blocked_at', 'is_currently_blocked'),
            'classes': ('collapse',)
        }),
    )

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        cache.delete(f"ip_blocked_{obj.ip_address}")

    def delete_model(self, request, obj):
        ip_address = obj.ip_address
        super().delete_model(request, obj)
        cache.delete(f"ip_blocked_{ip_address}")

    def delete_queryset(self, request, queryset):
        ip_addresses = list(queryset.values_list("ip_address", flat=True))
        super().delete_queryset(request, queryset)
        for ip_address in ip_addresses:
            cache.delete(f"ip_blocked_{ip_address}")
    
    def is_currently_blocked(self, obj):
        if obj.is_currently_blocked:
            return mark_safe('<span style="color: #dc2626; font-weight: bold;">✓ Active</span>')
        return mark_safe('<span style="color: #6b7280;">✗ Inactive</span>')
    is_currently_blocked.short_description = 'Currently Blocked'


@admin.register(SpamReport)
class SpamReportAdmin(admin.ModelAdmin):
    list_display = ('id', 'reporter', 'content_type_display', 'status', 'created_at', 'reviewed_by', 'action_buttons')
    list_filter = ('status', 'created_at', 'reviewed_at')
    search_fields = ('reporter__username', 'reporter__email', 'reason')
    readonly_fields = ('reporter', 'content_type', 'object_id', 'created_at', 'reviewed_at')
    list_editable = ('status',)
    date_hierarchy = 'created_at'
    actions = ['mark_as_confirmed', 'mark_as_rejected']
    
    fieldsets = (
        ('Report Details', {
            'fields': ('reporter', 'content_type', 'object_id', 'content_object_link')
        }),
        ('Reason', {
            'fields': ('reason',)
        }),
        ('Review', {
            'fields': ('status', 'reviewed_by', 'reviewed_at')
        }),
        ('Timestamps', {
            'fields': ('created_at',),
            'classes': ('collapse',)
        }),
    )
    
    def content_type_display(self, obj):
        return f"{obj.content_type.model.title()}"
    content_type_display.short_description = 'Content Type'
    
    def content_object_link(self, obj):
        if obj.content_object:
            return format_html(
                '<a href="{}" target="_blank">View Reported Content</a>',
                f'/admin/{obj.content_type.app_label}/{obj.content_type.model}/{obj.object_id}/change/'
            )
        return 'Content deleted'
    content_object_link.short_description = 'Reported Content'
    
    def action_buttons(self, obj):
        if obj.status == 'PENDING':
            confirm_url = f'/admin/security/spamreport/{obj.pk}/change/'
            return format_html(
                '<a class="button" style="background-color: #10b981; color: white; padding: 4px 10px; border-radius: 4px; text-decoration: none; margin-right: 5px;" href="{}">Review</a>',
                confirm_url
            )
        return '-'
    action_buttons.short_description = 'Actions'
    
    @admin.action(description='Mark as Confirmed Spam')
    def mark_as_confirmed(self, request, queryset):
        from django.utils import timezone
        count = queryset.update(
            status='CONFIRMED',
            reviewed_by=request.user,
            reviewed_at=timezone.now()
        )
        self.message_user(request, f'{count} report(s) marked as confirmed spam.')
    
    @admin.action(description='Mark as Not Spam')
    def mark_as_rejected(self, request, queryset):
        from django.utils import timezone
        count = queryset.update(
            status='REJECTED',
            reviewed_by=request.user,
            reviewed_at=timezone.now()
        )
        self.message_user(request, f'{count} report(s) marked as not spam.')


@admin.register(ContentHash)
class ContentHashAdmin(admin.ModelAdmin):
    list_display = ('content_hash_display', 'user', 'created_at', 'age_hours')
    list_filter = ('created_at',)
    search_fields = ('content_hash', 'user__username')
    readonly_fields = ('content_hash', 'user', 'created_at', 'age_hours')
    date_hierarchy = 'created_at'
    
    def has_add_permission(self, request):
        return False
    
    def content_hash_display(self, obj):
        return f"{obj.content_hash[:16]}..."
    content_hash_display.short_description = 'Hash'
    
    def age_hours(self, obj):
        from django.utils import timezone
        age = timezone.now() - obj.created_at
        hours = int(age.total_seconds() / 3600)
        color = '#dc2626' if hours > 24 else '#10b981'
        return format_html(
            '<span style="color: {};">{} hours</span>',
            color,
            hours
        )
    age_hours.short_description = 'Age'


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ('action', 'user', 'resource_type', 'resource_id', 'ip_address', 'timestamp')
    list_filter = ('action', 'resource_type', 'timestamp')
    search_fields = ('user__username', 'ip_address', 'details')
    readonly_fields = ('timestamp',)
