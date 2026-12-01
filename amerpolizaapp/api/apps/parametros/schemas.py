"""Esquemas de entrada y salida de los catálogos simples."""

from datetime import datetime

from ninja import Field, Schema


class CatalogoIn(Schema):
    nombre: str = Field(..., max_length=120, examples=["Incendio y/o rayo"])


class CatalogoOut(Schema):
    id: int
    nombre: str
    activo: bool
    creado_en: datetime


class MotivoIn(CatalogoIn):
    cancelacion: bool = False
    no_renovacion: bool = False
    anexo: bool = False


class MotivoOut(CatalogoOut):
    cancelacion: bool
    no_renovacion: bool
    anexo: bool


class EstadoSiniestroIn(CatalogoIn):
    color: str = Field(..., max_length=7, examples=["#1466D6"], description="Hexadecimal #RRGGBB")


class EstadoSiniestroOut(CatalogoOut):
    color: str


class EstadoIn(Schema):
    activo: bool
