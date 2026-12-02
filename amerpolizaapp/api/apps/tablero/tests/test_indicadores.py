"""HU-038 — indicadores del tablero (`HOY` = 2026-06-15; corte 31-may; mes anterior 1–15 may)."""

from datetime import date, timedelta
from decimal import Decimal

import pytest

from apps.polizas.models import Cuota, Poliza
from apps.tablero import services
from apps.usuarios.models import Usuario

from .conftest import HOY, dias

pytestmark = pytest.mark.usefixtures("hoy_fijo")

D = Decimal


def indicadores(usuario) -> dict:
    return services.resumen(usuario)["indicadores"]


def cuota(poliza, vence: int, valor="100000", pagado="0", numero=None):
    return Cuota.objects.create(
        poliza=poliza,
        numero=numero or poliza.cuotas.count() + 1,
        fecha_vencimiento=HOY + timedelta(days=vence),
        valor=D(valor),
        valor_pagado=D(pagado),
    )


# --- fechas y utilidades --------------------------------------------------------------------


@pytest.mark.parametrize(
    ("dia", "esperado"),
    [
        (date(2026, 6, 15), date(2026, 5, 31)),
        (date(2026, 3, 1), date(2026, 2, 28)),
        (date(2024, 3, 31), date(2024, 2, 29)),
        (date(2026, 1, 10), date(2025, 12, 31)),
    ],
)
def test_cierre_del_mes_anterior(dia, esperado):
    assert services.cierre_mes_anterior(dia) == esperado


@pytest.mark.parametrize(
    ("dia", "desde", "hasta"),
    [
        (date(2026, 6, 15), date(2026, 5, 1), date(2026, 5, 15)),
        (date(2026, 3, 31), date(2026, 2, 1), date(2026, 2, 28)),
        (date(2026, 1, 1), date(2025, 12, 1), date(2025, 12, 1)),
    ],
)
def test_d2_mismo_periodo_del_mes_anterior(dia, desde, hasta):
    assert services.mismo_periodo_anterior(dia) == (desde, hasta)


@pytest.mark.parametrize(
    ("actual", "anterior", "esperado"),
    [(105, 100, 5.0), (95, 100, -5.0), (100, 100, 0.0), (2, 3, -33.3), (0, 4, -100.0)],
)
def test_variacion_porcentual_con_signo_y_un_decimal(actual, anterior, esperado):
    assert services.variacion(actual, anterior) == esperado


@pytest.mark.parametrize("anterior", [0, None, D("0.00")])
def test_sin_valor_anterior_no_hay_variacion(anterior):
    assert services.variacion(10, anterior) is None


def test_porcentaje_sin_total_es_none():
    assert services.porcentaje(1, 0) is None
    assert services.porcentaje(1, 3) == 33.3


# --- base vacía -----------------------------------------------------------------------------


def test_tablero_vacio_da_ceros_sin_variacion(admin):
    datos = services.resumen(admin)
    assert datos["fecha_corte"] == HOY
    assert datos["alcance"] == "agencia"
    ind = datos["indicadores"]
    assert ind["polizas_vigentes"] == {"valor": 0, "anterior": 0, "variacion": None}
    assert ind["primas_mes"] == {
        "valor": D("0"),
        "anterior": D("0"),
        "variacion": None,
        "polizas": 0,
    }
    assert ind["comisiones_mes"]["variacion"] is None
    assert ind["cartera"] == {"saldo": D("0"), "vencido": D("0"), "cuotas_vencidas": 0}
    assert ind["renovaciones"] == {"polizas": 0, "prima": D("0"), "vencidas_sin_renovar": 0}
    assert datos["para_hoy"]["vencidas"] == 0
    assert datos["cartera"]["saldo"] == D("0")
    assert datos["composicion"]["aseguradoras"] == []
    assert all(m["polizas"] == 0 for m in datos["produccion"]["serie"])


# --- pólizas vigentes -----------------------------------------------------------------------


def test_vigentes_son_las_vigentes_con_fin_hoy_o_despues(admin, crear_poliza):
    crear_poliza(fin=200)
    crear_poliza(fin=10)
    crear_poliza(fin=0)  # vence hoy: sigue vigente
    crear_poliza(fin=-1)  # vencida
    crear_poliza(fin=200, estado=Poliza.Estado.CANCELADA)
    crear_poliza(fin=200, estado=Poliza.Estado.RENOVADA)
    assert indicadores(admin)["polizas_vigentes"]["valor"] == 3


def test_vigentes_se_comparan_con_el_cierre_del_mes_anterior(admin, crear_poliza, emitida):
    crear_poliza(inicio=-100, fin=200)  # vigente en el corte y hoy
    emitida(0)  # expedida hoy: no existía en el corte
    crear_poliza(inicio=-300, fin=-5)  # vigente en el corte, vencida hoy
    crear_poliza(inicio=-300, fin=dias(date(2026, 5, 20)))  # ya vencida en el corte
    assert indicadores(admin)["polizas_vigentes"] == {"valor": 2, "anterior": 2, "variacion": 0.0}


def test_la_renovada_cuenta_en_el_corte_si_se_renovo_despues(admin, crear_poliza):
    origen = crear_poliza(inicio=-355, fin=10, estado=Poliza.Estado.RENOVADA)
    crear_poliza(inicio=10, fin=390, fecha_expedicion=HOY, es_renovacion=True, poliza_origen=origen)
    vigentes = indicadores(admin)["polizas_vigentes"]
    assert vigentes["valor"] == 1
    assert vigentes["anterior"] == 1


def test_la_renovada_antes_del_corte_no_cuenta_dos_veces(admin, crear_poliza):
    origen = crear_poliza(inicio=-340, fin=25, estado=Poliza.Estado.RENOVADA)
    crear_poliza(
        inicio=25,
        fin=390,
        fecha_expedicion=date(2026, 5, 28),
        es_renovacion=True,
        poliza_origen=origen,
    )
    assert indicadores(admin)["polizas_vigentes"]["anterior"] == 1


def test_las_canceladas_no_cuentan_en_el_corte(admin, crear_poliza):
    crear_poliza(inicio=-100, fin=200, estado=Poliza.Estado.CANCELADA)
    assert indicadores(admin)["polizas_vigentes"]["anterior"] == 0


# --- primas y comisiones del mes ------------------------------------------------------------


def test_primas_del_mes_contra_el_mismo_periodo_del_mes_anterior(admin, emitida):
    emitida(0, prima_total=D("3000000"), valor_comision=D("450000"))
    emitida(-14, prima_total=D("1000000"), valor_comision=D("100000"))  # 1-jun
    emitida(-15, prima_total=D("9000000"))  # 31-may: fuera de ambos periodos
    emitida(dias(date(2026, 5, 10)), prima_total=D("2000000"), valor_comision=D("200000"))
    emitida(dias(date(2026, 5, 16)), prima_total=D("7000000"))  # después del día 15
    emitida(0, prima_total=D("5000000"), estado=Poliza.Estado.CANCELADA)
    ind = indicadores(admin)
    assert ind["primas_mes"] == {
        "valor": D("4000000.00"),
        "anterior": D("2000000.00"),
        "variacion": 100.0,
        "polizas": 2,
    }
    assert ind["comisiones_mes"] == {
        "valor": D("550000.00"),
        "anterior": D("200000.00"),
        "variacion": 175.0,
    }


def test_las_renovaciones_tambien_son_produccion(admin, crear_poliza, emitida):
    origen = crear_poliza(inicio=-355, fin=10, estado=Poliza.Estado.RENOVADA)
    emitida(0, es_renovacion=True, poliza_origen=origen, prima_total=D("1500000"))
    assert indicadores(admin)["primas_mes"]["valor"] == D("1500000.00")


@pytest.mark.parametrize("rol", [Usuario.Rol.ASESOR, Usuario.Rol.COBROS, Usuario.Rol.TECNICO])
def test_sin_comisiones_ver_no_hay_comisiones(crear_usuario, emitida, rol):
    usuario = crear_usuario(correo="perfil@amerseguros.com", rol=rol)
    emitida(0, asesor=usuario)
    datos = services.resumen(usuario)
    assert datos["indicadores"]["comisiones_mes"] is None
    assert all(m["comision"] is None for m in datos["produccion"]["serie"])
    assert all(g["comision"] is None for g in datos["composicion"]["aseguradoras"])


# --- cartera por cobrar ---------------------------------------------------------------------


def test_cartera_suma_el_saldo_y_resalta_lo_vencido(admin, crear_poliza):
    poliza = crear_poliza(inicio=-100, fin=265)
    cuota(poliza, -40, valor="300000", pagado="100000")  # vencida, saldo 200.000
    cuota(poliza, 20, valor="300000")  # al día
    cuota(poliza, -70, valor="300000", pagado="300000")  # pagada: no suma
    cancelada = crear_poliza(inicio=-100, fin=265, estado=Poliza.Estado.CANCELADA)
    cuota(cancelada, -40, valor="900000")  # de una cancelada: no se cobra
    assert indicadores(admin)["cartera"] == {
        "saldo": D("500000.00"),
        "vencido": D("200000.00"),
        "cuotas_vencidas": 1,
    }


def test_hu049_el_tecnico_ve_la_cartera_pero_no_las_comisiones(tecnico, crear_poliza):
    cuota(crear_poliza(), -10)
    datos = services.resumen(tecnico)
    assert datos["indicadores"]["cartera"] is not None
    assert datos["cartera"] is not None
    assert datos["para_hoy"]["cuotas_vencidas"] is not None
    assert datos["indicadores"]["comisiones_mes"] is None


# --- renovaciones en 30 días ----------------------------------------------------------------


def test_renovaciones_en_30_dias_con_prima_y_vencidas_sin_renovar(admin, crear_poliza):
    crear_poliza(inicio=-360, fin=0, prima_total=D("1000000"))  # vence hoy: cuenta
    crear_poliza(inicio=-360, fin=30, prima_total=D("2000000"))
    crear_poliza(inicio=-360, fin=31)  # fuera
    crear_poliza(inicio=-360, fin=20, renovable=False)
    crear_poliza(inicio=-360, fin=20, estado=Poliza.Estado.RENOVADA)
    crear_poliza(inicio=-360, fin=-30)  # vencida hace 30 días sin renovar
    crear_poliza(inicio=-400, fin=-31)  # demasiado vieja
    assert indicadores(admin)["renovaciones"] == {
        "polizas": 2,
        "prima": D("3000000.00"),
        "vencidas_sin_renovar": 1,
    }


# --- alcance --------------------------------------------------------------------------------


def test_el_asesor_ve_su_cartera_y_el_admin_la_agencia(admin, asesor, emitida, crear_sede):
    sede = crear_sede("Duitama")
    emitida(0, asesor=asesor, sede=sede, prima_total=D("1000000"))
    emitida(-3, asesor=asesor, sede=sede, fin=10, prima_total=D("1000000"))
    emitida(0, asesor=admin, sede=sede, prima_total=D("5000000"))
    emitida(0, asesor=None, sede=sede, prima_total=D("5000000"))
    del_asesor = services.resumen(asesor)
    assert del_asesor["alcance"] == "propia"
    assert del_asesor["indicadores"]["polizas_vigentes"]["valor"] == 2
    assert del_asesor["indicadores"]["primas_mes"]["valor"] == D("2000000.00")
    assert del_asesor["para_hoy"]["por_vencer"] == 1
    assert services.resumen(admin)["indicadores"]["polizas_vigentes"]["valor"] == 4


@pytest.mark.parametrize("rol", [Usuario.Rol.COBROS, Usuario.Rol.TECNICO])
def test_cobros_y_el_tecnico_ven_la_agencia(admin, asesor, crear_usuario, crear_poliza, rol):
    usuario = crear_usuario(correo="otro@amerseguros.com", rol=rol)
    crear_poliza(fin=200, asesor=asesor)
    crear_poliza(fin=200, asesor=admin)
    assert not services.es_cartera_propia(usuario)
    assert indicadores(usuario)["polizas_vigentes"]["valor"] == 2


def test_la_cartera_parte_de_las_polizas_visibles(admin, monkeypatch, crear_poliza):
    """El tablero no filtra por sede: delega en `polizas_visibles`."""
    visible = crear_poliza(fin=200)
    crear_poliza(fin=200)
    monkeypatch.setattr(
        services.polizas_services,
        "polizas_visibles",
        lambda usuario: Poliza.objects.filter(pk=visible.pk),
    )
    assert indicadores(admin)["polizas_vigentes"]["valor"] == 1
