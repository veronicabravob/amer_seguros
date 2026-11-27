"""Esquemas de entrada y salida de las pólizas."""

from datetime import date
from decimal import Decimal
from typing import Literal

from ninja import Field, Schema

EstadoFiltro = Literal["vigente", "por_vencer", "vencida", "nueva"]
EstadoVigencia = Literal["Vigente", "Por vencer", "Vencida", "Cancelada", "Renovada"]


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


class ConteosOut(Schema):
    todas: int
    vigente: int
    por_vencer: int
    vencida: int
    nueva: int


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
    """Valores guardados con la póliza (HU-015 RN-3). Comisión `null` sin `comisiones.ver`."""

    prima_neta: Decimal
    gastos_expedicion: Decimal
    pct_iva: Decimal
    valor_iva: Decimal
    prima_total: Decimal
    total_pagar: Decimal
    valor_asegurado: Decimal
    pct_comision: Decimal | None
    valor_comision: Decimal | None


class ContadoresOut(Schema):
    anexos: int
    archivos: int
    siniestros: int


class PolizaDetalleOut(PolizaFilaOut):
    fecha_expedicion: date | None
    renovable: bool
    forma_pago: str
    asesor_id: int | None
    sede: str | None
    tomador: ParteOut
    asegurado: ParteOut
    relacion: str
    beneficiario: BeneficiarioOut
    liquidacion: LiquidacionOut
    contadores: ContadoresOut
    puede_editar: bool = Field(..., description="¿Puede este usuario editar esta póliza? (D4)")
