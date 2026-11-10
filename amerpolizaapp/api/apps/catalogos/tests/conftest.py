"""Fixtures de los catálogos."""

import pytest

from apps.catalogos import services
from apps.catalogos.nit import digito_verificacion


def nit_con_dv(base: str) -> str:
    """NIT normalizado con su DV correcto a partir de una base de nueve dígitos."""
    return f"{base[:3]}.{base[3:6]}.{base[6:]}-{digito_verificacion(base)}"


def datos_aseguradora(**cambios) -> dict:
    datos = {
        "nombre": "Aseguradora de Prueba",
        "nit": nit_con_dv("900111222"),
        "email": "contacto@prueba.example",
        "telefono": "+57 601 000 0000",
        "pct_iva": "19.00",
    }
    datos.update(cambios)
    return datos


@pytest.fixture
def crear_aseguradora(usuario_admin):
    """Fábrica: `crear_aseguradora(nombre=..., nit=...)` usando el servicio real."""

    def _crear(**cambios):
        return services.crear_aseguradora(usuario_admin, datos_aseguradora(**cambios))

    return _crear
