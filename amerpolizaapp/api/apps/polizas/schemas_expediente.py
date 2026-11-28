"""Esquemas del expediente de la póliza (E9): anexos, archivos, cobros, siniestros e historial."""

from datetime import date, datetime

from ninja import Field, Schema

from .schemas import Dinero

# --- HU-027: anexos -------------------------------------------------------------------------


class AnexoIn(Schema):
    """`POST /api/polizas/{id}/anexos`. Prima y valor asegurado en `null` = sin cambio (D2)."""

    motivo_id: int | None = None
    fecha: date | None = None
    descripcion: str = Field("", max_length=500)
    prima_neta: Dinero | None = Field(None, description="Nueva prima neta (dispara la liquidación)")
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
    fecha: date
    descripcion: str
    cambia_valores: bool
    anterior: ValoresAnexoOut | None = Field(None, description="Liquidación antes del anexo")
    nueva: ValoresAnexoOut | None = Field(None, description="Liquidación que dejó el anexo")
    creado_por: str | None
    creado_en: datetime

    @staticmethod
    def resolve_motivo(obj) -> str:
        return obj.motivo.nombre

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


class ArchivoOut(Schema):
    """Sin la ruta interna ni la huella: el contenido sólo sale por la descarga autenticada."""

    id: int
    nombre: str
    tamano: int = Field(..., description="Bytes")
    tipo_contenido: str
    subido_por: str | None
    subido_en: datetime

    @staticmethod
    def resolve_subido_por(obj) -> str | None:
        return obj.creado_por.nombre if obj.creado_por_id else None

    @staticmethod
    def resolve_subido_en(obj) -> datetime:
        return obj.creado_en
