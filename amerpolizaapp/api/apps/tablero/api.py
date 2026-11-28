"""Endpoints del tablero (HU-021). Montado en `/api/dashboard`.

Exigen `dashboard.ver` (todos los perfiles); el alcance de la cartera lo decide
`services.cartera`.
"""

from ninja import Router

from apps.core.permisos import requiere_permiso
from apps.core.schemas import ErrorOut

from . import services
from .schemas import KpisOut

router = Router(tags=["tablero"])

ERRORES = {401: ErrorOut, 403: ErrorOut}


@router.get("/kpis", response={200: KpisOut, **ERRORES}, summary="Indicadores del tablero")
@requiere_permiso("dashboard.ver")
def kpis(request):
    """Pólizas activas, prima anual en cartera, por vencer (30 días) y renovaciones abiertas,
    cada uno con su variación frente al cierre del mes anterior."""
    return services.kpis(request.auth)
