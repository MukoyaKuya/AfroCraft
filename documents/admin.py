from django.contrib import admin

from documents.models import Document, DocumentReviewRequest


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ("title", "user", "category", "is_shared", "is_ai_processed", "upload_date")
    list_filter = ("category", "is_shared", "is_ai_processed", "upload_date")
    search_fields = ("title", "description", "user__username", "user__email")
    raw_id_fields = ("user",)
    readonly_fields = ("upload_date", "ai_summary", "ai_metadata")


@admin.register(DocumentReviewRequest)
class DocumentReviewRequestAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "status", "created_at", "updated_at")
    list_filter = ("status", "created_at", "updated_at")
    search_fields = ("user__username", "user__email", "error_message")
    raw_id_fields = ("user",)
    readonly_fields = ("created_at", "updated_at", "results", "error_message")
