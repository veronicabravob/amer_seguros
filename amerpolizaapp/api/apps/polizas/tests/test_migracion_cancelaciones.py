"""HU-045 — la migración 0016 pasa la cancelación de la póliza a su historial, y la reversa."""

from datetime import date
from decimal import Decimal

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

ANTES = [("polizas", "0015_cancelacion_de_poliza")]
DESPUES = [("polizas", "0016_historial_de_cancelaciones")]


def _migrar(destino):
    """Lleva `polizas` a `destino` y las demás apps a su última migración."""
    executor = MigrationExecutor(connection)
    executor.loader.build_graph()
    apps_destino = {app for app, _ in destino}
    destino = destino + [n for n in executor.loader.graph.leaf_nodes() if n[0] not in apps_destino]
    executor.migrate(destino)
    return executor.loader.project_state(destino).apps


@pytest.fixture
def sin_documentos_obligatorios():
    """Anula la fixture automática de `conftest`: aquí la base cambia de migración y aquella
    escribiría en tablas que, en otra migración, no tienen la columna."""


@pytest.fixture
def restaurar(transactional_db):
    """Empieza y termina con la base en la última migración, pase lo que pase."""
    _migrar(MigrationExecutor(connection).loader.graph.leaf_nodes())
    yield
    _migrar(MigrationExecutor(connection).loader.graph.leaf_nodes())


def _poliza(apps, **extra):
    Aseguradora = apps.get_model("catalogos", "Aseguradora")
    Ramo = apps.get_model("catalogos", "Ramo")
    Cliente = apps.get_model("clientes", "Cliente")
    aseguradora = Aseguradora.objects.create(
        nombre="Aseguradora Migración", nit="900111222-3", gira_neto=False
    )
    cliente = Cliente.objects.create(
        tipo="Persona", nombre="Cliente Migración", nombre_normalizado="cliente migracion"
    )
    return apps.get_model("polizas", "Poliza").objects.create(
        numero="MIG-1",
        numero_normalizado="mig-1",
        aseguradora=aseguradora,
        ramo=Ramo.objects.create(
            ramo_principal=apps.get_model("catalogos", "RamoPrincipal").objects.create(
                nombre="Línea migración", nombre_normalizado="linea migracion"
            ),
            subramo="Subramo migración",
            calcular_iva_gastos=False,
            aplica_iva=True,
            mostrar_mapa_oportunidad=True,
            activo=True,
        ),
        cliente=cliente,
        fecha_inicio=date(2026, 1, 1),
        fecha_fin=date(2027, 1, 1),
        prima_neta=Decimal("100"),
        **extra,
    )


@pytest.mark.django_db(transaction=True)
def test_hu045_la_cancelacion_pasa_al_historial_y_vuelve(restaurar):
    apps = _migrar(ANTES)
    motivo = apps.get_model("parametros", "MotivoPoliza").objects.create(
        nombre="Motivo migración", nombre_normalizado="motivo migracion", cancelacion=True
    )
    poliza = _poliza(
        apps,
        estado="Cancelada",
        fecha_cancelacion=date(2026, 6, 1),
        motivo_cancelacion=motivo,
        observacion_cancelacion="No pagó",
    )

    apps = _migrar(DESPUES)

    registro = apps.get_model("polizas", "CancelacionPoliza").objects.get(poliza_id=poliza.pk)
    assert (registro.fecha, registro.motivo_id, registro.observacion) == (
        date(2026, 6, 1),
        motivo.pk,
        "No pagó",
    )
    assert registro.reactivada_en is None

    apps = _migrar(ANTES)
    vuelta = apps.get_model("polizas", "Poliza").objects.get(pk=poliza.pk)
    assert (vuelta.fecha_cancelacion, vuelta.observacion_cancelacion) == (
        date(2026, 6, 1),
        "No pagó",
    )
