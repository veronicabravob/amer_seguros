"""Endpoints del expediente de la póliza (E9). Montado también en `/api/polizas`.

Consultar exige `polizas.ver` (todo perfil ve todas las sedes); registrar exige el permiso de la
acción y, sobre la póliza concreta, lo que decida cada servicio (p. ej. `exigir_edicion`).
"""

from ninja import File, Form, Router, Status
from ninja.files import UploadedFile

from apps.core import adjuntos
from apps.core.permisos import requiere_permiso
from apps.core.schemas import ErrorOut

from . import anexos, archivos, cobros, historial, siniestros
from .schemas_expediente import (
    AnexoIn,
    AnexoOut,
    ArchivoOut,
    BitacoraCobroOut,
    EntradaHistorialOut,
    EstadoSiniestroIn,
    GestionIn,
    GestionOut,
    PagoIn,
    PagoOut,
    PeriodicidadIn,
    SiniestroIn,
    SiniestroOut,
)

router = Router(tags=["expediente de la póliza"])
# Rutas por id de registro del expediente, montadas en `/api/archivos` (y siguientes HU).
archivos_router = Router(tags=["expediente de la póliza"])
siniestros_router = Router(tags=["expediente de la póliza"])

ERRORES_LECTURA = {401: ErrorOut, 403: ErrorOut, 404: ErrorOut, 422: ErrorOut}
ERRORES_ESCRITURA = {**ERRORES_LECTURA, 409: ErrorOut}


# --- HU-027: anexos -------------------------------------------------------------------------


@router.get(
    "/{poliza_id}/anexos",
    response={200: list[AnexoOut], **ERRORES_LECTURA},
    summary="Anexos de la póliza (HU-027)",
)
@requiere_permiso("polizas.ver")
def listar_anexos(request, poliza_id: int):
    """Del más reciente al más antiguo."""
    return anexos.listar(request.auth, poliza_id)


@router.post(
    "/{poliza_id}/anexos",
    response={201: AnexoOut, **ERRORES_ESCRITURA},
    summary="Registrar un anexo (HU-027)",
)
@requiere_permiso("polizas.editar")
def registrar_anexo(request, poliza_id: int, data: AnexoIn):
    """Póliza no vigente → 409 `poliza_no_vigente`; motivo o fecha no válidos → 422."""
    anexo = anexos.registrar(request.auth, poliza_id, data.dict(), request)
    return Status(201, anexo)


# --- HU-028: archivos -----------------------------------------------------------------------


@router.get(
    "/{poliza_id}/archivos",
    response={200: list[ArchivoOut], **ERRORES_LECTURA},
    summary="Archivos de la póliza (HU-028)",
)
@requiere_permiso("polizas.ver")
def listar_archivos(request, poliza_id: int):
    """Los no eliminados, del más reciente al más antiguo."""
    return archivos.listar(request.auth, poliza_id)


@router.post(
    "/{poliza_id}/archivos",
    response={201: ArchivoOut, **ERRORES_ESCRITURA},
    summary="Cargar un archivo (HU-028, multipart)",
)
@requiere_permiso("polizas.editar")
def cargar_archivo(
    request,
    poliza_id: int,
    archivo: UploadedFile | None = File(None),
    tipo_documento: str | None = Form(None),
):
    """PDF, JPG o PNG de hasta 10 MB, validado por contenido → 201; si no, 422 en `archivo`.

    `tipo_documento` (opcional, HU-032): `poliza`, `tarjeta_propiedad`, `cedula`, `contrato`
    (HU-044) u `otro`; otro valor → 422 en `tipo_documento`.
    """
    registro = archivos.subir(request.auth, poliza_id, archivo, request, tipo_documento)
    return Status(201, registro)


@archivos_router.get(
    "/{archivo_id}/descarga",
    response={200: None, **ERRORES_LECTURA},
    summary="Descargar el archivo original (HU-028)",
)
@requiere_permiso("polizas.ver")
def descargar_archivo(request, archivo_id: int):
    """El documento tal cual se cargó, como adjunto con su nombre original. Eliminado → 404."""
    return adjuntos.respuesta_descarga(archivos.para_descargar(request.auth, archivo_id))


@archivos_router.delete(
    "/{archivo_id}",
    response={204: None, **ERRORES_LECTURA},
    summary="Eliminar un archivo (HU-028, lógico)",
)
@requiere_permiso("polizas.editar")
def eliminar_archivo(request, archivo_id: int):
    """Deja de listarse pero se conserva para auditoría (RN-3)."""
    archivos.eliminar(request.auth, archivo_id, request)
    return Status(204, None)


# --- HU-029: bitácora de cobro --------------------------------------------------------------


@router.get(
    "/{poliza_id}/cobros",
    response={200: BitacoraCobroOut, **ERRORES_LECTURA},
    summary="Bitácora de cobro de la póliza (HU-029)",
)
@requiere_permiso("cobros.ver")
def bitacora_cobro(request, poliza_id: int):
    """Estado de cobro, saldo, cuotas (HU-033), gestiones y pagos, de lo más reciente a lo más
    antiguo."""
    return cobros.bitacora(request.auth, poliza_id)


@router.post(
    "/{poliza_id}/cobros",
    response={201: GestionOut, **ERRORES_ESCRITURA},
    summary="Registrar una gestión de cobro (HU-029)",
)
@requiere_permiso("cobros.registrar")
def registrar_gestion(request, poliza_id: int, data: GestionIn):
    """La gestión no se edita ni se borra después (RN-2)."""
    return Status(201, cobros.registrar_gestion(request.auth, poliza_id, data.dict(), request))


@router.post(
    "/{poliza_id}/pagos",
    response={201: PagoOut, **ERRORES_ESCRITURA},
    summary="Registrar un pago (HU-029)",
)
@requiere_permiso("cobros.registrar")
def registrar_pago(request, poliza_id: int, data: PagoIn):
    """El valor no puede exceder el saldo pendiente (RN-3) → 422 en `valor`.

    HU-033: `recibido_por` (`amer` o `aseguradora`) y `medio`; se aplica a las cuotas más
    antiguas o primero a `cuota_id`. Otro valor → 422 en su campo.
    """
    return Status(201, cobros.registrar_pago(request.auth, poliza_id, data.dict(), request))


@router.put(
    "/{poliza_id}/periodicidad",
    response={200: BitacoraCobroOut, **ERRORES_ESCRITURA},
    summary="Cambiar la periodicidad de pago (HU-033)",
)
@requiere_permiso("polizas.editar")
def cambiar_periodicidad(request, poliza_id: int, data: PeriodicidadIn):
    """Regenera sólo las cuotas sin abonos. Sin edición sobre la póliza → 403; cancelada → 409
    `poliza_cancelada`; periodicidad desconocida → 422. Devuelve la cartera actualizada."""
    cobros.cambiar_periodicidad(request.auth, poliza_id, data.periodicidad, request)
    return cobros.bitacora(request.auth, poliza_id)


# --- HU-030: siniestros e historial ---------------------------------------------------------


@router.get(
    "/{poliza_id}/siniestros",
    response={200: list[SiniestroOut], **ERRORES_LECTURA},
    summary="Siniestros de la póliza (HU-030)",
)
@requiere_permiso("polizas.ver")
def listar_siniestros(request, poliza_id: int):
    return siniestros.listar(request.auth, poliza_id)


@router.post(
    "/{poliza_id}/siniestros",
    response={201: SiniestroOut, **ERRORES_ESCRITURA},
    summary="Registrar un siniestro (HU-030)",
)
@requiere_permiso("polizas.editar")
def registrar_siniestro(request, poliza_id: int, data: SiniestroIn):
    """Queda "Solicitado". Fuera de la vigencia sin confirmar → 409 `fuera_de_vigencia`."""
    return Status(201, siniestros.registrar(request.auth, poliza_id, data.dict(), request))


@siniestros_router.patch(
    "/{siniestro_id}/estado",
    response={200: SiniestroOut, **ERRORES_ESCRITURA},
    summary="Cambiar el estado de un siniestro (HU-030)",
)
@requiere_permiso("polizas.editar")
def cambiar_estado_siniestro(request, siniestro_id: int, data: EstadoSiniestroIn):
    """Cualquier estado activo del catálogo distinto del actual; deja autor y fecha."""
    return siniestros.cambiar_estado(request.auth, siniestro_id, data.estado_id, request)


@router.get(
    "/{poliza_id}/historial",
    response={200: list[EntradaHistorialOut], **ERRORES_LECTURA},
    summary="Historial completo de la póliza (HU-030)",
)
@requiere_permiso("polizas.ver")
def historial_poliza(request, poliza_id: int):
    """Sólo lectura: no existen rutas para editar ni borrar el historial (CA-5)."""
    return historial.historial(request.auth, poliza_id)
