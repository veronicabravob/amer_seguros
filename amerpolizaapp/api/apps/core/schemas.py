"""Esquemas compartidos por todas las apps."""

from typing import Any

from ninja import Schema


class ErrorOut(Schema):
    """Cuerpo único de error del API (ver `config.api`).

    Úsalo en el `response=` de los endpoints para documentar sus errores::

        @router.post("/", response={201: AseguradoraOut, 409: ErrorOut, 422: ErrorOut})
    """

    codigo: str
    mensaje: str
    campo: str | None = None
    detalle: Any | None = None
