"""HU-034 — migraciones cobros 0001 y polizas 0013 hacia adelante y en reversa (design)."""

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
def test_hu034_migracion_de_ida_y_vuelta(restaurar):
    assert {"cobros_recibocaja", "cobros_cuadrecaja"} <= _tablas()
    assert {"recibo_id", "reversa_de_id"} <= _columnas("polizas_pagocobro")

    _migrar([("polizas", "0012_cuotas_cartera"), ("cobros", None)])

    assert not {"cobros_recibocaja", "cobros_cuadrecaja"} & _tablas()
    assert not {"recibo_id", "reversa_de_id"} & _columnas("polizas_pagocobro")

    _migrar(_ultimas())
    assert {"cobros_recibocaja", "cobros_cuadrecaja"} <= _tablas()
    assert {"recibo_id", "reversa_de_id"} <= _columnas("polizas_pagocobro")
