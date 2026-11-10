"""Esquemas de entrada y salida de los catálogos."""

from datetime import datetime
from decimal import Decimal

from ninja import Schema
from pydantic import Field


class AseguradoraIn(Schema):
    """Campos editables. `activa` no está: se cambia sólo con `PATCH …/estado` (CA-6)."""

    nombre: str = Field(max_length=150)
    nit: str = Field(max_length=30)
    email: str = Field("", max_length=254)
    telefono: str = Field("", max_length=40)
    direccion: str = Field("", max_length=200)
    codigo_intermediario: str = Field("", max_length=40)
    cuenta_bancaria: str = Field("", max_length=60)
    link_pago: str = Field("", max_length=255)
    pct_iva: Decimal = Decimal("19.00")
    pct_retencion: Decimal = Decimal("0.00")
    pct_retencion_iva: Decimal = Decimal("0.00")
    pct_retencion_ica: Decimal = Decimal("0.00")


class AseguradoraOut(Schema):
    id: int
    nombre: str
    nit: str
    email: str
    telefono: str
    direccion: str
    codigo_intermediario: str
    cuenta_bancaria: str
    link_pago: str
    pct_iva: Decimal
    pct_retencion: Decimal
    pct_retencion_iva: Decimal
    pct_retencion_ica: Decimal
    activa: bool
    ramos: int = 0
    creado_en: datetime


class EstadoAseguradoraIn(Schema):
    activa: bool
