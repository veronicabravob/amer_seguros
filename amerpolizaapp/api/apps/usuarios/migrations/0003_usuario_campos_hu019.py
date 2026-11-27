"""HU-019 (D4), paso 1: campos nuevos opcionales y la sede como llave foránea provisional."""

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("usuarios", "0002_control_ingreso"),
        ("sedes", "0001_sede"),
    ]

    operations = [
        migrations.AddField(
            model_name="usuario",
            name="nombre_usuario",
            field=models.CharField(max_length=40, null=True, verbose_name="nombre de usuario"),
        ),
        migrations.AddField(
            model_name="usuario",
            name="nombre_normalizado",
            field=models.CharField(
                blank=True,
                db_index=True,
                editable=False,
                max_length=120,
                verbose_name="nombre normalizado",
            ),
        ),
        migrations.AddField(
            model_name="usuario",
            name="telefono",
            field=models.CharField(blank=True, max_length=30, verbose_name="teléfono"),
        ),
        migrations.AddField(
            model_name="usuario",
            name="sede_ref",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="+",
                to="sedes.sede",
                verbose_name="sede",
            ),
        ),
    ]
