from django.contrib import admin

from .models import (
    Appointment,
    AvailabilityOverride,
    AvailabilityRule,
    AvailabilitySlot,
    BookingEventType,
    BookingHold,
)


class AvailabilityRuleInline(admin.TabularInline):
    model = AvailabilityRule
    extra = 1


class AvailabilityOverrideInline(admin.TabularInline):
    model = AvailabilityOverride
    extra = 1


@admin.register(BookingEventType)
class BookingEventTypeAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "creator",
        "duration_minutes",
        "minimum_notice_minutes",
        "booking_window_days",
        "is_active",
    )
    list_filter = ("is_active", "location_type", "duration_minutes")
    search_fields = ("name", "creator__user__username", "creator__user__email")
    inlines = [AvailabilityRuleInline, AvailabilityOverrideInline]


@admin.register(BookingHold)
class BookingHoldAdmin(admin.ModelAdmin):
    list_display = ("event_type", "client", "start_at", "status", "expires_at")
    list_filter = ("status",)
    search_fields = ("event_type__name", "client__username", "client__email", "token")


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ('id', 'client', 'creator', 'date', 'time', 'status')
    list_filter = ('status', 'date')
    search_fields = ('client__username', 'creator__user__username')


@admin.register(AvailabilitySlot)
class AvailabilitySlotAdmin(admin.ModelAdmin):
    list_display = ("creator", "date", "start_time", "end_time", "is_booked", "created_at")
    list_filter = ("is_booked", "date")
    search_fields = ("creator__user__username", "creator__user__email")
    raw_id_fields = ("creator",)
    readonly_fields = ("created_at",)


@admin.register(AvailabilityRule)
class AvailabilityRuleAdmin(admin.ModelAdmin):
    list_display = ("event_type", "weekday", "start_time", "end_time", "is_active")
    list_filter = ("weekday", "is_active")
    raw_id_fields = ("event_type",)


@admin.register(AvailabilityOverride)
class AvailabilityOverrideAdmin(admin.ModelAdmin):
    list_display = ("event_type", "date", "is_available", "start_time", "end_time")
    list_filter = ("is_available", "date")
    search_fields = ("event_type__name", "note")
    raw_id_fields = ("event_type",)
