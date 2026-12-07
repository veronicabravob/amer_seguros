"""Archivos adjuntos comunes a los expedientes (HU-028 D1–D6, reutilizado por HU-031).

Lo que no depende de a quién pertenece el archivo (póliza o cliente):

- `validar(archivo)`: tamaño (CA-3), extensión y contenido (CA-2, RN-1, D3).
- `preparar(registro, archivo)`: llena nombre, tamaño, tipo y huella del registro y guarda el
  contenido en `MEDIA_ROOT` con un nombre interno aleatorio (RN-2, D1). No guarda el registro.
- `marcar_eliminado(registro, usuario)`: eliminación lógica (RN-3, D6).
- `respuesta_descarga(registro)`: el archivo original tal cual, como adjunto (CA-4, D5).
- `copiar(registro, original)`: copia el contenido de otro adjunto en un archivo nuevo (HU-032).
- `atomico()`: transacción que, si se revierte, borra también los archivos que `preparar` y
  `copiar` escribieron en disco dentro de ella (HU-032 D3: nada de archivos huérfanos).

Cada modelo de adjunto (`ArchivoPoliza`, `ArchivoCliente`) tiene los campos `archivo`, `nombre`,
`tamano`, `tipo_contenido`, `sha256`, `eliminado`, `eliminado_en` y `eliminado_por`.
"""

import hashlib
import logging
import os
import uuid
from contextlib import contextmanager
from contextvars import ContextVar

from django.core.exceptions import ValidationError
from django.core.files import File
from django.core.files.uploadedfile import UploadedFile
from django.db import transaction
from django.http import FileResponse
from django.utils import timezone

from .services import guardar

TAMANO_MAXIMO = 70 * 1024 * 1024  # RN-1: 70 MB
TAMANO_MAXIMO_TEXTO = "70 MB"

# RN-1: extensión → (tipo de contenido, firma de los primeros bytes). D3: se valida el contenido.
FORMATOS = {
    ".pdf": ("application/pdf", b"%PDF-"),
    ".jpg": ("image/jpeg", b"\xff\xd8\xff"),
    ".jpeg": ("image/jpeg", b"\xff\xd8\xff"),
    ".png": ("image/png", b"\x89PNG\r\n\x1a\n"),
    # Office Open XML es un .zip: la firma sólo confirma el contenedor, no que sea Word o Excel.
    ".docx": (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        b"PK\x03\x04",
    ),
    ".xlsx": (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        b"PK\x03\x04",
    ),
}
FORMATOS_TEXTO = "PDF, JPG, PNG, DOCX o XLSX"

MENSAJE_TIPO = f"Formato no permitido. Los formatos válidos son {FORMATOS_TEXTO}"
MENSAJE_CONTENIDO = "El contenido del archivo no corresponde a un {formato} válido"
MENSAJE_TAMANO = f"El archivo supera el tamaño máximo de {TAMANO_MAXIMO_TEXTO}"
MENSAJE_VACIO = "El archivo está vacío"
MENSAJE_SIN_ARCHIVO = "Elige un archivo para cargar"
LARGO_NOMBRE = 255

logger = logging.getLogger(__name__)

# Archivos escritos en disco dentro del bloque `atomico()` en curso (None: fuera de uno).
_ESCRITOS: ContextVar[list | None] = ContextVar("adjuntos_escritos", default=None)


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


def huella(archivo: UploadedFile) -> str:
    sha = hashlib.sha256()
    for bloque in archivo.chunks():
        sha.update(bloque)
    archivo.seek(0)
    return sha.hexdigest()


def preparar(registro, archivo: UploadedFile | None):
    """Valida `archivo` y lo deja en `registro` (sin guardar el registro). Devuelve `registro`.

    D1: el nombre interno es aleatorio; el del usuario nunca forma la ruta (`upload_to` del
    modelo decide la carpeta).
    """
    extension, tipo = validar(archivo)
    registro.nombre = nombre_limpio(archivo.name)
    registro.tamano = archivo.size
    registro.tipo_contenido = tipo
    registro.sha256 = huella(archivo)
    registro.archivo.save(f"{uuid.uuid4().hex}{extension}", archivo, save=False)
    _anotar(registro)
    return registro


def copiar(registro, original):
    """Deja en `registro` una copia del archivo de `original` (otro adjunto), sin guardarlo.

    Conserva el nombre original, el tamaño, el tipo y la huella; el nombre interno es nuevo.
    """
    extension = os.path.splitext(original.archivo.name)[1].lower()
    registro.nombre = original.nombre
    registro.tamano = original.tamano
    registro.tipo_contenido = original.tipo_contenido
    registro.sha256 = original.sha256
    with original.archivo.open("rb") as contenido:
        registro.archivo.save(f"{uuid.uuid4().hex}{extension}", File(contenido), save=False)
    _anotar(registro)
    return registro


def _anotar(registro) -> None:
    escritos = _ESCRITOS.get()
    if escritos is not None:
        escritos.append((registro.archivo.storage, registro.archivo.name))


@contextmanager
def atomico():
    """`transaction.atomic()` que, si se revierte, borra los archivos que escribió (HU-032 D3).

    La base se revierte sola; los archivos en disco no. Este bloque anota lo que `preparar` y
    `copiar` escriben y lo borra si sale una excepción. Un bloque dentro de otro se une al de
    afuera, que es el que decide. Sirve también como decorador (`@adjuntos.atomico()`).
    """
    if _ESCRITOS.get() is not None:
        with transaction.atomic():
            yield
        return
    escritos: list = []
    marca = _ESCRITOS.set(escritos)
    try:
        with transaction.atomic():
            yield
    except BaseException:
        for almacen, nombre in escritos:
            try:
                almacen.delete(nombre)
            except OSError:  # pragma: no cover — sólo si el disco falla al borrar
                logger.exception("No se pudo borrar el archivo huérfano %s", nombre)
        raise
    finally:
        _ESCRITOS.reset(marca)


def marcar_eliminado(registro, usuario):
    """RN-3 (D6): deja de listarse pero el contenido se conserva para auditoría."""
    registro.eliminado = True
    registro.eliminado_en = timezone.now()
    registro.eliminado_por = usuario
    return guardar(registro, usuario)


def respuesta_descarga(registro, nombre: str | None = None) -> FileResponse:
    """CA-4 (D5): el documento tal cual se cargó, como adjunto con su nombre original (o con
    `nombre`, p. ej. el nombre del documento de HU-052)."""
    return FileResponse(
        registro.archivo.open("rb"),
        as_attachment=True,
        filename=nombre or registro.nombre,
        content_type=registro.tipo_contenido,
    )
