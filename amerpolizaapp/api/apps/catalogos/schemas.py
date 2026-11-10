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


# --- ramos (HU-005) -----------------------------------------------------------------------


class ComisionIn(Schema):
    aseguradora_id: int
    pct: Decimal
    gastos_defecto: Decimal = Decimal("0.00")


class RamoIn(Schema):
    """`comisiones` reemplaza por completo las del ramo; el orden define la principal."""

    ramo_principal: str = Field(max_length=40)
    subramo: str = Field(max_length=120)
    calcular_iva_gastos: bool = False
    mostrar_mapa_oportunidad: bool = True
    comisiones: list[ComisionIn] = []


class ComisionOut(Schema):
    aseguradora_id: int
    aseguradora_nombre: str
    aseguradora_pct_iva: Decimal
    aseguradora_activa: bool
    pct: Decimal
    gastos_defecto: Decimal

    @staticmethod
    def resolve_aseguradora_nombre(obj):
        return obj.aseguradora.nombre

    @staticmethod
    def resolve_aseguradora_pct_iva(obj):
        return obj.aseguradora.pct_iva

    @staticmethod
    def resolve_aseguradora_activa(obj):
        return obj.aseguradora.activa


class RamoOut(Schema):
    id: int
    ramo_principal: str
    subramo: str
    calcular_iva_gastos: bool
    mostrar_mapa_oportunidad: bool
    activo: bool
    creado_en: datetime
    comisiones: list[ComisionOut]
    aseguradora_principal: str | None
    adicionales: int

    @staticmethod
    def resolve_comisiones(obj):
        return list(obj.comisiones.all())

    @staticmethod
    def resolve_aseguradora_principal(obj):
        comisiones = list(obj.comisiones.all())
        return comisiones[0].aseguradora.nombre if comisiones else None

    @staticmethod
    def resolve_adicionales(obj):
        return max(len(obj.comisiones.all()) - 1, 0)


class EstadoRamoIn(Schema):
    activo: bool
