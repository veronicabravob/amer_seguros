"""HU-019 (D4), paso 3: la sede queda como llave foránea y el nombre de usuario, obligatorio."""

import django.core.validators
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("usuarios", "0004_usuario_datos_hu019"),
    ]

    operations = [
        migrations.RemoveField(model_name="usuario", name="sede"),
        migrations.RenameField(model_name="usuario", old_name="sede_ref", new_name="sede"),
        migrations.AlterField(
            model_name="usuario",
            name="sede",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="usuarios_asignados",
                to="sedes.sede",
                verbose_name="sede",
            ),
        ),
        migrations.AlterField(
            model_name="usuario",
            name="nombre_usuario",
            field=models.CharField(
                max_length=40,
                unique=True,
                validators=[
                    django.core.validators.RegexValidator(
                        "^[a-z0-9._-]{3,40}$",
                        "Usa de 3 a 40 caracteres: letras sin tildes, números, punto, guion o "
                        "guion bajo",
                    )
                ],
                verbose_name="nombre de usuario",
            ),
        ),
    ]
