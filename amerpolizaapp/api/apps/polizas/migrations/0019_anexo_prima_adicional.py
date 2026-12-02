"""HU-054 D2/D7: el anexo guarda su prima adicional (con signo), su IVA, total y comisión, su
fecha de expedición y su fecha de inicio (antes `fecha`)."""

from decimal import Decimal

from django.db import migrations, models

import apps.core.limites


def _monto(nombre):
    return models.DecimalField(
        decimal_places=2, default=Decimal("0"), max_digits=14, verbose_name=nombre
    )


class Migration(migrations.Migration):
    dependencies = [
        ("polizas", "0018_tipo_contenido_mas_largo"),
    ]

    operations = [
        migrations.RenameField(model_name="anexo", old_name="fecha", new_name="fecha_inicio"),
        migrations.AlterField(
            model_name="anexo",
            name="fecha_inicio",
            field=models.DateField(verbose_name="fecha de inicio del anexo"),
        ),
        migrations.AddField(
            model_name="anexo",
            name="fecha_expedicion",
            field=models.DateField(
                blank=True,
                null=True,
                validators=[apps.core.limites.validar_anio_razonable],
                verbose_name="fecha de expedición del anexo",
            ),
        ),
        migrations.AlterField(
            model_name="anexo",
            name="prima_neta",
            field=models.DecimalField(
                blank=True,
                decimal_places=2,
                max_digits=14,
                null=True,
                verbose_name="prima neta del anexo",
            ),
        ),
        migrations.AddField(model_name="anexo", name="valor_iva", field=_monto("IVA del anexo")),
        migrations.AddField(
            model_name="anexo", name="prima_total", field=_monto("prima del anexo con IVA")
        ),
        migrations.AddField(
            model_name="anexo", name="total_pagar", field=_monto("total a pagar del anexo")
        ),
        migrations.AddField(
            model_name="anexo", name="valor_comision", field=_monto("comisión del anexo")
        ),
        migrations.AddField(
            model_name="anexo", name="valor_retencion", field=_monto("retención del anexo")
        ),
        migrations.AddField(
            model_name="anexo", name="valor_retencion_iva", field=_monto("ReteIVA del anexo")
        ),
        migrations.AddField(
            model_name="anexo", name="valor_retencion_ica", field=_monto("ReteICA del anexo")
        ),
        migrations.AddField(
            model_name="anexo", name="comision_neta", field=_monto("comisión neta del anexo")
        ),
    ]
