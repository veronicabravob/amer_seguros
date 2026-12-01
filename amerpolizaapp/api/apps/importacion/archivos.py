"""Archivos del sistema anterior: los adjunta al cliente o a la póliza ya importados.

El sistema anterior exporta los documentos en un .zip (o una carpeta) con esta forma:

    <lote>/clientes/id_<id en el origen>/<archivo>
    <lote>/polizas/id_<id en el origen>/<archivo>

El `id` es el mismo que trae la primera columna de los Excel, así que se cruza con
`RegistroImportado` (fuente `clientes` o `polizas`) para hallar el registro de destino.

- Cada archivo pasa por las mismas validaciones que una carga desde la app (`apps.core.adjuntos`:
  formato, firma del contenido y tamaño) y deja el evento en la actividad del cliente o la póliza.
- Es idempotente: si el destino ya tiene un archivo vigente con la misma huella SHA-256, se omite;
  si ese archivo es de una póliza y no tiene tipo, al aplicar se le completa (HU-032 D8).
- El exportador antepone una `b` a todos los nombres (`bRUT_1.pdf`). Si **todos** los archivos del
  lote empiezan por `b`, se quita esa letra; si alguno no, los nombres se dejan como vienen.
- Los nombres con tildes o ñ vienen como representación de bytes (`b'p\\xc3\\xb3liza%20No.pdf`) y,
  al extraer el .zip en Windows, partidos en carpetas. Se recomponen y se decodifican
  (`póliza No.pdf`); ver `_nombre_del_archivo`.
- En el cliente se deduce el tipo de documento por el nombre (cédula, RUT, cámara de comercio,
  autorización de datos; lo demás queda como «Otro»).
- En la póliza también (HU-032 D8): el nombre sin extensión igual al número de la póliza es la
  Póliza; «tarjeta» o «propiedad», la Tarjeta de propiedad; «cedula», la Cédula; lo demás, «Otro».
- Sin `aplicar` sólo valida y cruza (no guarda archivos ni registros).
"""

import hashlib
import re
import unicodedata
import zipfile
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from urllib.parse import unquote

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import transaction

from apps.clientes.models import ArchivoCliente, Cliente
from apps.core import adjuntos
from apps.core.busqueda import normalizar
from apps.core.models import Bitacora
from apps.core.services import guardar, registrar_evento
from apps.polizas.models import ArchivoPoliza, Poliza

from .contexto import clave_de_origen
from .models import RegistroImportado

CARPETA_ID = re.compile(r"^id_(\d+)$")
FUENTES = {
    "clientes": RegistroImportado.Fuente.CLIENTES,
    "polizas": RegistroImportado.Fuente.POLIZAS,
}
TIPOS_CLIENTE = ArchivoCliente.TipoDocumento
# Orden importa: la primera palabra clave que aparezca en el nombre decide el tipo.
PALABRAS_TIPO = [
    ("autorizacion", TIPOS_CLIENTE.AUTORIZACION_DATOS),
    ("habeas", TIPOS_CLIENTE.AUTORIZACION_DATOS),
    ("camara", TIPOS_CLIENTE.CAMARA_COMERCIO),
    ("rut", TIPOS_CLIENTE.RUT),
    ("cedula", TIPOS_CLIENTE.CEDULA),
]
TIPOS_POLIZA = ArchivoPoliza.TipoDocumento
PALABRAS_TIPO_POLIZA = [
    ("tarjeta", TIPOS_POLIZA.TARJETA_PROPIEDAD),
    ("propiedad", TIPOS_POLIZA.TARJETA_PROPIEDAD),
    ("cedula", TIPOS_POLIZA.CEDULA),
    ("contrato", TIPOS_POLIZA.CONTRATO),  # HU-044 D1
]


class ResultadoArchivo:
    ADJUNTADO = "adjuntado"
    VALIDO = "válido (simulación)"
    YA_EXISTE = "ya estaba adjunto"
    TIPO_COMPLETADO = "tipo de documento completado"
    SIN_DESTINO = "sin destino"
    INVALIDO = "archivo rechazado"


@dataclass
class Fila:
    destino: str  # "clientes" o "polizas"
    id_origen: str
    nombre: str
    resultado: str = ""
    objeto_id: int | None = None
    detalle: str = ""


@dataclass
class Resumen:
    filas: list[Fila] = field(default_factory=list)
    prefijo_quitado: bool = False

    def contar(self) -> dict[str, int]:
        cuenta: dict[str, int] = {}
        for f in self.filas:
            cuenta[f.resultado] = cuenta.get(f.resultado, 0) + 1
        return cuenta


@dataclass
class _Entrada:
    destino: str
    id_origen: str
    nombre: str
    contenido: bytes


_BYTE_ESCAPADO = re.compile(r"\\x([0-9a-fA-F]{2})")
_REPRESENTACION_BYTES = "b'"


def _nombre_de_bytes(crudo: str) -> str | None:
    """Decodifica el nombre que el exportador dejó como representación de bytes.

    `b'C\\xc3\\xa9dula%20Ana.pdf` (cada `\\xNN` es un byte UTF-8 y `%20` un espacio) → el nombre
    real, normalizado (NFC). Devuelve None si no tiene esa forma o no es UTF-8 válido. El
    resultado conserva la `b` inicial, igual que el resto de los nombres del exportador.
    """
    if not crudo.startswith(_REPRESENTACION_BYTES):
        return None
    texto = _BYTE_ESCAPADO.sub(lambda m: f"%{m.group(1)}", crudo[len(_REPRESENTACION_BYTES) :])
    try:
        nombre = unquote(texto, errors="strict")
    except UnicodeDecodeError:
        return None
    return "b" + unicodedata.normalize("NFC", nombre)


def _nombre_del_archivo(resto: tuple[str, ...]) -> str | None:
    """El nombre de lo que cuelga de `id_<n>/`.

    Un archivo normal es una sola parte. Los nombres con tildes o ñ llegan partidos: al extraer
    el .zip en Windows, la barra invertida de `\\xc3` se vuelve una carpeta; en un .zip leído en
    Linux sigue siendo una sola parte con la barra. En ambos casos se recompone y se decodifica.
    Cualquier otra subcarpeta se ignora.
    """
    crudo = "\\".join(resto)
    decodificado = _nombre_de_bytes(crudo)
    if decodificado is not None:
        return decodificado
    return resto[0] if len(resto) == 1 else None


def _clasificar(partes: tuple[str, ...]) -> tuple[str, str, str] | None:
    """`(destino, id, nombre)` si la ruta es `…/clientes|polizas/id_<n>/<archivo>`; si no, None."""
    for i in range(len(partes) - 3, -1, -1):
        destino, coincide = partes[i].lower(), CARPETA_ID.match(partes[i + 1])
        if destino in FUENTES and coincide is not None:
            nombre = _nombre_del_archivo(partes[i + 2 :])
            return None if nombre is None else (destino, coincide.group(1), nombre)
    return None


def _leer(origen: Path) -> Iterator[_Entrada]:
    """Recorre el .zip sin extraerlo a disco, o la carpeta. Ignora lo que no siga la forma."""
    if origen.is_file() and zipfile.is_zipfile(origen):
        with zipfile.ZipFile(origen) as zf:
            for info in zf.infolist():
                if info.is_dir():
                    continue
                clase = _clasificar(PurePosixPath(info.filename).parts)
                if clase:
                    yield _Entrada(*clase, zf.read(info))
        return
    if not origen.is_dir():
        raise FileNotFoundError(f"No existe el .zip ni la carpeta {origen}")
    for ruta in sorted(p for p in origen.rglob("*") if p.is_file()):
        clase = _clasificar(ruta.relative_to(origen).parts)
        if clase:
            yield _Entrada(*clase, ruta.read_bytes())


def _sin_tildes(texto: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFD", texto.lower()) if unicodedata.category(c) != "Mn"
    )


def tipo_documento_cliente(nombre: str) -> str:
    base = _sin_tildes(nombre)
    for palabra, tipo in PALABRAS_TIPO:
        if re.search(rf"(^|[^a-z]){palabra}", base):
            return tipo
    return TIPOS_CLIENTE.OTRO


def _compacto(texto: str) -> str:
    """Sin mayúsculas, acentos ni separadores: «AUT 4451-08» → «aut445108»."""
    return re.sub(r"[^a-z0-9]", "", normalizar(texto))


def tipo_documento_poliza(nombre: str, numero: str = "") -> str:
    """HU-032 D8: el tipo del archivo de una póliza deducido por su nombre."""
    raiz = Path(nombre).stem
    if numero and _compacto(raiz) and _compacto(raiz) == _compacto(numero):
        return TIPOS_POLIZA.POLIZA
    base = _sin_tildes(raiz)
    for palabra, tipo in PALABRAS_TIPO_POLIZA:
        if palabra in base:
            return tipo
    return TIPOS_POLIZA.OTRO


def _destino(entrada: _Entrada) -> Cliente | Poliza | None:
    registro = RegistroImportado.objects.filter(
        fuente=FUENTES[entrada.destino], identificador=clave_de_origen(entrada.id_origen)
    ).first()
    if registro is None:
        return None
    modelo = Cliente if entrada.destino == "clientes" else Poliza
    return modelo.objects.filter(pk=registro.objeto_id).first()


def _adjuntar(usuario, objeto, archivo: SimpleUploadedFile, nombre: str) -> None:
    if isinstance(objeto, Cliente):
        registro = ArchivoCliente(cliente=objeto, tipo_documento=tipo_documento_cliente(nombre))
    else:
        registro = ArchivoPoliza(
            poliza=objeto, tipo_documento=tipo_documento_poliza(nombre, objeto.numero)
        )
    adjuntos.preparar(registro, archivo)
    guardar(registro, usuario)
    datos = {
        "tipo": "archivo",
        "archivo_id": registro.pk,
        "nombre": registro.nombre,
        "tipo_documento": registro.tipo_documento,
    }
    registrar_evento(
        usuario,
        Bitacora.Accion.CREAR,
        objeto,
        resumen=f"Cargó el archivo {registro.nombre} (importado del sistema anterior)",
        datos=datos,
    )


def importar(origen: Path, usuario, *, aplicar: bool = False) -> Resumen:
    entradas = list(_leer(origen))
    resumen = Resumen()
    resumen.prefijo_quitado = bool(entradas) and all(
        len(e.nombre) > 1 and e.nombre.startswith("b") for e in entradas
    )
    for e in entradas:
        nombre = e.nombre[1:] if resumen.prefijo_quitado else e.nombre
        fila = Fila(e.destino, e.id_origen, nombre)
        resumen.filas.append(fila)
        objeto = _destino(e)
        if objeto is None:
            fila.resultado = ResultadoArchivo.SIN_DESTINO
            fila.detalle = f"El id {e.id_origen} no está entre los {e.destino} importados"
            continue
        fila.objeto_id = objeto.pk
        archivo = SimpleUploadedFile(nombre, e.contenido)
        try:
            adjuntos.validar(archivo)
        except ValidationError as error:
            fila.resultado = ResultadoArchivo.INVALIDO
            fila.detalle = "; ".join(error.message_dict.get("archivo", error.messages))
            continue
        huella = hashlib.sha256(e.contenido).hexdigest()
        existentes = objeto.archivos.filter(eliminado=False, sha256=huella)
        if existentes.exists():
            fila.resultado = ResultadoArchivo.YA_EXISTE
            if isinstance(objeto, Poliza) and existentes.filter(tipo_documento="").exists():
                tipo = tipo_documento_poliza(nombre, objeto.numero)
                fila.detalle = (
                    f"sin tipo: se completa como {ArchivoPoliza.TipoDocumento(tipo).label}"
                )
                if aplicar:
                    existentes.filter(tipo_documento="").update(tipo_documento=tipo)
                    fila.resultado = ResultadoArchivo.TIPO_COMPLETADO
            continue
        if not aplicar:
            fila.resultado = ResultadoArchivo.VALIDO
            continue
        with transaction.atomic():
            _adjuntar(usuario, objeto, archivo, nombre)
        fila.resultado = ResultadoArchivo.ADJUNTADO
    return resumen
