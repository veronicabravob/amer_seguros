"""HU-036 — migración cobros 0003 hacia adelante y en reversa (design, Migration Plan)."""

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor


def _migrar(destino):
    executor = MigrationExecutor(connection)
    executor.loader.build_graph()
    executor.migrate(destino)


def _ultimas():
    return MigrationExecutor(connection).loader.graph.leaf_nodes()


def _tablas() -> set[str]:
    return set(connection.introspection.table_names())


@pytest.fixture
def sin_documentos_obligatorios():
    """Anula la fixture automática: aquí la base cambia de migración."""


@pytest.fixture
def restaurar(transactional_db):
    _migrar(_ultimas())
    yield
    _migrar(_ultimas())


@pytest.mark.django_db(transaction=True)
def test_hu036_migracion_de_ida_y_vuelta(restaurar):
    tablas = {"cobros_pagocomisionaseguradora", "cobros_aplicacioncomision"}
    assert tablas <= _tablas()

    _migrar([("cobros", "0002_giros_aseguradoras")])
    assert not tablas & _tablas()
    assert "cobros_giroaseguradora" in _tablas()

    _migrar(_ultimas())
    assert tablas <= _tablas()
