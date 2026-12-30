"""Esquemas de la edición de una póliza emitida (HU-056, design D1)."""

from datetime import date
from decimal import Decimal
from typing import Literal

from ninja import Field, Schema

from .schemas import (
    MAXIMO_CONTEO,
    CriterioAgrupacion,
    Dinero,
    FormaPago,
    Periodicidad,
    Porcentaje,
    TipoColectivo,
)

Relacion = Literal["Tomador y asegurado", "Familiar", "Laboral", "Contractual", "Otra"]


class PolizaEdicionIn(Schema):
    """`PATCH /api/polizas/{id}`: sólo los campos enviados cambian (D1). El tipo no se edita."""

    numero: str | None = Field(None, max_length=40)
    cliente_id: int | None = None
    asegurado_id: int | None = Field(None, description="`null` = el mismo tomador")
    relacion_asegurado: Relacion | None = None
    aseguradora_id: int | None = None
    ramo_id: int | None = None
    tipo_colectivo: TipoColectivo | None = None
    numero_asegurados: int | None = Field(None, le=MAXIMO_CONTEO)
    criterio_agrupacion: CriterioAgrupacion | None = None
    polizas_a_agrupar: int | None = Field(None, ge=0, le=MAXIMO_CONTEO)
    riesgo: str | None = Field(None, max_length=200)
    renovable: bool | None = None
    beneficiario_oneroso_nombre: str | None = Field(None, max_length=160)
    beneficiario_oneroso_documento: str | None = Field(None, max_length=30)
    beneficiario_en_remision: bool | None = None
    vendedor_id: int | None = Field(None, description="Un vendedor que el usuario puede asignar")
    observaciones: str | None = Field(None, max_length=2000)
    fecha_expedicion: date | None = None
    fecha_inicio: date | None = None
    fecha_fin: date | None = None
    periodicidad: Periodicidad | None = None
    forma_pago: FormaPago | None = Field(None, description="HU-059: Contado, Financiado o Acuerdo")
    numero_cuotas: int | None = Field(None, ge=1, le=12, description="HU-059: 1 a 12")
    dia_pago: int | None = Field(None, ge=1, le=31, description="HU-059: 1 a 31")
    prima_neta: Dinero | None = Field(None, description="La prima neta **inicial** (sin anexos)")
    gastos_expedicion: Dinero | None = None
    pct_iva: Porcentaje | None = None
    pct_comision: Porcentaje | None = Field(None, description="Sólo con `comisiones.ver`")
    valor_asegurado: Dinero | None = None


class ValoresEdicionOut(Schema):
    tipo: str
    numero: str
    cliente_id: int
    asegurado_id: int | None
    relacion_asegurado: str
    aseguradora_id: int
    ramo_id: int
    tipo_colectivo: str
    numero_asegurados: int | None
    criterio_agrupacion: str
    polizas_a_agrupar: int | None
    riesgo: str
    renovable: bool
    beneficiario_oneroso_nombre: str
    beneficiario_oneroso_documento: str
    beneficiario_en_remision: bool
    vendedor_id: int | None
    observaciones: str
    fecha_expedicion: date | None
    fecha_inicio: date
    fecha_fin: date
    periodicidad: str | None
    forma_pago: str = ""
    numero_cuotas: int | None = None
    dia_pago: int | None = None
    prima_neta: Decimal = Field(..., description="Prima neta inicial (sin anexos, HU-054)")
    gastos_expedicion: Decimal
    pct_iva: Decimal
    pct_comision: Decimal | None = Field(None, description="`null` sin `comisiones.ver`")
    valor_asegurado: Decimal


class ParteEdicionOut(Schema):
    id: int
    nombre: str
    documento: str


class AnexosEdicionOut(Schema):
    cantidad: int = Field(..., description="Anexos con prima")
    prima_neta: Decimal = Field(..., description="Σ prima neta de los anexos (con signo)")


class OpcionAseguradoraOut(Schema):
    id: int
    nombre: str
    activa: bool


class OpcionRamoOut(Schema):
    id: int
    nombre: str
    activo: bool
    aseguradoras: list[int] = Field(..., description="Aseguradoras asociadas al ramo")
    admite_beneficiario: bool


class OpcionVendedorOut(Schema):
    id: int
    nombre: str
    sede: str | None
    activo: bool


class OpcionesEdicionOut(Schema):
    aseguradoras: list[OpcionAseguradoraOut]
    ramos: list[OpcionRamoOut]
    vendedores: list[OpcionVendedorOut]
    relaciones: list[str]


class BloqueosEdicionOut(Schema):
    """D6: por grupo, por qué no se puede cambiar (vacío = se puede)."""

    dinero: str
    vigencia: str
    periodicidad: str
    aseguradora: str
    ramo: str
    asegurados: str


class EdicionOut(Schema):
    """`GET /api/polizas/{id}/edicion` (D1)."""

    poliza_id: int
    estado: str
    valores: ValoresEdicionOut
    cliente: ParteEdicionOut
    asegurado: ParteEdicionOut | None
    vendedor: str | None
    anexos: AnexosEdicionOut
    riesgos_activos: int
    ve_comision: bool
    opciones: OpcionesEdicionOut
    bloqueos: BloqueosEdicionOut
