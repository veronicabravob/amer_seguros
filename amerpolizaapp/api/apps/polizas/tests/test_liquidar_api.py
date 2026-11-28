"""HU-015: `POST /api/polizas/liquidar` y la liquidación guardada en el detalle (design D9, D10)."""

from decimal import Decimal

import pytest

from apps.catalogos.models import ComisionRamo
from apps.polizas import services
from apps.polizas.liquidacion import liquidar_para
from apps.usuarios.models import Usuario

URL = "/api/polizas/liquidar"
D = Decimal


@pytest.fixture
def config(crear_ramo, crear_aseguradora):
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


def _cuerpo(config, **extra):
    ramo, aseguradora = config
    return {"ramo_id": ramo.pk, "aseguradora_id": aseguradora.pk, "prima": "1000000", **extra}


def test_hu015_liquida_sin_guardar_para_la_administradora(cliente_admin, config):
    r = cliente_admin.post(URL, _cuerpo(config))

    assert r.status_code == 200
    c = r.json()
    assert D(c["prima_neta"]) == D("1000000")
    assert D(c["iva_prima"]) == D("190000")
    assert D(c["iva_gastos"]) == D("8550")
    assert D(c["total_pagar"]) == D("1243550")
    assert D(c["valor_comision"]) == D("200000")
    assert D(c["comision_neta"]) == D("170360")  # 200.000 − 22.000 − 5.700 − 1.940
    assert c["modo"] == "neta"
    assert c["aplica_iva"] is True and c["calcular_iva_gastos"] is True
    assert c["base_comision"] == "prima_neta"


def test_hu015_ca1_modo_total(cliente_admin, config):
    c = cliente_admin.post(URL, _cuerpo(config, prima="14880000", modo="total")).json()

    assert D(c["prima_neta"]) + D(c["iva_prima"]) == D(c["prima_total"]) == D("14880000")


def test_hu015_la_administradora_ajusta_porcentajes_y_gastos(cliente_admin, config):
    cuerpo = _cuerpo(config, pct_comision="10", pct_iva="5", gastos_expedicion="0")
    c = cliente_admin.post(URL, cuerpo).json()

    assert D(c["pct_comision"]) == D("10")
    assert D(c["valor_comision"]) == D("100000")
    assert D(c["valor_iva"]) == D("50000")
    assert D(c["gastos_expedicion"]) == 0


def test_hu015_ca3_el_asesor_no_ve_ni_ajusta_la_comision(cliente_asesor, config):
    c = cliente_asesor.post(URL, _cuerpo(config, pct_comision="99")).json()

    for campo in services.CAMPOS_DE_COMISION:
        assert c[campo] is None
    assert D(c["total_pagar"]) == D("1243550")


def test_hu015_ca3_el_ajuste_del_asesor_se_ignora_en_el_calculo(usuario_asesor, config):
    calculo = services.calcular_liquidacion(
        usuario_asesor, _cuerpo(config, prima=D("1000000"), pct_comision=D("99"))
    )

    assert calculo.pct_comision == D("20")


@pytest.mark.parametrize("prima", ["0", "-1000"])
def test_hu015_ca7_prima_no_valida_responde_422(cliente_admin, config, prima):
    r = cliente_admin.post(URL, _cuerpo(config, prima=prima))

    assert r.status_code == 422
    assert r.json()["campo"] == "prima"
    assert r.json()["mensaje"] == "La prima debe ser mayor que cero"


def test_ramo_o_aseguradora_inexistentes_responden_422(cliente_admin, config):
    r = cliente_admin.post(URL, _cuerpo(config, ramo_id=999_999))
    assert r.status_code == 422 and r.json()["campo"] == "ramo_id"

    r = cliente_admin.post(URL, _cuerpo(config, aseguradora_id=999_999))
    assert r.status_code == 422 and r.json()["campo"] == "aseguradora_id"


def test_porcentaje_fuera_de_rango_es_entrada_invalida(cliente_admin, config):
    r = cliente_admin.post(URL, _cuerpo(config, pct_iva="120"))

    assert r.status_code == 422
    assert r.json()["codigo"] == "entrada_invalida"


def test_sin_sesion_401_y_cobros_403(cliente_api, cliente_de, crear_usuario, config):
    assert cliente_api.post(URL, _cuerpo(config)).status_code == 401
    cobros = crear_usuario(correo="cobros@amerseguros.com", rol=Usuario.Rol.COBROS)

    assert cliente_de(cobros).post(URL, _cuerpo(config)).status_code == 403


# --- liquidación guardada (RN-3, D10) --------------------------------------------------------


def test_hu015_rn3_el_detalle_muestra_lo_guardado_aunque_cambie_el_ramo(
    usuario_admin, config, crear_poliza, hoy_fijo
):
    ramo, aseguradora = config
    calculo = liquidar_para(ramo, aseguradora, D("1000000"))
    poliza = crear_poliza(ramo=ramo, aseguradora=aseguradora, **calculo.campos_poliza())
    ComisionRamo.objects.filter(ramo=ramo).update(pct=D("35"))
    aseguradora.pct_retencion = D("0")
    aseguradora.save()

    liq = services.detalle(usuario_admin, poliza.pk)["liquidacion"]

    assert liq["pct_comision"] == D("20")
    assert liq["valor_comision"] == D("200000")
    assert liq["valor_retencion"] == D("22000")
    assert liq["comision_neta"] == D("170360")
    assert liq["iva_prima"] == D("190000")
    assert liq["iva_gastos"] == D("8550")


def test_hu015_el_detalle_oculta_retenciones_sin_comisiones_ver(
    usuario_asesor, config, crear_poliza, hoy_fijo
):
    ramo, aseguradora = config
    poliza = crear_poliza(ramo=ramo, aseguradora=aseguradora, sede=usuario_asesor.sede)

    liq = services.detalle(usuario_asesor, poliza.pk)["liquidacion"]

    for campo in services.CAMPOS_DE_COMISION:
        assert liq[campo] is None
    assert liq["prima_neta"] == D("1000000")
