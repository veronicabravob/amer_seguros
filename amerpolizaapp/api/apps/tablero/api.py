"""Endpoint del tablero (HU-038). Montado en `/api/dashboard`.

Exige `dashboard.ver` (todos los perfiles); el alcance de la cartera lo decide
`services.cartera` y cada bloque restringido (comisiones, cobros, vendedores) lo decide su
servicio con la matriz de HU-020.
"""

from ninja import Query, Router, Schema

from apps.core.filtros import Ids
from apps.core.permisos import requiere_permiso
from apps.core.schemas import ErrorOut

from . import services
from .schemas import OpcionesOut, ResumenOut

router = Router(tags=["tablero"])


class FiltrosIn(Schema):
    """HU-047: `?aseguradora=1&aseguradora=2`, `?ramo_excluir=3`… (ver `apps.core.filtros`)."""

    aseguradora: Ids = []
    aseguradora_excluir: Ids = []
    ramo: Ids = []
    ramo_excluir: Ids = []
    vendedor: Ids = []
    vendedor_excluir: Ids = []


@router.get(
    "/resumen",
    response={200: ResumenOut, 401: ErrorOut, 403: ErrorOut, 422: ErrorOut},
    summary="Resumen del tablero",
)
@requiere_permiso("dashboard.ver")
def resumen(request, filtros: Query[FiltrosIn]):
    """Indicadores, producción de doce meses, renovaciones, cartera por edades, composición de la
    cartera vigente y «Para hoy», calculados sobre la cartera del usuario.

    HU-047: `aseguradora`, `ramo` y `vendedor` (varios, o con `_excluir`) recortan la cartera de
    la que salen todos los bloques. `vendedor` no aplica con cartera propia.
    """
    return services.resumen(request.auth, services.Filtros(**filtros.dict()))


@router.get(
    "/opciones",
    response={200: OpcionesOut, 401: ErrorOut, 403: ErrorOut},
    summary="Opciones de los filtros del tablero",
)
@requiere_permiso("dashboard.ver")
def opciones(request):
    """Aseguradoras, ramos y vendedores de la cartera visible (HU-047), ordenados por nombre."""
    return services.opciones(request.auth)
