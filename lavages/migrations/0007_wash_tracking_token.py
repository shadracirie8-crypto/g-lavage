import uuid

from django.db import migrations, models


def populate_tracking_tokens(apps, schema_editor):
    Wash = apps.get_model("lavages", "Wash")
    database = schema_editor.connection.alias
    for wash in Wash.objects.using(database).filter(tracking_token__isnull=True).iterator():
        Wash.objects.using(database).filter(pk=wash.pk, tracking_token__isnull=True).update(
            tracking_token=uuid.uuid4()
        )


class Migration(migrations.Migration):
    dependencies = [("lavages", "0006_wash_created_by")]

    operations = [
        migrations.AddField(
            model_name="wash",
            name="tracking_token",
            field=models.UUIDField(
                blank=True,
                default=None,
                editable=False,
                null=True,
                unique=True,
                verbose_name="jeton privé de suivi client",
            ),
        ),
        migrations.RunPython(populate_tracking_tokens, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="wash",
            name="tracking_token",
            field=models.UUIDField(
                default=uuid.uuid4,
                editable=False,
                unique=True,
                verbose_name="jeton privé de suivi client",
            ),
        ),
    ]
