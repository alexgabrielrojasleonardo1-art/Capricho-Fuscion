import uuid

from django.db import migrations, models


def populate_tokens(apps, schema_editor):
    Mesa = apps.get_model("operacion", "Mesa")
    for mesa in Mesa.objects.filter(qr_token__isnull=True).iterator():
        mesa.qr_token = uuid.uuid4()
        mesa.save(update_fields=["qr_token"])


class Migration(migrations.Migration):
    dependencies = [("operacion", "0001_initial")]

    operations = [
        migrations.AddField(
            model_name="mesa",
            name="qr_token",
            field=models.UUIDField(null=True, editable=False),
        ),
        migrations.RunPython(populate_tokens, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="mesa",
            name="qr_token",
            field=models.UUIDField(default=uuid.uuid4, editable=False, unique=True),
        ),
    ]
