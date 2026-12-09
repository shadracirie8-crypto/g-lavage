from django.conf import settings
from django.db import migrations
from django.utils import timezone


def attach_existing_records(apps, schema_editor):
    BusinessProfile = apps.get_model("core", "BusinessProfile")
    AccountProfile = apps.get_model("core", "AccountProfile")
    User = apps.get_model(*settings.AUTH_USER_MODEL.split("."))
    Customer = apps.get_model("clients", "Customer")
    Vehicle = apps.get_model("clients", "Vehicle")
    Service = apps.get_model("catalogue", "Service")
    ServiceCategory = apps.get_model("catalogue", "ServiceCategory")
    Employee = apps.get_model("personnel", "Employee")
    Wash = apps.get_model("lavages", "Wash")
    CashMovement = apps.get_model("caisse", "CashMovement")
    CashClosing = apps.get_model("caisse", "CashClosing")

    owned_profiles = list(BusinessProfile.objects.filter(is_legacy=False).exclude(owner_id=None).order_by("created_at", "pk"))
    current_profile = owned_profiles[-1] if owned_profiles else BusinessProfile.objects.filter(is_legacy=False).order_by("pk").first()
    latest_profile_time = current_profile.created_at if current_profile else timezone.now()

    owner_ids = [profile.owner_id for profile in owned_profiles]
    legacy_user = User.objects.filter(is_superuser=True).exclude(pk__in=owner_ids).order_by("date_joined", "pk").first()
    historical_profile = None
    legacy_models = (Customer, Vehicle, Service, ServiceCategory, Employee, Wash, CashMovement, CashClosing)
    has_legacy_data = any(model.objects.exists() for model in legacy_models)
    if legacy_user and (has_legacy_data or current_profile):
        historical_profile = BusinessProfile.objects.filter(owner_id=legacy_user.pk).first()
        if historical_profile is None:
            historical_profile = BusinessProfile.objects.create(
                owner_id=legacy_user.pk,
                name="Données historiques — admin",
                currency_code=current_profile.currency_code if current_profile else "",
                is_legacy=True,
            )
        AccountProfile.objects.update_or_create(
            user_id=legacy_user.pk,
            defaults={"business_id": historical_profile.pk},
        )

    for profile in owned_profiles:
        AccountProfile.objects.update_or_create(
            user_id=profile.owner_id,
            defaults={"business_id": profile.pk},
        )

    if historical_profile and current_profile:
        for model, date_field in (
            (Customer, "created_at"),
            (Vehicle, "created_at"),
            (Service, "created_at"),
            (Employee, "created_at"),
            (Wash, "created_at"),
            (CashMovement, "occurred_at"),
            (CashClosing, "closed_at"),
        ):
            old_rows = model.objects.filter(business_id=None, **{f"{date_field}__lt": latest_profile_time})
            old_rows.update(business_id=historical_profile.pk)
            model.objects.filter(business_id=None).update(business_id=current_profile.pk)

        for category in ServiceCategory.objects.filter(business_id=None):
            service_business_ids = list(
                Service.objects.filter(category_id=category.pk)
                .exclude(business_id=None)
                .values_list("business_id", flat=True)
                .distinct()
            )
            if not service_business_ids:
                service_business_ids = [historical_profile.pk]
            category.business_id = service_business_ids[0]
            category.save(update_fields=["business"])
            for business_id in service_business_ids[1:]:
                duplicate = ServiceCategory.objects.create(
                    business_id=business_id,
                    name=category.name,
                    is_active=category.is_active,
                )
                Service.objects.filter(category_id=category.pk, business_id=business_id).update(category_id=duplicate.pk)
    elif historical_profile:
        for model in (Customer, Vehicle, Service, ServiceCategory, Employee, Wash, CashMovement, CashClosing):
            model.objects.filter(business_id=None).update(business_id=historical_profile.pk)
    else:
        fallback_profile = current_profile or historical_profile
        if fallback_profile:
            for model in (Customer, Vehicle, Service, ServiceCategory, Employee, Wash, CashMovement, CashClosing):
                model.objects.filter(business_id=None).update(business_id=fallback_profile.pk)


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0003_accountprofile_business"),
        ("clients", "0002_customer_business_vehicle_business"),
        ("catalogue", "0002_service_business_servicecategory_business_and_more"),
        ("personnel", "0002_employee_business"),
        ("lavages", "0005_wash_business"),
        ("caisse", "0004_cashclosing_business_cashmovement_business_and_more"),
    ]

    operations = [migrations.RunPython(attach_existing_records, migrations.RunPython.noop)]
