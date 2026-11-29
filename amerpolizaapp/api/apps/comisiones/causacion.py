"""Comisión de la agencia causada por lo pagado (HU-036 design D2; HU-035 D4).

No recalcula porcentajes ni retenciones: parte de los valores que la liquidación de HU-015 congeló
en la póliza (`valor_comision` bruta y `comision_neta`, ya descontadas las retenciones de la
aseguradora) y los reparte en proporción a lo pagado, con el mismo redondeo al peso (`al_peso`)::

    proporcional(c, v, total) = r(c × v / total)          (0 si la póliza no tiene total)

Por cuota (`causada_por_cuota`) la proporción es **acumulada** en el orden de las cuotas, con lo
pagado tope `total_pagar`::

    causada_k = r(c × P_k / total) − r(c × P_{k−1} / total)

así la suma de las cuotas es `r(c × pagado / total)` y la póliza pagada causa exactamente su
comisión: el residuo del redondeo cae en la última cuota pagada.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal

from apps.polizas.liquidacion import al_peso

CERO = Decimal("0.00")
CENTAVO = Decimal("0.01")


def proporcional(comision: Decimal, valor: Decimal, total: Decimal) -> Decimal:
    """`r(comision × valor / total)` con dos decimales; 0 sin total."""
    if not total:
        return CERO
    return al_peso(comision * valor / total).quantize(CENTAVO)


def comision_neta_de(poliza, valor: Decimal) -> Decimal:
    """Comisión neta de la agencia proporcional a `valor` de prima (giro neto de HU-035 D4)."""
    return proporcional(poliza.comision_neta, valor, poliza.total_pagar)


@dataclass(frozen=True)
class Causada:
    """Comisión causada por lo pagado de una cuota: bruta, retenciones y neta."""

    bruta: Decimal
    neta: Decimal

    @property
    def retenciones(self) -> Decimal:
        return self.bruta - self.neta


def causada_por_cuota(poliza, pagado: Iterable[tuple[int, int, Decimal]]) -> dict[int, Causada]:
    """`pagado`: `(numero, cuota_id, pagado que causa)` de cuotas de `poliza`. Devuelve la
    causada de cada cuota por id, acumulando en orden de número (D2)."""
    total = poliza.total_pagar
    resultado: dict[int, Causada] = {}
    acumulado = Decimal(0)
    bruta_antes = neta_antes = CERO
    for _numero, cuota_id, valor in sorted(pagado, key=lambda t: t[0]):
        acumulado += valor
        tope = min(max(acumulado, Decimal(0)), total) if total else Decimal(0)
        bruta = proporcional(poliza.valor_comision, tope, total)
        neta = proporcional(poliza.comision_neta, tope, total)
        resultado[cuota_id] = Causada(bruta=bruta - bruta_antes, neta=neta - neta_antes)
        bruta_antes, neta_antes = bruta, neta
    return resultado
