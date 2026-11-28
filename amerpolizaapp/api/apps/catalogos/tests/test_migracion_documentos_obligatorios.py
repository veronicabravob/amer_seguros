"""HU-032 D2 — las migraciones de documentos obligatorios, hacia adelante y en reversa."""

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

ANTES = [("catalogos", "0006_ramo_principal_fk"), ("polizas", "0010_siniestros")]
DESPUES = [
    ("catalogos", "0008_documentos_obligatorios_autos"),
    ("polizas", "0011_archivopoliza_tipo_documento"),
]


def _migrar(destino):
    executor = MigrationExecutor(connection)
    executor.loader.build_graph()
    executor.migrate(destino)
    return executor.loader.project_state(destino).apps


def _ultimas():
    executor = MigrationExecutor(connection)
    return executor.loader.graph.leaf_nodes()


@pytest.fixture
def restaurar(transactional_db):
    """Deja la base en la última migración al terminar, pase lo que pase."""
    yield
    _migrar(_ultimas())


@pytest.mark.django_db(transaction=True)
def test_hu032_d2_autos_queda_con_sus_tres_documentos(restaurar):
    apps = _migrar(ANTES)
    RamoPrincipal = apps.get_model("catalogos", "RamoPrincipal")
    # Otra escritura del mismo nombre también es Autos/Vehículos.
    RamoPrincipal.objects.filter(nombre="Autos/Vehículos").update(
        nombre="AUTOS / VEHICULOS", nombre_normalizado="autos / vehiculos"
    )
    RamoPrincipal.objects.create(nombre="Autos Clásicos", nombre_normalizado="autos clasicos")

    apps = _migrar(DESPUES)

    RamoPrincipal = apps.get_model("catalogos", "RamoPrincipal")
    documentos = dict(RamoPrincipal.objects.values_list("nombre", "documentos_obligatorios"))
    assert documentos.pop("AUTOS / VEHICULOS") == ["poliza", "tarjeta_propiedad", "cedula"]
    assert set(map(tuple, documentos.values())) == {()}
    ArchivoPoliza = apps.get_model("polizas", "ArchivoPoliza")
    assert ArchivoPoliza._meta.get_field("tipo_documento").default == ""


@pytest.mark.django_db(transaction=True)
def test_hu032_d2_sin_la_linea_de_autos_no_falla(restaurar):
    apps = _migrar(ANTES)
    RamoPrincipal = apps.get_model("catalogos", "RamoPrincipal")
    Ramo = apps.get_model("catalogos", "Ramo")
    Ramo.objects.filter(ramo_principal__nombre="Autos/Vehículos").delete()
    RamoPrincipal.objects.filter(nombre="Autos/Vehículos").delete()

    apps = _migrar(DESPUES)

    RamoPrincipal = apps.get_model("catalogos", "RamoPrincipal")
    assert not RamoPrincipal.objects.exclude(documentos_obligatorios=[]).exists()


@pytest.mark.django_db(transaction=True)
def test_hu032_d2_la_reversa_vacia_y_quita_las_columnas(restaurar):
    _migrar(DESPUES)

    apps = _migrar([("catalogos", "0007_ramoprincipal_documentos_obligatorios")])
    RamoPrincipal = apps.get_model("catalogos", "RamoPrincipal")
    assert not RamoPrincipal.objects.exclude(documentos_obligatorios=[]).exists()

    _migrar(ANTES)
    with connection.cursor() as cursor:
        columnas = {
            c.name
            for c in connection.introspection.get_table_description(
                cursor, "catalogos_ramoprincipal"
            )
        }
        de_archivos = {
            c.name
            for c in connection.introspection.get_table_description(cursor, "polizas_archivopoliza")
        }
    assert "documentos_obligatorios" not in columnas
    assert "tipo_documento" not in de_archivos
