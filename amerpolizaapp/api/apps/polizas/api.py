"""Endpoints de pólizas (HU-012 listado, HU-013 detalle). Montado en `/api/polizas`.

Permisos de la matriz de HU-020 con `requiere_permiso`: `polizas.ver` para consultar. El alcance
lo decide `services.polizas_visibles` (design D4): todo usuario ve todas las sedes.

Las rutas fijas (`resumen`) se declaran antes que las de `/{poliza_id}`.
"""

import json
from datetime import date
from itertools import zip_longest

import pydantic
from django.core.exceptions import ValidationError
from ninja import Field, File, Form, Query, Router, Schema, Status
from ninja.errors import ValidationError as EntradaInvalida
from ninja.files import UploadedFile

from apps.clientes.schemas import EventoOut
from apps.comisiones import services as comisiones
from apps.comisiones.schemas import ComisionPolizaOut
from apps.core import lotes
from apps.core.filtros import Ids, Valores
from apps.core.limites import Busqueda
from apps.core.permisos import requiere_permiso
from apps.core.schemas import ErrorOut, LoteIn, LoteOut

from . import cancelacion, documentos, edicion, emision, renovacion, services
from .schemas import (
    BorradorIn,
    BorradorOut,
    CancelarIn,
    ConteosOut,
    DocumentoFiltro,
    DocumentoRequeridoOut,
    EstadoFiltro,
    LiquidacionCalculadaOut,
    LiquidarIn,
    NumeroDisponibleOut,
    ObservacionesIn,
    PolizaDetalleOut,
    PolizaIn,
    PolizaPaginaOut,
    PropuestaCancelacionOut,
    PropuestaRenovacionOut,
    ReactivarIn,
    VendedorAsignableOut,
)
from .schemas_edicion import EdicionOut, PolizaEdicionIn

router = Router(tags=["polizas"])

ERRORES_LECTURA = {401: ErrorOut, 403: ErrorOut, 404: ErrorOut, 422: ErrorOut}


class FiltrosIn(Schema):
    """HU-047: `?estado=vigente&estado=por_vencer`, `?ramo=1&ramo=2`, `?aseguradora_excluir=3`
    (ver `apps.core.filtros`). Un solo valor funciona como antes."""

    q: Busqueda = None
    estado: Valores(EstadoFiltro) = []
    aseguradora: Ids = []
    aseguradora_excluir: Ids = []
    ramo: Ids = []
    ramo_excluir: Ids = []
    documentos: DocumentoFiltro | None = None


class ListadoIn(FiltrosIn):
    pagina: int = 1
    tam: int = services.TAM_PAGINA


@router.get("", response={200: PolizaPaginaOut, **ERRORES_LECTURA}, summary="Listar pólizas")
@requiere_permiso("polizas.ver")
def listar(request, filtros: Query[ListadoIn]):
    """Chip de estado, aseguradora, ramo y búsqueda combinables; 25 por página (RN-4).

    `documentos=pendientes` (HU-032) deja sólo las pólizas a las que les falta un documento
    obligatorio de su línea.
    """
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
    `numero_duplicado`; vendedor inactivo o ajeno al Asesor → 422 en `vendedor_id`.
    """
    poliza = emision.crear_poliza(request.auth, data.dict(), request)
    return Status(201, services.detalle(request.auth, poliza.pk))


# --- HU-032: emisión con documentos ---------------------------------------------------------


def _datos_del_formulario(datos: str | None) -> dict:
    """El campo `datos` del multipart: el mismo JSON de `POST /api/polizas` (design D3)."""
    try:
        return PolizaIn.model_validate_json(datos or "{}").dict()
    except pydantic.ValidationError as error:
        errores = error.errors(include_url=False, include_context=False, include_input=False)
        raise EntradaInvalida(
            [{**e, "loc": ("form", "datos", *e["loc"])} for e in errores]
        ) from error


def _documentos(poliza, tarjeta, cedula, contrato=None) -> dict:
    tipos = documentos.TIPOS
    return {
        tipos.POLIZA: poliza,
        tipos.TARJETA_PROPIEDAD: tarjeta,
        tipos.CEDULA: cedula,
        tipos.CONTRATO: contrato,
    }


MENSAJE_OTROS_NOMBRES = "Los nombres de los documentos adicionales no son válidos"


def _otros(archivos: list[UploadedFile] | None, nombres: str | None) -> list[tuple]:
    """HU-052: `otros_documentos` (archivos) y `otros_nombres` (JSON con un nombre por archivo,
    en el mismo orden) → `[(archivo, nombre)]`."""
    try:
        lista = json.loads(nombres) if nombres else []
    except ValueError:
        lista = None
    if not isinstance(lista, list) or not all(isinstance(n, str) for n in lista):
        raise ValidationError({"otros_nombres": MENSAJE_OTROS_NOMBRES})
    return list(zip_longest(archivos or [], lista))


DESCRIPCION_MULTIPART = (
    "`multipart/form-data`: `datos` lleva el mismo JSON de la emisión; `documento_poliza`, "
    "`documento_tarjeta_propiedad` y `documento_cedula`, los archivos (PDF, JPG, PNG, DOCX o XLSX "
    "de hasta 70 MB). Falta un documento obligatorio de la línea o no es válido → 422 en "
    "`documento_<tipo>`. HU-052: `otros_documentos` (repetido) y `otros_nombres` (JSON con el "
    "nombre de cada uno, en el mismo orden) para documentos adicionales de tipo «Otro»; sin nombre "
    "o con un archivo no válido → 422 en `otro_documento_<i>`. Atómico: si falla, no quedan ni la "
    "póliza ni archivos."
)


@router.post(
    "/con-documentos",
    response={201: PolizaDetalleOut, **ERRORES_ESCRITURA},
    summary="Emitir una póliza con sus documentos (HU-032, multipart)",
    description=DESCRIPCION_MULTIPART,
)
@requiere_permiso("polizas.crear")
def crear_con_documentos(
    request,
    datos: str = Form(""),
    documento_poliza: UploadedFile | None = File(None),
    documento_tarjeta_propiedad: UploadedFile | None = File(None),
    documento_cedula: UploadedFile | None = File(None),
    documento_contrato: UploadedFile | None = File(None),
    otros_documentos: list[UploadedFile] | None = File(None),
    otros_nombres: str = Form(""),
):
    poliza = emision.crear_poliza(
        request.auth,
        _datos_del_formulario(datos),
        request,
        documentos=_documentos(
            documento_poliza, documento_tarjeta_propiedad, documento_cedula, documento_contrato
        ),
        otros=_otros(otros_documentos, otros_nombres),
    )
    return Status(201, services.detalle(request.auth, poliza.pk))


class DocumentosRequeridosIn(Schema):
    ramo: int
    cliente: int | None = None
    origen: int | None = Field(None, description="Póliza que se renueva")
    tipo: str | None = Field(
        None, description="HU-050: en `Colectiva` la tarjeta de propiedad va por riesgo"
    )


@router.get(
    "/documentos-requeridos",
    response={200: list[DocumentoRequeridoOut], **ERRORES_LECTURA},
    summary="Documentos que exige el ramo (HU-032)",
)
@requiere_permiso("polizas.ver")
def documentos_requeridos(request, filtros: Query[DocumentosRequeridosIn]):
    """Por cada documento obligatorio de la línea, de dónde se cumple: `cargar`, `cliente` (la
    cédula ya está en la ficha) o `poliza_anterior` (en una renovación)."""
    return services.documentos_requeridos(
        request.auth, filtros.ramo, filtros.cliente, filtros.origen, filtros.tipo
    )


class ValidarNumeroIn(Schema):
    num: str = ""
    aseguradora: int | None = Field(
        None, description="HU-044: con ella, sólo la misma aseguradora bloquea; sin ella, avisa"
    )


@router.get(
    "/validar-numero",
    response={200: NumeroDisponibleOut, **ERRORES_LECTURA},
    summary="¿Está libre el número de póliza en la aseguradora?",
)
@requiere_permiso("polizas.crear")
def validar_numero(request, filtros: Query[ValidarNumeroIn]):
    """HU-044 D2: bloquea el mismo número en la misma aseguradora; en otra sólo advierte.
    Si existe, trae la póliza para enlazar a ella."""
    return emision.validar_numero(filtros.num, filtros.aseguradora)


@router.get(
    "/vendedores",
    response={200: list[VendedorAsignableOut], **ERRORES_LECTURA},
    summary="Vendedores que el usuario puede asignar",
)
@requiere_permiso("polizas.crear")
def vendedores(request):
    """El Administrador ve todos los vendedores activos; el Asesor, sólo el de su cuenta."""
    return list(emision.vendedores_asignables(request.auth))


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
    """Resumen, partes, beneficiario, liquidación y contadores. Inexistente → 404."""
    return services.detalle(request.auth, poliza_id)


# --- HU-056: edición -----------------------------------------------------------------------


@router.get(
    "/{poliza_id}/edicion",
    response={200: EdicionOut, **ERRORES_LECTURA},
    summary="Datos para editar la póliza (HU-056)",
)
@requiere_permiso("polizas.editar")
def datos_edicion(request, poliza_id: int):
    """Valores editables (prima inicial, sin anexos), opciones y bloqueos. 403 si el usuario no
    puede editar esa póliza."""
    return edicion.datos_para_editar(request.auth, poliza_id, request)


@router.patch(
    "/{poliza_id}",
    response={200: PolizaDetalleOut, **ERRORES_ESCRITURA},
    summary="Editar una póliza emitida (HU-056)",
)
@requiere_permiso("polizas.editar")
def editar(request, poliza_id: int, data: PolizaEdicionIn):
    """Sólo cambian los campos enviados, con las validaciones de la emisión (422 por campo; 409
    `numero_duplicado`). Re-liquida la prima inicial y suma los anexos; regenera las cuotas sin
    abonos. 409 `poliza_cancelada`, `poliza_renovada`, `aseguradora_con_movimientos`,
    `fechas_fuera_de_anexos` o `fechas_fuera_de_riesgos`. Queda en el historial."""
    edicion.editar(request.auth, poliza_id, data.dict(exclude_unset=True), request)
    return services.detalle(request.auth, poliza_id)


@router.patch(
    "/{poliza_id}/observaciones",
    response={200: PolizaDetalleOut, **ERRORES_ESCRITURA},
    summary="Editar las observaciones de la póliza (HU-044)",
)
@requiere_permiso("polizas.editar")
def editar_observaciones(request, poliza_id: int, data: ObservacionesIn):
    """Quien puede editar la póliza (el Asesor, sólo las suyas → 403). Queda en el historial."""
    services.editar_observaciones(request.auth, poliza_id, data.observaciones, request)
    return services.detalle(request.auth, poliza_id)


@router.get(
    "/{poliza_id}/actividad",
    response={200: list[EventoOut], **ERRORES_LECTURA},
    summary="Últimos eventos de la póliza",
)
@requiere_permiso("polizas.ver")
def actividad(request, poliza_id: int):
    return services.actividad(request.auth, poliza_id)


@router.get(
    "/{poliza_id}/comision",
    response={200: ComisionPolizaOut, **ERRORES_LECTURA},
    summary="Comisión de la agencia y del vendedor (HU-018)",
)
@requiere_permiso("comisiones.ver")
def comision(request, poliza_id: int):
    """Lee la comisión congelada al emitir (CA-5); sin vendedor, todo en 0 (CA-3)."""
    return comisiones.comision_de_poliza(services.obtener_poliza(request.auth, poliza_id))


# --- HU-045: cancelación --------------------------------------------------------------------


@router.post(
    "/{poliza_id}/cancelar",
    response={200: PolizaDetalleOut, **ERRORES_ESCRITURA},
    summary="Cancelar una póliza en vigor (HU-045)",
)
@requiere_permiso("polizas.cancelar")
def cancelar(request, poliza_id: int, data: CancelarIn):
    """Fecha (hoy por omisión, ni futura ni antes del inicio), motivo de cancelación y
    observación → 422 en el campo. Ya cancelada, renovada o vencida → 409 `no_cancelable`."""
    cancelacion.cancelar(request.auth, poliza_id, data.dict(), request)
    return services.detalle(request.auth, poliza_id)


class PropuestaCancelacionIn(Schema):
    fecha: date | None = None


@router.get(
    "/{poliza_id}/cancelacion/propuesta",
    response={200: PropuestaCancelacionOut, **ERRORES_LECTURA},
    summary="Devolución sugerida al cancelar (HU-045)",
)
@requiere_permiso("polizas.cancelar")
def propuesta_cancelacion(request, poliza_id: int, filtros: Query[PropuestaCancelacionIn]):
    """Prima con IVA no causada a prorrata por días (sin gastos de expedición) y ajuste de
    comisión (sólo con `comisiones.ver`). Fecha fuera de rango → 422 en `fecha`."""
    return cancelacion.propuesta(request.auth, poliza_id, filtros.fecha, request)


@router.post(
    "/{poliza_id}/reactivar",
    response={200: PolizaDetalleOut, **ERRORES_ESCRITURA},
    summary="Reactivar una póliza cancelada (HU-045)",
)
@requiere_permiso("polizas.cancelar")
def reactivar(request, poliza_id: int, data: ReactivarIn):
    """Vuelve a Vigente con fecha y observación; la cancelación queda en el historial y su
    devolución se anula. No cancelada → 409 `no_reactivable`."""
    cancelacion.reactivar(request.auth, poliza_id, data.dict(), request)
    return services.detalle(request.auth, poliza_id)


# --- HU-016: renovación ---------------------------------------------------------------------


@router.get(
    "/{poliza_id}/renovacion",
    response={200: PropuestaRenovacionOut, **ERRORES_LECTURA},
    summary="Propuesta de renovación (HU-016)",
)
@requiere_permiso("polizas.editar")
def propuesta_renovacion(request, poliza_id: int):
    """Datos heredados y vigencia siguiente; 403 si el usuario no puede editar esa póliza."""
    return renovacion.propuesta(request.auth, poliza_id, request)


@router.post(
    "/{poliza_id}/renovar",
    response={201: PolizaDetalleOut, **ERRORES_ESCRITURA},
    summary="Renovar una póliza (HU-016)",
)
@requiere_permiso("polizas.editar")
def renovar(request, poliza_id: int, data: PolizaIn):
    """Emite la renovación enlazada y deja la anterior Renovada. No renovable → 409."""
    nueva = renovacion.renovar(request.auth, poliza_id, data.dict(), request)
    return Status(201, services.detalle(request.auth, nueva.pk))


@router.post(
    "/{poliza_id}/renovar/con-documentos",
    response={201: PolizaDetalleOut, **ERRORES_ESCRITURA},
    summary="Renovar una póliza con sus documentos (HU-032, multipart)",
    description=DESCRIPCION_MULTIPART
    + " La tarjeta de propiedad y la cédula de la póliza anterior cuentan y se copian.",
)
@requiere_permiso("polizas.editar")
def renovar_con_documentos(
    request,
    poliza_id: int,
    datos: str = Form(""),
    documento_poliza: UploadedFile | None = File(None),
    documento_tarjeta_propiedad: UploadedFile | None = File(None),
    documento_cedula: UploadedFile | None = File(None),
    documento_contrato: UploadedFile | None = File(None),
    otros_documentos: list[UploadedFile] | None = File(None),
    otros_nombres: str = Form(""),
):
    nueva = renovacion.renovar(
        request.auth,
        poliza_id,
        _datos_del_formulario(datos),
        request,
        documentos=_documentos(
            documento_poliza, documento_tarjeta_propiedad, documento_cedula, documento_contrato
        ),
        otros=_otros(otros_documentos, otros_nombres),
    )
    return Status(201, services.detalle(request.auth, nueva.pk))
