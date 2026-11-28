"""Endpoints del expediente de la póliza (E9). Montado también en `/api/polizas`.

Consultar exige `polizas.ver` (todo perfil ve todas las sedes); registrar exige el permiso de la
acción y, sobre la póliza concreta, lo que decida cada servicio (p. ej. `exigir_edicion`).
"""

from ninja import Router, Status

from apps.core.permisos import requiere_permiso
from apps.core.schemas import ErrorOut

from . import anexos
from .schemas_expediente import AnexoIn, AnexoOut

router = Router(tags=["expediente de la póliza"])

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
