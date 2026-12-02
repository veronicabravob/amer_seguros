"""Endpoints de los riesgos de la póliza colectiva (HU-050). `router` se monta en `/api/polizas`
y `riesgos_router` en `/api/riesgos`.

Consultar y descargar exigen `polizas.ver`; agregar, retirar y cargar la tarjeta, `polizas.editar`
y poder editar esa póliza (el Asesor, sólo las suyas → 403).
"""

from django.http import HttpResponse
from ninja import File, Query, Router, Status
from ninja.files import UploadedFile

from apps.core.permisos import requiere_permiso
from apps.core.schemas import ErrorOut

from . import riesgos
from .schemas_expediente import ArchivoOut
from .schemas_riesgos import RetiroRiesgoIn, RiesgoIn, RiesgoOut, RiesgosFiltroIn, RiesgosPolizaOut

router = Router(tags=["riesgos de la póliza colectiva"])
riesgos_router = Router(tags=["riesgos de la póliza colectiva"])

ERRORES_LECTURA = {401: ErrorOut, 403: ErrorOut, 404: ErrorOut, 422: ErrorOut}
ERRORES_ESCRITURA = {**ERRORES_LECTURA, 409: ErrorOut}


def _detalle(riesgo) -> dict:
    """El riesgo recién guardado con su tarjeta (consulta nueva para el `prefetch`)."""
    return riesgos.como_dict(riesgos._con_tarjeta(type(riesgo).objects).get(pk=riesgo.pk))


@router.get(
    "/{poliza_id}/riesgos",
    response={200: RiesgosPolizaOut, **ERRORES_LECTURA},
    summary="Riesgos de la póliza colectiva (HU-050)",
)
@requiere_permiso("polizas.ver")
def listar_riesgos(request, poliza_id: int, filtros: Query[RiesgosFiltroIn]):
    """`estado` `activos` (por omisión), `retirados` o `todos`; `q` busca en placa, nombre e
    identificación sin distinguir mayúsculas ni acentos. Los conteos aplican la búsqueda."""
    return riesgos.listar(request.auth, poliza_id, filtros.estado, filtros.q)


@router.get(
    "/{poliza_id}/riesgos/exportar",
    response={200: None, **ERRORES_LECTURA},
    summary="Descargar los riesgos en Excel (HU-050)",
)
@requiere_permiso("polizas.ver")
def exportar_riesgos(request, poliza_id: int, filtros: Query[RiesgosFiltroIn]):
    """Placa, asegurado, identificación, fechas, estado, prima neta y si tiene tarjeta."""
    archivo = riesgos.exportar(request.auth, poliza_id, filtros.estado, filtros.q)
    respuesta = HttpResponse(archivo.contenido, content_type=archivo.tipo)
    respuesta["Content-Disposition"] = f'attachment; filename="{archivo.nombre}"'
    respuesta["X-Total-Registros"] = str(archivo.registros)
    return respuesta


@router.post(
    "/{poliza_id}/riesgos",
    response={201: RiesgoOut, **ERRORES_ESCRITURA},
    summary="Agregar un riesgo a la póliza colectiva (HU-050)",
)
@requiere_permiso("polizas.editar")
def agregar_riesgo(request, poliza_id: int, data: RiesgoIn):
    """No colectiva → 409 `no_colectiva`; no Vigente → 409 `poliza_no_vigente`; datos → 422.
    No cambia la prima de la póliza (si cambia su valor, se registra un anexo)."""
    riesgo = riesgos.agregar(request.auth, poliza_id, data.dict(), request)
    return Status(201, _detalle(riesgo))


@riesgos_router.post(
    "/{riesgo_id}/retirar",
    response={200: RiesgoOut, **ERRORES_ESCRITURA},
    summary="Retirar un riesgo (HU-050)",
)
@requiere_permiso("polizas.editar")
def retirar_riesgo(request, riesgo_id: int, data: RetiroRiesgoIn):
    """Fecha de retiro no anterior al ingreso y dentro de la vigencia → si no, 422. Ya retirado →
    409 `riesgo_retirado`."""
    return _detalle(riesgos.retirar(request.auth, riesgo_id, data.dict(), request))


@riesgos_router.post(
    "/{riesgo_id}/tarjeta",
    response={201: ArchivoOut, **ERRORES_ESCRITURA},
    summary="Cargar la tarjeta de propiedad de un riesgo (HU-050, multipart)",
)
@requiere_permiso("polizas.editar")
def cargar_tarjeta(request, riesgo_id: int, archivo: UploadedFile | None = File(None)):
    """PDF, JPG, PNG, DOCX o XLSX de hasta 70 MB, como archivo de la póliza (HU-028) con el tipo
    «Tarjeta de propiedad»; se ve también en la pestaña Archivos."""
    return Status(201, riesgos.cargar_tarjeta(request.auth, riesgo_id, archivo, request))
