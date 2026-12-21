from django.contrib import admin
from django.utils.html import format_html

from retainers.models import RetainerPlan, RetainerSubscription


class RetainerSubscriptionInline(admin.TabularInline):
    model = RetainerSubscription
    extra = 0
    readonly_fields = ('client', 'status', 'started_at', 'expires_at', 'payment_reference')
    can_delete = False
    show_change_link = True


@admin.register(RetainerPlan)
class RetainerPlanAdmin(admin.ModelAdmin):
    list_display = ('name', 'creator_name', 'monthly_rate', 'included_hours', 'subscription_count', 'is_active')
    list_filter = ('is_active',)
    search_fields = ('name', 'creator__user__first_name', 'creator__user__last_name')
    list_editable = ('is_active',)
    inlines = [RetainerSubscriptionInline]

    def creator_name(self, obj):
        return obj.creator.user.get_full_name()
    creator_name.short_description = 'Creator'

    def subscription_count(self, obj):
        count = obj.subscriptions.filter(status='ACTIVE').count()
        return format_html('<span style="font-weight:bold;color:#0A66C2">{}</span>', count)
    subscription_count.short_description = 'Active Subscribers'


@admin.register(RetainerSubscription)
class RetainerSubscriptionAdmin(admin.ModelAdmin):
    list_display = ('client', 'plan_name', 'creator_name', 'status', 'started_at', 'expires_at', 'payment_reference')
    list_filter = ('status', 'started_at', 'expires_at')
    search_fields = ('client__first_name', 'client__last_name', 'plan__name', 'payment_reference')
    readonly_fields = ('started_at',)
    actions = ['force_expire']

    def plan_name(self, obj):
        return obj.plan.name
    plan_name.short_description = 'Plan'

    def creator_name(self, obj):
        return obj.plan.creator.user.get_full_name()
    creator_name.short_description = 'Creator'

    @admin.action(description='Force-expire selected subscriptions')
    def force_expire(self, request, queryset):
        count = queryset.update(status='EXPIRED')
        self.message_user(request, f'{count} subscription(s) force-expired.')
