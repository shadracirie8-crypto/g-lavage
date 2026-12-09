from django.contrib import admin
from core.admin_mixins import BusinessScopedAdminMixin

from .models import Employee


@admin.register(Employee)
class EmployeeAdmin(BusinessScopedAdminMixin, admin.ModelAdmin):
    list_display = ("full_name", "role", "phone", "is_active", "created_at")
    list_filter = ("role", "is_active")
    search_fields = ("full_name", "phone")
    readonly_fields = ("user",)

    def get_readonly_fields(self, request, obj=None):
        readonly = list(super().get_readonly_fields(request, obj))
        if obj and obj.role == Employee.Role.MANAGER:
            readonly.extend(("role", "user"))
        return tuple(readonly)

    def formfield_for_choice_field(self, db_field, request, **kwargs):
        formfield = super().formfield_for_choice_field(db_field, request, **kwargs)
        if db_field.name == "role":
            formfield.choices = tuple(
                choice for choice in formfield.choices if choice[0] != Employee.Role.MANAGER
            )
        return formfield
