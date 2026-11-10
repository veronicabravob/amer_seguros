"""Fixtures de las pruebas de `core`."""

import pytest
from django.db import connection

from apps.core.tests.test_modelo_auditable import CosaAuditada


@pytest.fixture(scope="session", autouse=True)
def tabla_cosa_auditada(django_db_setup, django_db_blocker):
    """Crea una vez la tabla del modelo de prueba `CosaAuditada`.

    El modelo no tiene migración (sólo existe en las pruebas), pero queda registrado en
    Django con una llave foránea a `Usuario`: si la tabla no existiera, borrar un usuario
    en cualquier prueba de esta carpeta fallaría al revisar sus filas relacionadas.
    """
    with django_db_blocker.unblock():
        if CosaAuditada._meta.db_table not in connection.introspection.table_names():
            with connection.schema_editor() as editor:
                editor.create_model(CosaAuditada)
