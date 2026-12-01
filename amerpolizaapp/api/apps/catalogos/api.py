"""Endpoints de los catálogos maestros.

Cada operación declara su acción de la matriz de HU-020 (`requiere_permiso`): leer es
`<catalogo>.ver` (todos los perfiles: alimenta los selectores) y escribir
`<catalogo>.gestionar`. Los errores los traduce `config.api` (formato único).
"""

from ninja import Router, Status

from apps.core.limites import Busqueda
from apps.core.permisos import requiere_permiso
from apps.core.schemas import ErrorOut

from . import services
from .schemas import (
    AseguradoraIn,
    AseguradoraOut,
    EstadoAseguradoraIn,
    EstadoRamoIn,
    RamoIn,
    RamoOut,
)

aseguradoras_router = Router(tags=["aseguradoras"])
ramos_router = Router(tags=["ramos"])

ERRORES_LECTURA = {401: ErrorOut, 404: ErrorOut}
ERRORES_ESCRITURA = {401: ErrorOut, 403: ErrorOut, 404: ErrorOut, 409: ErrorOut, 422: ErrorOut}


@aseguradoras_router.get(
    "",
    response={200: list[AseguradoraOut], 401: ErrorOut},
    summary="Listar aseguradoras (búsqueda por nombre o NIT)",
)
@requiere_permiso("aseguradoras.ver")
def listar_aseguradoras(request, q: Busqueda = None, activa: bool | None = None):
    """`q` busca en nombre y NIT (con o sin puntos); `activa=true` es lo que usan los selectores."""
    return services.listar_aseguradoras(request.auth, q=q, activa=activa)


@aseguradoras_router.post(
    "",
    response={201: AseguradoraOut, **ERRORES_ESCRITURA},
    summary="Crear aseguradora",
)
@requiere_permiso("aseguradoras.gestionar")
def crear_aseguradora(request, data: AseguradoraIn):
    return Status(201, services.crear_aseguradora(request.auth, data.dict()))


@aseguradoras_router.get(
    "/{aseguradora_id}",
    response={200: AseguradoraOut, **ERRORES_LECTURA},
    summary="Detalle de una aseguradora",
)
@requiere_permiso("aseguradoras.ver")
def obtener_aseguradora(request, aseguradora_id: int):
    return services.obtener_aseguradora(request.auth, aseguradora_id)


@aseguradoras_router.put(
    "/{aseguradora_id}",
    response={200: AseguradoraOut, **ERRORES_ESCRITURA},
    summary="Editar aseguradora",
)
@requiere_permiso("aseguradoras.gestionar")
def actualizar_aseguradora(request, aseguradora_id: int, data: AseguradoraIn):
    return services.actualizar_aseguradora(request.auth, aseguradora_id, data.dict())


@aseguradoras_router.patch(
    "/{aseguradora_id}/estado",
    response={200: AseguradoraOut, **ERRORES_ESCRITURA},
    summary="Activar o inactivar una aseguradora",
)
@requiere_permiso("aseguradoras.gestionar")
def cambiar_estado_aseguradora(request, aseguradora_id: int, data: EstadoAseguradoraIn):
    return services.cambiar_estado(request.auth, aseguradora_id, data.activa)


# --- ramos (HU-005) -----------------------------------------------------------------------


@ramos_router.get(
    "",
    response={200: list[RamoOut], 401: ErrorOut},
    summary="Listar ramos (búsqueda por ramo o aseguradora)",
)
@requiere_permiso("ramos.ver")
def listar_ramos(request, q: Busqueda = None, activo: bool | None = None):
    return services.listar_ramos(request.auth, q=q, activo=activo)


@ramos_router.post("", response={201: RamoOut, **ERRORES_ESCRITURA}, summary="Crear ramo")
@requiere_permiso("ramos.gestionar")
def crear_ramo(request, data: RamoIn):
    return Status(201, services.crear_ramo(request.auth, data.dict()))


@ramos_router.get(
    "/{ramo_id}", response={200: RamoOut, **ERRORES_LECTURA}, summary="Detalle de un ramo"
)
@requiere_permiso("ramos.ver")
def obtener_ramo(request, ramo_id: int):
    return services.obtener_ramo(request.auth, ramo_id)


@ramos_router.put("/{ramo_id}", response={200: RamoOut, **ERRORES_ESCRITURA}, summary="Editar ramo")
@requiere_permiso("ramos.gestionar")
def actualizar_ramo(request, ramo_id: int, data: RamoIn):
    return services.actualizar_ramo(request.auth, ramo_id, data.dict())


@ramos_router.patch(
    "/{ramo_id}/estado",
    response={200: RamoOut, **ERRORES_ESCRITURA},
    summary="Activar o inactivar un ramo",
)
@requiere_permiso("ramos.gestionar")
def cambiar_estado_ramo(request, ramo_id: int, data: EstadoRamoIn):
    return services.cambiar_estado_ramo(request.auth, ramo_id, data.activo)


@ramos_router.delete(
    "/{ramo_id}",
    response={204: None, **ERRORES_ESCRITURA},
    summary="Eliminar un ramo sin pólizas (con pólizas sólo se inactiva)",
)
@requiere_permiso("ramos.gestionar")
def eliminar_ramo(request, ramo_id: int):
    services.eliminar_ramo(request.auth, ramo_id)
    return Status(204, None)
