from django.contrib import admin

from workrooms.models import WorkNote, WorkRoom


class WorkNoteInline(admin.TabularInline):
    model = WorkNote
    extra = 0
    readonly_fields = ('author', 'content', 'created_at')
    can_delete = False


@admin.register(WorkRoom)
class WorkRoomAdmin(admin.ModelAdmin):
    list_display = ('title', 'client_name', 'creator_name', 'status', 'note_count', 'created_at', 'updated_at')
    list_filter = ('status', 'created_at')
    search_fields = ('title', 'client__first_name', 'client__last_name', 'creator__first_name', 'creator__last_name')
    readonly_fields = ('created_at', 'updated_at')
    list_editable = ('status',)
    inlines = [WorkNoteInline]

    def client_name(self, obj):
        return obj.client.get_full_name()
    client_name.short_description = 'Client'

    def creator_name(self, obj):
        return obj.creator.get_full_name()
    creator_name.short_description = 'Creator'

    def note_count(self, obj):
        return obj.notes.count()
    note_count.short_description = 'Notes'


@admin.register(WorkNote)
class WorkNoteAdmin(admin.ModelAdmin):
    list_display = ("room", "author", "created_at", "updated_at")
    list_filter = ("created_at", "updated_at")
    search_fields = ("room__title", "author__username", "author__email", "content")
    raw_id_fields = ("room", "author")
    readonly_fields = ("created_at", "updated_at")
