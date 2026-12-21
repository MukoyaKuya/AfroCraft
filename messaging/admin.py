from django.contrib import admin

from messaging.models import Message


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ("sender", "recipient", "is_read", "created_at", "content_preview")
    list_filter = ("is_read", "created_at")
    search_fields = ("sender__username", "sender__email", "recipient__username", "recipient__email", "content")
    raw_id_fields = ("sender", "recipient")
    readonly_fields = ("created_at",)

    def content_preview(self, obj):
        return obj.content[:80] + "..." if len(obj.content) > 80 else obj.content
