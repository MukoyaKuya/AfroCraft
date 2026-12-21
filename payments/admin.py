from django.contrib import admin

from payments.models import Payment, Payout, Wallet, WalletTransaction


class WalletTransactionInline(admin.TabularInline):
    model = WalletTransaction
    extra = 0
    readonly_fields = ('created_at',)
    can_delete = False


@admin.register(Wallet)
class WalletAdmin(admin.ModelAdmin):
    list_display = ('user', 'balance', 'currency', 'updated_at')
    search_fields = ('user__email', 'user__first_name')
    readonly_fields = ('balance',)
    inlines = [WalletTransactionInline]


@admin.register(WalletTransaction)
class WalletTransactionAdmin(admin.ModelAdmin):
    list_display = ('wallet', 'amount', 'transaction_type', 'reference', 'created_at')
    list_filter = ('transaction_type', 'created_at')
    search_fields = ('wallet__user__email', 'reference')
    readonly_fields = ('created_at', 'amount', 'wallet', 'transaction_type', 'reference')

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ('id', 'appointment', 'amount', 'status', 'transaction_code', 'created_at')
    list_filter = ('status', 'created_at')
    search_fields = ('appointment__client__username', 'transaction_code')


@admin.register(Payout)
class PayoutAdmin(admin.ModelAdmin):
    list_display = ("id", "creator", "amount", "status", "transaction_reference", "created_at", "processed_at")
    list_filter = ("status", "created_at", "processed_at")
    search_fields = ("creator__user__username", "creator__user__email", "transaction_reference", "mpesa_number")
    raw_id_fields = ("creator",)
    readonly_fields = ("created_at",)
