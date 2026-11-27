"""Endpoints de pólizas (HU-012 listado, HU-013 detalle). Montado en `/api/polizas`.

Permisos de la matriz de HU-020 con `requiere_permiso`: `polizas.ver` para consultar. El alcance
por sede lo aplica `services.polizas_visibles` (design D4).

Las rutas fijas (`resumen`) se declaran antes que las de `/{poliza_id}`.
"""

from ninja import Query, Router, Schema

from apps.clientes.schemas import EventoOut
from apps.core.permisos import requiere_permiso
from apps.core.schemas import ErrorOut

from . import services
from .schemas import (
    ConteosOut,
    EstadoFiltro,
    LiquidacionCalculadaOut,
    LiquidarIn,
    PolizaDetalleOut,
    PolizaPaginaOut,
)

router = Router(tags=["polizas"])

ERRORES_LECTURA = {401: ErrorOut, 403: ErrorOut, 404: ErrorOut, 422: ErrorOut}


class FiltrosIn(Schema):
    q: str | None = None
    estado: EstadoFiltro | None = None
    aseguradora: int | None = None
    ramo: int | None = None


class ListadoIn(FiltrosIn):
    pagina: int = 1
    tam: int = services.TAM_PAGINA


@router.get("", response={200: PolizaPaginaOut, **ERRORES_LECTURA}, summary="Listar pólizas")
@requiere_permiso("polizas.ver")
def listar(request, filtros: Query[ListadoIn]):
    """Chip de estado, aseguradora, ramo y búsqueda combinables; 25 por página (RN-4)."""
    datos = filtros.dict()
    pagina, tam = datos.pop("pagina"), datos.pop("tam")
    return services.listar_polizas(request.auth, services.Filtros(**datos), pagina, tam)


@router.get("/resumen", response={200: ConteosOut, **ERRORES_LECTURA}, summary="Conteos por estado")
@requiere_permiso("polizas.ver")
def resumen(request, filtros: Query[FiltrosIn]):
    """Contadores de los chips con los filtros salvo el estado."""
    return services.resumen(request.auth, services.Filtros(**filtros.dict()))


# --- HU-015: liquidación -------------------------------------------------------------------


@router.post(
    "/liquidar",
    response={200: LiquidacionCalculadaOut, **ERRORES_LECTURA},
    summary="Previsualizar la liquidación",
)
@requiere_permiso("polizas.crear")
def liquidar(request, data: LiquidarIn):
    """Prima neta, IVA, gastos, total, comisión y retenciones sin guardar (HU-015 RN-1).

    Comisión y retenciones en `null` sin `comisiones.ver`. Prima ≤ 0 → 422 en `prima`.
    """
    return services.previsualizar_liquidacion(request.auth, data.dict())


# --- HU-013: detalle ------------------------------------------------------------------------


@router.get(
    "/{poliza_id}", response={200: PolizaDetalleOut, **ERRORES_LECTURA}, summary="Detalle de póliza"
)
@requiere_permiso("polizas.ver")
def detalle(request, poliza_id: int):
    """Resumen, partes, beneficiario, liquidación y contadores. Otra sede o inexistente → 404."""
    return services.detalle(request.auth, poliza_id)


@router.get(
    "/{poliza_id}/actividad",
    response={200: list[EventoOut], **ERRORES_LECTURA},
    summary="Últimos eventos de la póliza",
)
@requiere_permiso("polizas.ver")
def actividad(request, poliza_id: int):
    return services.actividad(request.auth, poliza_id)
