"""Esquemas de entrada y salida de las pólizas."""

import json
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from ninja import Field, Schema
from pydantic import field_validator

from apps.core import limites

from .schemas_riesgos import RiesgoIn, RiesgoPropuestaOut

EstadoFiltro = Literal["vigente", "por_vencer", "vencida", "no_renovable", "nueva", "cancelada"]
DocumentoFiltro = Literal["pendientes"]


class DocumentoOut(Schema):
    """Un tipo de documento de la póliza (HU-032): `poliza`, `tarjeta_propiedad`, `cedula`."""

    tipo: str
    etiqueta: str


class DocumentoRequeridoOut(DocumentoOut):
    origen: Literal["cargar", "cliente", "poliza_anterior", "otra_poliza"] = Field(
        ...,
        description="Cómo se cumple: cargándolo, con la cédula de la ficha del cliente, con el "
        "de la póliza anterior (renovación) o con la cédula de otra póliza del tomador (HU-057)",
    )


class DocumentosPolizaOut(Schema):
    exigidos: list[DocumentoOut] = Field(..., description="Los que exige la línea del ramo")
    pendientes: list[DocumentoOut] = Field(..., description="Los que le faltan a la póliza")


EstadoVigencia = Literal[
    "Vigente", "Por vencer", "Vencida", "No renovable", "Cancelada", "Renovada"
]


class PolizaFilaOut(Schema):
    """Una póliza del listado (HU-012, design D5). Sin comisiones."""

    id: int
    numero: str
    tipo: str
    riesgo: str
    cliente_id: int
    cliente: str
    documento: str
    aseguradora_id: int
    aseguradora: str
    ramo_id: int
    ramo: str
    prima_total: Decimal = Field(..., description="Prima anual, IVA incluido")
    fecha_inicio: date
    fecha_fin: date
    estado: str = Field(..., description="Ciclo de vida almacenado: Vigente, Cancelada, Renovada")
    estado_vigencia: EstadoVigencia = Field(..., description="Calculado contra la fecha de hoy")
    dias_restantes: int = Field(..., description="Negativo si ya venció")
    avance: int = Field(..., ge=0, le=100, description="% de la vigencia transcurrido")
    etiqueta_dias: str
    nueva: bool
    renovacion: bool
    asesor: str | None
    documentos_pendientes: list[DocumentoOut] = Field(
        default_factory=list, description="HU-032: documentos obligatorios que le faltan"
    )


class ConteosOut(Schema):
    todas: int
    vigente: int
    por_vencer: int
    vencida: int
    no_renovable: int = Field(0, description="HU-064: vencidas marcadas como no renovables")
    nueva: int
    cancelada: int = Field(0, description="HU-045: pólizas con estado Cancelada")


class OpcionOut(Schema):
    id: int
    nombre: str


class PolizaPaginaOut(Schema):
    resultados: list[PolizaFilaOut]
    total: int = Field(..., description="Pólizas que cumplen todos los filtros")
    total_agencia: int = Field(..., description="Todas las pólizas visibles para el usuario")
    pagina: int
    tam: int
    paginas: int
    conteos: ConteosOut = Field(..., description="Por chip, con los filtros salvo el estado")
    aseguradoras: list[OpcionOut]
    ramos: list[OpcionOut]


# --- HU-013: detalle ------------------------------------------------------------------------


class ParteOut(Schema):
    """Tomador o asegurado (HU-013 CA-3)."""

    id: int
    nombre: str
    tipo_documento: str
    documento: str
    tipo_persona: Literal["Natural", "Jurídica"]


class BeneficiarioOut(Schema):
    aplica: bool = Field(..., description="¿El ramo exige beneficiario oneroso? (CA-4)")
    nombre: str
    documento: str
    en_remision: bool


class LiquidacionOut(Schema):
    """Valores guardados con la póliza (HU-015 RN-3).

    Comisión, retenciones y comisión neta en `null` sin `comisiones.ver` (HU-020 RN-2).
    """

    prima_neta: Decimal
    iva_prima: Decimal = Field(..., description="IVA de la prima: prima anual − prima neta")
    gastos_expedicion: Decimal
    iva_gastos: Decimal = Field(..., description="IVA de los gastos (0 si el ramo no lo exige)")
    pct_iva: Decimal
    valor_iva: Decimal = Field(..., description="IVA de la prima + IVA de los gastos")
    prima_total: Decimal = Field(..., description="Prima anual, IVA incluido")
    total_pagar: Decimal = Field(..., description="Prima neta + gastos + IVA")
    valor_asegurado: Decimal
    pct_comision: Decimal | None
    valor_comision: Decimal | None = Field(..., description="Sobre la prima neta")
    pct_retencion: Decimal | None
    valor_retencion: Decimal | None
    pct_retencion_iva: Decimal | None
    valor_retencion_iva: Decimal | None
    pct_retencion_ica: Decimal | None
    valor_retencion_ica: Decimal | None
    comision_neta: Decimal | None = Field(..., description="Comisión − retenciones")


class AnexosValoresOut(Schema):
    """HU-054 CA-7: la prima de la emisión y el neto de los anexos (la póliza guarda el total)."""

    cantidad: int = Field(..., description="Anexos con prima (cobro o devolución)")
    prima_neta_inicial: Decimal
    prima_neta_anexos: Decimal = Field(..., description="Con signo: las devoluciones restan")
    prima_total_inicial: Decimal
    prima_total_anexos: Decimal


Dinero = limites.Dinero
Porcentaje = limites.Porcentaje


class LiquidarIn(Schema):
    """`POST /api/polizas/liquidar` (HU-015 D9). Los opcionales en `null` toman la propuesta."""

    ramo_id: int
    aseguradora_id: int
    prima: Dinero = Field(..., description="Prima neta (modo neta) o total con IVA (modo total)")
    modo: Literal["neta", "total"] = "neta"
    gastos_expedicion: Dinero | None = None
    pct_iva: Porcentaje | None = None
    pct_comision: Porcentaje | None = Field(None, description="Sólo con `comisiones.ver`")
    valor_asegurado: Dinero | None = None


class LiquidacionCalculadaOut(LiquidacionOut):
    modo: Literal["neta", "total"]
    aplica_iva: bool
    calcular_iva_gastos: bool
    base_comision: Literal["prima_neta"]


class ContadoresOut(Schema):
    anexos: int
    archivos: int
    siniestros: int
    riesgos: int = Field(0, description="HU-050: riesgos activos (sólo colectivas)")


class PolizaDetalleOut(PolizaFilaOut):
    fecha_expedicion: date | None
    renovable: bool
    forma_pago: str
    periodicidad: str | None = Field(None, description="HU-033: periodicidad del pago (texto)")
    asesor_id: int | None
    vendedor_id: int | None = Field(None, description="HU-017")
    vendedor: str | None = Field(None, description="Nombre del vendedor (HU-017)")
    sede: str | None
    tomador: ParteOut
    asegurado: ParteOut
    relacion: str
    beneficiario: BeneficiarioOut
    liquidacion: LiquidacionOut
    anexos_valores: AnexosValoresOut | None = Field(
        None, description="HU-054: prima inicial y de los anexos (null sin anexos con prima)"
    )
    contadores: ContadoresOut
    puede_editar: bool = Field(..., description="¿Puede este usuario editar esta póliza? (D4)")
    renovar: "RenovacionDisponibleOut"
    anexos: "RenovacionDisponibleOut" = Field(
        ..., description="HU-027 D4: ¿admite anexos? y, si no, por qué"
    )
    poliza_origen: "PolizaRefOut | None" = None
    renovaciones: list["PolizaRefOut"] = []
    documentos: DocumentosPolizaOut = Field(..., description="HU-032 D6")
    observaciones: str = Field("", description="HU-044: notas libres de la póliza")
    cancelar: "RenovacionDisponibleOut" = Field(
        ..., description="HU-045: ¿se puede cancelar? y, si no, por qué"
    )
    puede_cancelar: bool = Field(False, description="HU-045: ¿tiene `polizas.cancelar`?")
    cancelacion: "CancelacionOut | None" = Field(
        None,
        description="HU-045: fecha, motivo, observación, quién y devolución, si está cancelada",
    )
    reactivar: "RenovacionDisponibleOut" = Field(
        ..., description="HU-045 D8: ¿se puede reactivar? (sólo las canceladas)"
    )


class RenovacionDisponibleOut(Schema):
    """HU-016 D4: ¿se puede renovar? y, si no, por qué."""

    disponible: bool
    motivo: str


class CancelacionOut(Schema):
    """HU-045 D1. En una cancelada importada del sistema anterior todo llega vacío."""

    fecha: date | None
    motivo: str | None
    observacion: str
    usuario: str | None
    registrada_en: datetime | None
    importada: bool = Field(..., description="Cancelada en el sistema anterior, sin datos")
    dias_vigencia: int | None = None
    dias_no_causados: int | None = None
    devolucion_sugerida: Decimal | None = Field(None, description="Prima con IVA no causada")
    valor_devolucion: Decimal | None = Field(None, description="La registrada (editable)")
    ajuste_comision: Decimal | None = Field(None, description="Sólo con `comisiones.ver`")


class CancelarIn(Schema):
    """`POST /api/polizas/{id}/cancelar` (HU-045 D2, D7)."""

    fecha: date | None = Field(None, description="Por omisión hoy; ni futura ni antes del inicio")
    motivo_id: int | None = Field(None, description="Motivo activo marcado «Cancelación»")
    observacion: str = Field("", description="Obligatoria, hasta 1000 caracteres")
    valor_devolucion: Dinero | None = Field(
        None, description="Devolución registrada; por omisión la sugerida a prorrata"
    )
    ajuste_comision: Dinero | None = Field(
        None, description="Sólo con `comisiones.ver`; por omisión el sugerido"
    )


class PropuestaCancelacionOut(Schema):
    """`GET /api/polizas/{id}/cancelacion/propuesta?fecha=` (HU-045 D7)."""

    dias_vigencia: int
    dias_causados: int
    dias_no_causados: int
    prima_neta_no_causada: Decimal
    iva_no_causado: Decimal
    total_devolver: Decimal = Field(..., description="Prima con IVA × no causados / vigencia")
    ajuste_comision: Decimal | None = Field(None, description="Sólo con `comisiones.ver`")


class ReactivarIn(Schema):
    """`POST /api/polizas/{id}/reactivar` (HU-045 D8)."""

    fecha: date | None = Field(
        None, description="Por omisión hoy; ni futura ni antes de la cancelación"
    )
    observacion: str = Field("", description="Obligatoria, hasta 1000 caracteres")


class PolizaRefOut(Schema):
    id: int
    numero: str


# --- HU-014: emisión ------------------------------------------------------------------------

TipoPoliza = Literal["Individual", "Colectiva", "Agrupadora"]
Periodicidad = Literal["Unica", "Anual", "Semestral", "Trimestral", "Bimestral", "Mensual"]
# HU-059.
FormaPago = Literal["Contado", "Financiado", "Fraccionado", "Acuerdo"]
TipoColectivo = Literal["", "Empleados", "Deudores", "Estudiantes", "Asociados", "Empresarial"]
CriterioAgrupacion = Literal["", "Por cliente", "Por ramo", "Por aseguradora"]
# HU-048: tope de los conteos (asegurados, pólizas a agrupar): cabe en un entero de PostgreSQL.
MAXIMO_CONTEO = 1_000_000


class PolizaIn(Schema):
    """`POST /api/polizas` (HU-014 D2, D3). Los ajustes en `null` toman la propuesta (RN-4)."""

    tipo: TipoPoliza = "Individual"
    numero: str = Field("", max_length=40)
    cliente_id: int | None = None
    aseguradora_id: int | None = None
    ramo_id: int | None = None
    tipo_colectivo: TipoColectivo | None = Field(None, description="Obligatorio en Colectiva")
    numero_asegurados: int | None = Field(
        None, le=MAXIMO_CONTEO, description="Obligatorio en Colectiva (≥ 1)"
    )
    criterio_agrupacion: CriterioAgrupacion | None = Field(
        None, description="Obligatorio en Agrupadora"
    )
    polizas_a_agrupar: int | None = Field(None, ge=0, le=MAXIMO_CONTEO)
    fecha_inicio: date | None = None
    fecha_fin: date | None = None
    renovable: bool = True
    riesgo: str = Field("", max_length=200, description="Obligatorio en Individual")
    prima_neta: Dinero | None = None
    gastos_expedicion: Dinero | None = None
    pct_iva: Porcentaje | None = None
    pct_comision: Porcentaje | None = Field(None, description="Sólo con `comisiones.ver`")
    valor_asegurado: Dinero | None = None
    vendedor_id: int | None = Field(
        None, description="Vendedor activo (HU-017); por defecto, el enlazado a quien emite"
    )
    fecha_expedicion: date | None = Field(
        None,
        description="HU-051: obligatoria (422 si falta), libre frente al inicio; año 1900–2100",
    )
    periodicidad: Periodicidad | None = Field(
        None,
        description="HU-033: por omisión Única (contado) o, al renovar, la de la póliza de origen",
    )
    forma_pago: FormaPago | None = Field(
        None, description="HU-059: Contado, Financiado o Acuerdo; vacío = según la periodicidad"
    )
    numero_cuotas: int | None = Field(
        None, ge=1, le=12, description="HU-059: 1 a 12; vacío = según la vigencia"
    )
    dia_pago: int | None = Field(
        None, ge=1, le=31, description="HU-059: 1 a 31; vacío = 30 días tras el periodo"
    )
    observaciones: str = Field(
        "", max_length=2000, description="HU-044: notas libres de la póliza (opcional)"
    )
    riesgos: list[RiesgoIn] = Field(
        default_factory=list,
        max_length=limites.MAXIMO_RIESGOS_EMISION,
        description="HU-050: riesgos de la Colectiva (vehículos o personas). Con riesgos, la prima "
        "neta es su suma y el número de asegurados su cantidad; en otro tipo se ignoran",
    )


class PolizaExistenteOut(Schema):
    """HU-044 D2: la póliza que ya tiene el número, para enlazar a ella."""

    id: int
    numero: str
    aseguradora: str
    cliente: str


class NumeroDisponibleOut(Schema):
    disponible: bool
    mensaje: str
    poliza: PolizaExistenteOut | None = Field(
        None, description="HU-044: la póliza que ya usa el número (en cualquier aseguradora)"
    )
    misma_aseguradora: bool = Field(
        False, description="HU-044: la existente es de la misma aseguradora (bloquea)"
    )


class ObservacionesIn(Schema):
    """`PATCH /api/polizas/{id}/observaciones` (HU-044 D4)."""

    observaciones: str = Field("", max_length=2000)


class VendedorAsignableOut(Schema):
    """Vendedor del paso 4 (HU-017 D1)."""

    id: int
    nombre: str
    sede: str | None

    @staticmethod
    def resolve_sede(obj):
        return obj.sede.nombre if obj.sede_id else None


class BorradorIn(Schema):
    datos: dict = Field(
        default_factory=dict,
        description="Lo capturado en el asistente, tal cual (máximo 256 KB en JSON)",
    )
    paso: int = Field(1, ge=1, le=4)

    @field_validator("datos")
    @classmethod
    def _tamano_razonable(cls, datos: dict) -> dict:
        """HU-048: el borrador es lo que se escribió en el asistente; 256 KB sobra (HU-050)."""
        tamano = len(json.dumps(datos, default=str, ensure_ascii=False).encode("utf-8"))
        if tamano > limites.MAXIMO_BYTES_BORRADOR:
            raise ValueError("El borrador es demasiado grande")
        return datos


class BorradorOut(Schema):
    datos: dict
    paso: int
    actualizado_en: datetime


# --- HU-016: renovación ---------------------------------------------------------------------


class DatosRenovacionOut(Schema):
    tipo: str
    cliente_id: int
    cliente_nombre: str
    aseguradora_id: int
    ramo_id: int
    riesgo: str
    tipo_colectivo: str
    numero_asegurados: int | None
    criterio_agrupacion: str
    polizas_a_agrupar: int | None
    fecha_inicio: date
    fecha_fin: date
    renovable: bool
    prima_neta: Decimal
    valor_asegurado: Decimal
    vendedor_id: int | None
    periodicidad: str = Field(..., description="HU-033: la de la póliza de origen")
    riesgos: list[RiesgoPropuestaOut] = Field(
        default_factory=list,
        description="HU-050 D8: los riesgos activos, con la fecha de ingreso de la renovación",
    )


class PropuestaRenovacionOut(Schema):
    poliza_id: int
    numero: str
    disponible: bool
    motivo: str
    datos: DatosRenovacionOut
