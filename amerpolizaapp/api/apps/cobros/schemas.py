"""Esquemas del módulo Cobros (HU-033 D10)."""

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from ninja import Field, Schema

from apps.core import limites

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
    numero_recibo_aseguradora: str = Field("", description="HU-060 CA-4b: cambia cada mes")
    placas: list[str] = Field(default_factory=list, description="HU-060: vehículos activos")
    link_pago: bool = Field(False, description="HU-060 CA-9: la aseguradora tiene link de pago")
    ultimo_recordatorio: datetime | None = Field(None, description="HU-060 RN-2")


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


# --- HU-035: por pagar a aseguradoras y giros -----------------------------------------------


class SaldoAseguradoraOut(Schema):
    aseguradora_id: int
    aseguradora: str
    nit: str
    gira_neto: bool
    recibido: Decimal = Field(..., description="Aplicaciones de pagos recibidos por AMER, netas")
    girado: Decimal = Field(..., description="Detalles de giros registrados")
    saldo: Decimal = Field(..., description="Recibido − girado (negativo: saldo a favor de AMER)")
    a_favor: Decimal = Field(..., description="Suma de las cuotas con saldo a favor (≤ 0)")
    comision: Decimal | None = Field(
        ..., description="Comisión a descontar si gira neto; null sin `comisiones.ver`"
    )
    neto: Decimal = Field(..., description="Saldo − comisión")
    cuotas: int = Field(..., description="Cuotas con saldo por girar")
    desde: date | None = Field(..., description="Pago más antiguo por girar")


class TotalesPorPagarOut(Schema):
    recibido: Decimal
    girado: Decimal
    saldo: Decimal
    cuotas: int


class PorPagarOut(Schema):
    resultados: list[SaldoAseguradoraOut]
    totales: TotalesPorPagarOut


class AseguradoraGiroOut(Schema):
    id: int
    nombre: str
    nit: str
    cuenta_bancaria: str
    email: str
    gira_neto: bool


class CuotaPorGirarOut(Schema):
    cuota_id: int
    etiqueta: str
    poliza_id: int
    poliza_numero: str
    cliente: str
    documento: str
    fecha_pago: date = Field(..., description="Pago más antiguo por girar de la cuota")
    recibos: list[str]
    recibido: Decimal
    girado: Decimal
    pendiente: Decimal = Field(..., description="Negativo: saldo a favor (se descuenta)")
    comision: Decimal | None = Field(..., description="null sin `comisiones.ver`")
    neto: Decimal = Field(..., description="Pendiente − comisión (lo que se gira)")
    a_favor: bool


class TotalesPorGirarOut(Schema):
    por_girar: Decimal
    a_favor: Decimal
    saldo: Decimal
    comision: Decimal | None
    neto: Decimal
    cuotas: int


class DetallePorPagarOut(Schema):
    aseguradora: AseguradoraGiroOut
    cuotas: list[CuotaPorGirarOut]
    totales: TotalesPorGirarOut
    puede_girar: bool


class CuotaGiroIn(Schema):
    cuota_id: int
    valor: Decimal | None = Field(
        None, max_digits=14, decimal_places=2, description="Por omisión, todo su pendiente"
    )


class GiroIn(Schema):
    aseguradora_id: int | None = None
    fecha: date | None = Field(None, description="Por omisión, hoy")
    # El servicio valida la opción y responde el 422 con el campo (`MENSAJE_MEDIO`).
    medio: str = Field("", max_length=20)
    referencia: str = Field("", max_length=120)
    observacion: str = Field("", max_length=300)
    todo: bool = Field(False, description="Girar todo lo pendiente")
    cuotas: list[CuotaGiroIn] = Field(
        default_factory=list, max_length=limites.MAXIMO_CUOTAS_POR_OPERACION
    )


class GiroFilaOut(Schema):
    id: int
    numero: str = Field(..., description='Consecutivo: "GA-000042"')
    fecha: date
    aseguradora_id: int
    aseguradora: str
    medio: str
    medio_texto: str
    referencia: str
    gira_neto: bool
    total_primas: Decimal
    total_comision: Decimal | None = Field(..., description="null sin `comisiones.ver`")
    valor: Decimal = Field(..., description="Primas − comisión")
    estado: str
    estado_texto: str


class GirosPaginaOut(Schema):
    resultados: list[GiroFilaOut]
    total: int
    pagina: int
    tam: int
    paginas: int
    aseguradoras: list[OpcionOut]


class CuotaGiradaOut(Schema):
    cuota_id: int
    etiqueta: str
    poliza_id: int
    poliza_numero: str
    cliente: str
    documento: str
    recibos: list[str]
    valor: Decimal
    comision: Decimal | None


class GiroOut(GiroFilaOut):
    observacion: str
    aseguradora_detalle: AseguradoraGiroOut
    registrado_por: str | None
    registrado_en: datetime
    motivo_anulacion: str
    anulado_en: datetime | None
    anulado_por: str | None
    saldo_a_favor: Decimal
    cuotas: list[CuotaGiradaOut]
    puede_anular: bool


class AnularGiroIn(Schema):
    motivo: str = Field("", max_length=300, description="Obligatorio, al menos 10 caracteres")


# --- HU-036: comisiones por cobrar y pagos de comisiones ------------------------------------


class ComisionAseguradoraOut(Schema):
    aseguradora_id: int
    aseguradora: str
    nit: str
    gira_neto: bool
    causada: Decimal = Field(..., description="Comisión neta causada por lo pagado")
    cobrada: Decimal = Field(..., description="Pagos de comisiones + comisión de giros netos")
    cobrada_giros: Decimal = Field(..., description="Parte cobrada retenida en giros netos")
    por_cobrar: Decimal = Field(..., description="Causada − cobrada")
    cobrado_de_mas: Decimal = Field(..., description="Suma de las cuotas cobradas de más (≤ 0)")
    cuotas: int = Field(..., description="Cuotas con comisión por cobrar")
    desde: date | None = Field(..., description="Pago más antiguo por cobrar")


class TotalesComisionesOut(Schema):
    causada: Decimal
    cobrada: Decimal
    cobrada_giros: Decimal
    por_cobrar: Decimal
    cuotas: int


class ComisionesPorCobrarOut(Schema):
    resultados: list[ComisionAseguradoraOut]
    totales: TotalesComisionesOut


class CuotaComisionOut(Schema):
    cuota_id: int
    etiqueta: str
    poliza_id: int
    poliza_numero: str
    cliente: str
    documento: str
    estado_poliza: str
    fecha_pago: date | None = Field(..., description="Pago más antiguo que causa la comisión")
    vias: list[str] = Field(..., description="Quién recibió los pagos (AMER, aseguradora)")
    pagado: Decimal = Field(..., description="Pagado que causa comisión, neto de reversos")
    bruta: Decimal
    retenciones: Decimal
    causada: Decimal = Field(..., description="Comisión neta causada")
    cobrada_pagos: Decimal
    cobrada_giros: Decimal
    cobrada: Decimal
    por_cobrar: Decimal = Field(..., description="Negativo: cobrado de más (se descuenta)")
    cobrado_de_mas: bool


class TotalesComisionAseguradoraOut(Schema):
    causada: Decimal
    cobrada: Decimal
    cobrada_giros: Decimal
    por_cobrar: Decimal
    cobrado_de_mas: Decimal
    saldo: Decimal
    cuotas: int


class DetalleComisionesOut(Schema):
    aseguradora: AseguradoraGiroOut
    cuotas: list[CuotaComisionOut]
    totales: TotalesComisionAseguradoraOut
    puede_registrar: bool


class PagoComisionIn(Schema):
    aseguradora_id: int | None = None
    fecha: date | None = Field(None, description="Por omisión, hoy")
    # El servicio valida la opción y responde el 422 con el campo (`MENSAJE_MEDIO`).
    medio: str = Field("", max_length=20)
    referencia: str = Field("", max_length=120)
    observacion: str = Field("", max_length=300)
    retenciones: Decimal | None = Field(
        None, max_digits=14, decimal_places=2, description="Informadas por la aseguradora"
    )
    todo: bool = Field(False, description="Todo lo pendiente")
    valor: Decimal | None = Field(
        None,
        max_digits=14,
        decimal_places=2,
        description="Con `todo`: lo recibido, aplicado de lo más antiguo a lo más nuevo",
    )
    cuotas: list[CuotaGiroIn] = Field(
        default_factory=list, max_length=limites.MAXIMO_CUOTAS_POR_OPERACION
    )


class PagoComisionFilaOut(Schema):
    id: int
    numero: str = Field(..., description='Consecutivo: "PC-000042"')
    fecha: date
    aseguradora_id: int
    aseguradora: str
    medio: str
    medio_texto: str
    referencia: str
    valor: Decimal
    retenciones: Decimal
    estado: str
    estado_texto: str


class PagosComisionPaginaOut(Schema):
    resultados: list[PagoComisionFilaOut]
    total: int
    pagina: int
    tam: int
    paginas: int
    aseguradoras: list[OpcionOut]


class CuotaCobradaOut(Schema):
    cuota_id: int
    etiqueta: str
    poliza_id: int
    poliza_numero: str
    cliente: str
    documento: str
    valor: Decimal


class PagoComisionOut(PagoComisionFilaOut):
    observacion: str
    aseguradora_detalle: AseguradoraGiroOut
    registrado_por: str | None
    registrado_en: datetime
    motivo_anulacion: str
    anulado_en: datetime | None
    anulado_por: str | None
    cobrado_de_mas: Decimal
    cuotas: list[CuotaCobradaOut]
    puede_anular: bool


# --- HU-060: recordatorios de pago ----------------------------------------------------------

ClavePlantilla = Literal["recordatorio", "riesgo_cancelacion", "varias_polizas"]


class PlantillaCobroOut(Schema):
    clave: str
    nombre: str
    descripcion: str
    texto: str
    por_omision: bool = Field(..., description="Sin editar: usa el texto de fábrica")
    campos: list[str] = Field(..., description="Campos que admite, sin llaves")


class PlantillaCobroIn(Schema):
    texto: str = Field(..., max_length=2000)


class RecordatorioOut(Schema):
    plantilla: str
    texto: str
    telefono: str = Field(..., description="Con indicativo, sólo dígitos; vacío si no hay")
    enlace_whatsapp: str
    avisos: list[str] = Field(..., description="Sin link de pago, sin teléfono…")
    bloqueo: str | None = Field(None, description="RN-1: por qué no se puede enviar")
    enviado_en: datetime | None = Field(None, description="RN-2: último envío de esta plantilla")
    cuotas: list[int]


class RecordatorioEnvioIn(Schema):
    cuotas: list[int] = Field(..., min_length=1, max_length=limites.MAXIMO_CUOTAS_POR_OPERACION)
    plantilla: ClavePlantilla
    confirmar: bool = Field(False, description="RN-2: volver a enviar uno ya enviado")


class RecordatorioEnvioOut(Schema):
    registrados: int
    plantilla: str


class ReciboAseguradoraIn(Schema):
    numero_recibo_aseguradora: str = Field("", max_length=40)


class ReciboAseguradoraOut(Schema):
    id: int
    numero_recibo_aseguradora: str
