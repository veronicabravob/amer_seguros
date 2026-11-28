"""Esquemas compartidos por todas las apps."""

from typing import Any

from ninja import Field, Schema


class ErrorOut(Schema):
    """Cuerpo único de error del API (ver `config.api`).

    Úsalo en el `response=` de los endpoints para documentar sus errores::

        @router.post("/", response={201: AseguradoraOut, 409: ErrorOut, 422: ErrorOut})
    """

    codigo: str
    mensaje: str
    campo: str | None = None
    detalle: Any | None = None


# --- HU-024: acciones masivas -------------------------------------------------------------


class LoteIn(Schema):
    """`POST /api/<modulo>/acciones-masivas` (HU-024 design D3)."""

    accion: str = Field(..., description="Clave de la acción registrada para el módulo")
    ids: list[int] = Field(..., description="Entre 1 y 100 identificadores")


class ResultadoRegistroOut(Schema):
    id: int
    ok: bool
    motivo: str | None = Field(None, description="Por qué no se procesó (sólo si `ok` es false)")


class LoteOut(Schema):
    lote: str = Field(..., description="Identificador del lote en la bitácora")
    accion: str
    etiqueta: str
    total: int
    procesados: int
    fallidos: int
    resultados: list[ResultadoRegistroOut]
