"""HU-036 D2 — comisión causada por lo pagado (función pura, sin base). Valores ficticios."""

from decimal import Decimal
from types import SimpleNamespace

import pytest

from apps.comisiones.causacion import (
    Causada,
    causada_por_cuota,
    comision_neta_de,
    proporcional,
)

D = Decimal


def poliza(total="1200000", bruta="150000", neta="120000"):
    return SimpleNamespace(total_pagar=D(total), valor_comision=D(bruta), comision_neta=D(neta))


@pytest.mark.parametrize(
    ("comision", "valor", "total", "esperado"),
    [
        ("100000", "50000", "1200000", "4167"),  # 4166,67 → sube
        ("100000", "6000", "1200000", "500"),  # exacto
        ("100", "6", "1200", "1"),  # 0,5 → sube (ROUND_HALF_UP)
        ("100000", "0", "1200000", "0"),
        ("100000", "-100000", "1200000", "-8333"),  # reverso de un detalle de giro
        ("100000", "50000", "0", "0"),  # sin total
    ],
)
def test_hu036_proporcional_al_peso(comision, valor, total, esperado):
    resultado = proporcional(D(comision), D(valor), D(total))
    assert resultado == D(esperado) and resultado.as_tuple().exponent == -2


def test_hu036_comision_neta_de_usa_la_neta_congelada():
    assert comision_neta_de(poliza(), D("120000")) == D("12000")


def test_hu036_causada_telescopica_suma_exacta_y_residuo_en_la_ultima():
    p = poliza(bruta="100000", neta="100000")
    pagado = [(n, 100 + n, D("100000")) for n in range(12, 0, -1)]  # el orden no importa

    causadas = causada_por_cuota(p, pagado)

    netas = [causadas[100 + n].neta for n in range(1, 13)]
    assert sum(netas) == D("100000")
    assert netas[:3] == [D("8333"), D("8334"), D("8333")]


def test_hu036_causada_bruta_retenciones_y_neta():
    causadas = causada_por_cuota(poliza(), [(1, 7, D("100000"))])
    assert causadas[7] == Causada(bruta=D("12500"), neta=D("10000"))
    assert causadas[7].retenciones == D("2500")


def test_hu036_causada_con_tope_en_el_total_y_sin_negativos():
    # Un anexo bajó el total: lo pagado de más no causa más que la comisión de la póliza.
    p = poliza(total="100000", bruta="10000", neta="8000")
    causadas = causada_por_cuota(p, [(1, 1, D("80000")), (2, 2, D("50000"))])
    assert (causadas[1].neta, causadas[2].neta) == (D("6400"), D("1600"))
    # Una cuota en cero entre dos pagadas no causa nada.
    ceros = causada_por_cuota(poliza(), [(1, 1, D("0")), (2, 2, D("100000"))])
    assert (ceros[1].neta, ceros[2].neta) == (D("0"), D("10000"))


def test_hu036_causada_sin_total_es_cero():
    causadas = causada_por_cuota(poliza(total="0"), [(1, 1, D("100000"))])
    assert causadas[1] == Causada(D("0"), D("0"))
