"""HU-018: comisión del vendedor por póliza (apps.comisiones.services, design D1–D6)."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError

from apps.catalogos.models import ComisionRamo
from apps.comisiones import services
from apps.comisiones.models import ComisionAnualVendedor, Vendedor
from apps.polizas import emision
from apps.polizas.models import Poliza
from apps.usuarios.models import Usuario

from .conftest import HOY

pytestmark = pytest.mark.usefixtures("hoy_fijo")

D = Decimal
B = Vendedor.BaseComision


@pytest.fixture
def poliza_con(crear_poliza, crear_vendedor):
    """Una póliza con prima neta 1.000.000, comisión de agencia 150.000 y neta 130.000."""

    def _crear(vendedor=None, **extra):
        valores = {"comision_neta": D("130000"), **extra}
        return crear_poliza(vendedor=vendedor, **valores)

    return _crear


# --- D2: base de cálculo (RN-1) -------------------------------------------------------------


@pytest.mark.parametrize(
    ("base", "esperado"),
    [
        (B.PRIMA_NETA, D("100000")),  # 10 % de 1.000.000
        (B.AGENCIA_SIN_DEDUCCIONES, D("15000")),  # 10 % de 150.000
        (B.AGENCIA_CON_DEDUCCIONES, D("13000")),  # 10 % de 130.000
    ],
)
def test_hu018_rn1_la_base_del_esquema(poliza_con, crear_vendedor, base, esperado):
    poliza = services.congelar(poliza_con(crear_vendedor(base_comision=base)))

    assert poliza.vendedor_base == base
    assert poliza.vendedor_valor_comision == esperado


def test_hu018_ca3_sin_vendedor_todo_en_cero(poliza_con):
    poliza = services.congelar(poliza_con())

    assert poliza.vendedor_base == ""
    assert poliza.vendedor_valor_comision == poliza.vendedor_total_pagar == 0
    datos = services.comision_de_poliza(poliza)
    assert datos["sin_vendedor"] is True and datos["vendedor"] is None
    assert datos["base_texto"] == ""


def test_hu018_ca2_agencia_que_factura_suma_iva(poliza_con, crear_vendedor, crear_sede):
    agencia = crear_vendedor(
        "Agencia",
        tipo_persona=Vendedor.TipoPersona.JURIDICA,
        tipo_documento=Vendedor.TipoDocumento.NIT,
        es_agencia=True,
        base_comision=B.PRIMA_NETA,
        pct_retencion=D("11"),
    )

    poliza = services.congelar(poliza_con(agencia))

    assert poliza.vendedor_valor_iva == D("19000")
    assert poliza.vendedor_neto == D("89000")
    assert poliza.vendedor_total_pagar == D("108000")


# --- D3: año de vigencia --------------------------------------------------------------------


def test_hu018_d3_el_porcentaje_del_anio_de_la_cadena(poliza_con, crear_vendedor):
    vendedor = crear_vendedor(base_comision=B.PRIMA_NETA, comisiones_por_anio=True)
    ComisionAnualVendedor.objects.create(vendedor=vendedor, anio=1, pct=D("12"))
    ComisionAnualVendedor.objects.create(vendedor=vendedor, anio=2, pct=D("8"))
    original = poliza_con(vendedor)
    renovacion = poliza_con(vendedor, poliza_origen=original, es_renovacion=True)
    tercera = poliza_con(vendedor, poliza_origen=renovacion, es_renovacion=True)

    assert [services.anio_de_vigencia(p) for p in (original, renovacion, tercera)] == [1, 2, 3]
    assert services.congelar(original).vendedor_pct_comision == D("12")
    assert services.congelar(renovacion).vendedor_pct_comision == D("8")
    assert services.congelar(tercera).vendedor_pct_comision == D("8")


def test_hu018_d3_una_cadena_con_ciclo_no_se_cuelga(poliza_con):
    a = poliza_con()
    b = poliza_con(poliza_origen=a)
    Poliza.objects.filter(pk=a.pk).update(poliza_origen=b)
    a.refresh_from_db()

    assert services.anio_de_vigencia(a) == 2


# --- D1 / CA-5: congelado -------------------------------------------------------------------


@pytest.fixture
def emitida(
    crear_usuario, crear_sede, crear_vendedor, crear_ramo, crear_aseguradora, crear_cliente_poliza
):
    """Una póliza emitida por el asistente con un vendedor al 30 % de la comisión de la agencia."""
    admin = crear_usuario(sede=crear_sede("Duitama"))
    vendedor = crear_vendedor(
        "Carlos", base_comision=B.AGENCIA_SIN_DEDUCCIONES, pct_comision=D("30")
    )
    ramo, aseguradora = crear_ramo(), crear_aseguradora(pct_iva=D("19"))
    ComisionRamo.objects.create(ramo=ramo, aseguradora=aseguradora, pct=D("20"))
    poliza = emision.crear_poliza(
        admin,
        {
            "numero": "COM-1",
            "cliente_id": crear_cliente_poliza().pk,
            "aseguradora_id": aseguradora.pk,
            "ramo_id": ramo.pk,
            "fecha_inicio": HOY,
            "fecha_fin": HOY + timedelta(days=365),
            "riesgo": "Riesgo",
            "prima_neta": D("1000000"),
            "vendedor_id": vendedor.pk,
            "fecha_expedicion": HOY,
        },
    )
    return admin, vendedor, poliza


def test_hu018_ca1_la_emision_congela_la_comision_del_vendedor(emitida):
    _, vendedor, poliza = emitida
    poliza.refresh_from_db()

    assert poliza.valor_comision == D("200000")
    assert poliza.vendedor_valor_comision == D("60000")  # 30 % de 200.000
    assert poliza.vendedor_anio == 1
    datos = services.comision_de_poliza(poliza)
    assert datos["vendedor"] == {"id": vendedor.pk, "nombre": "Carlos", "es_agencia": False}
    assert datos["agencia"]["valor_comision"] == D("200000")
    assert datos["base_texto"] == "Comisión agencia sin deducciones"
    assert datos["excede_agencia"] is False


def test_hu018_ca5_cambiar_el_esquema_no_toca_lo_emitido(emitida):
    admin, vendedor, poliza = emitida
    vendedor.pct_comision = D("50")
    vendedor.base_comision = B.PRIMA_NETA
    vendedor.save()

    poliza.refresh_from_db()
    assert services.comision_de_poliza(poliza)["valor_comision"] == D("60000")
    periodo = services.consulta_periodo(vendedor.pk, HOY, HOY)
    assert periodo["totales"]["valor_comision"] == D("60000")


def test_hu018_d5_avisa_si_supera_a_la_agencia(poliza_con, crear_vendedor):
    poliza = services.congelar(
        poliza_con(crear_vendedor(base_comision=B.PRIMA_NETA, pct_comision=D("20")))
    )

    assert services.comision_de_poliza(poliza)["excede_agencia"] is True


# --- CA-4 / RN-2: consulta por periodo ------------------------------------------------------


def test_hu018_ca4_por_fecha_de_expedicion_con_total(poliza_con, crear_vendedor):
    vendedor = crear_vendedor(base_comision=B.PRIMA_NETA, pct_comision=D("10"))
    otro = crear_vendedor("Otro")

    def con_expedicion(dias, v=vendedor):
        p = services.congelar(
            poliza_con(v, inicio=dias, fecha_expedicion=HOY + timedelta(days=dias))
        )
        p.save()
        return p

    antes = con_expedicion(-40)
    dentro = [con_expedicion(-30), con_expedicion(-10), con_expedicion(0)]
    con_expedicion(-10, otro)

    periodo = services.consulta_periodo(vendedor.pk, HOY - timedelta(days=30), HOY)

    assert [f["id"] for f in periodo["polizas"]] == [p.pk for p in dentro]
    assert antes.pk not in [f["id"] for f in periodo["polizas"]]
    assert periodo["cantidad"] == 3
    assert periodo["totales"]["valor_comision"] == D("300000")
    assert periodo["totales"]["neto"] == D("300000")
    assert periodo["vendedor"] == {"id": vendedor.pk, "nombre": vendedor.nombre}


def test_hu018_ca4_periodo_vacio_suma_cero(crear_vendedor):
    periodo = services.consulta_periodo(crear_vendedor().pk, HOY, HOY)

    assert periodo["polizas"] == [] and periodo["totales"]["valor_comision"] == 0


def test_hu018_ca4_rango_invertido(crear_vendedor):
    with pytest.raises(ValidationError) as error:
        services.consulta_periodo(crear_vendedor().pk, HOY, HOY - timedelta(days=1))

    assert error.value.message_dict == {"desde": [services.MENSAJE_PERIODO]}


# --- contrato -------------------------------------------------------------------------------


def test_hu018_endpoint_comision_de_la_poliza(cliente_admin, poliza_con, crear_vendedor):
    poliza = services.congelar(poliza_con(crear_vendedor("V", base_comision=B.PRIMA_NETA)))
    poliza.save()

    r = cliente_admin.get(f"/api/polizas/{poliza.pk}/comision")

    assert r.status_code == 200, r.content
    c = r.json()
    assert c["numero"] == poliza.numero
    assert D(c["valor_comision"]) == D("100000")
    assert c["vendedor"]["nombre"] == "V"
    assert cliente_admin.get("/api/polizas/999999/comision").status_code == 404


def test_hu018_endpoint_consulta_periodo(cliente_admin, poliza_con, crear_vendedor):
    vendedor = crear_vendedor("V", base_comision=B.PRIMA_NETA)
    services.congelar(
        poliza_con(vendedor, inicio=-5, fecha_expedicion=HOY - timedelta(days=5))
    ).save()
    url = f"/api/comisiones?vendedor={vendedor.pk}"

    r = cliente_admin.get(f"{url}&desde={HOY - timedelta(days=10)}&hasta={HOY}")

    assert r.status_code == 200, r.content
    assert r.json()["cantidad"] == 1
    assert D(r.json()["totales"]["valor_comision"]) == D("100000")
    assert (
        cliente_admin.get(f"{url}&desde={HOY}&hasta={HOY - timedelta(days=1)}").status_code == 422
    )
    assert (
        cliente_admin.get(f"/api/comisiones?vendedor=999999&desde={HOY}&hasta={HOY}").status_code
        == 404
    )


@pytest.mark.parametrize("rol", [Usuario.Rol.ASESOR, Usuario.Rol.COBROS, Usuario.Rol.RECEPCION])
def test_hu020_rn2_solo_con_comisiones_ver(rol, cliente_de, crear_usuario, poliza_con):
    otro = cliente_de(crear_usuario(correo="otro@amerseguros.com", rol=rol))
    poliza = poliza_con()

    assert otro.get(f"/api/polizas/{poliza.pk}/comision").status_code == 403
    assert otro.get(f"/api/comisiones?vendedor=1&desde={HOY}&hasta={HOY}").status_code == 403
