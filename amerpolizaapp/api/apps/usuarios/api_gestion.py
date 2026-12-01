"""Endpoints de gestión de cuentas (HU-019). Montado en `/api/usuarios`.

Consultar: `usuarios.ver`; modificar: `usuarios.gestionar` (sólo el Administrador,
HU-020). Los errores los traduce `config.api`.
"""

from ninja import Query, Router, Schema, Status

from apps.core.filtros import Valores
from apps.core.limites import Busqueda
from apps.core.permisos import requiere_permiso
from apps.core.schemas import ErrorOut

from . import gestion
from .models import Usuario
from .schemas import EstadoUsuarioIn, UsuarioCrearIn, UsuarioEditarIn, UsuarioGestionOut

router = Router(tags=["usuarios"])

ERRORES = {401: ErrorOut, 403: ErrorOut, 404: ErrorOut, 409: ErrorOut, 422: ErrorOut}


class FiltrosIn(Schema):
    """HU-047: `?rol=Administrador&rol=Cobros`, `?rol_excluir=…` (ver `apps.core.filtros`)."""

    q: Busqueda = None
    rol: Valores(Usuario.Rol) = []
    rol_excluir: Valores(Usuario.Rol) = []
    estado: Valores(Usuario.Estado) = []


@router.get(
    "",
    response={200: list[UsuarioGestionOut], 401: ErrorOut, 403: ErrorOut, 422: ErrorOut},
    summary="Listar cuentas (búsqueda y filtro por perfil)",
)
@requiere_permiso("usuarios.ver")
def listar(request, filtros: Query[FiltrosIn]):
    """`q` busca en nombre (sin acentos), correo y nombre de usuario; `rol` filtra por uno o
    varios perfiles y `rol_excluir` deja fuera los indicados (HU-047)."""
    return list(
        gestion.listar_usuarios(
            filtros.q, filtros.rol, filtros.estado, rol_excluir=filtros.rol_excluir
        )
    )


@router.post("", response={201: UsuarioGestionOut, **ERRORES}, summary="Crear cuenta")
@requiere_permiso("usuarios.gestionar")
def crear(request, data: UsuarioCrearIn):
    return Status(201, gestion.crear_usuario(request.auth, data.dict()))


@router.get("/{usuario_id}", response={200: UsuarioGestionOut, **ERRORES}, summary="Detalle")
@requiere_permiso("usuarios.ver")
def obtener(request, usuario_id: int):
    return gestion.obtener_usuario(usuario_id)


@router.put("/{usuario_id}", response={200: UsuarioGestionOut, **ERRORES}, summary="Editar cuenta")
@requiere_permiso("usuarios.gestionar")
def editar(request, usuario_id: int, data: UsuarioEditarIn):
    return gestion.editar_usuario(request.auth, usuario_id, data.dict())


@router.patch(
    "/{usuario_id}/estado",
    response={200: UsuarioGestionOut, **ERRORES},
    summary="Activar o desactivar una cuenta",
)
@requiere_permiso("usuarios.gestionar")
def cambiar_estado(request, usuario_id: int, data: EstadoUsuarioIn):
    """Responde 409 `ultimo_administrador` si dejaría a la agencia sin administradores."""
    return gestion.cambiar_estado(request.auth, usuario_id, data.activo)
