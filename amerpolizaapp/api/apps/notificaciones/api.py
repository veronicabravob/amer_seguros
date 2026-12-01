"""Endpoints de notificaciones (HU-026, design D7). Montado en `/api/notificaciones`.

- `GET  /api/notificaciones?cliente=&poliza=`: historial de avisos (`clientes.ver`).
- `POST /api/notificaciones/procesar`: ejecuta el proceso diario (`notificaciones.procesar`, sólo
  el Administrador). Lo normal es el comando programado `manage.py enviar_avisos`. HU-046: en la
  petición intenta como mucho `NOTIFICACIONES_LIMITE_POR_PETICION` envíos; lo demás queda en
  `pendientes` para el comando.
"""

from datetime import date, datetime

from django.conf import settings
from ninja import Field, Query, Router, Schema

from apps.core.permisos import requiere_permiso
from apps.core.schemas import ErrorOut

from . import services

router = Router(tags=["notificaciones"])

ERRORES = {401: ErrorOut, 403: ErrorOut, 422: ErrorOut}


class NotificacionOut(Schema):
    id: int
    tipo: str
    tipo_etiqueta: str
    canal: str
    origen: str
    estado: str
    estado_etiqueta: str
    cliente_id: int
    poliza_id: int | None
    poliza_numero: str | None
    destinatario: str
    asunto: str
    ventana: int | None
    intentos: int
    ultimo_error: str
    creado_en: datetime
    enviada_en: datetime | None

    @staticmethod
    def resolve_tipo_etiqueta(obj) -> str:
        return obj.get_tipo_display()

    @staticmethod
    def resolve_estado_etiqueta(obj) -> str:
        return obj.get_estado_display()

    @staticmethod
    def resolve_poliza_numero(obj) -> str | None:
        return obj.poliza.numero if obj.poliza_id else None


class HistorialIn(Schema):
    cliente: int | None = None
    poliza: int | None = None


class ProcesarIn(Schema):
    fecha: date | None = Field(None, description="Por defecto, hoy (hora de Colombia)")


class ResumenOut(Schema):
    fecha: date
    enviadas: int
    fallidas: int
    reintentadas: int
    ya_registradas: int
    sin_autorizacion: int
    sin_preferencia: int
    pendientes: int = Field(
        0, description="HU-046: avisos que no se alcanzaron a intentar; los envía el comando"
    )


@router.get("", response={200: list[NotificacionOut], **ERRORES}, summary="Historial de avisos")
@requiere_permiso("clientes.ver")
def historial(request, filtros: Query[HistorialIn]):
    """Del más reciente al más antiguo, por cliente o por póliza (RN-3)."""
    return list(services.historial(filtros.cliente, filtros.poliza)[:200])


@router.post(
    "/procesar", response={200: ResumenOut, **ERRORES}, summary="Ejecutar el proceso diario"
)
@requiere_permiso("notificaciones.procesar")
def procesar(request, data: ProcesarIn):
    """Lo mismo que `manage.py enviar_avisos`: idempotente, no repite avisos ya registrados.

    HU-046: con tope de envíos por petición (`NOTIFICACIONES_LIMITE_POR_PETICION`), para no
    ocupar un hilo del servidor minutos enteros; el resto queda en `pendientes`.
    """
    return services.procesar(data.fecha, limite=settings.NOTIFICACIONES_LIMITE_POR_PETICION)
