"""Endpoints de los catálogos maestros.

Leer exige sólo sesión (la da el `auth` por defecto de la API); crear, editar y cambiar estado
exigen rol Administrador. Los errores los traduce `config.api` (formato único).
"""

from ninja import Router, Status

from apps.core.permisos import requiere_rol
from apps.core.schemas import ErrorOut
from apps.usuarios.models import Usuario

from . import services
from .schemas import AseguradoraIn, AseguradoraOut, EstadoAseguradoraIn

ADMIN = Usuario.Rol.ADMINISTRADOR

aseguradoras_router = Router(tags=["aseguradoras"])

ERRORES_LECTURA = {401: ErrorOut, 404: ErrorOut}
ERRORES_ESCRITURA = {401: ErrorOut, 403: ErrorOut, 404: ErrorOut, 409: ErrorOut, 422: ErrorOut}


@aseguradoras_router.get(
    "",
    response={200: list[AseguradoraOut], 401: ErrorOut},
    summary="Listar aseguradoras (búsqueda por nombre o NIT)",
)
def listar_aseguradoras(request, q: str | None = None, activa: bool | None = None):
    """`q` busca en nombre y NIT (con o sin puntos); `activa=true` es lo que usan los selectores."""
    return services.listar_aseguradoras(request.auth, q=q, activa=activa)


@aseguradoras_router.post(
    "",
    response={201: AseguradoraOut, **ERRORES_ESCRITURA},
    summary="Crear aseguradora",
)
@requiere_rol(ADMIN)
def crear_aseguradora(request, data: AseguradoraIn):
    return Status(201, services.crear_aseguradora(request.auth, data.dict()))


@aseguradoras_router.get(
    "/{aseguradora_id}",
    response={200: AseguradoraOut, **ERRORES_LECTURA},
    summary="Detalle de una aseguradora",
)
def obtener_aseguradora(request, aseguradora_id: int):
    return services.obtener_aseguradora(request.auth, aseguradora_id)


@aseguradoras_router.put(
    "/{aseguradora_id}",
    response={200: AseguradoraOut, **ERRORES_ESCRITURA},
    summary="Editar aseguradora",
)
@requiere_rol(ADMIN)
def actualizar_aseguradora(request, aseguradora_id: int, data: AseguradoraIn):
    return services.actualizar_aseguradora(request.auth, aseguradora_id, data.dict())


@aseguradoras_router.patch(
    "/{aseguradora_id}/estado",
    response={200: AseguradoraOut, **ERRORES_ESCRITURA},
    summary="Activar o inactivar una aseguradora",
)
@requiere_rol(ADMIN)
def cambiar_estado_aseguradora(request, aseguradora_id: int, data: EstadoAseguradoraIn):
    return services.cambiar_estado(request.auth, aseguradora_id, data.activa)
