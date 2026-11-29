"""Endpoints del módulo Cobros (HU-033). Montado en `/api/cobros`.

`cobros.ver` (matriz de HU-020) para consultar; el alcance lo decide
`polizas.services.polizas_visibles`. HU-034 a HU-037 agregan aquí sus rutas.
"""

from datetime import date

from ninja import Query, Router, Schema

from apps.core.permisos import requiere_permiso
from apps.core.schemas import ErrorOut

from . import services
from .schemas import EstadoPorCobrar, PorCobrarPaginaOut

router = Router(tags=["cobros"])

ERRORES_LECTURA = {401: ErrorOut, 403: ErrorOut, 422: ErrorOut}


class PorCobrarIn(Schema):
    q: str | None = None
    estado: EstadoPorCobrar | None = None
    aseguradora: int | None = None
    vendedor: int | None = None
    desde: date | None = None
    hasta: date | None = None
    pagina: int = 1
    tam: int = services.TAM_PAGINA


@router.get(
    "/por-cobrar",
    response={200: PorCobrarPaginaOut, **ERRORES_LECTURA},
    summary="Cuotas por cobrar (HU-033)",
)
@requiere_permiso("cobros.ver")
def por_cobrar(request, filtros: Query[PorCobrarIn]):
    """Cuotas con saldo de las pólizas no canceladas, de la que vence primero.

    `q` busca por número de póliza, tomador o asegurado (nombre o documento) y aseguradora;
    `estado` (vencida, parcial, pendiente), `aseguradora`, `vendedor` y `desde`/`hasta`
    (vencimiento) se combinan. 25 por página (máx. 100). `conteos` por estado con los demás
    filtros; `totales` (saldo y vencido) del filtro completo.
    """
    datos = filtros.dict()
    pagina, tam = datos.pop("pagina"), datos.pop("tam")
    return services.listar(request.auth, services.Filtros(**datos), pagina, tam)
