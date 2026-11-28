"""Endpoints de pólizas (HU-012 listado, HU-013 detalle). Montado en `/api/polizas`.

Permisos de la matriz de HU-020 con `requiere_permiso`: `polizas.ver` para consultar. El alcance
lo decide `services.polizas_visibles` (design D4): todo usuario ve todas las sedes.

Las rutas fijas (`resumen`) se declaran antes que las de `/{poliza_id}`.
"""

from ninja import Query, Router, Schema, Status

from apps.clientes.schemas import EventoOut
from apps.core import lotes
from apps.core.permisos import requiere_permiso
from apps.core.schemas import ErrorOut, LoteIn, LoteOut

from . import emision, services
from .schemas import (
    AsesorOut,
    BorradorIn,
    BorradorOut,
    ConteosOut,
    EstadoFiltro,
    LiquidacionCalculadaOut,
    LiquidarIn,
    NumeroDisponibleOut,
    PolizaDetalleOut,
    PolizaIn,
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


# --- HU-014: emisión -----------------------------------------------------------------------

ERRORES_ESCRITURA = {**ERRORES_LECTURA, 409: ErrorOut}


@router.post("", response={201: PolizaDetalleOut, **ERRORES_ESCRITURA}, summary="Emitir una póliza")
@requiere_permiso("polizas.crear")
def crear(request, data: PolizaIn):
    """Crea la póliza en estado Vigente con su liquidación (HU-014 D3).

    Obligatorios por tipo y vigencia → 422; número repetido en la aseguradora → 409
    `numero_duplicado`; el Asesor que asigna a otro asesor → 403.
    """
    poliza = emision.crear_poliza(request.auth, data.dict(), request)
    return Status(201, services.detalle(request.auth, poliza.pk))


class ValidarNumeroIn(Schema):
    num: str = ""
    aseguradora: int | None = None


@router.get(
    "/validar-numero",
    response={200: NumeroDisponibleOut, **ERRORES_LECTURA},
    summary="¿Está libre el número en la aseguradora?",
)
@requiere_permiso("polizas.crear")
def validar_numero(request, filtros: Query[ValidarNumeroIn]):
    return emision.validar_numero(filtros.num, filtros.aseguradora)


@router.get(
    "/asesores",
    response={200: list[AsesorOut], **ERRORES_LECTURA},
    summary="Vendedores que el usuario puede asignar",
)
@requiere_permiso("polizas.crear")
def asesores(request):
    """El Administrador ve todos los vendedores activos; el Asesor, sólo a sí mismo (D1)."""
    return list(emision.asesores_asignables(request.auth))


@router.get(
    "/borrador", response={200: BorradorOut, **ERRORES_LECTURA}, summary="Mi borrador de póliza"
)
@requiere_permiso("polizas.crear")
def obtener_borrador(request):
    """El borrador del usuario (privado) o 404 si no tiene (CA-8)."""
    return emision.obtener_borrador(request.auth)


@router.post(
    "/borrador", response={200: BorradorOut, **ERRORES_LECTURA}, summary="Guardar mi borrador"
)
@requiere_permiso("polizas.crear")
def guardar_borrador(request, data: BorradorIn):
    return emision.guardar_borrador(request.auth, data.datos, data.paso)


@router.delete(
    "/borrador", response={204: None, **ERRORES_LECTURA}, summary="Descartar mi borrador"
)
@requiere_permiso("polizas.crear")
def descartar_borrador(request):
    emision.descartar_borrador(request.auth)
    return Status(204, None)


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


# --- HU-024: acciones masivas -------------------------------------------------------------


@router.post(
    "/acciones-masivas",
    response={200: LoteOut, **ERRORES_LECTURA},
    summary="Aplicar una acción a varias pólizas",
)
@requiere_permiso("polizas.ver")
def acciones_masivas(request, data: LoteIn):
    """Una petición por lote con el resultado de cada póliza (HU-024 D3).

    Exige además el permiso propio de la acción (403 para todo el lote si falta). Una póliza que
    el usuario no puede consultar falla como no disponible; acción desconocida o más de 100 ids →
    422.
    """
    return lotes.ejecutar_lote(request.auth, "polizas", data.accion, data.ids, request)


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
