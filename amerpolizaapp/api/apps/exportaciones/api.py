"""Endpoints de exportación (HU-025, design D2). Montado en `/api/exportar`.

Una ruta por módulo para declarar su permiso de la matriz de HU-020: `polizas.ver` y
`clientes.ver`. Las columnas de comisión las decide `columnas.columnas` con `comisiones.ver`.
"""

from datetime import date
from typing import Literal

from django.http import HttpResponse
from ninja import Field, Router, Schema

from apps.clientes.schemas import EstadoCliente, TipoCliente
from apps.core.filtros import Ids, Textos, Valores
from apps.core.limites import Busqueda
from apps.core.permisos import requiere_permiso
from apps.core.schemas import ErrorOut
from apps.polizas.schemas import DocumentoFiltro, EstadoFiltro

from . import services

router = Router(tags=["exportar"])

Formato = Literal["xlsx", "csv"]

ERRORES = {401: ErrorOut, 403: ErrorOut, 409: ErrorOut, 422: ErrorOut}
ARCHIVO = {
    "responses": {
        200: {
            "description": "El archivo adjunto (`Content-Disposition`), con `X-Total-Registros`",
            "content": {tipo: {} for tipo in services.FORMATOS.values()},
        }
    }
}


class FiltrosPolizasIn(Schema):
    """Los mismos filtros del listado (HU-047): un valor o una lista, y `_excluir`."""

    q: Busqueda = None
    estado: Valores(EstadoFiltro) = []
    aseguradora: Ids = []
    aseguradora_excluir: Ids = []
    ramo: Ids = []
    ramo_excluir: Ids = []
    documentos: DocumentoFiltro | None = Field(None, description="HU-032: `pendientes`")
    # HU-042 D1: rango de fechas, ambos incluidos y opcionales; se ignora con selección (`ids`).
    desde: date | None = Field(None, description="HU-042: desde esta fecha (incluida)")
    hasta: date | None = Field(None, description="HU-042: hasta esta fecha (incluida)")
    fecha: Literal["expedicion", "inicio"] | None = Field(
        None, description="HU-042: a qué fecha aplica el rango; por omisión `expedicion`"
    )


class FiltrosClientesIn(Schema):
    """Los mismos filtros del listado (HU-047): un valor o una lista, y `_excluir`."""

    q: Busqueda = None
    estado: Valores(EstadoCliente) = []
    tipo: Valores(TipoCliente) = []
    tipo_excluir: Valores(TipoCliente) = []
    ciudad: Textos = []
    ciudad_excluir: Textos = []
    # HU-042 D9: rango por fecha de alta, ambos incluidos y opcionales; se ignora con `ids`.
    desde: date | None = Field(None, description="HU-042: dados de alta desde esta fecha")
    hasta: date | None = Field(None, description="HU-042: dados de alta hasta esta fecha")
    fecha: Literal["alta"] | None = Field(None, description="HU-042: sólo `alta` (por omisión)")


class ExportarPolizasIn(Schema):
    formato: Formato = "xlsx"
    ids: list[int] | None = Field(None, description="Si llega, sólo estos registros (CA-2)")
    filtros: FiltrosPolizasIn = Field(default_factory=FiltrosPolizasIn)


class ExportarClientesIn(Schema):
    formato: Formato = "xlsx"
    ids: list[int] | None = Field(None, description="Si llega, sólo estos registros (CA-2)")
    filtros: FiltrosClientesIn = Field(default_factory=FiltrosClientesIn)


def _respuesta(archivo: services.Archivo) -> HttpResponse:
    respuesta = HttpResponse(archivo.contenido, content_type=archivo.tipo)
    respuesta["Content-Disposition"] = f'attachment; filename="{archivo.nombre}"'
    respuesta["X-Total-Registros"] = str(archivo.registros)
    return respuesta


def _exportar(request, modulo: str, data) -> HttpResponse:
    archivo = services.exportar(
        request.auth, modulo, data.formato, ids=data.ids, filtros=data.filtros.dict()
    )
    return _respuesta(archivo)


@router.post("/polizas", response=ERRORES, summary="Exportar pólizas", openapi_extra=ARCHIVO)
@requiere_permiso("polizas.ver")
def exportar_polizas(request, data: ExportarPolizasIn):
    """Lo filtrado o lo seleccionado, en XLSX o CSV. Sin registros → 409 `exportacion_vacia`.

    HU-042: `filtros.desde`/`hasta`/`fecha` acotan por fecha de expedición (por omisión) o de
    inicio de vigencia; un `desde` posterior al `hasta` → 422. El nombre indica el rango.
    """
    return _exportar(request, "polizas", data)


@router.post("/clientes", response=ERRORES, summary="Exportar clientes", openapi_extra=ARCHIVO)
@requiere_permiso("clientes.ver")
def exportar_clientes(request, data: ExportarClientesIn):
    """Lo filtrado o lo seleccionado, en XLSX o CSV. Sin registros → 409 `exportacion_vacia`.

    HU-042: `filtros.desde`/`hasta` acotan por fecha de alta del cliente; un `desde` posterior al
    `hasta` → 422. El nombre indica el rango (`clientes-alta-…`).
    """
    return _exportar(request, "clientes", data)
