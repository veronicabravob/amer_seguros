"""Endpoints de vendedores (HU-017). Montado en `/api/vendedores`.

Consultar: `vendedores.ver`; crear, editar y cambiar el estado: `vendedores.gestionar`. Ambos sólo
para el Administrador (matriz de HU-020): el esquema de comisión es dato de comisiones.
"""

from ninja import Router, Status

from apps.core.permisos import requiere_permiso
from apps.core.schemas import ErrorOut

from . import vendedores
from .schemas import EstadoIn, VendedorIn, VendedorListaOut, VendedorOut

router = Router(tags=["vendedores"])

ERRORES = {403: ErrorOut, 404: ErrorOut, 409: ErrorOut, 422: ErrorOut}


@router.get("", response={200: VendedorListaOut, 403: ErrorOut}, summary="Listar vendedores")
@requiere_permiso("vendedores.ver")
def listar(request, q: str | None = None, activo: bool | None = None):
    """CA-6: filtra por nombre o documento. `activo` separa las pestañas Activos / Inactivos."""
    return {
        "resultados": list(vendedores.listar_vendedores(q, activo)),
        "conteos": vendedores.conteos(),
    }


@router.post("", response={201: VendedorOut, **ERRORES}, summary="Crear vendedor")
@requiere_permiso("vendedores.gestionar")
def crear(request, data: VendedorIn):
    return Status(201, vendedores.crear_vendedor(request.auth, data.dict()))


@router.get("/{vendedor_id}", response={200: VendedorOut, **ERRORES}, summary="Ver vendedor")
@requiere_permiso("vendedores.ver")
def detalle(request, vendedor_id: int):
    return vendedores.obtener_vendedor(vendedor_id)


@router.put("/{vendedor_id}", response={200: VendedorOut, **ERRORES}, summary="Editar vendedor")
@requiere_permiso("vendedores.gestionar")
def editar(request, vendedor_id: int, data: VendedorIn):
    return vendedores.editar_vendedor(request.auth, vendedor_id, data.dict())


@router.patch(
    "/{vendedor_id}/estado", response={200: VendedorOut, **ERRORES}, summary="Activar o desactivar"
)
@requiere_permiso("vendedores.gestionar")
def cambiar_estado(request, vendedor_id: int, data: EstadoIn):
    return vendedores.cambiar_estado(request.auth, vendedor_id, data.activo)
