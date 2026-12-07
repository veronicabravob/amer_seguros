"""Archivos de la ficha del cliente (HU-031).

Reutiliza `apps.core.adjuntos` (validación, almacenamiento, eliminación lógica y descarga de
HU-028). Permisos de la matriz de HU-020: consultar exige `clientes.ver`; cargar y eliminar,
`clientes.editar` (Administrador, Cobros y Técnico; el Asesor comercial sólo consulta, HU-049).

- `listar(cliente_id)`: los no eliminados, del más reciente al más antiguo (CA-1).
- `subir(usuario, cliente_id, archivo, tipo_documento)`: carga validada y evento en la
  actividad del cliente (CA-1, CA-2, CA-3, CA-6, RN-5).
- `para_descargar(cliente_id, archivo_id)`: el original, si no está eliminado (CA-4).
- `eliminar(usuario, cliente_id, archivo_id)`: eliminación lógica con evento (CA-5, RN-3).
"""

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import UploadedFile
from django.db import transaction

from apps.core import adjuntos
from apps.core.models import Bitacora
from apps.core.permisos import verificar_permiso
from apps.core.services import guardar, registrar_evento

from .models import ArchivoCliente
from .services import obtener_cliente

TIPOS = ArchivoCliente.TipoDocumento
MENSAJE_TIPO_DOCUMENTO = "Elige un tipo de documento de la lista"


def _tipo_documento(valor: str | None) -> str:
    """CA-6 / RN-6: vacío o uno de la lista fija; si no, 422 en `tipo_documento`."""
    valor = (valor or "").strip()
    if valor and valor not in TIPOS.values:
        raise ValidationError({"tipo_documento": MENSAJE_TIPO_DOCUMENTO})
    return valor


def visibles(cliente):
    """Archivos no eliminados del cliente (RN-3), del más reciente al más antiguo."""
    return cliente.archivos.filter(eliminado=False).order_by("-creado_en", "-id")


def contar(cliente) -> int:
    return visibles(cliente).count()


def listar(cliente_id: int) -> list[ArchivoCliente]:
    """Un borrador o un id inexistente → 404 (`obtener_cliente`)."""
    return list(visibles(obtener_cliente(cliente_id)).select_related("creado_por"))


def _datos(registro: ArchivoCliente) -> dict:
    return {
        "tipo": "archivo",
        "archivo_id": registro.pk,
        "nombre": registro.nombre,
        "tipo_documento": registro.tipo_documento,
    }


@transaction.atomic
def subir(
    usuario,
    cliente_id: int,
    archivo: UploadedFile | None,
    tipo_documento: str | None = None,
    request=None,
) -> ArchivoCliente:
    """`POST /api/clientes/{id}/archivos`: 403 sin `clientes.editar`, 422 formato o tamaño."""
    cliente = obtener_cliente(cliente_id)
    verificar_permiso(usuario, "clientes.editar", request=request)
    tipo = _tipo_documento(tipo_documento)
    registro = adjuntos.preparar(ArchivoCliente(cliente=cliente, tipo_documento=tipo), archivo)
    guardar(registro, usuario)
    registrar_evento(
        usuario,
        Bitacora.Accion.CREAR,
        cliente,
        resumen=f"Cargó el archivo {registro.nombre}",
        datos=_datos(registro),
    )
    return registro


def _del_cliente(cliente_id: int, archivo_id: int) -> ArchivoCliente:
    """El archivo no eliminado de ese cliente registrado, o `DoesNotExist` (404)."""
    cliente = obtener_cliente(cliente_id)
    return ArchivoCliente.objects.select_related("cliente").get(
        pk=archivo_id, cliente=cliente, eliminado=False
    )


def para_descargar(cliente_id: int, archivo_id: int) -> ArchivoCliente:
    """CA-4: el registro con su archivo, listo para servirse tal cual."""
    return _del_cliente(cliente_id, archivo_id)


@transaction.atomic
def eliminar(usuario, cliente_id: int, archivo_id: int, request=None) -> None:
    """CA-5 / RN-3: marca el archivo eliminado; el contenido se conserva para auditoría."""
    registro = _del_cliente(cliente_id, archivo_id)
    verificar_permiso(usuario, "clientes.editar", request=request)
    adjuntos.marcar_eliminado(registro, usuario)
    registrar_evento(
        usuario,
        Bitacora.Accion.ELIMINAR,
        registro.cliente,
        resumen=f"Eliminó el archivo {registro.nombre}",
        datos=_datos(registro),
    )
