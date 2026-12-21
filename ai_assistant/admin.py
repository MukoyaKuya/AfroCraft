from django.contrib import admin

from ai_assistant.models import AIChatMessage, AIChatSession


class AIChatMessageInline(admin.TabularInline):
    model = AIChatMessage
    extra = 0
    readonly_fields = ('role', 'content', 'created_at')
    can_delete = False


@admin.register(AIChatSession)
class AIChatSessionAdmin(admin.ModelAdmin):
    list_display = ('session_id', 'user', 'suggested_category', 'created_at', 'updated_at')
    list_filter = ('suggested_category', 'created_at')
    search_fields = ('session_id', 'user__username', 'user__email', 'summary')
    readonly_fields = ('session_id', 'created_at', 'updated_at')
    inlines = [AIChatMessageInline]


@admin.register(AIChatMessage)
class AIChatMessageAdmin(admin.ModelAdmin):
    list_display = ("session", "role", "created_at")
    list_filter = ("role", "created_at")
    search_fields = ("session__session_id", "session__user__username", "content")
    raw_id_fields = ("session",)
    readonly_fields = ("created_at",)
