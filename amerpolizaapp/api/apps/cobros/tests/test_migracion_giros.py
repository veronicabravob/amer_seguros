"""HU-035 — migraciones cobros 0002 y catalogos 0009 hacia adelante y en reversa (design)."""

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


def _columnas(tabla: str) -> set[str]:
    with connection.cursor() as cursor:
        return {c.name for c in connection.introspection.get_table_description(cursor, tabla)}


@pytest.fixture
def sin_documentos_obligatorios():
    """Anula la fixture automática: aquí la base cambia de migración."""


@pytest.fixture
def restaurar(transactional_db):
    _migrar(_ultimas())
    yield
    _migrar(_ultimas())


@pytest.mark.django_db(transaction=True)
def test_hu035_migracion_de_ida_y_vuelta(restaurar):
    giros = {"cobros_giroaseguradora", "cobros_detallegiro"}
    assert giros <= _tablas()
    assert "gira_neto" in _columnas("catalogos_aseguradora")

    _migrar(
        [
            ("cobros", "0001_recibos_cuadre_caja"),
            ("catalogos", "0008_documentos_obligatorios_autos"),
        ]
    )

    assert not giros & _tablas()
    assert "gira_neto" not in _columnas("catalogos_aseguradora")

    _migrar(_ultimas())
    assert giros <= _tablas()
    assert "gira_neto" in _columnas("catalogos_aseguradora")
