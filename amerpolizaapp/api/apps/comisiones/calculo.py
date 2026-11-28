"""Comisión del vendedor de una póliza (HU-018, design D2). Función pura: no lee la base.

Con `b` el valor de la base elegida en el esquema del vendedor (HU-017 D4) y `c = b × %/100`
exacta::

    comisión bruta = r(c)
    retención      = r(c × %retención / 100)
    ReteICA        = r(c × %ICA / 100)
    neto           = máx(0, bruta − retención − ReteICA)
    IVA            = r(c × %IVA / 100) sólo si el vendedor es agencia (factura); si no, 0
    total a pagar  = neto + IVA

`r` redondea al peso con `ROUND_HALF_UP` (el mismo `al_peso` de HU-015).
"""

from dataclasses import asdict, dataclass
from decimal import Decimal

from apps.polizas.liquidacion import CERO, CIEN, al_peso


@dataclass(frozen=True)
class EntradaVendedor:
    valor_base: Decimal
    pct_comision: Decimal = CERO
    pct_retencion: Decimal = CERO
    pct_retencion_ica: Decimal = CERO
    pct_iva: Decimal = CERO
    factura_iva: bool = False


@dataclass(frozen=True)
class ComisionVendedor:
    valor_base: Decimal
    pct_comision: Decimal
    valor_comision: Decimal
    pct_retencion: Decimal
    valor_retencion: Decimal
    pct_retencion_ica: Decimal
    valor_retencion_ica: Decimal
    pct_iva: Decimal
    valor_iva: Decimal
    neto: Decimal
    total_pagar: Decimal

    def como_dict(self) -> dict:
        return asdict(self)


def liquidar_vendedor(entrada: EntradaVendedor) -> ComisionVendedor:
    c = entrada.valor_base * entrada.pct_comision / CIEN  # exacta: base de retenciones e IVA
    bruta = al_peso(c)
    retencion = al_peso(c * entrada.pct_retencion / CIEN)
    ica = al_peso(c * entrada.pct_retencion_ica / CIEN)
    neto = max(CERO, bruta - retencion - ica)
    pct_iva = entrada.pct_iva if entrada.factura_iva else CERO
    iva = al_peso(c * pct_iva / CIEN)
    return ComisionVendedor(
        valor_base=al_peso(entrada.valor_base),
        pct_comision=entrada.pct_comision,
        valor_comision=bruta,
        pct_retencion=entrada.pct_retencion,
        valor_retencion=retencion,
        pct_retencion_ica=entrada.pct_retencion_ica,
        valor_retencion_ica=ica,
        pct_iva=pct_iva,
        valor_iva=iva,
        neto=neto,
        total_pagar=neto + iva,
    )


SIN_VENDEDOR = liquidar_vendedor(EntradaVendedor(valor_base=CERO))
