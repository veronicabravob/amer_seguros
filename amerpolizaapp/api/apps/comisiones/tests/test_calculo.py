"""HU-018 D2: cálculo puro de la comisión del vendedor. 100 % de ramas (skill de pruebas)."""

from decimal import Decimal

import pytest

from apps.comisiones.calculo import SIN_VENDEDOR, EntradaVendedor, liquidar_vendedor

D = Decimal


def test_hu018_ca1_comision_sobre_la_base():
    calculo = liquidar_vendedor(EntradaVendedor(valor_base=D("250000"), pct_comision=D("30")))

    assert calculo.valor_comision == D("75000")
    assert calculo.neto == calculo.total_pagar == D("75000")


def test_hu018_ca2_retencion_e_ica_sobre_la_bruta_y_neto():
    calculo = liquidar_vendedor(
        EntradaVendedor(
            valor_base=D("1000000"),
            pct_comision=D("10"),
            pct_retencion=D("10"),
            pct_retencion_ica=D("0.97"),
        )
    )

    assert (calculo.valor_comision, calculo.valor_retencion, calculo.valor_retencion_ica) == (
        D("100000"),
        D("10000"),
        D("970"),
    )
    assert calculo.neto == D("89030")
    assert calculo.valor_iva == 0 and calculo.total_pagar == D("89030")


def test_hu018_ca2_el_iva_solo_se_suma_si_el_vendedor_factura():
    sin = liquidar_vendedor(
        EntradaVendedor(valor_base=D("100000"), pct_comision=D("10"), pct_iva=D("19"))
    )
    con = liquidar_vendedor(
        EntradaVendedor(
            valor_base=D("100000"), pct_comision=D("10"), pct_iva=D("19"), factura_iva=True
        )
    )

    assert (sin.pct_iva, sin.valor_iva, sin.total_pagar) == (0, 0, D("10000"))
    assert (con.pct_iva, con.valor_iva, con.total_pagar) == (D("19"), D("1900"), D("11900"))


def test_hu018_redondeo_desde_el_valor_exacto():
    # c = 3,5 → 4; retención 50 % de 3,5 = 1,75 → 2 (no 50 % de 4 = 2 por casualidad: 1,5 → 2)
    calculo = liquidar_vendedor(
        EntradaVendedor(valor_base=D("35"), pct_comision=D("10"), pct_retencion=D("50"))
    )

    assert (calculo.valor_comision, calculo.valor_retencion, calculo.neto) == (
        D("4"),
        D("2"),
        D("2"),
    )


def test_hu018_el_neto_nunca_es_negativo():
    # c = 2,4 → 2; retención 60 % = 1,44 → 1; ICA 60 % → 1: 2 − 2 = 0, y con más, tope en 0.
    calculo = liquidar_vendedor(
        EntradaVendedor(
            valor_base=D("24"),
            pct_comision=D("10"),
            pct_retencion=D("70"),
            pct_retencion_ica=D("70"),
        )
    )

    assert calculo.valor_retencion + calculo.valor_retencion_ica == D("4")
    assert calculo.neto == 0


@pytest.mark.parametrize("base", ["0", "0.4"])
def test_hu018_base_cero_o_menor_a_medio_peso(base):
    calculo = liquidar_vendedor(EntradaVendedor(valor_base=D(base), pct_comision=D("100")))

    assert calculo.valor_comision == 0
    assert calculo.neto == 0


def test_hu018_ca3_sin_vendedor_todo_en_cero():
    assert all(valor == 0 for valor in SIN_VENDEDOR.como_dict().values())


def test_hu018_valor_maximo():
    calculo = liquidar_vendedor(
        EntradaVendedor(valor_base=D("999999999999.99"), pct_comision=D("100"))
    )

    assert calculo.valor_comision == D("1000000000000")
