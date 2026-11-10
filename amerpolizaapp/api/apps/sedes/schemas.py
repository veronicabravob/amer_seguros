"""Esquemas de entrada y salida de las sedes."""

from datetime import datetime

from ninja import Field, Schema


class SedeIn(Schema):
    """Datos que captura el Administrador. El conteo de usuarios no se recibe (RN-3)."""

    nombre: str = Field(..., examples=["Duitama"])
    correo: str = Field(..., examples=["duitama@amerseguros.com"])
    telefono: str = Field(..., examples=["+57 (608) 700 1001"])
    direccion: str = Field(..., examples=["Cra 15 # 10-20"])
    ciudad: str = Field(..., examples=["Duitama"])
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
