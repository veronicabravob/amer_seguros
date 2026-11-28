"""Archivos adjuntos de la póliza (HU-028, design D1–D8).

- `validar(archivo)`: tamaño (CA-3), extensión y contenido (CA-2, RN-1, D3).
- `subir(usuario, poliza_id, archivo)`: guarda el archivo fuera del repositorio (`MEDIA_ROOT`,
  RN-2, D1) con un nombre interno aleatorio y deja el evento en la actividad (CA-1).
- `para_descargar(usuario, archivo_id)`: el archivo original, sólo si el usuario ve la póliza y
  el archivo no está eliminado (CA-4, D5).
- `eliminar(usuario, archivo_id)`: eliminación lógica con permiso de edición (CA-5, RN-3, D6).
"""

import hashlib
import os
import uuid

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import UploadedFile
from django.db import transaction
from django.utils import timezone

from apps.core.models import Bitacora
from apps.core.services import guardar, registrar_evento

from . import services
from .models import ArchivoPoliza

TAMANO_MAXIMO = 10 * 1024 * 1024  # RN-1: 10 MB
TAMANO_MAXIMO_TEXTO = "10 MB"

# RN-1: extensión → (tipo de contenido, firma de los primeros bytes). D3: se valida el contenido.
FORMATOS = {
    ".pdf": ("application/pdf", b"%PDF-"),
    ".jpg": ("image/jpeg", b"\xff\xd8\xff"),
    ".jpeg": ("image/jpeg", b"\xff\xd8\xff"),
    ".png": ("image/png", b"\x89PNG\r\n\x1a\n"),
}
FORMATOS_TEXTO = "PDF, JPG o PNG"

MENSAJE_TIPO = f"Formato no permitido. Los formatos válidos son {FORMATOS_TEXTO}"
MENSAJE_CONTENIDO = "El contenido del archivo no corresponde a un {formato} válido"
MENSAJE_TAMANO = f"El archivo supera el tamaño máximo de {TAMANO_MAXIMO_TEXTO}"
MENSAJE_VACIO = "El archivo está vacío"
MENSAJE_SIN_ARCHIVO = "Elige un archivo para cargar"
LARGO_NOMBRE = 255


def _error(mensaje: str) -> ValidationError:
    return ValidationError({"archivo": mensaje})


def nombre_limpio(nombre: str | None) -> str:
    """Sólo el nombre del archivo (sin carpetas), sin caracteres de control, máx. 255."""
    base = os.path.basename((nombre or "").replace("\\", "/"))
    base = "".join(c for c in base if c.isprintable()).strip()
    if len(base) > LARGO_NOMBRE:
        raiz, ext = os.path.splitext(base)
        base = raiz[: LARGO_NOMBRE - len(ext)] + ext
    return base


def validar(archivo: UploadedFile | None) -> tuple[str, str]:
    """D3: devuelve `(extensión, tipo de contenido)` o lanza `ValidationError` en `archivo`."""
    if archivo is None:
        raise _error(MENSAJE_SIN_ARCHIVO)
    if not archivo.size:
        raise _error(MENSAJE_VACIO)
    if archivo.size > TAMANO_MAXIMO:
        raise _error(MENSAJE_TAMANO)
    extension = os.path.splitext(nombre_limpio(archivo.name))[1].lower()
    if extension not in FORMATOS:
        raise _error(MENSAJE_TIPO)
    tipo, firma = FORMATOS[extension]
    archivo.seek(0)
    inicio = archivo.read(len(firma))
    archivo.seek(0)
    if inicio != firma:
        raise _error(MENSAJE_CONTENIDO.format(formato=extension[1:].upper().replace("JPEG", "JPG")))
    return extension, tipo


def _huella(archivo: UploadedFile) -> str:
    sha = hashlib.sha256()
    for bloque in archivo.chunks():
        sha.update(bloque)
    archivo.seek(0)
    return sha.hexdigest()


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
    extension, tipo = validar(archivo)
    nombre = nombre_limpio(archivo.name)
    registro = ArchivoPoliza(
        poliza=poliza,
        nombre=nombre,
        tamano=archivo.size,
        tipo_contenido=tipo,
        sha256=_huella(archivo),
    )
    # D1: el nombre interno es aleatorio; el del usuario nunca forma la ruta.
    registro.archivo.save(f"{uuid.uuid4().hex}{extension}", archivo, save=False)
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
    registro.eliminado = True
    registro.eliminado_en = timezone.now()
    registro.eliminado_por = usuario
    guardar(registro, usuario)
    registrar_evento(
        usuario,
        Bitacora.Accion.ELIMINAR,
        registro.poliza,
        resumen=f"Eliminó el archivo {registro.nombre}",
        datos={"tipo": "archivo", "archivo_id": registro.pk, "nombre": registro.nombre},
    )
