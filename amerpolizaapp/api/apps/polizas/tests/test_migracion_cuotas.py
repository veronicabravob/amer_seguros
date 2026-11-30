"""HU-033 — la migración 0012 hacia adelante (pagos anteriores en `sin_dato`) y en reversa."""

from datetime import date
from decimal import Decimal

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor


def _con_polizas_en(migracion: str) -> list[tuple[str, str]]:
    """Todas las apps en su última migración, salvo pólizas en `migracion` y cobros en 0001.

    Cobros 0002 (HU-035) y siguientes dependen de pólizas 0013: con pólizas antes de esa
    migración, cobros sólo puede estar en 0001 (de la que depende pólizas 0013)."""
    hojas = MigrationExecutor(connection).loader.graph.leaf_nodes()
    return [n for n in hojas if n[0] not in ("polizas", "cobros")] + [
        ("cobros", "0001_recibos_cuadre_caja"),
        ("polizas", migracion),
    ]


def _migrar(destino):
    executor = MigrationExecutor(connection)
    executor.loader.build_graph()
    executor.migrate(destino)
    return executor.loader.project_state(destino).apps


def _ultimas():
    return MigrationExecutor(connection).loader.graph.leaf_nodes()


def _columnas(tabla: str) -> set[str]:
    with connection.cursor() as cursor:
        return {c.name for c in connection.introspection.get_table_description(cursor, tabla)}


@pytest.fixture
def sin_documentos_obligatorios():
    """Anula la fixture automática de `conftest`: aquí la base cambia de migración y aquella
    consulta columnas que una migración anterior aún no tiene."""


@pytest.fixture
def restaurar(transactional_db):
    """Parte de la última migración y la deja así al terminar, pase lo que pase."""
    _migrar(_ultimas())
    yield
    _migrar(_ultimas())


def _poliza_con_pago(apps):
    Aseguradora = apps.get_model("catalogos", "Aseguradora")
    Ramo = apps.get_model("catalogos", "Ramo")
    RamoPrincipal = apps.get_model("catalogos", "RamoPrincipal")
    Cliente = apps.get_model("clientes", "Cliente")
    Poliza = apps.get_model("polizas", "Poliza")
    PagoCobro = apps.get_model("polizas", "PagoCobro")
    # Las pruebas transaccionales vacían la base: la línea puede no existir.
    principal = RamoPrincipal.objects.first() or RamoPrincipal.objects.create(
        nombre="Línea Mig", nombre_normalizado="linea mig"
    )
    poliza = Poliza.objects.create(
        numero="MIG-1",
        numero_normalizado="mig-1",
        aseguradora=Aseguradora.objects.create(nombre="Aseguradora Mig", nit="860.026.182-5"),
        ramo=Ramo.objects.create(ramo_principal=principal, subramo="Migración"),
        cliente=Cliente.objects.create(
            tipo="Empresa", tipo_documento="NIT", documento="900.555.111-0", razon_social="Mig SAS"
        ),
        fecha_inicio=date(2026, 1, 1),
        fecha_fin=date(2027, 1, 1),
        total_pagar=Decimal("1000"),
    )
    PagoCobro.objects.create(poliza=poliza, valor=Decimal("100"), fecha=date(2026, 2, 1))
    return poliza


@pytest.mark.django_db(transaction=True)
def test_hu033_los_pagos_anteriores_quedan_sin_dato_y_los_nuevos_en_amer(restaurar):
    apps = _migrar(_con_polizas_en("0011_archivopoliza_tipo_documento"))
    poliza = _poliza_con_pago(apps)

    apps = _migrar(_con_polizas_en("0012_cuotas_cartera"))

    PagoCobro = apps.get_model("polizas", "PagoCobro")
    anterior = PagoCobro.objects.get()
    assert (anterior.recibido_por, anterior.medio) == ("sin_dato", "")
    nuevo = PagoCobro.objects.create(poliza_id=poliza.pk, valor=Decimal("5"), fecha=date.today())
    assert nuevo.recibido_por == "amer"
    assert apps.get_model("polizas", "Poliza").objects.get().periodicidad == ""


@pytest.mark.django_db(transaction=True)
def test_hu033_la_reversa_quita_tablas_y_columnas_y_conserva_los_pagos(restaurar):
    apps = _migrar(_con_polizas_en("0011_archivopoliza_tipo_documento"))
    _poliza_con_pago(apps)
    _migrar(_con_polizas_en("0012_cuotas_cartera"))
    assert "recibido_por" in _columnas("polizas_pagocobro")

    apps = _migrar(_con_polizas_en("0011_archivopoliza_tipo_documento"))

    assert "periodicidad" not in _columnas("polizas_poliza")
    assert {"recibido_por", "medio"}.isdisjoint(_columnas("polizas_pagocobro"))
    assert "polizas_cuota" not in connection.introspection.table_names()
    assert apps.get_model("polizas", "PagoCobro").objects.count() == 1
