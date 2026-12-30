"""HU-060 CA-7: aviso de cobro por correo por línea de negocio, encendido en Cumplimiento y
Responsabilidad Civil (pedido de AMER, 29-dic)."""

from django.db import migrations, models
from django.db.models import Q

LINEAS_CON_AVISO = ("cumplimiento", "responsabilidad civil")


def encender(apps, schema_editor):
    RamoPrincipal = apps.get_model("catalogos", "RamoPrincipal")
    condicion = Q()
    for linea in LINEAS_CON_AVISO:
        condicion |= Q(nombre_normalizado__contains=linea)
    RamoPrincipal.objects.filter(condicion).update(aviso_cobro_por_correo=True)


class Migration(migrations.Migration):
    dependencies = [
        ("catalogos", "0010_contrato_en_cumplimiento"),
    ]

    operations = [
        migrations.AddField(
            model_name="ramoprincipal",
            name="aviso_cobro_por_correo",
            field=models.BooleanField(default=False, verbose_name="aviso de cobro por correo"),
        ),
        migrations.RunPython(encender, migrations.RunPython.noop),
    ]
