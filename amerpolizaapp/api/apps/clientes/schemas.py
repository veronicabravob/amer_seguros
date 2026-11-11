"""Esquemas de entrada y salida de los clientes."""

from datetime import datetime
from typing import Literal

from ninja import Field, Schema

TipoCliente = Literal["Persona", "Empresa", "Consorcio"]
EstadoCliente = Literal["Prospecto", "Cliente", "Inactivo"]


class ClienteFilaOut(Schema):
    """Una fila del listado (HU-008)."""

    id: int
    tipo: TipoCliente
    nombre: str
    tipo_documento: str
    documento: str
    telefono: str
    correo: str
    ciudad: str
    estado: EstadoCliente
    polizas: int = Field(..., description="Pólizas asociadas, calculado")
    creado_en: datetime


class ConteosOut(Schema):
    todos: int
    Cliente: int
    Prospecto: int
    Inactivo: int


class ClientePaginaOut(Schema):
    resultados: list[ClienteFilaOut]
    total: int = Field(..., description="Clientes que cumplen todos los filtros")
    total_agencia: int = Field(..., description="Todos los clientes de la agencia")
    pagina: int
    tam: int
    paginas: int
    conteos: ConteosOut = Field(..., description="Por estado, con los filtros salvo el estado")
    ciudades: list[str]
