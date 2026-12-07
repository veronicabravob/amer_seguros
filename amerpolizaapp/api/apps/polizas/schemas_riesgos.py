"""Esquemas de los riesgos de la póliza colectiva (HU-050)."""

from datetime import date
from decimal import Decimal
from typing import Literal

from ninja import Field, Schema

from apps.core import limites

# HU-048: anchos de las columnas de `RiesgoPoliza` (la placa llega sin normalizar: con guion o
# espacios cabe en 10).
MAX_PLACA = 10
MAX_NOMBRE_ASEGURADO = 160
MAX_IDENTIFICACION = 20
MAX_OBSERVACION_RETIRO = 500

EstadoRiesgoFiltro = Literal["activos", "retirados", "todos"]


class RiesgoIn(Schema):
    """Un riesgo de la colectiva: en la emisión (`PolizaIn.riesgos`) o al agregarlo después."""

    fecha_ingreso: date | None = Field(None, description="Dentro de la vigencia de la póliza")
    placa: str = Field(
        "", max_length=MAX_PLACA, description="Obligatoria en ramos de vehículos (`ABC123`)"
    )
    nombre_asegurado: str = Field("", max_length=MAX_NOMBRE_ASEGURADO)
    numero_identificacion: str = Field("", max_length=MAX_IDENTIFICACION)
    prima_neta: limites.Dinero | None = Field(None, description="Mayor que cero")


class RetiroRiesgoIn(Schema):
    """`POST /api/riesgos/{id}/retirar` (HU-050 CA-8)."""

    fecha_retiro: date | None = Field(None, description="No anterior al ingreso; en la vigencia")
    observacion: str = Field("", max_length=MAX_OBSERVACION_RETIRO)


class TarjetaRiesgoOut(Schema):
    """La tarjeta de propiedad más reciente del riesgo (un archivo de la póliza, HU-028)."""

    id: int
    nombre: str


class RiesgoOut(Schema):
    id: int
    poliza_id: int
    fecha_ingreso: date
    placa: str
    nombre_asegurado: str
    numero_identificacion: str
    prima_neta: Decimal
    estado: Literal["Activo", "Retirado"]
    fecha_retiro: date | None
    observacion_retiro: str
    registrado_por: str | None
    retirado_por: str | None
    tarjeta: TarjetaRiesgoOut | None = Field(None, description="Tarjeta de propiedad vigente")


class ConteosRiesgosOut(Schema):
    activos: int
    retirados: int
    todos: int


class RiesgosPolizaOut(Schema):
    """`GET /api/polizas/{id}/riesgos`."""

    con_placa: bool = Field(..., description="El ramo es de vehículos: los riesgos llevan placa")
    resultados: list[RiesgoOut]
    conteos: ConteosRiesgosOut = Field(..., description="Por chip, con la búsqueda aplicada")
    total_prima_activos: Decimal = Field(..., description="Suma de la prima de los activos")


class RiesgoPropuestaOut(Schema):
    """Un riesgo activo que la renovación propone (HU-050 D8)."""

    fecha_ingreso: date
    placa: str
    nombre_asegurado: str
    numero_identificacion: str
    prima_neta: Decimal


class RiesgosFiltroIn(Schema):
    estado: EstadoRiesgoFiltro = "activos"
    q: limites.Busqueda = None
