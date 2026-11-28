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


TipoAtencion = Literal["vencida", "por_vencer", "renovacion", "cobro"]
AccionAtencion = Literal["renovar", "contactar", "gestionar", "recordar"]


class ElementoAtencionOut(Schema):
    poliza_id: int
    numero: str
    cliente_id: int
    cliente: str
    ramo: str
    tipo: TipoAtencion
    etiqueta_tipo: str
    color: Literal["red", "amb", "teal"] = Field(..., description="Semáforo (tokens del diseño)")
    dias_restantes: int = Field(..., description="Negativo si ya venció")
    detalle: str = Field(..., description="Número · ramo · días")
    accion: AccionAtencion
    etiqueta_accion: str


class PorTipoOut(Schema):
    vencida: int
    por_vencer: int
    renovacion: int
    cobro: int


class AtencionOut(Schema):
    total: int = Field(..., description="Todos los pendientes, aunque la bandeja muestre 10")
    por_tipo: PorTipoOut
    ver_todo: Literal["vencida", "por_vencer"] | None = Field(
        None, description="Chip del listado para 'Ver todo'"
    )
    elementos: list[ElementoAtencionOut] = Field(..., max_length=10)


class MesProduccionOut(Schema):
    mes: str = Field(..., description="AAAA-MM")
    etiqueta: str = Field(..., description="Ene … Dic")
    nuevas: int = Field(..., description="Pólizas expedidas en el mes que no son renovación")
    renovaciones: int
    prima: Decimal = Field(..., description="Prima anual de las pólizas nuevas del mes")
    actual: bool


class ProduccionOut(Schema):
    serie: list[MesProduccionOut]
    mes_actual: int = Field(..., description="Pólizas nuevas del mes en curso")
    variacion: float | None = Field(None, description="% frente al mes anterior; null si fue 0")


class RamoCarteraOut(Schema):
    ramo: str = Field(..., description="Ramo principal")
    polizas: int
    prima: Decimal = Field(..., description="Prima anual guardada de las pólizas vigentes")
    comision: Decimal | None = Field(None, description="null sin el permiso comisiones.ver")
    porcentaje: int = Field(..., ge=0, le=100, description="Barra frente al ramo de mayor prima")
