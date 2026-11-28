"""Archivos adjuntos de la póliza (HU-028, design D1–D8).

La validación, el almacenamiento y la eliminación lógica viven en `apps.core.adjuntos`, que
comparte con los archivos del cliente (HU-031).

- `validar(archivo)`: tamaño (CA-3), extensión y contenido (CA-2, RN-1, D3).
- `subir(usuario, poliza_id, archivo)`: guarda el archivo fuera del repositorio (`MEDIA_ROOT`,
  RN-2, D1) con un nombre interno aleatorio y deja el evento en la actividad (CA-1).
- `para_descargar(usuario, archivo_id)`: el archivo original, sólo si el usuario ve la póliza y
  el archivo no está eliminado (CA-4, D5).
- `eliminar(usuario, archivo_id)`: eliminación lógica con permiso de edición (CA-5, RN-3, D6).
"""

from django.core.files.uploadedfile import UploadedFile
from django.db import transaction

from apps.core import adjuntos
from apps.core.adjuntos import (  # noqa: F401 — se reexportan para HU-028 y sus pruebas
    FORMATOS,
    FORMATOS_TEXTO,
    MENSAJE_CONTENIDO,
    MENSAJE_SIN_ARCHIVO,
    MENSAJE_TAMANO,
    MENSAJE_TIPO,
    MENSAJE_VACIO,
    TAMANO_MAXIMO,
    TAMANO_MAXIMO_TEXTO,
    nombre_limpio,
    validar,
)
from apps.core.models import Bitacora
from apps.core.services import guardar, registrar_evento

from . import services
from .models import ArchivoPoliza


def visibles(poliza):
    """Archivos no eliminados de la póliza (RN-3), del más reciente al más antiguo."""
    return poliza.archivos.filter(eliminado=False).order_by("-creado_en", "-id")


def listar(usuario, poliza_id: int):
    poliza = services.obtener_poliza(usuario, poliza_id)
    return list(visibles(poliza).select_related("creado_por"))


@transaction.atomic
def subir(usuario, poliza_id: int, archivo: UploadedFile | None, request=None) -> ArchivoPoliza:
    """`POST /api/polizas/{id}/archivos` (CA-1): 403 sin edición, 422 formato o tamaño."""
    poliza = services.obtener_poliza(usuario, poliza_id)
    services.exigir_edicion(usuario, poliza, request)
    registro = adjuntos.preparar(ArchivoPoliza(poliza=poliza), archivo)
    nombre = registro.nombre
    guardar(registro, usuario)
    registrar_evento(
        usuario,
        Bitacora.Accion.CREAR,
        poliza,
        resumen=f"Cargó el archivo {nombre}",
        datos={"tipo": "archivo", "archivo_id": registro.pk, "nombre": nombre},
    )
    return registro


def _del_usuario(usuario, archivo_id: int) -> ArchivoPoliza:
    """El archivo no eliminado de una póliza visible para el usuario, o `DoesNotExist` (404)."""
    return ArchivoPoliza.objects.select_related("poliza").get(
        pk=archivo_id,
        eliminado=False,
        poliza__in=services.polizas_visibles(usuario),
    )


def para_descargar(usuario, archivo_id: int) -> ArchivoPoliza:
    """CA-4 (D5): el registro con su archivo, listo para servirse tal cual."""
    return _del_usuario(usuario, archivo_id)


@transaction.atomic
def eliminar(usuario, archivo_id: int, request=None) -> None:
    """CA-5 / RN-3 (D6): marca el archivo eliminado; el contenido se conserva para auditoría."""
    registro = _del_usuario(usuario, archivo_id)
    services.exigir_edicion(usuario, registro.poliza, request)
    adjuntos.marcar_eliminado(registro, usuario)
    registrar_evento(
        usuario,
        Bitacora.Accion.ELIMINAR,
        registro.poliza,
        resumen=f"Eliminó el archivo {registro.nombre}",
        datos={"tipo": "archivo", "archivo_id": registro.pk, "nombre": registro.nombre},
    )
