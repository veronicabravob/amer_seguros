# HU-063: buscar pólizas por placa. Agrega el riesgo sin separadores y lo llena en las pólizas
# existentes (la copia de `texto_sin_separadores` es a propósito: una migración no importa código
# que puede cambiar).

import unicodedata

from django.db import migrations, models


def _sin_separadores(texto):
    if not texto:
        return ""
    descompuesto = unicodedata.normalize("NFKD", texto)
    sin_marcas = "".join(c for c in descompuesto if not unicodedata.combining(c)).casefold()
    return "".join(c for c in sin_marcas if c.isalnum())[:200]


def llenar(apps, schema_editor):
    Poliza = apps.get_model("polizas", "Poliza")
    lote = []
    for poliza in Poliza.objects.exclude(riesgo="").only("pk", "riesgo").iterator(chunk_size=500):
        poliza.riesgo_normalizado = _sin_separadores(poliza.riesgo)
        lote.append(poliza)
        if len(lote) >= 500:
            Poliza.objects.bulk_update(lote, ["riesgo_normalizado"])
            lote = []
    if lote:
        Poliza.objects.bulk_update(lote, ["riesgo_normalizado"])


class Migration(migrations.Migration):
    dependencies = [
        ("polizas", "0023_hu053_radicado_y_observacion_siniestro"),
    ]

    operations = [
        migrations.AddField(
            model_name="poliza",
            name="riesgo_normalizado",
            field=models.CharField(
                blank=True,
                default="",
                editable=False,
                max_length=200,
                verbose_name="riesgo normalizado",
            ),
        ),
        migrations.RunPython(llenar, migrations.RunPython.noop),
    ]
