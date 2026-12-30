"""Esquemas del expediente de la póliza (E9): anexos, archivos, cobros, siniestros e historial."""

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

from ninja import Field, Schema

from .schemas import Dinero, FormaPago, Periodicidad

# --- HU-027: anexos -------------------------------------------------------------------------


class AnexoIn(Schema):
    """`POST /api/polizas/{id}/anexos` (HU-054 D3).

    `prima_neta` es la prima **del anexo** (positiva): `tipo_movimiento` dice si se cobra o se
    devuelve. `null` = sin movimiento de prima. `fecha` es el nombre anterior de `fecha_inicio`.
    """

    motivo_id: int | None = None
    fecha_expedicion: date | None = Field(None, description="Fecha de expedición del anexo")
    fecha_inicio: date | None = Field(None, description="Fecha de inicio del anexo")
    fecha: date | None = Field(None, description="Sinónimo anterior de `fecha_inicio`")
    descripcion: str = Field("", max_length=500)
    tipo_movimiento: Literal["cobro", "devolucion"] = Field(
        "cobro", description="Cobro adicional o devolución (exclusión o retiro)"
    )
    prima_neta: Dinero | None = Field(None, description="Prima neta del anexo (sin signo)")
    valor_asegurado: Dinero | None = Field(None, description="Nuevo valor asegurado")


class ValoresAnexoOut(Schema):
    """Los valores visibles de una liquidación (sin comisiones, HU-020 RN-2)."""

    prima_neta: Dinero
    valor_iva: Dinero
    prima_total: Dinero
    total_pagar: Dinero
    valor_asegurado: Dinero


class AnexoOut(Schema):
    id: int
    numero: int
    motivo_id: int
    motivo: str
    fecha: date = Field(..., description="La fecha de inicio (nombre anterior)")
    fecha_inicio: date
    fecha_expedicion: date | None
    descripcion: str
    tipo_movimiento: Literal["cobro", "devolucion"] | None = Field(
        None, description="`null` si el anexo no mueve la prima"
    )
    prima_neta: Decimal | None = Field(None, description="Prima neta del anexo, con signo")
    valor_iva: Decimal
    prima_total: Decimal = Field(..., description="Prima del anexo con IVA, con signo")
    total_pagar: Decimal
    valor_asegurado: Decimal | None = Field(None, description="Nuevo valor asegurado")
    cambia_valores: bool
    anterior: ValoresAnexoOut | None = Field(None, description="Liquidación antes del anexo")
    nueva: ValoresAnexoOut | None = Field(None, description="Liquidación que dejó el anexo")
    creado_por: str | None
    creado_en: datetime

    @staticmethod
    def resolve_motivo(obj) -> str:
        return obj.motivo.nombre

    @staticmethod
    def resolve_fecha(obj) -> date:
        return obj.fecha_inicio

    @staticmethod
    def resolve_anterior(obj):
        return obj.liquidacion_anterior or None

    @staticmethod
    def resolve_nueva(obj):
        return obj.liquidacion_nueva or None

    @staticmethod
    def resolve_creado_por(obj) -> str | None:
        return obj.creado_por.nombre if obj.creado_por_id else None


# --- HU-028: archivos -----------------------------------------------------------------------


class ArchivoDescripcionIn(Schema):
    """HU-052: el nuevo nombre del documento (vacío lo quita, salvo en el tipo «Otro»)."""

    descripcion: str = Field("", max_length=120)


class ArchivoOut(Schema):
    """Sin la ruta interna ni la huella: el contenido sólo sale por la descarga autenticada."""

    id: int
    nombre: str
    tamano: int = Field(..., description="Bytes")
    tipo_contenido: str
    tipo_documento: str | None = Field(
        None, description="HU-032: poliza, tarjeta_propiedad, cedula u otro (vacío: sin tipo)"
    )
    tipo_documento_texto: str | None = None
    descripcion: str | None = Field(
        None, description="HU-052: nombre del documento («Cámara de comercio»); vacío: sin nombre"
    )
    subido_por: str | None
    subido_en: datetime

    @staticmethod
    def resolve_tipo_documento(obj) -> str | None:
        return obj.tipo_documento or None

    @staticmethod
    def resolve_tipo_documento_texto(obj) -> str | None:
        return obj.get_tipo_documento_display() if obj.tipo_documento else None

    @staticmethod
    def resolve_descripcion(obj) -> str | None:
        return obj.descripcion or None

    @staticmethod
    def resolve_subido_por(obj) -> str | None:
        return obj.creado_por.nombre if obj.creado_por_id else None

    @staticmethod
    def resolve_subido_en(obj) -> datetime:
        return obj.creado_en


# --- HU-029: bitácora de cobro --------------------------------------------------------------


# HU-048: opciones cerradas como en el modelo. `""` sigue llegando al servicio, que responde el
# 422 con el campo («Elige un canal…») o toma el valor por omisión (AMER, Otro).
CanalGestion = Literal["", "llamada", "whatsapp", "correo", "visita"]
ResultadoGestion = Literal[
    "", "no_contesta", "volver_a_llamar", "pago_comprometido", "informacion_enviada", "se_niega"
]
RecibidoPorPago = Literal["", "amer", "aseguradora"]
MedioPago = Literal[
    "", "efectivo", "transferencia", "consignacion", "tarjeta", "link_aseguradora", "otro"
]


class GestionIn(Schema):
    canal: CanalGestion = Field("", description="llamada, whatsapp, correo o visita (RN-1)")
    resultado: ResultadoGestion = Field("", description="Resultado de la gestión (D2)")
    observacion: str = Field("", max_length=500)
    fecha_compromiso: date | None = Field(None, description='Obligatoria con "Pago comprometido"')
    proximo_contacto: date | None = None


class GestionOut(Schema):
    id: int
    canal: str
    canal_texto: str
    resultado: str
    resultado_texto: str
    observacion: str
    fecha_compromiso: date | None
    proximo_contacto: date | None
    registrado_por: str | None
    registrado_en: datetime

    @staticmethod
    def resolve_canal_texto(obj) -> str:
        return obj.get_canal_display()

    @staticmethod
    def resolve_resultado_texto(obj) -> str:
        return obj.get_resultado_display()

    @staticmethod
    def resolve_registrado_por(obj) -> str | None:
        return obj.creado_por.nombre if obj.creado_por_id else None

    @staticmethod
    def resolve_registrado_en(obj) -> datetime:
        return obj.creado_en


class PagoIn(Schema):
    valor: Dinero | None = None
    fecha: date | None = Field(None, description="Por defecto, hoy; no puede ser futura")
    referencia: str = Field("", max_length=120)
    recibido_por: RecibidoPorPago = Field(
        "amer", description="HU-033: `amer` (AMER) o `aseguradora` (la aseguradora directo)"
    )
    medio: MedioPago = Field(
        "otro",
        description="HU-033: efectivo, transferencia, consignacion, tarjeta, "
        "link_aseguradora u otro",
    )
    cuota_id: int | None = Field(
        None, description="HU-033: cuota a la que se abona primero; el resto, a las más antiguas"
    )


class AplicacionOut(Schema):
    cuota_id: int
    numero: int
    valor: Dinero

    @staticmethod
    def resolve_numero(obj) -> int:
        return obj.cuota.numero


class PagoOut(Schema):
    id: int
    valor: Dinero
    fecha: date
    referencia: str
    recibido_por: str
    recibido_por_texto: str
    medio: str
    medio_texto: str
    aplicaciones: list[AplicacionOut] = Field(
        default_factory=list, description="HU-033: a qué cuotas se aplicó"
    )
    recibo_id: int | None = Field(None, description="HU-034: recibo (sólo si lo recibió AMER)")
    recibo_numero: str | None = None
    reversa_de_id: int | None = Field(
        None, description="HU-034: si es un reverso, el pago que revierte (valor negativo)"
    )
    anulado: bool = Field(False, description="HU-034: el pago tiene reverso (su recibo se anuló)")
    registrado_por: str | None
    registrado_en: datetime

    @staticmethod
    def _recibo(obj):
        """El recibo del pago o, en un reverso, el del pago revertido."""
        return obj.recibo or (obj.reversa_de.recibo if obj.reversa_de_id else None)

    @staticmethod
    def resolve_recibo_id(obj) -> int | None:
        recibo = PagoOut._recibo(obj)
        return recibo.pk if recibo else None

    @staticmethod
    def resolve_recibo_numero(obj) -> str | None:
        recibo = PagoOut._recibo(obj)
        return recibo.numero if recibo else None

    @staticmethod
    def resolve_anulado(obj) -> bool:
        return hasattr(obj, "reverso")

    @staticmethod
    def resolve_recibido_por_texto(obj) -> str:
        return obj.get_recibido_por_display()

    @staticmethod
    def resolve_medio_texto(obj) -> str:
        return obj.get_medio_display() if obj.medio else ""

    @staticmethod
    def resolve_aplicaciones(obj) -> list:
        return sorted(obj.aplicaciones.all(), key=lambda a: a.cuota.numero)

    @staticmethod
    def resolve_registrado_por(obj) -> str | None:
        return obj.creado_por.nombre if obj.creado_por_id else None

    @staticmethod
    def resolve_registrado_en(obj) -> datetime:
        return obj.creado_en


class CuotaOut(Schema):
    """Una cuota de la cartera (HU-033 D4)."""

    id: int
    numero: int
    total_cuotas: int
    etiqueta: str = Field(..., description='"3/12"')
    fecha_vencimiento: date
    valor: Dinero
    pagado: Dinero
    saldo: Dinero
    estado: str = Field(..., description="Pagada, Vencida, Parcial o Pendiente (derivado)")
    dias_mora: int
    numero_recibo_aseguradora: str = Field("", description="HU-060 CA-4b: cambia cada mes")


class BitacoraCobroOut(Schema):
    estado: str = Field(..., description="Pagada, Pago comprometido, En mora o Pendiente (D3)")
    total_pagar: Dinero
    pagado: Dinero
    saldo: Dinero
    fecha_compromiso: date | None
    proximo_contacto: date | None
    pendiente: bool = Field(..., description="CA-5: el próximo contacto llegó y hay saldo")
    puede_registrar: bool
    gestiones: list[GestionOut]
    pagos: list[PagoOut]
    # HU-033: cartera.
    periodicidad: str | None = Field(None, description="Texto de la periodicidad")
    periodicidad_valor: str | None = Field(None, description="Valor: Unica, Anual, … Mensual")
    puede_cambiar_periodicidad: bool = False
    # HU-059: plan de pago.
    forma_pago: str = Field("", description="Contado, Financiado, Acuerdo o Fraccionado")
    dia_pago: int | None = None
    numero_cuotas: int | None = None
    valores_cuotas: list[Dinero] = Field(default_factory=list)
    puede_cambiar_plan: bool = False
    plan_texto: str = Field("", description="«Financiado · Mensual · 10 cuotas · día 16»")
    cuotas_vencidas: int = 0
    saldo_vencido: Dinero = Decimal("0")
    cuotas: list[CuotaOut] = Field(default_factory=list)


class PlanPagoIn(Schema):
    """HU-059: el plan de pago. Contado ignora periodicidad, cuotas, día y valores."""

    forma_pago: FormaPago = Field(..., description="Contado, Financiado, Acuerdo o Fraccionado")
    periodicidad: Periodicidad | None = Field(None, description="Semestral, … Mensual")
    numero_cuotas: int | None = Field(
        None, ge=1, le=12, description="1 a 12; vacío = según la vigencia"
    )
    dia_pago: int | None = Field(
        None, ge=1, le=31, description="1 a 31; vacío = 30 días tras el periodo"
    )
    valores_cuotas: list[Dinero] | None = Field(
        None, description="Sólo Acuerdo de pago: el valor de cada cuota (suman el total)"
    )


class CuotaPreviaOut(Schema):
    numero: int
    fecha_vencimiento: date
    valor: Dinero
    pagado: Dinero
    conservada: bool = Field(..., description="Tiene abonos: no cambia con el plan nuevo")


class VistaPreviaPlanOut(Schema):
    cuotas: list[CuotaPreviaOut]
    pagado: Dinero
    pendiente: Dinero
    aviso: str | None = None
    advertencias: list[str] = Field(default_factory=list)


class PeriodicidadIn(Schema):
    periodicidad: str | None = Field(
        None, description="Unica, Anual, Semestral, Trimestral, Bimestral o Mensual"
    )


# --- HU-030: siniestros e historial ---------------------------------------------------------


class SiniestroIn(Schema):
    fecha_ocurrencia: date | None = None
    descripcion: str = Field("", max_length=500)
    valor_reclamado: Dinero | None = None
    confirmar_fuera_de_vigencia: bool = Field(
        False, description="CA-3: confirma una ocurrencia fuera de la vigencia"
    )
    numero_radicado: str = Field(
        "", max_length=40, description="HU-053: número de radicado ante la aseguradora (opcional)"
    )
    observacion: str = Field(
        "", max_length=2000, description="HU-053: observación de la gestión (opcional)"
    )


class SiniestroGestionIn(Schema):
    """HU-053: `PATCH /api/siniestros/{id}`. Un campo en `null` (o ausente) no se toca."""

    numero_radicado: str | None = Field(None, max_length=40)
    observacion: str | None = Field(None, max_length=2000)


class EstadoSiniestroIn(Schema):
    estado_id: int | None = None


class EstadoRefOut(Schema):
    id: int
    nombre: str
    color: str


class CambioSiniestroOut(Schema):
    id: int
    estado_anterior: str | None
    estado_nuevo: str
    usuario: str | None
    fecha: datetime

    @staticmethod
    def resolve_estado_anterior(obj) -> str | None:
        return obj.estado_anterior.nombre if obj.estado_anterior_id else None

    @staticmethod
    def resolve_estado_nuevo(obj) -> str:
        return obj.estado_nuevo.nombre

    @staticmethod
    def resolve_usuario(obj) -> str | None:
        return obj.creado_por.nombre if obj.creado_por_id else None

    @staticmethod
    def resolve_fecha(obj) -> datetime:
        return obj.creado_en


class EdicionSiniestroOut(Schema):
    """HU-053: un cambio del número de radicado o de la observación, con quién y cuándo."""

    id: int
    campo: str = Field(..., description="numero_radicado u observacion")
    campo_texto: str
    antes: str
    despues: str
    usuario: str | None
    fecha: datetime

    @staticmethod
    def resolve_campo_texto(obj) -> str:
        return obj.get_campo_display()

    @staticmethod
    def resolve_usuario(obj) -> str | None:
        return obj.creado_por.nombre if obj.creado_por_id else None

    @staticmethod
    def resolve_fecha(obj) -> datetime:
        return obj.creado_en


class SiniestroOut(Schema):
    id: int
    numero: int
    fecha_ocurrencia: date
    descripcion: str
    valor_reclamado: Dinero
    estado: EstadoRefOut
    fuera_de_vigencia: bool
    numero_radicado: str = Field("", description="HU-053: vacío si aún no se radica")
    observacion: str = Field("", description="HU-053: qué ha pasado en la gestión")
    cambios: list[CambioSiniestroOut] = Field(..., description="Del más reciente al más antiguo")
    ediciones: list[EdicionSiniestroOut] = Field(
        ...,
        description="HU-053: cambios de radicado y observación, del más reciente al más antiguo",
    )

    @staticmethod
    def resolve_cambios(obj) -> list:
        return sorted(obj.cambios.all(), key=lambda c: (c.creado_en, c.pk), reverse=True)

    @staticmethod
    def resolve_ediciones(obj) -> list:
        return sorted(obj.ediciones.all(), key=lambda c: (c.creado_en, c.pk), reverse=True)


class CambioHistorialOut(Schema):
    campo: str
    antes: Any = None
    despues: Any = None


class EntradaHistorialOut(Schema):
    id: int
    tipo: str
    etiqueta: str
    resumen: str
    usuario: str | None
    fecha: datetime
    poliza_id: int
    poliza_numero: str
    cambios: list[CambioHistorialOut]
