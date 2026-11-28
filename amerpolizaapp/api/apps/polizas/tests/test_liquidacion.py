"""HU-015: liquidación de la póliza (design D1–D8). 100 % de ramas exigido por la skill."""

from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError

from apps.catalogos.models import ComisionRamo
from apps.polizas.liquidacion import (
    MENSAJE_PORCENTAJE,
    MENSAJE_PRIMA_NO_VALIDA,
    MENSAJE_RETENCIONES,
    Entrada,
    al_peso,
    liquidar,
    liquidar_para,
    proponer,
)

D = Decimal


def _liq(**datos):
    return liquidar(Entrada(**{"prima": D("1000000"), "pct_iva": D("19"), **datos}))


# --- CA-1: descomposición de la prima -------------------------------------------------------


def test_hu015_ca1_desde_la_prima_total_neta_mas_iva_es_el_total():
    liq = _liq(prima=D("14880000"), modo="total")

    assert liq.prima_neta == D("12504202")
    assert liq.iva_prima == D("2375798")
    assert liq.prima_neta + liq.iva_prima == liq.prima_total == D("14880000")


def test_hu015_ca1_desde_la_prima_neta_calcula_iva_y_total():
    liq = _liq()

    assert (liq.prima_neta, liq.iva_prima, liq.prima_total) == (
        D("1000000"),
        D("190000"),
        D("1190000"),
    )
    assert liq.total_pagar == D("1190000")


@pytest.mark.parametrize("total", ["1", "2", "119", "999999", "14880000", "12345678.49"])
def test_hu015_rn2_la_igualdad_neta_mas_iva_se_conserva_tras_redondear(total):
    liq = _liq(prima=D(total), modo="total")

    assert liq.prima_neta + liq.iva_prima == liq.prima_total
    assert liq.total_pagar == liq.prima_neta + liq.gastos_expedicion + liq.valor_iva


def test_hu015_rn2_un_valor_terminado_en_medio_peso_sube():
    # 50 × 19 % = 9,5 → 10; 2,5 → 3 (ROUND_HALF_UP, no el redondeo bancario).
    assert _liq(prima=D("50")).iva_prima == D("10")
    assert al_peso(D("2.5")) == D("3")
    assert al_peso(D("3.5")) == D("4")
    assert al_peso(D("2.49")) == D("2")


def test_hu015_rn2_la_prima_capturada_con_centavos_se_lleva_al_peso():
    liq = _liq(prima=D("1000.50"))

    assert liq.prima_neta == D("1001")


def test_hu015_prima_minima_de_un_peso():
    liq = _liq(prima=D("1"), modo="total")

    assert liq.prima_neta == D("1")
    assert liq.iva_prima == D("0")


# --- CA-2: ramo sin IVA ---------------------------------------------------------------------


def test_hu015_ca2_ramo_sin_iva_deja_prima_neta_igual_al_total():
    liq = _liq(prima=D("18600000"), modo="total", aplica_iva=False, gastos_expedicion=D("35000"))

    assert liq.pct_iva == 0
    assert liq.valor_iva == 0
    assert liq.prima_neta == liq.prima_total == D("18600000")
    assert liq.total_pagar == D("18635000")


def test_hu015_ca2_iva_cero_por_porcentaje():
    liq = _liq(pct_iva=D("0"), calcular_iva_gastos=True, gastos_expedicion=D("1000"))

    assert liq.valor_iva == 0
    assert liq.iva_gastos == 0


# --- CA-3: comisión -------------------------------------------------------------------------


def test_hu015_ca3_comision_sobre_la_prima_neta_sin_gastos_ni_iva():
    liq = _liq(pct_comision=D("20"), gastos_expedicion=D("45000"), calcular_iva_gastos=True)

    assert liq.valor_comision == D("200000")
    assert liq.comision_neta == D("200000")


def test_hu015_ca3_comision_con_decimales_se_redondea_al_peso():
    liq = _liq(prima=D("1234567"), pct_comision=D("12.5"))

    assert liq.valor_comision == D("154321")  # 154 320,875 → 154 321


# --- CA-4: gastos ---------------------------------------------------------------------------


def test_hu015_ca4_con_la_marca_el_iva_de_los_gastos_se_suma_al_total():
    liq = _liq(gastos_expedicion=D("45000"), calcular_iva_gastos=True)

    assert liq.iva_gastos == D("8550")
    assert liq.valor_iva == D("198550")
    assert liq.total_pagar == D("1000000") + D("45000") + D("198550")


def test_hu015_ca4_sin_la_marca_los_gastos_no_llevan_iva():
    liq = _liq(gastos_expedicion=D("45000"))

    assert liq.iva_gastos == 0
    assert liq.total_pagar == D("1235000")


# --- CA-5: retenciones ----------------------------------------------------------------------


def test_hu015_ca5_retenciones_combinadas_y_comision_neta():
    liq = _liq(
        pct_comision=D("20"),
        pct_retencion=D("11"),
        pct_retencion_iva=D("15"),
        pct_retencion_ica=D("0.97"),
    )

    # ReteIVA sobre el IVA de la comisión: 200.000 × 19 % × 15 % = 5.700.
    assert (liq.valor_retencion, liq.valor_retencion_iva, liq.valor_retencion_ica) == (
        D("22000"),
        D("5700"),
        D("1940"),
    )
    assert liq.comision_neta == D("170360")


def test_hu015_ca5_reteiva_se_calcula_sobre_el_iva_de_la_comision_y_no_sobre_la_comision():
    liq = _liq(pct_comision=D("10"), pct_retencion_iva=D("15"))  # c = 100.000

    assert liq.valor_retencion_iva == al_peso(D("100000") * D("0.19") * D("0.15")) == D("2850")
    assert liq.valor_retencion_iva != D("15000")


def test_hu015_ca5_reteiva_usa_el_iva_configurado_y_no_un_19_fijo():
    liq = _liq(pct_comision=D("10"), pct_retencion_iva=D("15"), pct_iva_comision=D("16"))

    assert liq.valor_retencion_iva == D("2400")  # 100.000 × 16 % × 15 %


def test_hu015_ca5_reteiva_redondea_al_peso_desde_el_valor_exacto():
    # c exacta = 33.333,33…; IVA 19 % × ReteIVA 15 % = 949,99… → 950.
    liq = _liq(prima=D("333333.33"), pct_comision=D("10"), pct_retencion_iva=D("15"))

    assert liq.valor_retencion_iva == D("950")


def test_hu015_ca5_agencia_no_responsable_de_iva_no_tiene_reteiva():
    liq = _liq(
        pct_comision=D("20"),
        pct_retencion=D("11"),
        pct_retencion_iva=D("15"),
        pct_retencion_ica=D("0.97"),
        agencia_responsable_iva=False,
    )

    assert liq.valor_retencion_iva == 0
    assert liq.pct_retencion_iva == 0
    assert liq.comision_neta == D("176060")  # 200.000 − 22.000 − 1.940


def test_hu015_ca5_iva_de_comision_fuera_de_rango_se_rechaza():
    with pytest.raises(ValidationError) as error:
        _liq(pct_iva_comision=D("101"))

    assert error.value.message_dict == {"pct_iva_comision": [MENSAJE_PORCENTAJE]}


def test_hu015_ca5_las_retenciones_se_calculan_sobre_la_comision_exacta():
    # Comisión exacta 0,5 → 1 peso; 50 % de retención sobre 0,5 = 0,25 → 0 (no 50 % de 1).
    liq = _liq(prima=D("5"), pct_iva=D("0"), pct_comision=D("10"), pct_retencion=D("50"))

    assert liq.valor_comision == D("1")
    assert liq.valor_retencion == D("0")
    assert liq.comision_neta == D("1")


def test_hu015_ca5_la_comision_neta_nunca_es_negativa():
    # Comisión exacta 1,5 → 2; tres retenciones de 33,34 % redondean hacia arriba.
    liq = _liq(
        prima=D("15"),
        pct_iva=D("0"),
        pct_comision=D("10"),
        pct_retencion=D("50"),
        pct_retencion_iva=D("50"),
        pct_iva_comision=D("100"),  # el IVA de la comisión es toda la comisión
    )

    assert liq.valor_retencion + liq.valor_retencion_iva == D("2")
    assert liq.comision_neta == 0


def test_hu015_ca5_comision_neta_tope_en_cero():
    liq = _liq(
        prima=D("7"),
        pct_iva=D("0"),
        pct_comision=D("50"),  # 3,5 → 4
        pct_retencion=D("33.34"),  # 1,1669 → 1
        pct_retencion_iva=D("33.33"),  # 1,16655 → 1
        pct_retencion_ica=D("33.33"),
        pct_iva_comision=D("100"),
    )
    assert liq.comision_neta == D("1")

    # Comisión exacta 2,4 → 2; tres retenciones de 21 % (0,504 → 1) suman 3: tope en 0.
    liq = _liq(
        prima=D("24"),
        pct_iva=D("0"),
        pct_comision=D("10"),
        pct_retencion=D("21"),
        pct_retencion_iva=D("21"),
        pct_retencion_ica=D("21"),
        pct_iva_comision=D("100"),
    )
    assert liq.valor_comision == D("2")
    assert liq.comision_neta == D("0")


def test_hu015_ca5_retenciones_que_suman_mas_de_cien_se_rechazan():
    with pytest.raises(ValidationError) as error:
        _liq(pct_retencion=D("60"), pct_retencion_ica=D("41"))

    assert error.value.message_dict == {"pct_retencion": [MENSAJE_RETENCIONES]}


def test_hu015_ca5_la_reteiva_pesa_segun_el_iva_al_sumar_las_retenciones():
    # 60 % + 100 % × 19 % = 79 %: no supera 100 aunque los porcentajes sumen 160.
    liq = _liq(pct_comision=D("10"), pct_retencion=D("60"), pct_retencion_iva=D("100"))

    assert liq.comision_neta == D("100000") - D("60000") - D("19000")


# --- CA-7: prima no válida y demás entradas -------------------------------------------------


@pytest.mark.parametrize("prima", ["0", "-1000"])
def test_hu015_ca7_prima_cero_o_negativa_se_rechaza(prima):
    with pytest.raises(ValidationError) as error:
        _liq(prima=D(prima))

    assert error.value.message_dict == {"prima": [MENSAJE_PRIMA_NO_VALIDA]}


def test_hu015_ca7_prima_nula_se_rechaza():
    with pytest.raises(ValidationError):
        _liq(prima=None)


def test_hu015_montos_negativos_y_porcentajes_fuera_de_rango_se_rechazan():
    with pytest.raises(ValidationError) as error:
        _liq(gastos_expedicion=D("-1"), valor_asegurado=D("-1"), pct_iva=D("101"))

    errores = error.value.message_dict
    assert set(errores) == {"gastos_expedicion", "valor_asegurado", "pct_iva"}
    assert errores["pct_iva"] == [MENSAJE_PORCENTAJE]


def test_hu015_retencion_fuera_de_rango_no_suma_otro_error():
    with pytest.raises(ValidationError) as error:
        _liq(pct_retencion=D("150"))

    assert error.value.message_dict == {"pct_retencion": [MENSAJE_PORCENTAJE]}


def test_hu015_valor_asegurado_es_dato_de_entrada():
    assert _liq(valor_asegurado=D("595200000")).valor_asegurado == D("595200000")


def test_hu015_rn3_campos_poliza_sin_los_iva_derivados():
    campos = _liq().campos_poliza()

    assert "iva_prima" not in campos and "iva_gastos" not in campos
    assert campos["comision_neta"] == 0


# --- propuesta desde ramo y aseguradora (HU-014 RN-4) ----------------------------------------


@pytest.fixture
def ramo_con_comision(crear_ramo, crear_aseguradora):
    ramo = crear_ramo(calcular_iva_gastos=True)
    aseguradora = crear_aseguradora(
        pct_iva=D("19"),
        pct_retencion=D("11"),
        pct_retencion_iva=D("15"),
        pct_retencion_ica=D("0.97"),
    )
    ComisionRamo.objects.create(
        ramo=ramo, aseguradora=aseguradora, pct=D("20"), gastos_defecto=D("45000")
    )
    return ramo, aseguradora


def test_propone_iva_de_la_aseguradora_comision_y_gastos_del_ramo(ramo_con_comision):
    propuesta = proponer(*ramo_con_comision)

    assert (propuesta.pct_iva, propuesta.pct_comision, propuesta.gastos_expedicion) == (
        D("19"),
        D("20"),
        D("45000"),
    )


def test_sin_asociacion_propone_comision_y_gastos_en_cero(crear_ramo, crear_aseguradora):
    propuesta = proponer(crear_ramo(aplica_iva=False), crear_aseguradora())

    assert propuesta.pct_iva == 0
    assert propuesta.pct_comision == 0
    assert propuesta.gastos_expedicion == 0


def test_liquidar_para_usa_la_configuracion(ramo_con_comision):
    liq = liquidar_para(*ramo_con_comision, D("1000000"))

    assert liq.iva_gastos == D("8550")
    assert liq.valor_comision == D("200000")
    assert liq.valor_retencion_iva == D("5700")
    assert liq.comision_neta == D("170360")
    assert liq.valor_asegurado == 0


def test_liquidar_para_reteiva_con_el_iva_de_la_aseguradora_aunque_el_ramo_este_exento(
    ramo_con_comision,
):
    ramo, aseguradora = ramo_con_comision
    ramo.aplica_iva = False

    liq = liquidar_para(ramo, aseguradora, D("1000000"))

    assert liq.pct_iva == 0
    assert liq.valor_retencion_iva == D("5700")


def test_liquidar_para_lee_agencia_responsable_iva_de_settings(ramo_con_comision, settings):
    settings.AGENCIA_RESPONSABLE_IVA = False

    liq = liquidar_para(*ramo_con_comision, D("1000000"))

    assert liq.valor_retencion_iva == 0
    assert liq.comision_neta == D("176060")


def test_liquidar_para_respeta_los_ajustes(ramo_con_comision):
    liq = liquidar_para(
        *ramo_con_comision,
        D("1190000"),
        modo="total",
        gastos_expedicion=D("0"),
        pct_iva=D("19"),
        pct_comision=D("10"),
        valor_asegurado=D("5000000"),
    )

    assert liq.prima_neta == D("1000000")
    assert liq.gastos_expedicion == 0
    assert liq.valor_comision == D("100000")
    assert liq.valor_asegurado == D("5000000")


def test_hu015_ca2_ramo_sin_iva_ignora_el_porcentaje_enviado(ramo_con_comision):
    ramo, aseguradora = ramo_con_comision
    ramo.aplica_iva = False

    liq = liquidar_para(ramo, aseguradora, D("1000000"), pct_iva=D("19"))

    assert liq.pct_iva == 0
    assert liq.valor_iva == 0
