from django.contrib import admin
from core.admin_mixins import BusinessScopedAdminMixin

from .models import Service, ServiceCategory


@admin.register(ServiceCategory)
class ServiceCategoryAdmin(BusinessScopedAdminMixin, admin.ModelAdmin):
    list_display = ("name", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name",)


@admin.register(Service)
class ServiceAdmin(BusinessScopedAdminMixin, admin.ModelAdmin):
    list_display = ("name", "category", "price", "is_active", "updated_at")
    list_filter = ("is_active", "category")
    search_fields = ("name", "description")
    autocomplete_fields = ("category",)
