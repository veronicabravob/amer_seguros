"""Esquemas de entrada y salida de vendedores (HU-017)."""

from datetime import date, datetime
from decimal import Decimal

from ninja import Field, Schema

from apps.usuarios.permisos import puede

from .models import Vendedor


class ComisionAnualIn(Schema):
    anio: int = Field(..., ge=1, le=100, examples=[1])
    pct: Decimal = Field(..., ge=0, le=100, max_digits=5, decimal_places=2, examples=["12.00"])


class VendedorIn(Schema):
    """Datos del formulario. `comisiones_anuales` sólo cuenta con `comisiones_por_anio`.

    HU-049 D5: el esquema de comisión (`pct_comision`, `base_comision`, `comisiones_por_anio`,
    `comisiones_anuales`) sólo lo envía y lo cambia quien tiene `comisiones.ver`; para los demás
    el servicio lo ignora (conserva el guardado o, en un vendedor nuevo, 0 % sobre la prima neta).
    Por eso `pct_comision` es opcional aquí y obligatorio en el servicio con `comisiones.ver`.
    """

    nombre: str = Field(..., min_length=1, max_length=120, examples=["Álvaro Rueda Tovar"])
    tipo_persona: Vendedor.TipoPersona = Vendedor.TipoPersona.NATURAL
    tipo_documento: Vendedor.TipoDocumento = Vendedor.TipoDocumento.CC
    documento: str = Field(..., max_length=20, examples=["1.098.100.201"])
    celular: str = Field("", max_length=30)
    correo: str = Field("", max_length=254)
    cuenta_bancaria: str = Field("", max_length=40)
    sede_id: int | None = Field(None, examples=[1])
    usuario_id: int | None = None
    pct_comision: Decimal | None = Field(None, ge=0, le=100, max_digits=5, decimal_places=2)
    base_comision: Vendedor.BaseComision = Vendedor.BaseComision.PRIMA_NETA
    pct_iva: Decimal = Field(Decimal("19"), ge=0, le=100, max_digits=5, decimal_places=2)
    pct_retencion: Decimal = Field(Decimal("0"), ge=0, le=100, max_digits=5, decimal_places=2)
    pct_retencion_ica: Decimal = Field(Decimal("0"), ge=0, le=100, max_digits=5, decimal_places=2)
    es_agencia: bool = False
    comisiones_por_anio: bool = False
    comisiones_anuales: list[ComisionAnualIn] = Field(default_factory=list, max_length=100)
    activo: bool = True


class EstadoIn(Schema):
    activo: bool


class ComisionAnualOut(Schema):
    anio: int
    pct: Decimal


def _ve_comisiones(context) -> bool:
    """HU-020 RN-2 / HU-049 D5: sólo quien tiene `comisiones.ver` recibe el esquema de comisión."""
    request = (context or {}).get("request")
    return puede(getattr(request, "auth", None), "comisiones.ver")


class VendedorOut(Schema):
    """Un vendedor. Sin `comisiones.ver`, el esquema de comisión sale en `null` (HU-049 D5)."""

    id: int
    nombre: str
    tipo_persona: str
    tipo_documento: str
    documento: str
    celular: str
    correo: str
    cuenta_bancaria: str
    sede_id: int
    sede: str = Field(..., description="Nombre de la sede")
    usuario_id: int | None
    usuario: str | None = Field(None, description="Nombre de la cuenta enlazada")
    pct_comision: Decimal | None
    base_comision: str | None
    base_comision_texto: str | None
    pct_iva: Decimal
    pct_retencion: Decimal
    pct_retencion_ica: Decimal
    es_agencia: bool
    comisiones_por_anio: bool | None
    comisiones_anuales: list[ComisionAnualOut] | None
    activo: bool
    creado_en: datetime

    @staticmethod
    def resolve_sede(obj) -> str:
        return obj.sede.nombre

    @staticmethod
    def resolve_usuario(obj) -> str | None:
        return obj.usuario.nombre if obj.usuario_id else None

    @staticmethod
    def resolve_pct_comision(obj, context) -> Decimal | None:
        return obj.pct_comision if _ve_comisiones(context) else None

    @staticmethod
    def resolve_base_comision(obj, context) -> str | None:
        return obj.base_comision if _ve_comisiones(context) else None

    @staticmethod
    def resolve_base_comision_texto(obj, context) -> str | None:
        return obj.get_base_comision_display() if _ve_comisiones(context) else None

    @staticmethod
    def resolve_comisiones_por_anio(obj, context) -> bool | None:
        return obj.comisiones_por_anio if _ve_comisiones(context) else None

    @staticmethod
    def resolve_comisiones_anuales(obj, context) -> list | None:
        return list(obj.comisiones_anuales.all()) if _ve_comisiones(context) else None


class VendedorListaOut(Schema):
    resultados: list[VendedorOut]
    conteos: dict[str, int]


class VendedorAsignableOut(Schema):
    """Un vendedor del paso 4 del asistente (HU-014)."""

    id: int
    nombre: str
    sede: str | None = None

    @staticmethod
    def resolve_sede(obj) -> str | None:
        return obj.sede.nombre if obj.sede_id else None


# --- HU-018: comisión del vendedor ------------------------------------------------------------


class ComisionVendedorCampos(Schema):
    base: str = Field(
        ..., description="prima_neta, agencia_sin_deducciones, agencia_con_deducciones"
    )
    base_texto: str
    anio: int = Field(..., description="Año de vigencia (1 = emisión original)")
    valor_base: Decimal
    pct_comision: Decimal
    valor_comision: Decimal = Field(..., description="Comisión bruta del vendedor")
    pct_retencion: Decimal
    valor_retencion: Decimal
    pct_retencion_ica: Decimal
    valor_retencion_ica: Decimal
    pct_iva: Decimal
    valor_iva: Decimal
    neto: Decimal
    total_pagar: Decimal


class ComisionAgenciaOut(Schema):
    pct_comision: Decimal
    valor_comision: Decimal
    retenciones: Decimal
    comision_neta: Decimal


class VendedorRefOut(Schema):
    id: int
    nombre: str
    es_agencia: bool = False


class ComisionPolizaOut(ComisionVendedorCampos):
    poliza_id: int
    numero: str
    agencia: ComisionAgenciaOut
    vendedor: VendedorRefOut | None
    sin_vendedor: bool
    excede_agencia: bool


class ComisionFilaOut(ComisionVendedorCampos):
    id: int
    numero: str
    cliente: str
    fecha_expedicion: date | None
    estado: str
    renovacion: bool
    comision_agencia: Decimal


class TotalesOut(Schema):
    valor_comision: Decimal
    valor_retencion: Decimal
    valor_retencion_ica: Decimal
    valor_iva: Decimal
    neto: Decimal
    total_pagar: Decimal


class ConsultaPeriodoOut(Schema):
    vendedor: VendedorRefOut
    desde: date
    hasta: date
    polizas: list[ComisionFilaOut]
    cantidad: int
    totales: TotalesOut
