"""Endpoints de sedes (HU-007). Montado en `/api/sedes`.

Consultar: cualquier usuario con sesión. Crear, editar, marcar principal y eliminar: sólo el
Administrador (`requiere_rol`).
"""

from ninja import Router, Status

from apps.core.permisos import requiere_rol
from apps.core.schemas import ErrorOut
from apps.usuarios.models import Usuario

from . import services
from .schemas import SedeIn, SedeOut

router = Router(tags=["sedes"])

ADMIN = Usuario.Rol.ADMINISTRADOR
ERRORES = {403: ErrorOut, 404: ErrorOut, 409: ErrorOut, 422: ErrorOut}


@router.get("", response={200: list[SedeOut]}, summary="Listar sedes con su conteo de usuarios")
def listar(request, q: str | None = None):
    """Filtra por nombre o ciudad sin distinguir mayúsculas ni acentos."""
    return list(services.listar_sedes(q))


@router.post("", response={201: SedeOut, **ERRORES}, summary="Crear sede")
@requiere_rol(ADMIN)
def crear(request, data: SedeIn):
    return Status(201, services.crear_sede(request.auth, data.dict()))


@router.put("/{sede_id}", response={200: SedeOut, **ERRORES}, summary="Editar sede")
@requiere_rol(ADMIN)
def editar(request, sede_id: int, data: SedeIn):
    return services.editar_sede(request.auth, sede_id, data.dict())


@router.patch(
    "/{sede_id}/principal", response={200: SedeOut, **ERRORES}, summary="Marcar como principal"
)
@requiere_rol(ADMIN)
def marcar_principal(request, sede_id: int):
    return services.marcar_principal(request.auth, sede_id)


@router.delete("/{sede_id}", response={204: None, **ERRORES}, summary="Eliminar sede")
@requiere_rol(ADMIN)
def eliminar(request, sede_id: int):
    """Responde 409 si la sede tiene usuarios o si es la principal y hay otras."""
    services.eliminar_sede(request.auth, sede_id)
    return Status(204, None)
