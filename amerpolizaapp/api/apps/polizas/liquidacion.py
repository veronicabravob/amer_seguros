"""Liquidación de la póliza: prima, IVA, gastos, comisión y retenciones (HU-015).

Único lugar donde se calcula la liquidación (RN-1). Todo es `Decimal` (RN-2) y cada valor que se
muestra se redondea **una sola vez** al peso con `ROUND_HALF_UP` desde su valor exacto; los
complementos (IVA de la prima en modo total, comisión neta) salen por diferencia de valores ya
redondeados para que las sumas cuadren al peso (design D1).

`liquidar()` es una función pura: no lee la base. `proponer()` lee la configuración del ramo y de
la aseguradora (design D8) y `liquidar_para()` junta ambas cosas.

Retenciones de la aseguradora sobre la comisión (CA-5, design D7, decisión del producto del
2026-11-27). Con `c` la comisión exacta (sin redondear)::

    retención en la fuente = r(c × %retención / 100)
    ReteICA                = r(c × %ICA / 100)
    ReteIVA                = r(c × %IVA comisión / 100 × %ReteIVA / 100)   (sólo si la agencia
                             es responsable de IVA, `settings.AGENCIA_RESPONSABLE_IVA`; si no, 0)
    comisión neta          = máx(0, r(c) − retención − ReteIVA − ReteICA)

`r` redondea al peso con `ROUND_HALF_UP`. El %IVA de la comisión es el % de IVA configurado en la
aseguradora (no depende de si el ramo está exento: la comisión es un servicio de la agencia).
"""

from dataclasses import asdict, dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

from django.conf import settings
from django.core.exceptions import ValidationError

from apps.catalogos.models import ComisionRamo
from apps.catalogos.services import comision_aplicable

Modo = Literal["neta", "total"]

CERO = Decimal("0")
CIEN = Decimal("100")
UN_PESO = Decimal("1")
BASE_COMISION = "prima_neta"  # D4: la comisión de la agencia se calcula sobre la prima neta.

PORCENTAJES = ("pct_iva", "pct_comision", "pct_retencion", "pct_retencion_iva", "pct_retencion_ica")

MENSAJE_PRIMA_NO_VALIDA = "La prima debe ser mayor que cero"
MENSAJE_NEGATIVO = "El valor no puede ser negativo"
MENSAJE_PORCENTAJE = "El porcentaje debe estar entre 0 y 100"
MENSAJE_RETENCIONES = "Las retenciones de la aseguradora suman más que la comisión"


def al_peso(valor: Decimal) -> Decimal:
    """Redondeo al peso: 0,5 sube (`ROUND_HALF_UP`)."""
    return valor.quantize(UN_PESO, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class Entrada:
    """Lo que se liquida. Porcentajes de 0 a 100; montos en pesos."""

    prima: Decimal
    modo: Modo = "neta"
    pct_iva: Decimal = CERO
    aplica_iva: bool = True
    gastos_expedicion: Decimal = CERO
    calcular_iva_gastos: bool = False
    pct_comision: Decimal = CERO
    pct_retencion: Decimal = CERO
    pct_retencion_iva: Decimal = CERO
    pct_retencion_ica: Decimal = CERO
    valor_asegurado: Decimal = CERO
    # ReteIVA (D7): % de IVA de la comisión (`None` = el `pct_iva` capturado) y si la agencia es
    # responsable de IVA (si no lo es, no hay IVA de la comisión que retener).
    pct_iva_comision: Decimal | None = None
    agencia_responsable_iva: bool = True

    @property
    def tasa_iva_comision(self) -> Decimal:
        """Fracción del IVA de la comisión sobre la que se aplica la ReteIVA (0 si no aplica)."""
        if not self.agencia_responsable_iva:
            return CERO
        pct = self.pct_iva if self.pct_iva_comision is None else self.pct_iva_comision
        return pct / CIEN


@dataclass(frozen=True)
class Liquidacion:
    prima_neta: Decimal
    iva_prima: Decimal
    gastos_expedicion: Decimal
    iva_gastos: Decimal
    pct_iva: Decimal
    valor_iva: Decimal
    prima_total: Decimal
    total_pagar: Decimal
    valor_asegurado: Decimal
    pct_comision: Decimal
    valor_comision: Decimal
    pct_retencion: Decimal
    valor_retencion: Decimal
    pct_retencion_iva: Decimal
    valor_retencion_iva: Decimal
    pct_retencion_ica: Decimal
    valor_retencion_ica: Decimal
    comision_neta: Decimal

    def como_dict(self) -> dict:
        return asdict(self)

    def campos_poliza(self) -> dict:
        """Los valores que se guardan con la póliza (RN-3): todo salvo los IVA derivados."""
        datos = self.como_dict()
        datos.pop("iva_prima")
        datos.pop("iva_gastos")
        return datos


def _validar(entrada: Entrada) -> None:
    errores = {}
    if entrada.prima is None or entrada.prima <= 0:
        errores["prima"] = MENSAJE_PRIMA_NO_VALIDA
    for campo in ("gastos_expedicion", "valor_asegurado"):
        if getattr(entrada, campo) < 0:
            errores[campo] = MENSAJE_NEGATIVO
    for campo in PORCENTAJES:
        if not CERO <= getattr(entrada, campo) <= CIEN:
            errores[campo] = MENSAJE_PORCENTAJE
    if entrada.pct_iva_comision is not None and not CERO <= entrada.pct_iva_comision <= CIEN:
        errores["pct_iva_comision"] = MENSAJE_PORCENTAJE
    # Porcentaje efectivo sobre la comisión: la ReteIVA pesa %ReteIVA × %IVA de la comisión.
    efectiva_iva = entrada.pct_retencion_iva * entrada.tasa_iva_comision
    retenciones = entrada.pct_retencion + efectiva_iva + entrada.pct_retencion_ica
    if "pct_retencion" not in errores and retenciones > CIEN:
        errores["pct_retencion"] = MENSAJE_RETENCIONES
    if errores:
        raise ValidationError(errores)


def liquidar(entrada: Entrada) -> Liquidacion:
    """Liquida la prima (design D1). Lanza `ValidationError` (422) con entradas no válidas."""
    _validar(entrada)
    pct_iva = entrada.pct_iva if entrada.aplica_iva else CERO
    tasa_iva = pct_iva / CIEN

    if entrada.modo == "total":
        prima_total = al_peso(entrada.prima)
        prima_neta = al_peso(prima_total / (1 + tasa_iva))
        iva_prima = prima_total - prima_neta
    else:
        prima_neta = al_peso(entrada.prima)
        iva_prima = al_peso(prima_neta * tasa_iva)
        prima_total = prima_neta + iva_prima

    gastos = al_peso(entrada.gastos_expedicion)
    iva_gastos = al_peso(gastos * tasa_iva) if entrada.calcular_iva_gastos else CERO
    valor_iva = iva_prima + iva_gastos

    comision = prima_neta * entrada.pct_comision / CIEN  # exacta: base de las retenciones
    valor_comision = al_peso(comision)
    retencion = al_peso(comision * entrada.pct_retencion / CIEN)
    retencion_iva = al_peso(comision * entrada.tasa_iva_comision * entrada.pct_retencion_iva / CIEN)
    retencion_ica = al_peso(comision * entrada.pct_retencion_ica / CIEN)
    comision_neta = max(CERO, valor_comision - retencion - retencion_iva - retencion_ica)

    return Liquidacion(
        prima_neta=prima_neta,
        iva_prima=iva_prima,
        gastos_expedicion=gastos,
        iva_gastos=iva_gastos,
        pct_iva=pct_iva,
        valor_iva=valor_iva,
        prima_total=prima_total,
        total_pagar=prima_neta + gastos + valor_iva,
        valor_asegurado=al_peso(entrada.valor_asegurado),
        pct_comision=entrada.pct_comision,
        valor_comision=valor_comision,
        pct_retencion=entrada.pct_retencion,
        valor_retencion=retencion,
        # Sin IVA de la comisión que retener (agencia no responsable), el % congelado es 0.
        pct_retencion_iva=entrada.pct_retencion_iva if entrada.tasa_iva_comision else CERO,
        valor_retencion_iva=retencion_iva,
        pct_retencion_ica=entrada.pct_retencion_ica,
        valor_retencion_ica=retencion_ica,
        comision_neta=comision_neta,
    )


@dataclass(frozen=True)
class Propuesta:
    """Valores que se proponen desde el ramo y la aseguradora (HU-014 RN-4, design D8)."""

    pct_iva: Decimal
    pct_comision: Decimal
    gastos_expedicion: Decimal


def proponer(ramo, aseguradora) -> Propuesta:
    gastos = (
        ComisionRamo.objects.filter(ramo=ramo, aseguradora=aseguradora)
        .values_list("gastos_defecto", flat=True)
        .first()
    )
    return Propuesta(
        pct_iva=aseguradora.pct_iva if ramo.aplica_iva else CERO,
        pct_comision=comision_aplicable(ramo, aseguradora) or CERO,
        gastos_expedicion=gastos or CERO,
    )


def liquidar_para(
    ramo,
    aseguradora,
    prima: Decimal,
    *,
    modo: Modo = "neta",
    gastos_expedicion: Decimal | None = None,
    pct_iva: Decimal | None = None,
    pct_comision: Decimal | None = None,
    valor_asegurado: Decimal | None = None,
) -> Liquidacion:
    """Liquida con la configuración del ramo y la aseguradora y los ajustes recibidos.

    Un ajuste en `None` toma la propuesta. Quién puede ajustar la comisión lo decide quien llama
    (sólo `comisiones.ver`, design D8).
    """
    propuesta = proponer(ramo, aseguradora)
    return liquidar(
        Entrada(
            prima=prima,
            modo=modo,
            pct_iva=propuesta.pct_iva if pct_iva is None else pct_iva,
            aplica_iva=ramo.aplica_iva,
            gastos_expedicion=(
                propuesta.gastos_expedicion if gastos_expedicion is None else gastos_expedicion
            ),
            calcular_iva_gastos=ramo.calcular_iva_gastos,
            pct_comision=propuesta.pct_comision if pct_comision is None else pct_comision,
            pct_retencion=aseguradora.pct_retencion,
            pct_retencion_iva=aseguradora.pct_retencion_iva,
            pct_retencion_ica=aseguradora.pct_retencion_ica,
            valor_asegurado=CERO if valor_asegurado is None else valor_asegurado,
            pct_iva_comision=aseguradora.pct_iva,
            agencia_responsable_iva=settings.AGENCIA_RESPONSABLE_IVA,
        )
    )
