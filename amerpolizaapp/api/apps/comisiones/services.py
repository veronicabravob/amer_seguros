"""Comisión del vendedor por póliza y consulta por periodo (HU-018, design D1–D6).

- `congelar(poliza)` calcula y deja en la póliza la comisión del vendedor al emitir (CA-5).
- `comision_de_poliza` y `consulta_periodo` leen lo guardado: no recalculan.
"""

from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db.models import Sum

from apps.polizas.models import Poliza

from . import vendedores
from .calculo import EntradaVendedor, liquidar_vendedor
from .models import Vendedor

MENSAJE_PERIODO = "La fecha inicial no puede ser posterior a la final"

# Valor de la base elegida en el esquema del vendedor (HU-017 D4), leído de la póliza.
BASES = {
    Vendedor.BaseComision.PRIMA_NETA: "prima_neta",
    Vendedor.BaseComision.AGENCIA_SIN_DEDUCCIONES: "valor_comision",
    Vendedor.BaseComision.AGENCIA_CON_DEDUCCIONES: "comision_neta",
}

CAMPOS = (
    "valor_base",
    "pct_comision",
    "valor_comision",
    "pct_retencion",
    "valor_retencion",
    "pct_retencion_ica",
    "valor_retencion_ica",
    "pct_iva",
    "valor_iva",
    "neto",
    "total_pagar",
)


def anio_de_vigencia(poliza: Poliza) -> int:
    """D3: 1 en una emisión nueva; una renovación es el año de su origen + 1."""
    anio, actual, vistos = 1, poliza.poliza_origen, {poliza.pk}
    while actual is not None and actual.pk not in vistos:
        vistos.add(actual.pk)
        anio += 1
        actual = actual.poliza_origen
    return anio


def congelar(poliza: Poliza) -> Poliza:
    """Deja en `poliza` (sin guardar) la comisión de su vendedor; sin vendedor, todo en 0."""
    vendedor = poliza.vendedor
    anio = anio_de_vigencia(poliza)
    if vendedor is None:
        poliza.vendedor_base = ""
        poliza.vendedor_anio = anio
        for campo in CAMPOS:
            setattr(poliza, f"vendedor_{campo}", Decimal("0"))
        return poliza
    calculo = liquidar_vendedor(
        EntradaVendedor(
            valor_base=getattr(poliza, BASES[vendedor.base_comision]),
            pct_comision=vendedores.pct_para_anio(vendedor, anio),
            pct_retencion=vendedor.pct_retencion,
            pct_retencion_ica=vendedor.pct_retencion_ica,
            pct_iva=vendedor.pct_iva,
            factura_iva=vendedor.es_agencia,
        )
    )
    poliza.vendedor_base = vendedor.base_comision
    poliza.vendedor_anio = anio
    for campo, valor in calculo.como_dict().items():
        setattr(poliza, f"vendedor_{campo}", valor)
    return poliza


def recalcular_congelada(poliza: Poliza) -> Poliza:
    """HU-056 D5: la comisión del mismo vendedor sobre la base nueva de la póliza (editada), con
    los porcentajes congelados al emitir (no los del esquema de hoy). Sin vendedor o sin base
    congelada (pólizas anteriores a HU-018), congela como al emitir. No guarda."""
    if poliza.vendedor is None or poliza.vendedor_base not in BASES:
        return congelar(poliza)
    calculo = liquidar_vendedor(
        EntradaVendedor(
            valor_base=getattr(poliza, BASES[poliza.vendedor_base]),
            pct_comision=poliza.vendedor_pct_comision,
            pct_retencion=poliza.vendedor_pct_retencion,
            pct_retencion_ica=poliza.vendedor_pct_retencion_ica,
            pct_iva=poliza.vendedor_pct_iva,
            factura_iva=poliza.vendedor.es_agencia,
        )
    )
    for campo, valor in calculo.como_dict().items():
        setattr(poliza, f"vendedor_{campo}", valor)
    return poliza


# --- lectura (D4–D6): siempre de lo congelado --------------------------------------------------


def _vendedor_de_poliza(poliza: Poliza) -> dict:
    datos = {campo: getattr(poliza, f"vendedor_{campo}") for campo in CAMPOS}
    base = poliza.vendedor_base
    return {
        **datos,
        "base": base,
        "base_texto": Vendedor.BaseComision(base).label if base else "",
        "anio": poliza.vendedor_anio,
    }


def comision_de_poliza(poliza: Poliza) -> dict:
    """`GET /api/polizas/{id}/comision`: la de la agencia y la del vendedor, guardadas."""
    vendedor = poliza.vendedor
    retenciones_agencia = (
        poliza.valor_retencion + poliza.valor_retencion_iva + poliza.valor_retencion_ica
    )
    return {
        "poliza_id": poliza.pk,
        "numero": poliza.numero,
        "agencia": {
            "pct_comision": poliza.pct_comision,
            "valor_comision": poliza.valor_comision,
            "retenciones": retenciones_agencia,
            "comision_neta": poliza.comision_neta,
        },
        "vendedor": (
            None
            if vendedor is None
            else {"id": vendedor.pk, "nombre": vendedor.nombre, "es_agencia": vendedor.es_agencia}
        ),
        "sin_vendedor": vendedor is None,
        # D5: se permite, pero se avisa.
        "excede_agencia": poliza.vendedor_valor_comision > poliza.valor_comision,
        **_vendedor_de_poliza(poliza),
    }


TOTALES = (
    "valor_comision",
    "valor_retencion",
    "valor_retencion_ica",
    "valor_iva",
    "neto",
    "total_pagar",
)


def consulta_periodo(vendedor_id: int, desde: date, hasta: date) -> dict:
    """CA-4 / RN-2: pólizas del vendedor expedidas entre `desde` y `hasta` (incluidos)."""
    if desde > hasta:
        raise ValidationError({"desde": MENSAJE_PERIODO})
    vendedor = Vendedor.objects.get(pk=vendedor_id)
    polizas = (
        Poliza.objects.filter(
            vendedor=vendedor, fecha_expedicion__gte=desde, fecha_expedicion__lte=hasta
        )
        .select_related("cliente")
        .order_by("fecha_expedicion", "id")
    )
    filas = [
        {
            "id": p.pk,
            "numero": p.numero,
            "cliente": p.cliente.nombre,
            "fecha_expedicion": p.fecha_expedicion,
            "estado": p.estado,
            "renovacion": p.es_renovacion,
            "comision_agencia": p.valor_comision,
            **_vendedor_de_poliza(p),
        }
        for p in polizas
    ]
    sumas = polizas.aggregate(**{c: Sum(f"vendedor_{c}") for c in TOTALES})
    return {
        "vendedor": {"id": vendedor.pk, "nombre": vendedor.nombre},
        "desde": desde,
        "hasta": hasta,
        "polizas": filas,
        "cantidad": len(filas),
        "totales": {c: sumas[c] or Decimal("0") for c in TOTALES},
    }
