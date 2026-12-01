"""Esquemas de entrada y salida de las sedes."""

from datetime import datetime

from ninja import Field, Schema


class SedeIn(Schema):
    """Datos que captura el Administrador. El conteo de usuarios no se recibe (RN-3)."""

    nombre: str = Field(..., max_length=80, examples=["Duitama"])
    correo: str = Field(..., max_length=254, examples=["duitama@amerseguros.com"])
    telefono: str = Field(..., max_length=30, examples=["+57 (608) 700 1001"])
    direccion: str = Field(..., max_length=160, examples=["Cra 15 # 10-20"])
    ciudad: str = Field(..., max_length=80, examples=["Duitama"])
    es_principal: bool = False


class SedeOut(Schema):
    id: int
    nombre: str
    correo: str
    telefono: str
    direccion: str
    ciudad: str
    es_principal: bool
    usuarios: int = Field(..., description="Usuarios asignados, calculado")
    creado_en: datetime
