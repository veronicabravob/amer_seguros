"""HU-054 D7: los anexos anteriores guardaban la **nueva** liquidación de la póliza (reemplazo).
Pasan a la semántica nueva: el anexo vale la diferencia (nueva − anterior) de cada monto y su
fecha de expedición es la que tenía (`fecha_inicio`). Las pólizas no se tocan: sus totales ya
incluían el anexo.

Reversa: la prima vuelve a ser la «nueva prima neta» de `liquidacion_nueva` y los montos a cero.
"""

from decimal import Decimal

from django.db import migrations

MONTOS = (
    "prima_neta",
    "valor_iva",
    "prima_total",
    "total_pagar",
    "valor_comision",
    "valor_retencion",
    "valor_retencion_iva",
    "valor_retencion_ica",
    "comision_neta",
)
CERO = Decimal("0")


def _decimal(valor) -> Decimal:
    return Decimal(str(valor)) if valor not in (None, "") else CERO


def a_prima_adicional(apps, schema_editor):
    Anexo = apps.get_model("polizas", "Anexo")
    for anexo in Anexo.objects.all().iterator():
        anexo.fecha_expedicion = anexo.fecha_expedicion or anexo.fecha_inicio
        anterior, nueva = anexo.liquidacion_anterior or {}, anexo.liquidacion_nueva or {}
        for campo in MONTOS:
            diferencia = (
                _decimal(nueva.get(campo)) - _decimal(anterior.get(campo)) if nueva else CERO
            )
            setattr(anexo, campo, diferencia)
        if not anexo.prima_neta:
            anexo.prima_neta = None
        anexo.save(update_fields=["fecha_expedicion", *MONTOS])


def a_reemplazo(apps, schema_editor):
    Anexo = apps.get_model("polizas", "Anexo")
    for anexo in Anexo.objects.all().iterator():
        nueva = anexo.liquidacion_nueva or {}
        prima = anexo.prima_neta
        for campo in MONTOS:
            setattr(anexo, campo, CERO)
        # Antes, `prima_neta` era la nueva prima de la póliza si el anexo la cambió.
        anexo.prima_neta = _decimal(nueva.get("prima_neta")) if prima else None
        anexo.save(update_fields=list(MONTOS))


class Migration(migrations.Migration):
    dependencies = [
        ("polizas", "0019_anexo_prima_adicional"),
    ]

    operations = [migrations.RunPython(a_prima_adicional, a_reemplazo)]
