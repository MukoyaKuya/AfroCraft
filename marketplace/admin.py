from django.contrib import admin
from django.urls import reverse
from django.utils.html import format_html

from marketplace.models import DocumentTemplate, TemplatePurchase


@admin.register(DocumentTemplate)
class DocumentTemplateAdmin(admin.ModelAdmin):
    list_display = ('title', 'author_name', 'category', 'price_display', 'sales_count', 'is_approved', 'created_at', 'approval_action')
    list_filter = ('is_approved', 'category', 'created_at')
    search_fields = ('title', 'description', 'author__user__first_name', 'author__user__last_name')
    readonly_fields = ('sales_count', 'created_at', 'updated_at')
    list_editable = ('is_approved',)
    actions = ['approve_templates', 'reject_templates']

    def author_name(self, obj):
        return obj.author.user.get_full_name()
    author_name.short_description = 'Author'

    def price_display(self, obj):
        if obj.price == 0:
            return format_html(
                '<span style="color:#10b981;font-weight:bold">{}</span>',
                'FREE',
            )
        return f'KES {obj.price:,.0f}'
    price_display.short_description = 'Price'

    def approval_action(self, obj):
        if not obj.is_approved:
            url = reverse('admin:marketplace_documenttemplate_change', args=[obj.pk])
            return format_html(
                '<a class="button" style="background:#10b981;color:white;padding:4px 10px;border-radius:4px;text-decoration:none;" href="{}">Review</a>',
                url
            )
        return format_html('<span style="color:#10b981">{}</span>', '✓ Live')
    approval_action.short_description = 'Action'

    @admin.action(description='Approve selected templates')
    def approve_templates(self, request, queryset):
        count = queryset.update(is_approved=True)
        self.message_user(request, f'{count} template(s) approved and now live in marketplace.')

    @admin.action(description='Reject / unpublish selected templates')
    def reject_templates(self, request, queryset):
        count = queryset.update(is_approved=False)
        self.message_user(request, f'{count} template(s) unpublished.')


@admin.register(TemplatePurchase)
class TemplatePurchaseAdmin(admin.ModelAdmin):
    list_display = ('buyer', 'template_title', 'amount_paid', 'status', 'mpesa_reference', 'created_at')
    list_filter = ('status', 'created_at')
    search_fields = ('buyer__first_name', 'buyer__last_name', 'template__title', 'mpesa_reference', 'checkout_request_id')
    readonly_fields = ('buyer', 'template', 'amount_paid', 'status', 'mpesa_reference', 'checkout_request_id', 'created_at')

    def template_title(self, obj):
        return obj.template.title
    template_title.short_description = 'Template'

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
