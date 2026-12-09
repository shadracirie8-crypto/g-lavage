from django.db import migrations, models


ADMIN_MODELS = (
    ("core", "businessprofile"),
    ("personnel", "employee"),
    ("catalogue", "servicecategory"),
    ("catalogue", "service"),
    ("clients", "customer"),
    ("clients", "vehicle"),
    ("lavages", "wash"),
    ("lavages", "washline"),
    ("caisse", "cashmovement"),
    ("caisse", "cashclosing"),
)


def restrict_existing_owners(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    Permission = apps.get_model("auth", "Permission")
    ContentType = apps.get_model("contenttypes", "ContentType")
    group, _ = Group.objects.using(schema_editor.connection.alias).get_or_create(name="Administrateur")
    db = schema_editor.connection.alias
    for app_label, model in ADMIN_MODELS:
        content_type, _ = ContentType.objects.using(db).get_or_create(app_label=app_label, model=model)
        for action in ("add", "change", "delete", "view"):
            permission, _ = Permission.objects.using(db).get_or_create(
                content_type=content_type,
                codename=f"{action}_{model}",
                defaults={"name": f"Can {action} {model}"},
            )
            group.permissions.add(permission)

    BusinessProfile = apps.get_model("core", "BusinessProfile")
    User = apps.get_model("auth", "User")
    owner_ids = BusinessProfile.objects.using(db).filter(
        is_legacy=False, owner__isnull=False,
    ).values_list("owner_id", flat=True)
    User.objects.using(db).filter(pk__in=owner_ids).update(is_staff=True, is_superuser=False)
    through = User.groups.through
    through.objects.using(db).bulk_create(
        [through(user_id=user_id, group_id=group.pk) for user_id in owner_ids],
        ignore_conflicts=True,
    )


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0006_accountprofile_password_change_required"),
        ("auth", "0012_alter_user_first_name_max_length"),
        ("contenttypes", "0002_remove_content_type_name"),
        ("personnel", "0003_employee_user"),
        ("catalogue", "0002_service_business_servicecategory_business_and_more"),
        ("clients", "0002_customer_business_vehicle_business"),
        ("lavages", "0007_wash_tracking_token"),
        ("caisse", "0004_cashclosing_business_cashmovement_business_and_more"),
    ]

    operations = [
        migrations.CreateModel(
            name="RegistrationThrottleBucket",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("address_digest", models.CharField(max_length=64)),
                ("bucket_start", models.DateTimeField()),
                ("attempt_count", models.PositiveSmallIntegerField(default=0)),
            ],
            options={
                "indexes": [models.Index(fields=["bucket_start"], name="registration_bucket_time_idx")],
                "constraints": [models.UniqueConstraint(fields=("address_digest", "bucket_start"), name="unique_registration_ip_bucket")],
            },
        ),
        migrations.RunPython(restrict_existing_owners, migrations.RunPython.noop),
    ]
