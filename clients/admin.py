from django.contrib import admin
from core.admin_mixins import BusinessScopedAdminMixin

from .models import Customer, Vehicle


@admin.register(Customer)
class CustomerAdmin(BusinessScopedAdminMixin, admin.ModelAdmin):
    list_display = ("full_name", "phone", "created_at")
    search_fields = ("full_name", "phone")


@admin.register(Vehicle)
class VehicleAdmin(BusinessScopedAdminMixin, admin.ModelAdmin):
    list_display = ("registration", "make", "model", "customer", "color")
    list_filter = ("make", "color")
    search_fields = ("registration", "make", "model", "customer__full_name")
    autocomplete_fields = ("customer",)
