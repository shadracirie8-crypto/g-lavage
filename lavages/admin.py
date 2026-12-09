from django.contrib import admin

from core.admin_mixins import BusinessScopedAdminMixin
from core.permissions import has_administrator_role

from .models import Wash, WashLine


class WashLineInline(BusinessScopedAdminMixin, admin.TabularInline):
    model = WashLine
    extra = 0
    autocomplete_fields = ("service", "washer")

    def get_readonly_fields(self, request, obj=None):
        readonly_fields = [
            "commission_is_voided",
            "commission_void_reason",
            "commission_voided_at",
            "commission_voided_by",
        ]
        if not has_administrator_role(request.user):
            readonly_fields.append("commission_amount")
        if obj and obj.status == Wash.Status.CANCELLED:
            readonly_fields.extend(
                field.name for field in self.model._meta.fields if field.name not in {"id", "wash"}
            )
        return tuple(dict.fromkeys(readonly_fields))

    def has_add_permission(self, request, obj=None):
        return not obj or obj.status != Wash.Status.CANCELLED

    def has_delete_permission(self, request, obj=None):
        return False

@admin.register(Wash)
class WashAdmin(BusinessScopedAdminMixin, admin.ModelAdmin):
    list_display = (
        "reference",
        "status",
        "customer",
        "vehicle",
        "created_by",
        "created_at",
        "service_total",
        "commission_total",
        "establishment_net",
    )
    list_filter = ("status", "created_at")
    search_fields = ("reference", "customer__full_name", "vehicle__registration")
    autocomplete_fields = ("customer", "vehicle")
    readonly_fields = (
        "reference",
        "status",
        "cancellation_reason",
        "cancelled_at",
        "cancelled_by",
        "created_by",
        "created_at",
        "service_total",
        "commission_total",
        "establishment_net",
    )
    inlines = (WashLineInline,)

    def get_readonly_fields(self, request, obj=None):
        fields = super().get_readonly_fields(request, obj)
        if obj and obj.status == Wash.Status.CANCELLED:
            return tuple(field.name for field in self.model._meta.fields if field.name != "id") + (
                "service_total",
                "commission_total",
                "establishment_net",
            )
        return fields

    def has_delete_permission(self, request, obj=None):
        return False

    def save_model(self, request, obj, form, change):
        if not obj.created_by_id:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)
