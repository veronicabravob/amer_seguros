"""HU-047: la exportación (HU-025) respeta los mismos filtros múltiples del listado."""

import csv
import io

import pytest

from apps.clientes.models import Cliente
from apps.core.models import Bitacora
from apps.exportaciones import services
from apps.polizas import services as polizas
from apps.polizas.models import Poliza

pytestmark = pytest.mark.django_db


def numeros(contenido: bytes) -> set[str]:
    filas = list(csv.reader(io.StringIO(contenido.decode("utf-8-sig"))))
    return {f[0] for f in filas[1:]}


@pytest.fixture
def cartera(hoy_fijo, crear_poliza, crear_aseguradora):
    otra = crear_aseguradora(nombre="Otra Aseguradora", nit="860.004.875-6")
    return {
        "otra": otra,
        "vigente": crear_poliza(fin=200),
        "por_vencer": crear_poliza(fin=10),
        "vencida": crear_poliza(fin=-5, aseguradora=otra),
        "cancelada": crear_poliza(estado=Poliza.Estado.CANCELADA),
    }


def test_hu047_exporta_exactamente_lo_del_listado_con_varios_valores(usuario_asesor, cartera):
    filtros = {"estado": ["por_vencer", "vencida"], "aseguradora_excluir": [cartera["otra"].pk]}
    archivo = services.exportar(usuario_asesor, "polizas", "csv", filtros=filtros)

    listado = polizas.polizas_filtradas(usuario_asesor, polizas.Filtros(**filtros))
    assert (
        numeros(archivo.contenido) == {p.numero for p in listado} == {cartera["por_vencer"].numero}
    )
    evento = Bitacora.objects.get(accion=Bitacora.Accion.EXPORTAR)
    assert evento.datos["filtros"] == filtros


def test_hu047_endpoint_de_polizas_con_listas_y_un_valor(cliente_asesor, cartera):
    cuerpo = {"formato": "csv", "filtros": {"estado": ["vigente", "vencida"]}}
    r = cliente_asesor.post("/api/exportar/polizas", cuerpo)
    assert r.status_code == 200, r.content
    assert numeros(r.content) == {cartera["vigente"].numero, cartera["vencida"].numero}
    # Compatibilidad: un solo valor como antes de HU-047.
    r = cliente_asesor.post(
        "/api/exportar/polizas", {"formato": "csv", "filtros": {"estado": "vencida"}}
    )
    assert numeros(r.content) == {cartera["vencida"].numero}
    malo = {"formato": "csv", "filtros": {"aseguradora": [0]}}
    assert cliente_asesor.post("/api/exportar/polizas", malo).status_code == 422


def test_hu047_endpoint_de_clientes_con_listas_y_exclusion(cliente_asesor, crear_cliente_poliza):
    crear_cliente_poliza(nombre="Andina SAS", ciudad="Tunja")
    crear_cliente_poliza(nombre="Boyacá SAS", ciudad="Duitama", estado=Cliente.Estado.PROSPECTO)
    crear_cliente_poliza(nombre="Inactiva SAS", ciudad="Tunja", estado=Cliente.Estado.INACTIVO)

    cuerpo = {"formato": "csv", "filtros": {"estado": ["Cliente", "Prospecto"]}}
    r = cliente_asesor.post("/api/exportar/clientes", cuerpo)
    assert r.status_code == 200, r.content
    assert numeros(r.content) == {"Andina SAS", "Boyacá SAS"}
    cuerpo = {"formato": "csv", "filtros": {"ciudad_excluir": ["tunja"]}}
    assert numeros(cliente_asesor.post("/api/exportar/clientes", cuerpo).content) == {"Boyacá SAS"}


def test_hu047_hu042_filtros_multiples_y_rango_de_fechas_a_la_vez(
    usuario_asesor, hoy_fijo, crear_poliza, crear_aseguradora
):
    from datetime import timedelta

    otra = crear_aseguradora(nombre="Otra Aseguradora", nit="860.004.875-6")
    dentro = crear_poliza(inicio=-5, fin=200, fecha_expedicion=hoy_fijo - timedelta(days=5))
    crear_poliza(
        inicio=-60, fin=200, fecha_expedicion=hoy_fijo - timedelta(days=60)
    )  # fuera del rango
    crear_poliza(
        inicio=-5, fin=200, fecha_expedicion=hoy_fijo - timedelta(days=5), aseguradora=otra
    )

    filtros = {
        "estado": ["vigente", "por_vencer"],
        "aseguradora_excluir": [otra.pk],
        "desde": hoy_fijo - timedelta(days=10),
        "hasta": hoy_fijo,
    }
    archivo = services.exportar(usuario_asesor, "polizas", "csv", filtros=filtros)
    assert numeros(archivo.contenido) == {dentro.numero}
