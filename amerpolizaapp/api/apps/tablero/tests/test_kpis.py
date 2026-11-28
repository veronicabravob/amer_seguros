"""HU-021 — indicadores del tablero, con fechas fijas (`HOY` = 2026-06-15, corte 2026-05-31)."""

from datetime import date, timedelta
from decimal import Decimal

import pytest

from apps.polizas.models import Poliza
from apps.tablero import services
from apps.usuarios.models import Usuario

from .conftest import HOY

pytestmark = pytest.mark.usefixtures("hoy_fijo")

CORTE = date(2026, 5, 31)
URL = "/api/dashboard/kpis"


def dias(d: date) -> int:
    """Días de `d` relativos a `HOY` (la fábrica recibe días, no fechas)."""
    return (d - HOY).days


@pytest.fixture
def admin(crear_usuario):
    return crear_usuario()


@pytest.fixture
def asesor(crear_usuario, crear_sede):
    crear_sede("Duitama")
    return crear_usuario(
        correo="carlos.rincon@amerseguros.com",
        nombre="Carlos Rincón",
        rol=Usuario.Rol.ASESOR,
        sede="Duitama",
    )


# --- fechas -------------------------------------------------------------------------------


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


# --- variación (CA-2, CA-3) -----------------------------------------------------------------


@pytest.mark.parametrize(
    ("actual", "anterior", "esperado"),
    [
        (105, 100, 5.0),
        (95, 100, -5.0),
        (100, 100, 0.0),
        (2, 3, -33.3),
        (1, 3, -66.7),
        (Decimal("4812.5"), Decimal("4500"), 6.9),
        (0, 4, -100.0),
    ],
)
def test_hu021_ca2_variacion_porcentual_con_signo_y_un_decimal(actual, anterior, esperado):
    assert services.variacion(actual, anterior) == esperado


@pytest.mark.parametrize("anterior", [0, None, Decimal("0.00")])
def test_hu021_ca3_sin_valor_anterior_no_hay_variacion(anterior):
    assert services.variacion(10, anterior) is None


# --- cada indicador (CA-1, RN-1, RN-2) ------------------------------------------------------


def test_hu021_ca1_tablero_vacio_da_ceros_sin_variacion(admin):
    datos = services.kpis(admin)
    assert datos["polizas_activas"] == {"valor": 0, "anterior": 0, "variacion": None}
    assert datos["prima_cartera"]["valor"] == Decimal("0")
    assert datos["por_vencer"]["variacion"] is None
    assert datos["renovaciones_abiertas"]["vencidas"] == 0
    assert datos["fecha_corte"] == HOY
    assert datos["fecha_comparacion"] == CORTE
    assert datos["alcance"] == "agencia"


def test_hu021_ca1_polizas_activas_son_vigentes_y_por_vencer(admin, crear_poliza):
    crear_poliza(fin=200)  # Vigente
    crear_poliza(fin=10)  # Por vencer
    crear_poliza(fin=0)  # vence hoy: Por vencer
    crear_poliza(fin=-1)  # Vencida
    crear_poliza(fin=200, estado=Poliza.Estado.CANCELADA)
    crear_poliza(fin=200, estado=Poliza.Estado.RENOVADA)
    assert services.kpis(admin)["polizas_activas"]["valor"] == 3


def test_hu021_rn2_prima_en_cartera_suma_la_prima_guardada_de_las_activas(admin, crear_poliza):
    crear_poliza(fin=200, prima_total=Decimal("14880000"), prima_neta=Decimal("12500000"))
    crear_poliza(fin=5, prima_total=Decimal("1190000.50"))
    crear_poliza(fin=-3, prima_total=Decimal("99000000"))  # vencida: no suma
    crear_poliza(fin=90, prima_total=Decimal("5000000"), estado=Poliza.Estado.CANCELADA)
    assert services.kpis(admin)["prima_cartera"]["valor"] == Decimal("16070000.50")


def test_hu021_rn1_por_vencer_cuenta_los_proximos_30_dias(admin, crear_poliza):
    crear_poliza(fin=0)
    crear_poliza(fin=30)
    crear_poliza(fin=31)  # fuera
    crear_poliza(fin=-1)  # vencida
    crear_poliza(fin=15, estado=Poliza.Estado.RENOVADA)  # ya renovada
    assert services.kpis(admin)["por_vencer"]["valor"] == 2


def test_hu021_renovaciones_abiertas_renovables_por_vencer_o_vencidas_hace_30_dias(
    admin, crear_poliza
):
    crear_poliza(inicio=-360, fin=12)  # por vencer
    crear_poliza(inicio=-360, fin=-26)  # vencida hace 26 días: abierta
    crear_poliza(inicio=-360, fin=-30)  # borde: abierta
    crear_poliza(inicio=-400, fin=-31)  # demasiado vieja
    crear_poliza(inicio=-360, fin=20, renovable=False)
    crear_poliza(inicio=-360, fin=20, estado=Poliza.Estado.RENOVADA)
    crear_poliza(inicio=-10, fin=200)  # lejos del vencimiento
    renovaciones = services.kpis(admin)["renovaciones_abiertas"]
    assert renovaciones["valor"] == 3
    assert renovaciones["vencidas"] == 2


# --- comparación con el cierre del mes anterior (CA-2, D2) ----------------------------------


def test_hu021_ca2_compara_contra_el_cierre_del_mes_anterior(admin, crear_poliza):
    # Activa en el corte y hoy.
    crear_poliza(inicio=-100, fin=200, prima_total=Decimal("1000000"))
    # Expedida este mes: no existía en el corte.
    crear_poliza(inicio=0, fin=365, fecha_expedicion=HOY, prima_total=Decimal("3000000"))
    # Vencida entre el corte y hoy: activa en el corte, no hoy.
    crear_poliza(inicio=-300, fin=-5, prima_total=Decimal("500000"))
    datos = services.kpis(admin)
    assert datos["polizas_activas"] == {"valor": 2, "anterior": 2, "variacion": 0.0}
    assert datos["prima_cartera"]["valor"] == Decimal("4000000")
    assert datos["prima_cartera"]["anterior"] == Decimal("1500000")
    assert datos["prima_cartera"]["variacion"] == 166.7


def test_hu021_d2_en_el_corte_cuentan_las_por_vencer_de_entonces(admin, crear_poliza):
    # En el corte (31-may) vencía el 10-jun: estaba por vencer; hoy está vencida.
    crear_poliza(inicio=-300, fin=dias(date(2026, 6, 10)))
    # Hoy por vencer; en el corte faltaban más de 30 días.
    crear_poliza(inicio=-300, fin=20)
    datos = services.kpis(admin)
    assert datos["por_vencer"] == {"valor": 1, "anterior": 1, "variacion": 0.0}


def test_hu021_d2_la_renovada_cuenta_en_el_corte_si_se_renovo_despues(admin, crear_poliza):
    origen = crear_poliza(inicio=-355, fin=10, estado=Poliza.Estado.RENOVADA)
    crear_poliza(
        inicio=10,
        fin=390,
        fecha_expedicion=HOY,
        es_renovacion=True,
        poliza_origen=origen,
    )
    datos = services.kpis(admin)
    # Hoy sólo la renovación está activa; en el corte, sólo la de origen (aún sin renovar).
    assert datos["polizas_activas"]["valor"] == 1
    assert datos["polizas_activas"]["anterior"] == 1
    assert datos["renovaciones_abiertas"]["anterior"] == 1
    assert datos["renovaciones_abiertas"]["valor"] == 0


def test_hu021_d2_la_renovada_antes_del_corte_no_cuenta_dos_veces(admin, crear_poliza):
    origen = crear_poliza(inicio=-340, fin=25, estado=Poliza.Estado.RENOVADA)
    crear_poliza(
        inicio=25,
        fin=390,
        fecha_expedicion=CORTE - timedelta(days=3),
        es_renovacion=True,
        poliza_origen=origen,
    )
    assert services.kpis(admin)["polizas_activas"]["anterior"] == 1


def test_hu021_d2_las_canceladas_no_cuentan_en_el_corte(admin, crear_poliza):
    crear_poliza(inicio=-100, fin=200, estado=Poliza.Estado.CANCELADA)
    assert services.kpis(admin)["polizas_activas"]["anterior"] == 0


def test_hu021_ca3_sin_historia_la_variacion_se_omite(admin, crear_poliza):
    crear_poliza(inicio=0, fin=365, fecha_expedicion=HOY)
    datos = services.kpis(admin)
    assert datos["polizas_activas"]["valor"] == 1
    assert datos["polizas_activas"]["anterior"] == 0
    assert datos["polizas_activas"]["variacion"] is None
    assert datos["prima_cartera"]["variacion"] is None


# --- alcance por rol (CA-4) -----------------------------------------------------------------


def test_hu021_ca4_el_asesor_ve_su_cartera_y_el_admin_la_agencia(
    admin, asesor, crear_poliza, crear_sede
):
    sede = crear_sede("Duitama")
    crear_poliza(fin=200, asesor=asesor, sede=sede)
    crear_poliza(fin=10, asesor=asesor, sede=sede)
    crear_poliza(fin=200, asesor=admin, sede=sede)
    crear_poliza(fin=200, asesor=None, sede=sede)
    del_asesor = services.kpis(asesor)
    assert del_asesor["alcance"] == "propia"
    assert del_asesor["polizas_activas"]["valor"] == 2
    assert del_asesor["por_vencer"]["valor"] == 1
    assert services.kpis(admin)["polizas_activas"]["valor"] == 4


@pytest.mark.parametrize("rol", [Usuario.Rol.COBROS, Usuario.Rol.RECEPCION])
def test_hu021_ca4_cobros_y_recepcion_ven_la_agencia(
    admin, asesor, crear_usuario, crear_poliza, crear_sede, rol
):
    sede = crear_sede("Duitama")
    usuario = crear_usuario(correo="otro@amerseguros.com", rol=rol, sede=sede)
    crear_poliza(fin=200, asesor=asesor, sede=sede)
    crear_poliza(fin=200, asesor=admin, sede=sede)
    assert not services.es_cartera_propia(usuario)
    assert services.kpis(usuario)["polizas_activas"]["valor"] == 2


def test_hu021_cartera_parte_de_las_polizas_visibles(admin, monkeypatch, crear_poliza):
    """El tablero no filtra por sede: delega en `polizas_visibles`."""
    visible = crear_poliza(fin=200)
    crear_poliza(fin=200)
    monkeypatch.setattr(
        services.polizas_services,
        "polizas_visibles",
        lambda usuario: Poliza.objects.filter(pk=visible.pk),
    )
    assert services.kpis(admin)["polizas_activas"]["valor"] == 1


# --- RN-3: una sola consulta ----------------------------------------------------------------


def test_hu021_rn3_los_indicadores_salen_en_una_sola_consulta(
    admin, crear_poliza, django_assert_num_queries
):
    crear_poliza(fin=10)
    crear_poliza(fin=-20)
    with django_assert_num_queries(1):
        services.kpis(admin)


# --- endpoint -------------------------------------------------------------------------------


def test_kpis_200_con_su_contrato(cliente_admin, crear_poliza):
    crear_poliza(fin=12, prima_total=Decimal("8320000"))
    r = cliente_admin.get(URL)
    assert r.status_code == 200
    cuerpo = r.json()
    assert set(cuerpo) == {
        "fecha_corte",
        "fecha_comparacion",
        "alcance",
        "polizas_activas",
        "prima_cartera",
        "por_vencer",
        "renovaciones_abiertas",
    }
    assert cuerpo["fecha_corte"] == "2026-06-15"
    assert cuerpo["fecha_comparacion"] == "2026-05-31"
    assert cuerpo["polizas_activas"]["valor"] == 1
    assert cuerpo["prima_cartera"]["valor"] == "8320000.00"
    assert cuerpo["por_vencer"]["valor"] == 1
    assert cuerpo["renovaciones_abiertas"] == {
        "valor": 1,
        "anterior": 1,
        "variacion": 0.0,
        "vencidas": 0,
    }


def test_kpis_sin_sesion_401(cliente_api):
    assert cliente_api.get(URL).status_code == 401


@pytest.mark.parametrize("rol", [r.value for r in Usuario.Rol])
def test_hu020_todos_los_perfiles_ven_el_tablero(crear_usuario, cliente_de, rol):
    usuario = crear_usuario(correo="perfil@amerseguros.com", rol=rol)
    r = cliente_de(usuario).get(URL)
    assert r.status_code == 200
    esperado = "propia" if rol == Usuario.Rol.ASESOR else "agencia"
    assert r.json()["alcance"] == esperado
