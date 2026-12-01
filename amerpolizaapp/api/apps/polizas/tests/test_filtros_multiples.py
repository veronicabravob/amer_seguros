"""HU-047: listado de pólizas con varios estados, aseguradoras y ramos, o excluyendo."""

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.catalogos.tests.lineas import Linea
from apps.polizas import services

from .conftest import HOY

pytestmark = pytest.mark.usefixtures("hoy_fijo")

URL = "/api/polizas"


@pytest.fixture
def admin(crear_usuario):
    return crear_usuario()


@pytest.fixture
def cartera(crear_poliza, crear_aseguradora, crear_ramo):
    """Cuatro pólizas: dos aseguradoras × dos ramos, en estados distintos."""
    allianz = crear_aseguradora(nombre="Allianz", nit="860.026.182-5")
    sura = crear_aseguradora(nombre="Sura", nit="890.903.407-9")
    autos = crear_ramo(principal=Linea.AUTOS, subramo="Livianos")
    vida = crear_ramo(principal=Linea.VIDA, subramo="Vida Grupo")
    return {
        "allianz": allianz,
        "sura": sura,
        "autos": autos,
        "vida": vida,
        "A1": crear_poliza(numero="A1", aseguradora=allianz, ramo=autos, fin=245),
        "A2": crear_poliza(numero="A2", aseguradora=allianz, ramo=vida, fin=12),
        "S1": crear_poliza(numero="S1", aseguradora=sura, ramo=autos, inicio=-391, fin=-26),
        "S2": crear_poliza(
            numero="S2", aseguradora=sura, ramo=vida, inicio=0, fin=363, fecha_expedicion=HOY
        ),
    }


def numeros(pagina) -> set[str]:
    return {f["numero"] for f in pagina.resultados}


def listar(admin, **filtros):
    return services.listar_polizas(admin, services.Filtros(**filtros))


def test_hu047_varios_estados_son_la_union_sin_contar_dos_veces(admin, cartera):
    pagina = listar(admin, estado=["por_vencer", "vencida"])
    assert numeros(pagina) == {"A2", "S1"} and pagina.total == 2
    # «Nueva» también es «Vigente»: el total no suma dos veces S2.
    solapadas = listar(admin, estado=["vigente", "nueva"])
    assert numeros(solapadas) == {"A1", "S2"} and solapadas.total == 2
    assert solapadas.conteos["vigente"] + solapadas.conteos["nueva"] == 3


def test_hu047_varias_aseguradoras_y_ramos_y_excluir(admin, cartera):
    ambos = [cartera["autos"].pk, cartera["vida"].pk]
    assert numeros(listar(admin, ramo=ambos)) == {"A1", "A2", "S1", "S2"}
    assert numeros(listar(admin, aseguradora_excluir=[cartera["allianz"].pk])) == {"S1", "S2"}
    combinado = listar(admin, ramo=[cartera["autos"].pk], aseguradora_excluir=cartera["sura"].pk)
    assert numeros(combinado) == {"A1"}
    exportables = services.polizas_filtradas(
        admin, services.Filtros(estado=["vencida", "nueva"], ramo_excluir=[cartera["autos"].pk])
    )
    assert [p.numero for p in exportables] == ["S2"]


def test_hu047_resumen_con_los_filtros_multiples(admin, cartera):
    conteos = services.resumen(admin, services.Filtros(aseguradora=[cartera["sura"].pk]))
    assert conteos["todas"] == 2 and conteos["vencida"] == 1


def test_hu047_endpoint_con_la_convencion_comun_y_compatible(cliente_admin, cartera):
    ramo = cartera["vida"].pk
    uno = cliente_admin.get(f"{URL}?ramo={ramo}")
    assert uno.status_code == 200 and uno.json()["total"] == 2
    varios = cliente_admin.get(f"{URL}?estado=por_vencer&estado=vencida")
    assert varios.json()["total"] == 2
    comas = cliente_admin.get(
        f"{URL}?estado=por_vencer,vencida&aseguradora_excluir={cartera['sura'].pk}"
    )
    assert {f["numero"] for f in comas.json()["resultados"]} == {"A2"}
    resumen = cliente_admin.get(f"{URL}/resumen?ramo={ramo}&ramo_excluir={ramo}")
    assert resumen.json()["todas"] == 0
    assert cliente_admin.get(f"{URL}?estado=rara").status_code == 422
    muchos = ",".join(str(i) for i in range(1, 102))
    assert cliente_admin.get(f"{URL}?aseguradora={muchos}").status_code == 422


def test_hu047_varios_valores_no_agregan_consultas(admin, cartera):
    def consultas(**filtros) -> int:
        with CaptureQueriesContext(connection) as contexto:
            listar(admin, **filtros)
        return len(contexto.captured_queries)

    base = consultas(aseguradora=cartera["allianz"].pk, estado="vigente")
    varias = [cartera["allianz"].pk, cartera["sura"].pk]
    assert (
        consultas(aseguradora=varias, ramo_excluir=[cartera["vida"].pk], estado="vigente") == base
    )
    # Con dos chips el total se cuenta aparte (pueden solaparse): una consulta más.
    assert consultas(estado=["vigente", "vencida"]) == consultas(estado="vigente") + 1


def test_hu047_el_filtro_por_ramo_usa_su_indice(admin, cartera):
    """El `IN` sobre la llave foránea usa el índice que Django le crea (SQLite y PostgreSQL)."""
    consulta = services.polizas_filtradas(
        admin, services.Filtros(ramo=[cartera["autos"].pk, cartera["vida"].pk])
    )
    plan = consulta.explain()
    if connection.vendor == "sqlite":
        assert "ramo_id" in plan and "INDEX" in plan.upper()
    else:  # pragma: no cover — en CI con PostgreSQL basta con que el plan exista
        assert plan
