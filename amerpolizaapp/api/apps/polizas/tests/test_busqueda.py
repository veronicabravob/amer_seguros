"""HU-003: búsqueda global de pólizas (normalización y predicado de coincidencia)."""

import pytest

from apps.clientes.models import Cliente
from apps.core.busqueda import normalizar
from apps.polizas import services
from apps.polizas.models import Poliza

pytestmark = pytest.mark.usefixtures("hoy_fijo")


@pytest.fixture
def admin(crear_usuario):
    return crear_usuario()


@pytest.fixture
def cartera(crear_poliza, crear_cliente_poliza, crear_aseguradora):
    andina = crear_cliente_poliza(nombre="Andina Construcciones SAS", documento="800.451.223-2")
    persona = Cliente.objects.create(
        tipo="Persona",
        tipo_documento="C.C.",
        documento="79.512.334",
        nombres="Álvaro",
        apellidos="Salgado Guzmán",
        telefono="1",
        estado="Cliente",
    )
    mundial = crear_aseguradora(nombre="Mundial de Seguros", nit="860.004.875-6")
    return {
        "numero": crear_poliza(numero="994-0024-14"),
        "andina": crear_poliza(numero="AND-1", cliente=andina, fin=10),
        "asegurado": crear_poliza(numero="ASG-1", asegurado=persona, fin=200),
        "aseguradora": crear_poliza(numero="MUN-1", aseguradora=mundial),
        "otra": crear_poliza(numero="OTRA-9"),
    }


def numeros(q, **filtros):
    return {p.numero for p in services.buscar_texto(Poliza.objects.filter(**filtros), q)}


def test_hu003_normalizacion_minusculas_acentos_y_espacios():
    assert normalizar("  ÁNDINA   Vía ") == "andina via"
    assert normalizar("Ándina") == normalizar("andina") == normalizar("ANDINA")


def test_hu003_ca1_por_numero_contenido(cartera):
    assert numeros("994-0024") == {"994-0024-14"}
    assert numeros("0024-1") == {"994-0024-14"}


def test_hu003_ca2_por_nombre_del_tomador(cartera):
    assert numeros("construcciones") == {"AND-1"}


def test_hu003_ca2_por_nombre_o_documento_del_asegurado(cartera):
    assert numeros("salgado") == {"ASG-1"}
    assert numeros("79512334") == {"ASG-1"}


@pytest.mark.parametrize("texto", ["800.451.223", "800451223", "800 451", "800-451-223-2"])
def test_hu003_ca2_documento_sin_puntos_ni_guion(cartera, texto):
    assert numeros(texto) == {"AND-1"}


def test_hu003_rn2_por_aseguradora(cartera):
    assert numeros("mundial") == {"MUN-1"}


@pytest.mark.parametrize("texto", ["andina", "ANDINA", "Ándina", "  AnDiNa  "])
def test_hu003_ca4_insensible_a_mayusculas_y_acentos(cartera, texto):
    assert numeros(texto) == {"AND-1"}


def test_hu003_ca4_acentos_en_el_dato_guardado(cartera):
    assert numeros("alvaro") == numeros("ÁLVARO") == {"ASG-1"}


def test_hu003_ca3_sin_coincidencias(cartera):
    assert numeros("no existe") == set()


def test_hu003_texto_vacio_no_filtra(cartera):
    assert len(numeros("")) == len(numeros(None)) == len(numeros("   ")) == 5


def test_hu003_ca5_interseccion_con_el_chip_y_conteos(admin, cartera):
    pagina = services.listar_polizas(admin, services.Filtros(q="andina", estado="por_vencer"))
    assert [f["numero"] for f in pagina.resultados] == ["AND-1"]
    assert pagina.total == 1
    assert pagina.conteos["todas"] == 1
    vacia = services.listar_polizas(admin, services.Filtros(q="andina", estado="vencida"))
    assert vacia.total == 0
    assert vacia.total_agencia == 5


def test_hu003_endpoint_q(cliente_admin, cartera):
    r = cliente_admin.get("/api/polizas", {"q": "ANDINA"})
    assert r.status_code == 200
    assert [f["numero"] for f in r.json()["resultados"]] == ["AND-1"]
