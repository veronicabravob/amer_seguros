"""HU-049 (D1): el perfil Recepción pasa a llamarse Técnico.

Cambia las opciones del campo `rol` y pasa las cuentas existentes de «Recepción» a «Técnico».
Reversible: al deshacerla, las cuentas Técnico vuelven a «Recepción».
"""

from django.db import migrations, models

ANTES = "Recepción"
DESPUES = "Técnico"


def a_tecnico(apps, schema_editor):
    Usuario = apps.get_model("usuarios", "Usuario")
    Usuario.objects.filter(rol=ANTES).update(rol=DESPUES)


def a_recepcion(apps, schema_editor):
    Usuario = apps.get_model("usuarios", "Usuario")
    Usuario.objects.filter(rol=DESPUES).update(rol=ANTES)


class Migration(migrations.Migration):
    dependencies = [
        ("usuarios", "0005_usuario_sede_fk"),
    ]

    operations = [
        migrations.AlterField(
            model_name="usuario",
            name="rol",
            field=models.CharField(
                choices=[
                    ("Administrador", "Administrador"),
                    ("Asesor comercial", "Asesor comercial"),
                    ("Cobros", "Cobros"),
                    ("Técnico", "Técnico"),
                ],
                default="Asesor comercial",
                max_length=30,
                verbose_name="rol",
            ),
        ),
        migrations.RunPython(a_tecnico, a_recepcion),
    ]
