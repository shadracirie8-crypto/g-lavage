from core.permissions import get_business_for_user, has_administrator_role, has_manager_role


class BusinessScopedAdminMixin:
    """Restrict Django Admin data and related choices to the signed-in user's business."""

    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        business = get_business_for_user(request.user)
        model_fields = {field.name for field in self.model._meta.fields}
        if "business" in model_fields:
            queryset = queryset.filter(business=business)
        elif "wash" in model_fields:
            queryset = queryset.filter(wash__business=business)
        else:
            return queryset
        if has_manager_role(request.user) and not has_administrator_role(request.user):
            if self.model._meta.model_name in {"service", "servicecategory", "employee", "cashclosing"}:
                return queryset.none()
            if "created_by" in model_fields:
                queryset = queryset.filter(created_by=request.user)
            elif "recorded_by" in model_fields:
                queryset = queryset.filter(recorded_by=request.user)
            elif "wash" in model_fields:
                queryset = queryset.filter(wash__created_by=request.user)
            elif self.model._meta.model_name in {"customer", "vehicle"}:
                queryset = queryset.filter(washes__created_by=request.user).distinct()
        return queryset

    def save_model(self, request, obj, form, change):
        if any(field.name == "business" for field in obj._meta.fields):
            obj.business = get_business_for_user(request.user)
        super().save_model(request, obj, form, change)

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        related_fields = {field.name for field in db_field.related_model._meta.fields}
        if "business" in related_fields:
            kwargs["queryset"] = db_field.related_model.objects.filter(
                business=get_business_for_user(request.user)
            )
        return super().formfield_for_foreignkey(db_field, request, **kwargs)
