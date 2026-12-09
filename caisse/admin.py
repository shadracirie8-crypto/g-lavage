from django.contrib import admin
from core.admin_mixins import BusinessScopedAdminMixin

from .models import CashClosing, CashMovement


@admin.register(CashMovement)
class CashMovementAdmin(BusinessScopedAdminMixin, admin.ModelAdmin):
    list_display = ("occurred_at", "movement_type", "amount", "payment_method", "wash", "employee", "is_voided", "reversal_of", "recorded_by")
    list_filter = ("movement_type", "payment_method", "occurred_at")
    readonly_fields = tuple(field.name for field in CashMovement._meta.fields if field.name != "id")
    search_fields = (
        "description",
        "expense_category",
        "wash__reference",
        "employee__full_name",
        "recorded_by__username",
    )
    # recorded_by is read-only; it must not use autocomplete because the
    # User model is intentionally hidden from Django Admin.
    autocomplete_fields = ("wash", "employee")
    actions = None

    def get_readonly_fields(self, request, obj=None):
        return self.readonly_fields

    def has_delete_permission(self, request, obj=None):
        return False

    def has_add_permission(self, request):
        return False


@admin.register(CashClosing)
class CashClosingAdmin(BusinessScopedAdminMixin, admin.ModelAdmin):
    list_display = ("period_start", "opening_balance", "total_incoming", "total_outgoing", "closing_balance", "closed_at", "closed_by")
    list_filter = ("period_start", "closed_at")
    readonly_fields = tuple(field.name for field in CashClosing._meta.fields)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
