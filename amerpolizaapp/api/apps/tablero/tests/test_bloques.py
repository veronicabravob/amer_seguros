"""HU-038 — producción, renovaciones, cartera por edades, composición, «Para hoy» y endpoint."""

from datetime import date, timedelta
from decimal import Decimal

import pytest

from apps.polizas import cobros
from apps.polizas.models import Cuota, Poliza
from apps.tablero import services
from apps.usuarios.models import Usuario

from .conftest import HOY, dias, gestionar

pytestmark = pytest.mark.usefixtures("hoy_fijo")

D = Decimal
URL = "/api/dashboard/resumen"


# --- producción (D3) ------------------------------------------------------------------------


def test_produccion_doce_meses_con_ceros_y_el_actual_al_final(admin, emitida):
    emitida(0, prima_total=D("3000000"), valor_comision=D("300000"))
    emitida(-1, prima_total=D("1000000"), valor_comision=D("100000"))
    emitida(dias(date(2026, 4, 2)), prima_total=D("2000000"), valor_comision=D("250000"))
    emitida(dias(date(2025, 7, 1)), prima_total=D("8000000"))  # primer mes de la serie
    emitida(dias(date(2025, 6, 30)), prima_total=D("8000000"))  # fuera de la serie
    emitida(0, prima_total=D("9000000"), estado=Poliza.Estado.CANCELADA)
    datos = services.resumen(admin)["produccion"]
    serie = datos["serie"]
    assert [m["mes"] for m in (serie[0], serie[-1])] == ["2025-07", "2026-06"]
    assert len(serie) == 12
    junio, abril, mayo = serie[-1], serie[-3], serie[-2]
    assert junio == {
        "mes": "2026-06",
        "etiqueta": "Jun",
        "polizas": 2,
        "renovaciones": 0,
        "prima": D("4000000.00"),
        "comision": D("400000.00"),
        "actual": True,
    }
    assert abril["prima"] == D("2000000.00") and abril["comision"] == D("250000.00")
    assert mayo["polizas"] == 0 and mayo["prima"] == D("0.00")
    assert serie[0]["prima"] == D("8000000.00")
    assert sum(m["actual"] for m in serie) == 1
    assert datos["prima_total"] == D("14000000.00")


def test_produccion_cuenta_las_renovaciones_del_mes(admin, crear_poliza, emitida):
    origen = crear_poliza(inicio=-355, fin=10, estado=Poliza.Estado.RENOVADA)
    emitida(0, es_renovacion=True, poliza_origen=origen)
    actual = services.resumen(admin)["produccion"]["serie"][-1]
    assert actual["polizas"] == 1 and actual["renovaciones"] == 1


def test_como_fecha_acepta_datetime():
    from datetime import datetime

    assert services._como_fecha(datetime(2026, 6, 1, 0, 0)) == date(2026, 6, 1)
    assert services._como_fecha(date(2026, 6, 1)) == date(2026, 6, 1)


# --- renovaciones (D4) ----------------------------------------------------------------------


def test_ventanas_de_renovacion_a_30_60_y_90_dias(admin, crear_poliza):
    crear_poliza(inicio=-355, fin=10, prima_total=D("1000000"))
    crear_poliza(inicio=-355, fin=30, prima_total=D("1000000"))
    crear_poliza(inicio=-320, fin=45, prima_total=D("2000000"))
    crear_poliza(inicio=-280, fin=80, prima_total=D("3000000"))
    crear_poliza(inicio=-270, fin=91)  # fuera
    crear_poliza(inicio=-355, fin=10, renovable=False)  # no renovable: no aparece
    crear_poliza(inicio=-355, fin=10, estado=Poliza.Estado.RENOVADA)
    ventanas = services.resumen(admin)["renovaciones"]["ventanas"]
    assert ventanas == [
        {"desde": 0, "hasta": 30, "polizas": 2, "prima": D("2000000.00")},
        {"desde": 31, "hasta": 60, "polizas": 1, "prima": D("2000000.00")},
        {"desde": 61, "hasta": 90, "polizas": 1, "prima": D("3000000.00")},
    ]


def test_resultado_de_los_vencimientos_de_los_ultimos_90_dias(admin, crear_poliza):
    crear_poliza(inicio=-400, fin=-20, estado=Poliza.Estado.RENOVADA)
    crear_poliza(inicio=-400, fin=-1)  # sin renovar
    crear_poliza(inicio=-400, fin=-90, renovable=False)  # no renovable, en el borde
    crear_poliza(inicio=-400, fin=-91, estado=Poliza.Estado.RENOVADA)  # fuera de la ventana
    crear_poliza(inicio=-400, fin=-10, estado=Poliza.Estado.CANCELADA)  # no cuenta
    crear_poliza(inicio=-300, fin=0)  # vence hoy: aún no es resultado
    resultado = services.resumen(admin)["renovaciones"]["resultado"]
    assert resultado == {
        "dias": 90,
        "renovadas": 1,
        "sin_renovar": 1,
        "no_renovables": 1,
        "porcentaje_renovado": 33.3,
    }


def test_sin_vencimientos_no_hay_porcentaje(admin):
    assert services.resumen(admin)["renovaciones"]["resultado"]["porcentaje_renovado"] is None


# --- cartera por edades (D5) ----------------------------------------------------------------


def test_cartera_por_edades_reparte_el_saldo_por_dias_de_mora(admin, crear_poliza):
    poliza = crear_poliza(inicio=-200, fin=165)
    for numero, (vence, valor) in enumerate(
        [
            (0, "100000"),
            (1, "100000"),
            (-1, "200000"),
            (-30, "300000"),
            (-31, "400000"),
            (-60, "500000"),
            (-61, "600000"),
            (-90, "700000"),
        ],
        start=1,
    ):
        Cuota.objects.create(
            poliza=poliza,
            numero=numero,
            fecha_vencimiento=HOY + timedelta(days=vence),
            valor=D(valor),
        )
    cartera = services.resumen(admin)["cartera"]
    tramos = {t["clave"]: (t["cuotas"], t["saldo"]) for t in cartera["tramos"]}
    assert tramos == {
        "al_dia": (2, D("200000.00")),
        "d1_30": (2, D("500000.00")),
        "d31_60": (2, D("900000.00")),
        "d60": (2, D("1300000.00")),
    }
    assert cartera["saldo"] == D("2900000.00")
    assert [t["etiqueta"] for t in cartera["tramos"]] == [
        "Al día",
        "1–30 días",
        "31–60 días",
        "Más de 60 días",
    ]
    assert round(sum(t["porcentaje"] for t in cartera["tramos"])) == 100


def test_cartera_vacia_da_porcentajes_en_cero(admin):
    cartera = services.resumen(admin)["cartera"]
    assert cartera["saldo"] == D("0")
    assert all(t["porcentaje"] == 0 for t in cartera["tramos"])


def test_la_cartera_del_asesor_es_la_de_sus_polizas(asesor, admin, crear_poliza):
    propia = crear_poliza(asesor=asesor)
    ajena = crear_poliza(asesor=admin)
    for poliza in (propia, ajena):
        Cuota.objects.create(poliza=poliza, numero=1, fecha_vencimiento=HOY, valor=D("100"))
    assert services.resumen(asesor)["cartera"]["saldo"] == D("100.00")
    assert services.resumen(admin)["cartera"]["saldo"] == D("200.00")


# --- composición (D6) -----------------------------------------------------------------------


def test_composicion_cinco_aseguradoras_y_otros(admin, crear_poliza, crear_aseguradora):
    primas = [7, 6, 5, 4, 3, 2, 1]
    for indice, millones in enumerate(primas):
        aseguradora = crear_aseguradora(f"Aseguradora {chr(65 + indice)}", nit=f"9000{indice}")
        crear_poliza(
            fin=200,
            aseguradora=aseguradora,
            prima_total=D(millones * 1_000_000),
            valor_comision=D(millones * 100_000),
        )
    crear_poliza(fin=-3, prima_total=D("50000000"))  # vencida: fuera de la cartera vigente
    grupos = services.resumen(admin)["composicion"]["aseguradoras"]
    assert [g["nombre"] for g in grupos] == [
        "Aseguradora A",
        "Aseguradora B",
        "Aseguradora C",
        "Aseguradora D",
        "Aseguradora E",
        "Otros",
    ]
    otros = grupos[-1]
    assert otros["otros"] == 2 and otros["polizas"] == 2
    assert otros["prima"] == D("3000000.00") and otros["comision"] == D("300000.00")
    assert grupos[0]["porcentaje"] == 25.0
    assert round(sum(g["porcentaje"] for g in grupos)) == 100


def test_composicion_con_seis_grupos_no_los_junta(admin, crear_poliza, crear_aseguradora):
    for indice in range(6):
        crear_poliza(fin=200, aseguradora=crear_aseguradora(f"A{indice}", nit=f"8000{indice}"))
    grupos = services.resumen(admin)["composicion"]["aseguradoras"]
    assert len(grupos) == 6 and all(g["otros"] == 0 for g in grupos)


def test_composicion_por_ramo_con_empates_por_nombre(admin, crear_poliza, crear_ramo):
    crear_poliza(fin=200, ramo=crear_ramo("Vida Grupo", "Vida"))
    crear_poliza(fin=200, ramo=crear_ramo("Hogar", "Hogar"))
    nombres = [g["nombre"] for g in services.resumen(admin)["composicion"]["ramos"]]
    assert nombres == ["Hogar", "Vida Grupo"]


def test_composicion_por_vendedor_solo_para_la_agencia(admin, asesor, crear_poliza, crear_vendedor):
    vendedor = crear_vendedor("Agencia Norte")
    crear_poliza(fin=200, vendedor=vendedor, asesor=asesor)
    crear_poliza(fin=200, asesor=asesor)
    vendedores = services.resumen(admin)["composicion"]["vendedores"]
    assert {g["nombre"] for g in vendedores} == {"Agencia Norte", "Sin vendedor"}
    assert services.resumen(asesor)["composicion"]["vendedores"] is None


# --- «Para hoy» (D7) ------------------------------------------------------------------------


def test_para_hoy_cuenta_vencidas_y_por_vencer(admin, crear_poliza):
    crear_poliza(inicio=-400, fin=-40)
    crear_poliza(inicio=-400, fin=-1)
    crear_poliza(fin=0)
    crear_poliza(fin=30)
    crear_poliza(fin=31)
    crear_poliza(fin=10, estado=Poliza.Estado.RENOVADA)  # renovada: sale de los conteos
    crear_poliza(fin=-10, estado=Poliza.Estado.CANCELADA)
    para_hoy = services.resumen(admin)["para_hoy"]
    assert para_hoy["vencidas"] == 2
    assert para_hoy["por_vencer"] == 2


def test_para_hoy_compromisos_de_cobro_los_tres_mas_antiguos(admin, cobrador, crear_poliza):
    polizas = [crear_poliza(numero=f"COB-{n}", fin=200) for n in range(5)]
    for atraso, poliza in zip([4, 0, 2, 1, 3], polizas, strict=True):
        gestionar(cobrador, poliza, HOY - timedelta(days=atraso))
    crear_poliza(numero="LUEGO", fin=200)
    gestionar(cobrador, Poliza.objects.get(numero="LUEGO"), HOY + timedelta(days=2))
    cobros.registrar_pago(cobrador, polizas[0].pk, {"valor": D("190000"), "fecha": HOY})
    compromisos = services.resumen(admin)["para_hoy"]["compromisos"]
    assert compromisos["total"] == 5
    assert [e["numero"] for e in compromisos["elementos"]] == ["COB-0", "COB-4", "COB-2"]
    primero = compromisos["elementos"][0]
    assert primero["saldo"] == D("1000000.00")
    assert primero["fecha"] == HOY - timedelta(days=4)
    assert primero["cliente"] == polizas[0].cliente.nombre


def test_compromiso_con_las_cuotas_pagadas_tiene_saldo_cero(admin, cobrador, crear_poliza):
    """Con cuotas, el saldo del compromiso es el de sus cuotas: todas pagadas → 0."""
    poliza = crear_poliza(numero="PAGADA", fin=200)
    Cuota.objects.create(
        poliza=poliza, numero=1, fecha_vencimiento=HOY, valor=D("100"), valor_pagado=D("100")
    )
    gestionar(cobrador, poliza, HOY)
    elementos = services.resumen(admin)["para_hoy"]["compromisos"]["elementos"]
    assert [(e["numero"], e["saldo"]) for e in elementos] == [("PAGADA", D("0.00"))]


def test_para_hoy_cuotas_vencidas_solo_para_quien_registra_cobros(cobrador, asesor, crear_poliza):
    poliza = crear_poliza(inicio=-100, fin=265, asesor=asesor)
    Cuota.objects.create(
        poliza=poliza, numero=1, fecha_vencimiento=HOY - timedelta(days=5), valor=D("250000")
    )
    Cuota.objects.create(poliza=poliza, numero=2, fecha_vencimiento=HOY, valor=D("250000"))
    assert services.resumen(cobrador)["para_hoy"]["cuotas_vencidas"] == {
        "cuotas": 1,
        "saldo": D("250000.00"),
    }
    del_asesor = services.resumen(asesor)["para_hoy"]
    assert del_asesor["cuotas_vencidas"] is None
    assert del_asesor["compromisos"] == {"total": 0, "elementos": []}


# --- rendimiento (D9) -----------------------------------------------------------------------


def test_numero_fijo_de_consultas(admin, cobrador, crear_poliza, django_assert_max_num_queries):
    """Las consultas no crecen con las pólizas: se mide con 3 y con 14 compromisos de cobro."""

    def medir() -> int:
        from django.db import connection
        from django.test.utils import CaptureQueriesContext

        with CaptureQueriesContext(connection) as contexto:
            services.resumen(admin)
        return len(contexto.captured_queries)

    for _ in range(3):
        gestionar(cobrador, crear_poliza(fin=10), HOY)
    pocas = medir()
    for n in range(11):
        gestionar(cobrador, crear_poliza(fin=n - 5), HOY)
    assert medir() == pocas
    # HU-054 D5: tres más por los anexos (indicadores y la serie de doce meses).
    # HU-060 CA-2: una más por las cuotas por vencer de «Para hoy».
    with django_assert_max_num_queries(16):
        services.resumen(admin)


# --- endpoint -------------------------------------------------------------------------------


def test_resumen_200_con_su_contrato(cliente_admin, emitida):
    emitida(0, prima_total=D("8320000"), fin=12)
    r = cliente_admin.get(URL)
    assert r.status_code == 200
    cuerpo = r.json()
    assert set(cuerpo) == {
        "fecha_corte",
        "alcance",
        "indicadores",
        "produccion",
        "renovaciones",
        "cartera",
        "composicion",
        "para_hoy",
    }
    assert cuerpo["fecha_corte"] == "2026-06-15"
    assert cuerpo["indicadores"]["primas_mes"]["valor"] == "8320000.00"
    assert cuerpo["indicadores"]["renovaciones"]["polizas"] == 1
    assert cuerpo["para_hoy"]["por_vencer"] == 1
    assert len(cuerpo["produccion"]["serie"]) == 12


def test_resumen_sin_sesion_401(cliente_api):
    assert cliente_api.get(URL).status_code == 401


@pytest.mark.parametrize("rol", [r.value for r in Usuario.Rol])
def test_todos_los_perfiles_ven_el_tablero(crear_usuario, cliente_de, rol):
    usuario = crear_usuario(correo="perfil@amerseguros.com", rol=rol)
    r = cliente_de(usuario).get(URL)
    assert r.status_code == 200
    esperado = "propia" if rol == Usuario.Rol.ASESOR else "agencia"
    assert r.json()["alcance"] == esperado
