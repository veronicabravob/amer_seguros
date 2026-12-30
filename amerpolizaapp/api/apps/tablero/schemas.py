"""Esquema de salida del tablero renovado (HU-038, `GET /api/dashboard/resumen`)."""

from datetime import date
from decimal import Decimal
from typing import Literal

from ninja import Field, Schema

DESC_VARIACION = "% frente al periodo anterior, un decimal; null si el anterior es cero"


class ConteoComparadoOut(Schema):
    valor: int
    anterior: int = Field(..., description="Valor al cierre del mes anterior")
    variacion: float | None = Field(None, description=DESC_VARIACION)


class DineroComparadoOut(Schema):
    valor: Decimal = Field(..., description="Pesos, de la liquidación guardada")
    anterior: Decimal = Field(..., description="Mismo periodo del mes anterior")
    variacion: float | None = Field(None, description=DESC_VARIACION)


class PrimasMesOut(DineroComparadoOut):
    polizas: int = Field(..., description="Pólizas expedidas en el mes, sin canceladas")


class CarteraTotalOut(Schema):
    saldo: Decimal = Field(..., description="Saldo de las cuotas por cobrar")
    vencido: Decimal = Field(..., description="Saldo de las cuotas vencidas")
    cuotas_vencidas: int


class RenovacionesProximasOut(Schema):
    polizas: int = Field(..., description="Renovables vigentes que vencen en 30 días")
    prima: Decimal
    vencidas_sin_renovar: int = Field(..., description="Renovables vencidas en los últimos 30 días")


class IndicadoresOut(Schema):
    polizas_vigentes: ConteoComparadoOut
    primas_mes: PrimasMesOut
    comisiones_mes: DineroComparadoOut | None = Field(None, description="null sin comisiones.ver")
    cartera: CarteraTotalOut | None = Field(None, description="null sin cobros.ver")
    renovaciones: RenovacionesProximasOut


class MesProduccionOut(Schema):
    mes: str = Field(..., description="AAAA-MM")
    etiqueta: str = Field(..., description="Ene … Dic")
    polizas: int = Field(..., description="Pólizas expedidas en el mes, sin canceladas")
    renovaciones: int
    prima: Decimal
    comision: Decimal | None = Field(None, description="null sin comisiones.ver")
    actual: bool


class ProduccionOut(Schema):
    serie: list[MesProduccionOut] = Field(..., min_length=12, max_length=12)
    prima_total: Decimal = Field(..., description="Primas de los doce meses")


class VentanaRenovacionOut(Schema):
    desde: int = Field(..., description="Días desde hoy")
    hasta: int
    polizas: int
    prima: Decimal


class ResultadoRenovacionOut(Schema):
    dias: int = Field(..., description="Vencimientos de los últimos N días")
    renovadas: int
    sin_renovar: int
    no_renovables: int
    porcentaje_renovado: float | None = Field(None, description="null si no hubo vencimientos")


class RenovacionesOut(Schema):
    ventanas: list[VentanaRenovacionOut]
    resultado: ResultadoRenovacionOut


class TramoMoraOut(Schema):
    clave: Literal["al_dia", "d1_30", "d31_60", "d60"]
    etiqueta: str
    saldo: Decimal
    cuotas: int
    porcentaje: float = Field(..., description="% del saldo total")


class CarteraEdadesOut(Schema):
    saldo: Decimal
    tramos: list[TramoMoraOut]


class GrupoOut(Schema):
    nombre: str
    otros: int = Field(0, description="En «Otros», cuántos grupos suma")
    polizas: int
    prima: Decimal
    comision: Decimal | None = Field(None, description="null sin comisiones.ver")
    porcentaje: float = Field(..., description="% de la prima vigente")


class ComposicionOut(Schema):
    aseguradoras: list[GrupoOut]
    ramos: list[GrupoOut]
    vendedores: list[GrupoOut] | None = Field(None, description="null con cartera propia")


class CuotasVencidasOut(Schema):
    cuotas: int
    saldo: Decimal


class CuotasPorVencerOut(Schema):
    """HU-060 CA-2."""

    cuotas: int
    saldo: Decimal
    dias: int = Field(..., description="Días del atajo «Próximos N días» (10)")


class CompromisoOut(Schema):
    poliza_id: int
    numero: str
    cliente: str
    saldo: Decimal
    fecha: date = Field(..., description="Próximo contacto comprometido")


class CompromisosOut(Schema):
    total: int
    elementos: list[CompromisoOut] = Field(..., max_length=3)


class ParaHoyOut(Schema):
    vencidas: int = Field(..., description="Vigentes con fin anterior a hoy")
    por_vencer: int = Field(..., description="Vigentes que vencen en 30 días")
    cuotas_vencidas: CuotasVencidasOut | None = Field(None, description="null sin cobros.registrar")
    cuotas_por_vencer: CuotasPorVencerOut | None = Field(None, description="null sin cobros.ver")
    compromisos: CompromisosOut | None = Field(None, description="null sin cobros.ver")


class ResumenOut(Schema):
    fecha_corte: date = Field(..., description="Hoy, en la hora de Colombia")
    alcance: Literal["agencia", "propia"]
    indicadores: IndicadoresOut
    produccion: ProduccionOut
    renovaciones: RenovacionesOut
    cartera: CarteraEdadesOut | None = Field(None, description="null sin cobros.ver")
    composicion: ComposicionOut
    para_hoy: ParaHoyOut


class OpcionOut(Schema):
    id: int
    nombre: str


class OpcionesOut(Schema):
    """HU-047: opciones de los filtros del tablero."""

    aseguradoras: list[OpcionOut]
    ramos: list[OpcionOut]
    vendedores: list[OpcionOut] = Field(..., description="Vacía con cartera propia")
