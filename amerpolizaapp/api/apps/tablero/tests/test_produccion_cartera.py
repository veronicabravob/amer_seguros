"""HU-023 — producción mensual y cartera por ramo, con `HOY` = 2026-06-15."""

from datetime import date
from decimal import Decimal

import pytest

from apps.catalogos.models import Ramo
from apps.polizas.models import Poliza
from apps.tablero import services
from apps.usuarios.models import Usuario

from .conftest import HOY

pytestmark = pytest.mark.usefixtures("hoy_fijo")


def expedida(d: date) -> dict:
    """Póliza expedida en `d` (inicio el mismo día), con fechas relativas a `HOY`."""
    inicio = (d - HOY).days
    return {"inicio": inicio, "fin": inicio + 365, "fecha_expedicion": d}


@pytest.fixture
def admin(crear_usuario):
    return crear_usuario()


@pytest.fixture
def sede(crear_sede):
    return crear_sede("Duitama")


@pytest.fixture
def asesor(crear_usuario, sede):
    return crear_usuario(
        correo="carlos.rincon@amerseguros.com",
        nombre="Carlos Rincón",
        rol=Usuario.Rol.ASESOR,
        sede=sede,
    )


# --- fechas ---------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("atras", "esperado"),
    [(0, date(2026, 6, 1)), (5, date(2026, 1, 1)), (6, date(2025, 12, 1)), (17, date(2025, 1, 1))],
)
def test_inicio_de_mes(atras, esperado):
    assert services.inicio_de_mes(HOY, atras) == esperado


def test_fin_de_mes():
    assert services.fin_de_mes(date(2024, 2, 10)) == date(2024, 2, 29)
    assert services.fin_de_mes(HOY) == date(2026, 6, 30)


# --- producción (CA-1, CA-4, RN-1) ----------------------------------------------------------


def test_hu023_ca1_serie_de_seis_meses_con_el_actual_resaltado(admin):
    datos = services.produccion(admin)
    serie = datos["serie"]
    assert [m["mes"] for m in serie] == [
        "2026-01",
        "2026-02",
        "2026-03",
        "2026-04",
        "2026-05",
        "2026-06",
    ]
    assert [m["etiqueta"] for m in serie] == ["Ene", "Feb", "Mar", "Abr", "May", "Jun"]
    assert [m["actual"] for m in serie] == [False] * 5 + [True]


def test_hu023_rn1_cuenta_cada_poliza_en_el_mes_de_su_expedicion(admin, crear_poliza):
    crear_poliza(**expedida(date(2026, 6, 1)))
    crear_poliza(**expedida(date(2026, 6, 15)))
    crear_poliza(**expedida(date(2026, 5, 31)))
    crear_poliza(**expedida(date(2026, 1, 1)))
    crear_poliza(**expedida(date(2025, 12, 31)))  # fuera de la serie
    crear_poliza(**expedida(date(2026, 3, 10)), estado=Poliza.Estado.CANCELADA)
    datos = services.produccion(admin)
    assert [m["nuevas"] for m in datos["serie"]] == [1, 0, 1, 0, 1, 2]
    assert datos["mes_actual"] == 2
    assert datos["variacion"] == 100.0


def test_hu023_d1_las_renovaciones_no_son_polizas_nuevas(admin, crear_poliza):
    crear_poliza(**expedida(date(2026, 6, 2)))
    crear_poliza(**expedida(date(2026, 6, 3)), es_renovacion=True, prima_total=Decimal("9"))
    actual = services.produccion(admin)["serie"][-1]
    assert actual["nuevas"] == 1
    assert actual["renovaciones"] == 1
    assert actual["prima"] == Decimal("1190000.00")


def test_hu023_ca4_meses_sin_produccion_quedan_en_cero(admin, crear_poliza):
    crear_poliza(**expedida(date(2026, 2, 14)))
    datos = services.produccion(admin)
    assert [m["nuevas"] for m in datos["serie"]] == [0, 1, 0, 0, 0, 0]
    assert all(m["prima"] == Decimal("0.00") for i, m in enumerate(datos["serie"]) if i != 1)
    assert datos["mes_actual"] == 0
    assert datos["variacion"] is None


def test_hu023_serie_cruza_el_cambio_de_anio(admin, crear_poliza):
    crear_poliza(**expedida(date(2025, 11, 20)))
    serie = services.produccion(admin, meses=8)["serie"]
    assert serie[0]["mes"] == "2025-11"
    assert serie[0]["etiqueta"] == "Nov"
    assert serie[0]["nuevas"] == 1


@pytest.mark.parametrize(("pedidos", "devueltos"), [(1, 1), (12, 12), (0, 1), (99, 24)])
def test_hu023_numero_de_meses_acotado(admin, pedidos, devueltos):
    assert len(services.produccion(admin, meses=pedidos)["serie"]) == devueltos


def test_hu023_produccion_en_una_sola_consulta(admin, crear_poliza, django_assert_num_queries):
    crear_poliza(**expedida(date(2026, 6, 2)))
    with django_assert_num_queries(1):
        services.produccion(admin)


def test_hu023_produccion_del_asesor_es_su_cartera(admin, asesor, sede, crear_poliza):
    crear_poliza(**expedida(date(2026, 6, 2)), asesor=asesor, sede=sede)
    crear_poliza(**expedida(date(2026, 6, 3)), asesor=admin, sede=sede)
    assert services.produccion(asesor)["mes_actual"] == 1
    assert services.produccion(admin)["mes_actual"] == 2


# --- cartera por ramo (CA-2, CA-3, RN-2) ----------------------------------------------------


@pytest.fixture
def ramos(crear_ramo):
    return {
        "autos": crear_ramo(Ramo.Principal.AUTOS, "Livianos"),
        "autos2": crear_ramo(Ramo.Principal.AUTOS, "Pesados"),
        "cumplimiento": crear_ramo(Ramo.Principal.CUMPLIMIENTO, "Seriedad"),
        "vida": crear_ramo(Ramo.Principal.VIDA, "Vida Grupo"),
        "salud": crear_ramo(Ramo.Principal.SALUD, "Familiar"),
    }


def test_hu023_ca2_cartera_por_ramo_ordenada_de_mayor_a_menor_prima(admin, ramos, crear_poliza):
    crear_poliza(ramo=ramos["autos"], fin=200, prima_total=Decimal("2000000"))
    crear_poliza(ramo=ramos["autos2"], fin=10, prima_total=Decimal("3000000"))
    crear_poliza(ramo=ramos["cumplimiento"], fin=300, prima_total=Decimal("10000000"))
    crear_poliza(ramo=ramos["vida"], fin=100, prima_total=Decimal("2500000"))
    datos = services.cartera_por_ramo(admin)
    assert [(r["ramo"], r["polizas"], r["prima"]) for r in datos] == [
        ("Cumplimiento", 1, Decimal("10000000.00")),
        ("Autos/Vehículos", 2, Decimal("5000000.00")),
        ("Vida", 1, Decimal("2500000.00")),
    ]


def test_hu023_rn2_solo_suma_polizas_vigentes(admin, ramos, crear_poliza):
    crear_poliza(ramo=ramos["vida"], fin=100)
    crear_poliza(ramo=ramos["vida"], fin=-1)
    crear_poliza(ramo=ramos["salud"], fin=100, estado=Poliza.Estado.CANCELADA)
    crear_poliza(ramo=ramos["salud"], fin=100, estado=Poliza.Estado.RENOVADA)
    datos = services.cartera_por_ramo(admin)
    assert [(r["ramo"], r["polizas"]) for r in datos] == [("Vida", 1)]


def test_hu023_ca3_la_barra_es_proporcional_al_ramo_de_mayor_prima(admin, ramos, crear_poliza):
    crear_poliza(ramo=ramos["cumplimiento"], fin=300, prima_total=Decimal("8000000"))
    crear_poliza(ramo=ramos["autos"], fin=300, prima_total=Decimal("2000000"))
    crear_poliza(ramo=ramos["vida"], fin=300, prima_total=Decimal("1000000"))
    crear_poliza(ramo=ramos["salud"], fin=300, prima_total=Decimal("20000"))
    datos = services.cartera_por_ramo(admin)
    assert [r["porcentaje"] for r in datos] == [100, 25, 13, 0]


def test_hu023_empates_de_prima_por_nombre(admin, ramos, crear_poliza):
    crear_poliza(ramo=ramos["vida"], fin=300)
    crear_poliza(ramo=ramos["autos"], fin=300)
    crear_poliza(ramo=ramos["salud"], fin=300)
    datos = services.cartera_por_ramo(admin)
    assert [r["ramo"] for r in datos] == ["Autos/Vehículos", "Salud", "Vida"]
    assert {r["porcentaje"] for r in datos} == {100}


def test_hu023_sin_polizas_vigentes_la_cartera_esta_vacia(admin, crear_poliza):
    crear_poliza(fin=-10)
    assert services.cartera_por_ramo(admin) == []


def test_hu023_la_comision_solo_sale_con_comisiones_ver(admin, asesor, sede, ramos, crear_poliza):
    crear_poliza(ramo=ramos["vida"], fin=300, asesor=asesor, sede=sede)
    crear_poliza(
        ramo=ramos["vida"], fin=300, asesor=asesor, sede=sede, valor_comision=Decimal("50000.5")
    )
    assert services.cartera_por_ramo(admin)[0]["comision"] == Decimal("200000.50")
    assert services.cartera_por_ramo(asesor)[0]["comision"] is None


def test_hu023_cartera_por_ramo_del_asesor(admin, asesor, sede, ramos, crear_poliza):
    crear_poliza(ramo=ramos["vida"], fin=300, asesor=asesor, sede=sede)
    crear_poliza(ramo=ramos["autos"], fin=300, asesor=admin, sede=sede)
    assert [r["ramo"] for r in services.cartera_por_ramo(asesor)] == ["Vida"]
    assert len(services.cartera_por_ramo(admin)) == 2


def test_hu023_cartera_en_una_sola_consulta(admin, ramos, crear_poliza, django_assert_num_queries):
    crear_poliza(ramo=ramos["vida"], fin=300)
    with django_assert_num_queries(1):
        services.cartera_por_ramo(admin)


# --- endpoints ------------------------------------------------------------------------------


def test_produccion_200_con_su_contrato(cliente_admin, crear_poliza):
    crear_poliza(**expedida(date(2026, 6, 2)))
    r = cliente_admin.get("/api/dashboard/produccion", {"meses": 3})
    assert r.status_code == 200
    cuerpo = r.json()
    assert set(cuerpo) == {"serie", "mes_actual", "variacion"}
    assert cuerpo["serie"][-1] == {
        "mes": "2026-06",
        "etiqueta": "Jun",
        "nuevas": 1,
        "renovaciones": 0,
        "prima": "1190000.00",
        "actual": True,
    }
    assert len(cuerpo["serie"]) == 3


@pytest.mark.parametrize("meses", [0, 25, "x"])
def test_produccion_meses_fuera_de_rango_422(cliente_admin, meses):
    assert cliente_admin.get("/api/dashboard/produccion", {"meses": meses}).status_code == 422


def test_cartera_ramo_200_con_su_contrato(cliente_admin, crear_poliza):
    crear_poliza(fin=100)
    r = cliente_admin.get("/api/dashboard/cartera-ramo")
    assert r.status_code == 200
    assert r.json() == [
        {
            "ramo": "Autos/Vehículos",
            "polizas": 1,
            "prima": "1190000.00",
            "comision": "150000.00",
            "porcentaje": 100,
        }
    ]


def test_cartera_ramo_sin_comision_para_el_asesor(cliente_asesor, usuario_asesor, crear_poliza):
    crear_poliza(fin=100, asesor=usuario_asesor, sede=usuario_asesor.sede)
    assert cliente_asesor.get("/api/dashboard/cartera-ramo").json()[0]["comision"] is None


def test_produccion_y_cartera_sin_sesion_401(cliente_api):
    assert cliente_api.get("/api/dashboard/produccion").status_code == 401
    assert cliente_api.get("/api/dashboard/cartera-ramo").status_code == 401


def test_hu023_ca3_sin_prima_mayor_las_barras_quedan_en_cero(admin, ramos, crear_poliza):
    crear_poliza(ramo=ramos["vida"], fin=300, prima_total=Decimal("0"))
    assert services.cartera_por_ramo(admin)[0]["porcentaje"] == 0
