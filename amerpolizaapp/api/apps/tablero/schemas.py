"""Esquemas de salida del tablero (HU-021)."""

from datetime import date
from decimal import Decimal
from typing import Literal

from ninja import Field, Schema

DESC_VARIACION = "% frente al cierre del mes anterior, un decimal; null sin historia (CA-3)"


class IndicadorConteoOut(Schema):
    valor: int
    anterior: int = Field(..., description="Valor al cierre del mes anterior")
    variacion: float | None = Field(None, description=DESC_VARIACION)


class IndicadorDineroOut(Schema):
    valor: Decimal = Field(..., description="Pesos, de la liquidación guardada")
    anterior: Decimal
    variacion: float | None = Field(None, description=DESC_VARIACION)


class IndicadorRenovacionesOut(IndicadorConteoOut):
    vencidas: int = Field(..., description="Renovaciones abiertas cuya póliza ya venció")


class KpisOut(Schema):
    fecha_corte: date = Field(..., description="Hoy, en la hora de Colombia")
    fecha_comparacion: date = Field(..., description="Último día del mes anterior")
    alcance: Literal["agencia", "propia"]
    polizas_activas: IndicadorConteoOut
    prima_cartera: IndicadorDineroOut
    por_vencer: IndicadorConteoOut
    renovaciones_abiertas: IndicadorRenovacionesOut
