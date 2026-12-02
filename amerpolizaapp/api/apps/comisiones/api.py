"""Endpoints de vendedores (HU-017, `/api/vendedores`) y de comisiones (HU-018, `/api/comisiones`).

Consultar: `vendedores.ver`; crear, editar y cambiar el estado: `vendedores.gestionar`
(Administrador, Cobros y Técnico desde HU-049). El esquema de comisión es dato de comisiones: sin
`comisiones.ver` el API lo entrega en `null` y al guardar lo conserva (HU-049 D5).
"""

from datetime import date

from ninja import Router, Status

from apps.core.limites import Busqueda
from apps.core.permisos import requiere_permiso
from apps.core.schemas import ErrorOut

from . import services, vendedores
from .schemas import (
    ConsultaPeriodoOut,
    EstadoIn,
    VendedorIn,
    VendedorListaOut,
    VendedorOut,
)

router = Router(tags=["vendedores"])
# HU-018: `/api/comisiones` (sólo `comisiones.ver`).
comisiones_router = Router(tags=["comisiones"])

ERRORES = {403: ErrorOut, 404: ErrorOut, 409: ErrorOut, 422: ErrorOut}


@router.get("", response={200: VendedorListaOut, 403: ErrorOut}, summary="Listar vendedores")
@requiere_permiso("vendedores.ver")
def listar(request, q: Busqueda = None, activo: bool | None = None, sin_cuenta: bool | None = None):
    """CA-6: filtra por nombre o documento. `activo` separa las pestañas Activos / Inactivos.

    `sin_cuenta=true`: sólo los que no tienen cuenta enlazada (HU-041, para enlazar una cuenta).
    """
    return {
        "resultados": list(vendedores.listar_vendedores(q, activo, sin_cuenta)),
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


@comisiones_router.get(
    "",
    response={200: ConsultaPeriodoOut, 403: ErrorOut, 404: ErrorOut, 422: ErrorOut},
    summary="Comisiones de un vendedor en un periodo",
)
@requiere_permiso("comisiones.ver")
def consulta_periodo(request, vendedor: int, desde: date, hasta: date):
    """HU-018 CA-4: por fecha de expedición (RN-2), ambos extremos incluidos. Lee lo congelado."""
    return services.consulta_periodo(vendedor, desde, hasta)
