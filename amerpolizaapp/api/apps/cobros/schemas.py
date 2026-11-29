"""Esquemas del módulo Cobros (HU-033 D10)."""

from datetime import date, datetime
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


# --- HU-034: recibos y caja -----------------------------------------------------------------

EstadoRecibo = Literal["emitido", "anulado"]


class ReciboFilaOut(Schema):
    id: int
    numero: str = Field(..., description='Consecutivo por sede: "RC01-000042"')
    fecha: date
    sede_id: int
    sede: str
    cliente_id: int
    cliente: str
    documento: str
    polizas: list[str]
    valor: Decimal
    medio: str
    medio_texto: str
    estado: str
    estado_texto: str
    cuadre_id: int | None
    cuadre_fecha: date | None


class ConteosRecibosOut(Schema):
    todos: int
    emitido: int
    anulado: int


class RecibosPaginaOut(Schema):
    resultados: list[ReciboFilaOut]
    total: int
    pagina: int
    tam: int
    paginas: int
    conteos: ConteosRecibosOut = Field(..., description="Con los filtros salvo el estado")
    sedes: list[OpcionOut]


class SedeReciboOut(Schema):
    nombre: str
    direccion: str
    ciudad: str
    telefono: str
    correo: str


class CuotaAbonadaOut(Schema):
    numero: int
    etiqueta: str
    fecha_vencimiento: date
    valor: Decimal


class PagoReciboOut(Schema):
    id: int
    poliza_id: int
    poliza_numero: str
    aseguradora: str
    ramo: str
    fecha: date
    valor: Decimal
    cuotas: list[CuotaAbonadaOut]


class ReciboOut(ReciboFilaOut):
    consecutivo: int
    tipo_documento: str
    referencia: str
    sede_detalle: SedeReciboOut
    emitido_por: str | None
    emitido_en: datetime
    motivo_anulacion: str
    anulado_en: datetime | None
    anulado_por: str | None
    cuadre_anulacion_id: int | None
    pagos: list[PagoReciboOut]
    puede_anular: bool


class AnularReciboIn(Schema):
    motivo: str = Field("", max_length=300, description="Obligatorio, al menos 10 caracteres")


class TotalMedioOut(Schema):
    medio: str
    medio_texto: str
    recibido: Decimal
    anulado: Decimal
    neto: Decimal
    recibos: int


class AnulacionPendienteOut(ReciboFilaOut):
    anulado_en: datetime | None
    motivo_anulacion: str


class CajaOut(Schema):
    estado: str = Field(..., description='"Abierta": la caja en curso no se guarda (D6)')
    sede_id: int
    sede: str
    fecha: date
    desde: date | None = Field(..., description="Fecha del recibo más antiguo sin cuadrar")
    recibos: list[ReciboFilaOut]
    anulaciones: list[AnulacionPendienteOut]
    total_recibido: Decimal
    total_anulado: Decimal
    total_neto: Decimal
    efectivo_esperado: Decimal
    por_medio: list[TotalMedioOut]
    cerrada_hoy_id: int | None
    puede_cerrar: bool
    sedes: list[OpcionOut]


class CerrarCajaIn(Schema):
    sede_id: int | None = Field(None, description="Por omisión, la sede del usuario")
    efectivo_contado: Decimal | None = Field(None, max_digits=14, decimal_places=2)
    observacion: str = Field("", max_length=300)


class CuadreFilaOut(Schema):
    id: int
    estado: str
    sede_id: int
    sede: str
    fecha: date
    total_recibido: Decimal
    total_anulado: Decimal
    total_neto: Decimal
    efectivo_esperado: Decimal
    efectivo_contado: Decimal
    diferencia: Decimal = Field(..., description="Contado − esperado (negativa: faltante)")
    cerrado_por: str | None
    cerrado_en: datetime


class CuadresPaginaOut(Schema):
    resultados: list[CuadreFilaOut]
    total: int
    pagina: int
    tam: int
    paginas: int


class CuadreOut(CuadreFilaOut):
    observacion: str
    por_medio: list[TotalMedioOut]
    recibos: list[ReciboFilaOut]
    anulaciones: list[AnulacionPendienteOut]
