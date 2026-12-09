from django.contrib import admin
from django.contrib.auth.models import Group, User

from .models import BusinessProfile, BusinessSubscription, SubscriptionPayment


# These account and role screens can cause accidental access changes. Keep
# them unavailable even when someone enters their Django Admin URLs directly.
for protected_model in (User, Group):
    try:
        admin.site.unregister(protected_model)
    except admin.sites.NotRegistered:
        pass


@admin.register(BusinessProfile)
class BusinessProfileAdmin(admin.ModelAdmin):
    list_display = ("name", "owner", "phone", "currency_code", "updated_at")
    fields = ("name", "owner", "logo", "address", "phone", "currency_code", "receipt_footer")
    readonly_fields = ("owner",)

    def get_queryset(self, request):
        return super().get_queryset(request).filter(owner=request.user)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(BusinessSubscription)
class BusinessSubscriptionAdmin(admin.ModelAdmin):
    list_display = ("business", "trial_started_at", "trial_ends_at", "paid_through", "get_status")
    readonly_fields = ("trial_started_at", "trial_ends_at", "paid_through", "created_at", "updated_at")
    search_fields = ("business__name", "business__owner__email")

    @admin.display(description="État")
    def get_status(self, obj):
        return dict(BusinessSubscription.Status.choices).get(obj.status, obj.status)

    def has_module_permission(self, request):
        return request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(SubscriptionPayment)
class SubscriptionPaymentAdmin(admin.ModelAdmin):
    list_display = ("subscription", "amount", "transaction_reference", "status", "created_at", "confirmed_at", "confirmed_by")
    list_filter = ("status", "created_at")
    search_fields = ("transaction_reference", "subscription__business__name", "subscription__business__owner__email")
    readonly_fields = ("subscription", "amount", "transaction_reference", "created_at", "confirmed_at", "confirmed_by")
    actions = ("confirm_selected_payments",)

    @admin.action(description="Confirmer et activer les paiements sélectionnés")
    def confirm_selected_payments(self, request, queryset):
        count = sum(payment.confirm(request.user) for payment in queryset if payment.status == SubscriptionPayment.Status.PENDING)
        self.message_user(request, f"{count} paiement(s) confirmé(s).")

    def has_module_permission(self, request):
        return request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
