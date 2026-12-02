"""HU-049 CA-1 — la migración 0006 pasa las cuentas de Recepción a Técnico, y la reversa."""

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

ANTES = [("usuarios", "0005_usuario_sede_fk")]
DESPUES = [("usuarios", "0006_rol_tecnico")]


def _migrar(destino):
    """Lleva `usuarios` a `destino` y las demás apps a su última migración."""
    executor = MigrationExecutor(connection)
    executor.loader.build_graph()
    apps_destino = {app for app, _ in destino}
    destino = destino + [n for n in executor.loader.graph.leaf_nodes() if n[0] not in apps_destino]
    executor.migrate(destino)
    return executor.loader.project_state(destino).apps


@pytest.fixture
def restaurar(transactional_db):
    """Empieza y termina con la base en la última migración, pase lo que pase."""
    _migrar(MigrationExecutor(connection).loader.graph.leaf_nodes())
    yield
    _migrar(MigrationExecutor(connection).loader.graph.leaf_nodes())


def _cuenta(apps, correo, rol):
    return apps.get_model("usuarios", "Usuario").objects.create(
        correo=correo, nombre_usuario=correo.split("@")[0], nombre="Cuenta Ficticia", rol=rol
    )


def test_hu049_ca1_recepcion_pasa_a_tecnico_y_vuelve(restaurar):
    apps = _migrar(ANTES)
    _cuenta(apps, "recepcion.ficticia@amerseguros.com", "Recepción")
    _cuenta(apps, "cobros.ficticio@amerseguros.com", "Cobros")

    apps = _migrar(DESPUES)
    Usuario = apps.get_model("usuarios", "Usuario")
    roles = dict(Usuario.objects.values_list("correo", "rol"))
    assert roles["recepcion.ficticia@amerseguros.com"] == "Técnico"
    assert roles["cobros.ficticio@amerseguros.com"] == "Cobros"

    apps = _migrar(ANTES)
    Usuario = apps.get_model("usuarios", "Usuario")
    assert Usuario.objects.get(correo="recepcion.ficticia@amerseguros.com").rol == "Recepción"
