"""Esquemas del módulo Cobros (HU-033 D10)."""

from datetime import date
from decimal import Decimal
from typing import Literal

from ninja import Field, Schema

EstadoPorCobrar = Literal["vencida", "parcial", "pendiente"]


class CuotaPorCobrarOut(Schema):
    id: int
    numero: int
    total_cuotas: int
    etiqueta: str = Field(..., description='"3/12"')
    poliza_id: int
    poliza_numero: str
    ramo: str
    cliente_id: int
    cliente: str
    documento: str
    aseguradora_id: int
    aseguradora: str
    vendedor: str | None
    fecha_vencimiento: date
    valor: Decimal
    pagado: Decimal
    saldo: Decimal
    estado: str = Field(..., description="Vencida, Parcial o Pendiente (derivado contra hoy)")
    dias_mora: int


class ConteosPorCobrarOut(Schema):
    todas: int
    vencida: int
    parcial: int
    pendiente: int


class TotalesPorCobrarOut(Schema):
    saldo: Decimal = Field(..., description="Saldo de las cuotas del filtro")
    vencido: Decimal = Field(..., description="Saldo vencido de las cuotas del filtro")


class OpcionOut(Schema):
    id: int
    nombre: str


class PorCobrarPaginaOut(Schema):
    resultados: list[CuotaPorCobrarOut]
    total: int
    pagina: int
    tam: int
    paginas: int
    conteos: ConteosPorCobrarOut = Field(..., description="Con los filtros salvo el estado")
    totales: TotalesPorCobrarOut = Field(..., description="Del filtro completo, estado incluido")
    aseguradoras: list[OpcionOut]
    vendedores: list[OpcionOut]
