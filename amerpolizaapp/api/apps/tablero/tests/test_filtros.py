"""HU-047 — filtros del tablero: aseguradora, ramo y vendedor, varios o excluyendo."""

from decimal import Decimal

import pytest

from apps.polizas.models import Cuota
from apps.tablero import services

from .conftest import HOY

pytestmark = pytest.mark.usefixtures("hoy_fijo")

D = Decimal
URL = "/api/dashboard/resumen"


@pytest.fixture
def cartera_variada(crear_poliza, crear_aseguradora, crear_ramo, crear_vendedor, asesor, admin):
    """Tres pólizas vigentes de aseguradoras, ramos y vendedores distintos."""
    a1, a2, a3 = (crear_aseguradora(nombre=n) for n in ("Allianz", "Bolívar", "Sura"))
    r1, r2 = crear_ramo(subramo="Livianos"), crear_ramo(principal="Vida", subramo="Grupo")
    v1 = crear_vendedor("Agencia Norte")
    p1 = crear_poliza(aseguradora=a1, ramo=r1, vendedor=v1, asesor=asesor)
    p2 = crear_poliza(aseguradora=a2, ramo=r2, asesor=admin)
    p3 = crear_poliza(aseguradora=a3, ramo=r1, asesor=asesor)
    for p in (p1, p2, p3):
        Cuota.objects.create(poliza=p, numero=1, fecha_vencimiento=HOY, valor=D("100"))
    return {"a": (a1, a2, a3), "r": (r1, r2), "v": v1, "p": (p1, p2, p3)}


def _aseguradoras(datos) -> set[str]:
    return {g["nombre"] for g in datos["composicion"]["aseguradoras"]}


def test_hu047_sin_filtros_es_el_tablero_de_siempre(admin, cartera_variada):
    assert services.resumen(admin) == services.resumen(admin, services.Filtros())


def test_hu047_varias_aseguradoras_recortan_todos_los_bloques(admin, cartera_variada):
    a1, a2, _ = cartera_variada["a"]
    datos = services.resumen(admin, services.Filtros(aseguradora=[a1.pk, a2.pk]))
    assert _aseguradoras(datos) == {"Allianz", "Bolívar"}
    assert datos["cartera"]["saldo"] == D("200.00")


def test_hu047_excluir_una_aseguradora(admin, cartera_variada):
    a1, *_ = cartera_variada["a"]
    datos = services.resumen(admin, services.Filtros(aseguradora_excluir=a1.pk))
    assert _aseguradoras(datos) == {"Bolívar", "Sura"}


def test_hu047_ramo_y_vendedor_se_combinan(admin, cartera_variada):
    r1, _ = cartera_variada["r"]
    datos = services.resumen(
        admin, services.Filtros(ramo=[r1.pk], vendedor=[cartera_variada["v"].pk])
    )
    assert _aseguradoras(datos) == {"Allianz"}
    # Excluir al vendedor conserva las pólizas sin vendedor.
    datos = services.resumen(admin, services.Filtros(vendedor_excluir=[cartera_variada["v"].pk]))
    assert _aseguradoras(datos) == {"Bolívar", "Sura"}


def test_hu047_los_filtros_no_amplian_la_cartera_propia(asesor, cartera_variada):
    _, a2, _ = cartera_variada["a"]
    # La póliza de Bolívar es del administrador: el asesor no la ve aunque la pida.
    datos = services.resumen(asesor, services.Filtros(aseguradora=[a2.pk]))
    assert datos["composicion"]["aseguradoras"] == []
    # Con cartera propia el vendedor no filtra.
    datos = services.resumen(asesor, services.Filtros(vendedor=[cartera_variada["v"].pk]))
    assert _aseguradoras(datos) == {"Allianz", "Sura"}


def test_hu047_endpoint_recibe_la_convencion_comun(cliente_de, admin, cartera_variada):
    cliente_admin = cliente_de(admin)
    a1, a2, a3 = cartera_variada["a"]
    r = cliente_admin.get(f"{URL}?aseguradora={a1.pk}&aseguradora={a2.pk}")
    assert r.status_code == 200
    assert {g["nombre"] for g in r.json()["composicion"]["aseguradoras"]} == {"Allianz", "Bolívar"}
    r = cliente_admin.get(f"{URL}?aseguradora_excluir={a1.pk},{a2.pk}")
    assert {g["nombre"] for g in r.json()["composicion"]["aseguradoras"]} == {"Sura"}
    assert cliente_admin.get(f"{URL}?ramo=abc").status_code == 422


def test_hu047_filtrar_no_agrega_consultas(admin, cartera_variada, django_assert_max_num_queries):
    # HU-054 D5: tres más por los anexos (indicadores y la serie de doce meses).
    # HU-060 CA-2: una más por las cuotas por vencer de «Para hoy».
    with django_assert_max_num_queries(16):
        services.resumen(admin, services.Filtros(aseguradora=[1, 2, 3], ramo_excluir=[9]))


def test_hu047_opciones_de_la_cartera_visible(cliente_de, admin, asesor, cartera_variada):
    r = cliente_de(admin).get("/api/dashboard/opciones")
    assert r.status_code == 200
    cuerpo = r.json()
    assert [a["nombre"] for a in cuerpo["aseguradoras"]] == ["Allianz", "Bolívar", "Sura"]
    assert len(cuerpo["ramos"]) == 2
    assert [v["nombre"] for v in cuerpo["vendedores"]] == ["Agencia Norte"]

    propias = cliente_de(asesor).get("/api/dashboard/opciones").json()
    assert [a["nombre"] for a in propias["aseguradoras"]] == ["Allianz", "Sura"]
    assert propias["vendedores"] == []
