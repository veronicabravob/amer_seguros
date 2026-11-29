"""Fixtures de las pruebas de clientes."""

import pytest

from apps.clientes.models import Cliente
from apps.polizas.tests.conftest import (  # noqa: F401 - pólizas para HU-040
    crear_aseguradora,
    crear_cliente_poliza,
    crear_poliza,
    crear_ramo,
)


@pytest.fixture
def crear_cliente(db):
    """Fábrica: `crear_cliente(nombres="Ana", estado="Cliente", ...)` con datos ficticios."""
    contador = {"n": 0}

    def _crear(**extra) -> Cliente:
        contador["n"] += 1
        n = contador["n"]
        tipo = extra.pop("tipo", Cliente.Tipo.PERSONA)
        persona = tipo == Cliente.Tipo.PERSONA
        valores = {
            "tipo": tipo,
            "tipo_documento": "C.C." if persona else "NIT",
            "documento": f"{10_000_000 + n}" if persona else "",
            "nombres": f"Persona {n}" if persona else "",
            "apellidos": "Prueba" if persona else "",
            "razon_social": "" if persona else f"Empresa {n} SAS",
            "telefono": f"+57 310 000 {n:04d}",
            "ciudad": "Duitama",
            "estado": Cliente.Estado.PROSPECTO,
        }
        valores.update(extra)
        return Cliente.objects.create(**valores)

    return _crear
