"""Endpoints del módulo Cobros (HU-033, HU-034). Montado en `/api/cobros`.

`cobros.ver` (matriz de HU-020) para consultar Por cobrar y los recibos; el alcance lo decide
`polizas.services.polizas_visibles`. HU-034 D7: `caja.cuadrar` para la caja y los cuadres,
`caja.anular` para anular un recibo. HU-035 a HU-037 agregan aquí sus rutas.
"""

from datetime import date

from ninja import Query, Router, Schema, Status

from apps.core.permisos import requiere_permiso
from apps.core.schemas import ErrorOut

from . import caja, recibos, services
from .schemas import (
    AnularReciboIn,
    CajaOut,
    CerrarCajaIn,
    CuadreOut,
    CuadresPaginaOut,
    EstadoPorCobrar,
    EstadoRecibo,
    PorCobrarPaginaOut,
    ReciboOut,
    RecibosPaginaOut,
)

router = Router(tags=["cobros"])

ERRORES_LECTURA = {401: ErrorOut, 403: ErrorOut, 422: ErrorOut}
ERRORES_DETALLE = {**ERRORES_LECTURA, 404: ErrorOut}
ERRORES_ESCRITURA = {**ERRORES_DETALLE, 409: ErrorOut}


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


# --- HU-034: recibos de caja ----------------------------------------------------------------


class RecibosIn(Schema):
    q: str | None = None
    estado: EstadoRecibo | None = None
    sede: int | None = None
    desde: date | None = None
    hasta: date | None = None
    pagina: int = 1
    tam: int = recibos.TAM_PAGINA


@router.get(
    "/recibos",
    response={200: RecibosPaginaOut, **ERRORES_LECTURA},
    summary="Recibos de caja (HU-034)",
)
@requiere_permiso("cobros.ver")
def listar_recibos(request, filtros: Query[RecibosIn]):
    """Del más reciente al más antiguo. `q` busca por número de recibo, cliente (nombre o
    documento) o número de póliza; `estado` (emitido, anulado), `sede` y `desde`/`hasta` (fecha
    de emisión) se combinan. `conteos` por estado con los demás filtros."""
    datos = filtros.dict()
    pagina, tam = datos.pop("pagina"), datos.pop("tam")
    return recibos.listar(request.auth, recibos.Filtros(**datos), pagina, tam)


@router.get(
    "/recibos/{recibo_id}",
    response={200: ReciboOut, **ERRORES_DETALLE},
    summary="Recibo de caja imprimible (HU-034 CA-1)",
)
@requiere_permiso("cobros.ver")
def detalle_recibo(request, recibo_id: int):
    """Sede emisora, cliente, pólizas con sus cuotas abonadas, valor, medio y estado."""
    return recibos.detalle(request.auth, recibo_id)


@router.post(
    "/recibos/{recibo_id}/anular",
    response={200: ReciboOut, **ERRORES_ESCRITURA},
    summary="Anular un recibo de caja (HU-034 CA-4)",
)
@requiere_permiso("caja.anular")
def anular_recibo(request, recibo_id: int, data: AnularReciboIn):
    """Exige `caja.anular`. Revierte cada pago con un pago de reverso a las mismas cuotas; si el
    cuadre ya se cerró, la anulación se descuenta en el cuadre siguiente. 409 si ya está anulado;
    422 sin motivo."""
    recibos.anular(request.auth, recibo_id, data.motivo, request)
    return recibos.detalle(request.auth, recibo_id)


# --- HU-034: caja y cuadres -----------------------------------------------------------------


@router.get(
    "/caja",
    response={200: CajaOut, **ERRORES_LECTURA},
    summary="Caja en curso de una sede (HU-034 CA-3)",
)
@requiere_permiso("caja.cuadrar")
def caja_en_curso(request, sede: int | None = None):
    """Recibos sin cuadre, anulaciones pendientes, totales por medio y efectivo esperado. Por
    omisión, la sede del usuario."""
    return caja.caja(request.auth, sede)


@router.post(
    "/caja/cerrar",
    response={201: CuadreOut, **ERRORES_ESCRITURA},
    summary="Cerrar la caja de una sede (HU-034 CA-3)",
)
@requiere_permiso("caja.cuadrar")
def cerrar_caja(request, data: CerrarCajaIn):
    """Exige `caja.cuadrar`. Diferencia = contado − esperado; con diferencia, la observación es
    obligatoria. 409 si la caja no tiene movimientos o ya se cerró hoy."""
    cuadre = caja.cerrar(request.auth, data.dict(), request)
    return Status(201, caja.detalle_cuadre(request.auth, cuadre.pk))


@router.get(
    "/cuadres",
    response={200: CuadresPaginaOut, **ERRORES_LECTURA},
    summary="Cuadres de caja cerrados (HU-034)",
)
@requiere_permiso("caja.cuadrar")
def listar_cuadres(request, sede: int | None = None, pagina: int = 1, tam: int = caja.TAM_PAGINA):
    return caja.listar_cuadres(request.auth, sede, pagina, tam)


@router.get(
    "/cuadres/{cuadre_id}",
    response={200: CuadreOut, **ERRORES_DETALLE},
    summary="Detalle de un cuadre de caja (HU-034)",
)
@requiere_permiso("caja.cuadrar")
def detalle_cuadre(request, cuadre_id: int):
    return caja.detalle_cuadre(request.auth, cuadre_id)
