import json

from django.contrib import admin
from django.core.exceptions import PermissionDenied
from django.http import JsonResponse
from django.template.defaultfilters import unordered_list
from django.urls import path, reverse
from django.utils.html import format_html
from django.utils.safestring import mark_safe

from community.models import Answer, Notification, Question, SavedQuestion


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    """
    Admin for Questions in the Q&A system with enhanced moderation tools.
    """
    list_display = ('short_title', 'author', 'skill_category', 'vote_count', 'answer_count', 'has_image', 'created_at', 'delete_action')
    list_filter = ('skill_category', 'created_at', 'author__role', 'author__is_staff')
    search_fields = ('title', 'content', 'author__username', 'author__email', 'author__first_name', 'author__last_name')
    readonly_fields = ('created_at', 'updated_at', 'vote_count', 'view_count', 'comment_count', 'image_preview')
    date_hierarchy = 'created_at'
    actions = ['delete_selected_posts']
    list_per_page = 50

    class Media:
        css = {
            'all': ('admin/css/custom_admin_fixes.css',)
        }
        js = ('admin/js/custom_delete_confirm.js',)

    fieldsets = (
        ('Post Content', {
            'fields': ('title', 'content', 'image', 'image_preview')
        }),
        ('Author & Category', {
            'fields': ('author', 'skill_category')
        }),
        ('Engagement Metrics', {
            'fields': ('vote_count', 'view_count', 'comment_count'),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

    def short_title(self, obj):
        """Truncated title for list view."""
        title = obj.title
        if len(title) > 50:
            title = title[:50] + '…'
        return title
    short_title.short_description = 'Title'
    short_title.admin_order_field = 'title'

    def content_preview(self, obj):
        """Show first 100 characters of content for quick moderation review."""
        if obj.content:
            preview = obj.content[:100] + '...' if len(obj.content) > 100 else obj.content
            return format_html('<span style="color: #374151;">{}</span>', preview)
        return '-'
    content_preview.short_description = 'Content Preview'

    def answer_count(self, obj):
        """Count of answers to this question."""
        count = obj.answers.count()
        return format_html('<span style="font-weight: bold;">{}</span>', count)
    answer_count.short_description = 'Answers'

    def vote_count(self, obj):
        """Display vote count with visual indicator."""
        count = obj.votes.count()
        color = '#10b981' if count > 10 else '#6b7280' if count > 0 else '#9ca3af'
        return format_html('<span style="color: {}; font-weight: bold;">{}</span>', color, count)
    vote_count.short_description = 'Votes'

    def view_count(self, obj):
        """Display view count."""
        return obj.views
    view_count.short_description = 'Views'

    def comment_count(self, obj):
        """Display comment/answer count."""
        return obj.answers.count()
    comment_count.short_description = 'Comments'

    def has_image(self, obj):
        """Visual indicator if post has an attached image."""
        if obj.image:
            return mark_safe('<span style="color: #10b981; font-size: 18px;">✓</span>')
        return mark_safe('<span style="color: #d1d5db; font-size: 18px;">-</span>')
    has_image.short_description = 'Image'

    def image_preview(self, obj):
        """Show image preview in detail view."""
        if obj.image:
            return format_html(
                '<img src="{}" style="max-width: 400px; max-height: 300px; border: 1px solid #e5e7eb; border-radius: 8px;" onerror="this.src=\'https://placehold.co/400x300?text=Image+Not+Found\'"/>',
                obj.image.url
            )
        return 'No image attached'
    image_preview.short_description = 'Image Preview'

    def delete_action(self, obj):
        """Red delete button for quick moderation."""
        url = reverse('admin:community_question_delete', args=[obj.pk])
        return format_html(
            '<a class="button question-delete-link" style="background-color: #dc2626; color: white; padding: 6px 12px; border-radius: 6px; text-decoration: none; font-weight: 600; font-size: 12px; cursor: pointer;" href="{}" aria-label="Delete question">Delete</a>',
            url
        )
    delete_action.short_description = 'Actions'

    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path('confirm-delete-ajax/', self.admin_site.admin_view(self.confirm_delete_ajax), name='community_question_confirm_delete_ajax'),
        ]
        return custom_urls + urls

    def confirm_delete_ajax(self, request):
        if not self.has_delete_permission(request):
            raise PermissionDenied

        ids = request.POST.getlist('ids[]') or request.POST.getlist('ids')
        if not ids and request.body:
            try:
                data = json.loads(request.body)
                ids = data.get('ids', [])
            except json.JSONDecodeError:
                pass

        if not ids:
            return JsonResponse({'error': 'No questions selected'}, status=400)

        queryset = self.get_queryset(request).filter(pk__in=ids)
        (
            deletable_objects,
            model_count,
            perms_needed,
            protected,
        ) = self.get_deleted_objects(queryset, request)

        html_list = f"<ul>{unordered_list(deletable_objects)}</ul>" if deletable_objects else ""
        formatted_model_count = [
            {'name': str(model_meta), 'count': count}
            for model_meta, count in model_count.items()
        ]

        return JsonResponse({
            'html': html_list,
            'count': queryset.count(),
            'model_count': formatted_model_count,
            'perms_needed': list(perms_needed),
            'protected': list(protected),
        })

    @admin.action(description='Delete selected posts')
    def delete_selected_posts(self, request, queryset):
        """Bulk delete action for moderating multiple posts at once."""
        from django.contrib.admin.actions import delete_selected
        return delete_selected(self, request, queryset)


@admin.register(Answer)
class AnswerAdmin(admin.ModelAdmin):
    """
    Admin for Answers - user responses to questions.
    """
    list_display = ('get_question_title', 'author', 'is_accepted', 'created_at')
    list_filter = ('is_accepted', 'author__role', 'created_at')
    search_fields = ('content', 'question__title', 'author__first_name')
    readonly_fields = ('created_at', 'updated_at')
    list_editable = ('is_accepted',)

    def get_question_title(self, obj):
        return obj.question.title[:50] + '...' if len(obj.question.title) > 50 else obj.question.title
    get_question_title.short_description = 'Question'


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("recipient", "title", "is_read", "created_at")
    list_filter = ("is_read", "created_at")
    search_fields = ("recipient__username", "recipient__email", "title", "message")
    raw_id_fields = ("recipient",)
    readonly_fields = ("created_at",)


@admin.register(SavedQuestion)
class SavedQuestionAdmin(admin.ModelAdmin):
    list_display = ("user", "question", "saved_at")
    search_fields = ("user__username", "user__email", "question__title")
    raw_id_fields = ("user", "question")
    readonly_fields = ("saved_at",)
