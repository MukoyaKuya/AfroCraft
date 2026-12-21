from django.contrib import admin

from jobs.models import (
    ExternalJob,
    JobApplication,
    JobMilestone,
    JobProposal,
    JobRejection,
    JobReview,
    Job,
    PlatformJob,
)


@admin.register(Job)
class JobAdmin(admin.ModelAdmin):
    list_display = ('title', 'client', 'job_type', 'skill_category', 'county', 'status', 'budget_display', 'proposal_count', 'created_at')
    list_filter = ('status', 'job_type', 'skill_category', 'county', 'urgency', 'created_at')
    search_fields = ('title', 'description', 'client__first_name', 'client__last_name', 'client__email')
    readonly_fields = ('created_at', 'updated_at', 'proposal_count')
    list_editable = ('status',)

    fieldsets = (
        ('Job Details', {
            'fields': ('client', 'title', 'description', 'job_type', 'skill_category', 'county')
        }),
        ('Budget', {
            'fields': ('budget_type', 'budget_min', 'budget_max')
        }),
        ('Timeline', {
            'fields': ('deadline', 'urgency')
        }),
        ('Status', {
            'fields': ('status', 'assigned_to')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

    def proposal_count(self, obj):
        return obj.proposals.count()
    proposal_count.short_description = 'Proposals'


@admin.register(JobProposal)
class JobProposalAdmin(admin.ModelAdmin):
    list_display = ('job', 'professional', 'proposed_rate', 'rate_type', 'status', 'created_at')
    list_filter = ('status', 'rate_type', 'created_at', 'professional__role')
    search_fields = ('job__title', 'professional__first_name', 'professional__last_name', 'cover_letter')
    readonly_fields = ('created_at', 'updated_at')
    list_editable = ('status',)

    fieldsets = (
        ('Job & Professional', {
            'fields': ('job', 'professional')
        }),
        ('Proposal Details', {
            'fields': ('cover_letter', 'proposed_rate', 'rate_type', 'estimated_duration')
        }),
        ('Status', {
            'fields': ('status', 'client_notes')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )


@admin.register(JobReview)
class JobReviewAdmin(admin.ModelAdmin):
    list_display = ('job', 'rating', 'comment_preview', 'created_at')
    list_filter = ('rating', 'created_at')
    search_fields = ('job__title', 'comment')
    readonly_fields = ('created_at',)

    def comment_preview(self, obj):
        if obj.comment:
            return obj.comment[:50] + '...' if len(obj.comment) > 50 else obj.comment
        return '-'
    comment_preview.short_description = 'Comment'


@admin.register(ExternalJob)
class ExternalJobAdmin(admin.ModelAdmin):
    list_display = ('title', 'company', 'source', 'posted_at', 'deadline', 'created_at')
    list_filter = ('source', 'posted_at', 'deadline', 'created_at')
    search_fields = ('title', 'company', 'location', 'url')
    readonly_fields = ('created_at',)
    ordering = ('-posted_at',)

    fieldsets = (
        ('Job Details', {
            'fields': ('title', 'company', 'location', 'url', 'source')
        }),
        ('Dates', {
            'fields': ('posted_at', 'deadline', 'created_at')
        }),
    )


@admin.register(PlatformJob)
class PlatformJobAdmin(admin.ModelAdmin):
    list_display = ('title', 'job_type', 'location', 'is_active', 'deadline', 'created_at')
    list_filter = ('job_type', 'is_active', 'location', 'created_at')
    search_fields = ('title', 'description', 'requirements')
    readonly_fields = ('created_at', 'updated_at')
    list_editable = ('is_active',)

    fieldsets = (
        ('Job Details', {
            'fields': ('title', 'description', 'requirements', 'location', 'job_type')
        }),
        ('Status', {
            'fields': ('is_active', 'deadline')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )


@admin.register(JobApplication)
class JobApplicationAdmin(admin.ModelAdmin):
    list_display = ('first_name', 'last_name', 'email', 'job', 'applied_at')
    list_filter = ('job', 'applied_at')
    search_fields = ('first_name', 'last_name', 'email', 'job__title')
    readonly_fields = ('job', 'first_name', 'last_name', 'email', 'phone', 'cv', 'cover_letter', 'applied_at')

    def has_add_permission(self, request):
        return False


class JobMilestoneInline(admin.TabularInline):
    model = JobMilestone
    extra = 1


@admin.register(JobMilestone)
class JobMilestoneAdmin(admin.ModelAdmin):
    list_display = ('title', 'job', 'amount', 'status', 'due_date')
    list_filter = ('status', 'due_date')
    search_fields = ('title', 'job__title')
    list_editable = ('status',)


@admin.register(JobRejection)
class JobRejectionAdmin(admin.ModelAdmin):
    list_display = ('job', 'professional', 'rejected_at')
    list_filter = ('rejected_at',)
    search_fields = ('job__title', 'professional__username', 'professional__email')
    readonly_fields = ('job', 'professional', 'rejected_at')

    def has_add_permission(self, request):
        return False
