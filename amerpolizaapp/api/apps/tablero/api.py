"""Endpoints del tablero (HU-021, HU-022, HU-023). Montado en `/api/dashboard`.

Exigen `dashboard.ver` (todos los perfiles); el alcance de la cartera lo decide
`services.cartera`.
"""

from ninja import Field, Query, Router, Schema

from apps.core.permisos import requiere_permiso
from apps.core.schemas import ErrorOut

from . import services
from .schemas import AtencionOut, KpisOut, ProduccionOut, RamoCarteraOut

router = Router(tags=["tablero"])

ERRORES = {401: ErrorOut, 403: ErrorOut}


@router.get("/kpis", response={200: KpisOut, **ERRORES}, summary="Indicadores del tablero")
@requiere_permiso("dashboard.ver")
def kpis(request):
    """Pólizas activas, prima anual en cartera, por vencer (30 días) y renovaciones abiertas,
    cada uno con su variación frente al cierre del mes anterior."""
    return services.kpis(request.auth)


@router.get(
    "/atencion", response={200: AtencionOut, **ERRORES}, summary="Bandeja Requiere tu atención"
)
@requiere_permiso("dashboard.ver")
def atencion(request):
    """Hasta 10 pendientes en orden de urgencia: vencidas (las más antiguas primero) y por vencer
    (las de menos días primero), con la acción de cada fila y el chip de "Ver todo"."""
    return services.atencion(request.auth)


class ProduccionIn(Schema):
    meses: int = Field(services.MESES_PRODUCCION, ge=1, le=services.MESES_MAXIMO)


@router.get(
    "/produccion",
    response={200: ProduccionOut, **ERRORES, 422: ErrorOut},
    summary="Producción mensual",
)
@requiere_permiso("dashboard.ver")
def produccion(request, filtros: Query[ProduccionIn]):
    """Pólizas nuevas por mes de expedición en los últimos `meses` (incluido el actual)."""
    return services.produccion(request.auth, filtros.meses)


@router.get(
    "/cartera-ramo", response={200: list[RamoCarteraOut], **ERRORES}, summary="Cartera por ramo"
)
@requiere_permiso("dashboard.ver")
def cartera_ramo(request):
    """Pólizas vigentes por ramo principal, de mayor a menor prima."""
    return services.cartera_por_ramo(request.auth)
