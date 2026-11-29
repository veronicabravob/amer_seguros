"""Endpoint del tablero (HU-038). Montado en `/api/dashboard`.

Exige `dashboard.ver` (todos los perfiles); el alcance de la cartera lo decide
`services.cartera` y cada bloque restringido (comisiones, cobros, vendedores) lo decide su
servicio con la matriz de HU-020.
"""

from ninja import Router

from apps.core.permisos import requiere_permiso
from apps.core.schemas import ErrorOut

from . import services
from .schemas import ResumenOut

router = Router(tags=["tablero"])


@router.get(
    "/resumen",
    response={200: ResumenOut, 401: ErrorOut, 403: ErrorOut},
    summary="Resumen del tablero",
)
@requiere_permiso("dashboard.ver")
def resumen(request):
    """Indicadores, producción de doce meses, renovaciones, cartera por edades, composición de la
    cartera vigente y «Para hoy», calculados sobre la cartera del usuario."""
    return services.resumen(request.auth)
