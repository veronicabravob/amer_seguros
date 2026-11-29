"""Fixtures del tablero: reutiliza las fábricas de pólizas (fechas relativas a `HOY`)."""

from apps.polizas.tests.conftest import (  # noqa: F401
    HOY,
    crear_aseguradora,
    crear_cliente_poliza,
    crear_poliza,
    crear_ramo,
    hoy_fijo,
    sede_de_caja,
)
