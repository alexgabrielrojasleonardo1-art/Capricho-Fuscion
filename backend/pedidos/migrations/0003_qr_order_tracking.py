import uuid

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


def populate_tracking_tokens(apps, schema_editor):
    Pedido = apps.get_model("pedidos", "Pedido")
    for pedido in Pedido.objects.filter(token_seguimiento__isnull=True).iterator():
        pedido.token_seguimiento = uuid.uuid4()
        pedido.save(update_fields=["token_seguimiento"])


class Migration(migrations.Migration):
    dependencies = [
        ("operacion", "0002_mesa_qr_token"),
        ("pedidos", "0002_alter_pedido_options_pedido_entregado_en"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AlterField(
            model_name="pedido",
            name="creado_por",
            field=models.ForeignKey(
                blank=True, null=True, on_delete=django.db.models.deletion.PROTECT,
                related_name="pedidos_creados", to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.AddField(
            model_name="pedido",
            name="token_seguimiento",
            field=models.UUIDField(null=True, editable=False),
        ),
        migrations.RunPython(populate_tracking_tokens, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="pedido",
            name="token_seguimiento",
            field=models.UUIDField(default=uuid.uuid4, editable=False, unique=True),
        ),
    ]
