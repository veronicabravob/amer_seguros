"""HU-044 (respuesta de AMER) — la migración que hace exigir el Contrato en Cumplimiento."""

import importlib

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

ANTES = [("catalogos", "0009_aseguradora_gira_neto")]
DESPUES = [("catalogos", "0010_contrato_en_cumplimiento")]
migracion = importlib.import_module("apps.catalogos.migrations.0010_contrato_en_cumplimiento")


def _migrar(destino):
    executor = MigrationExecutor(connection)
    executor.loader.build_graph()
    executor.migrate(destino)
    return executor.loader.project_state(destino).apps


@pytest.fixture
def restaurar(transactional_db):
    """Empieza y termina con la base en la última migración, pase lo que pase."""
    _migrar(MigrationExecutor(connection).loader.graph.leaf_nodes())
    yield
    _migrar(MigrationExecutor(connection).loader.graph.leaf_nodes())


def _documentos(apps):
    RamoPrincipal = apps.get_model("catalogos", "RamoPrincipal")
    return dict(RamoPrincipal.objects.values_list("nombre", "documentos_obligatorios"))


@pytest.mark.django_db(transaction=True)
def test_hu044_cumplimiento_exige_el_contrato_y_conserva_lo_demas(restaurar):
    apps = _migrar(ANTES)
    RamoPrincipal = apps.get_model("catalogos", "RamoPrincipal")
    RamoPrincipal.objects.update(documentos_obligatorios=[])
    # Otra escritura del mismo nombre también es Cumplimiento (se crea si otra prueba la borró).
    RamoPrincipal.objects.update_or_create(
        nombre_normalizado="cumplimiento",
        defaults={"nombre": "CUMPLIMIENTO", "documentos_obligatorios": ["poliza"]},
    )

    apps = _migrar(DESPUES)

    documentos = _documentos(apps)
    assert documentos.pop("CUMPLIMIENTO") == ["poliza", "contrato"]
    assert all(docs == [] for docs in documentos.values())
    # Idempotente: correrla otra vez no repite el contrato.
    migracion.adelante(apps, None)
    assert _documentos(apps)["CUMPLIMIENTO"] == ["poliza", "contrato"]

    apps = _migrar(ANTES)
    assert _documentos(apps)["CUMPLIMIENTO"] == ["poliza"]


@pytest.mark.django_db(transaction=True)
def test_hu044_sin_la_linea_cumplimiento_no_falla(restaurar):
    apps = _migrar(ANTES)
    RamoPrincipal = apps.get_model("catalogos", "RamoPrincipal")
    Ramo = apps.get_model("catalogos", "Ramo")
    Ramo.objects.filter(ramo_principal__nombre="Cumplimiento").delete()
    RamoPrincipal.objects.filter(nombre="Cumplimiento").delete()
    RamoPrincipal.objects.update(documentos_obligatorios=[])

    apps = _migrar(DESPUES)

    assert (
        not apps.get_model("catalogos", "RamoPrincipal")
        .objects.exclude(documentos_obligatorios=[])
        .exists()
    )
