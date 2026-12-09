from django.conf import settings
from django.db import migrations


def create_legacy_admin_space(apps, schema_editor):
    BusinessProfile = apps.get_model("core", "BusinessProfile")
    AccountProfile = apps.get_model("core", "AccountProfile")
    User = apps.get_model(*settings.AUTH_USER_MODEL.split("."))

    owner_ids = BusinessProfile.objects.filter(is_legacy=False).exclude(owner_id=None).values_list("owner_id", flat=True)
    legacy_admin = User.objects.filter(is_superuser=True).exclude(pk__in=owner_ids).order_by("date_joined", "pk").first()
    if not legacy_admin or BusinessProfile.objects.filter(owner_id=legacy_admin.pk).exists():
        return

    business = BusinessProfile.objects.create(
        owner_id=legacy_admin.pk,
        name="Données historiques — admin",
        is_legacy=True,
    )
    AccountProfile.objects.update_or_create(
        user_id=legacy_admin.pk,
        defaults={"business_id": business.pk},
    )


class Migration(migrations.Migration):
    dependencies = [("core", "0004_backfill_business_data")]

    operations = [migrations.RunPython(create_legacy_admin_space, migrations.RunPython.noop)]
