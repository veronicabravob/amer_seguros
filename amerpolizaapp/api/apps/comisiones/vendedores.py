"""Lógica de negocio de los vendedores (HU-017).

- D3: documento según el tipo de persona (Jurídica ⇒ NIT válido; sólo Jurídica es agencia).
- CA-2: documento único (sólo letras y dígitos).
- D5: porcentaje por año de vigencia (`pct_para_anio`), que consumen HU-018 y HU-016.
- D6: activar y desactivar; un inactivo no se asigna a pólizas nuevas (RN-2).
"""

from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Case, IntegerField, Q, QuerySet, Value, When

from apps.catalogos.nit import normalizar_nit
from apps.clientes.models import documento_para_buscar
from apps.core.busqueda import normalizar
from apps.core.excepciones import ReglaDeNegocio
from apps.core.models import Bitacora
from apps.core.services import guardar, registrar_evento
from apps.sedes.models import Sede
from apps.usuarios.models import Usuario

from .models import MENSAJE_DOCUMENTO_DUPLICADO, ComisionAnualVendedor, Vendedor

MENSAJE_OBLIGATORIO = "Este campo es obligatorio"
MENSAJE_JURIDICA_NIT = "Una persona jurídica se identifica con NIT"
MENSAJE_NATURAL_SIN_NIT = "Una persona natural no se identifica con NIT"
MENSAJE_AGENCIA_JURIDICA = "Sólo una persona jurídica puede ser agencia"
MENSAJE_SEDE = "La sede no existe"
MENSAJE_SIN_ANIOS = "Define el porcentaje de al menos un año"
MENSAJE_ANIO_REPETIDO = "Cada año se define una sola vez"
MENSAJE_USUARIO = "La cuenta no existe o ya está enlazada a otro vendedor"

CAMPOS = (
    "nombre",
    "tipo_persona",
    "tipo_documento",
    "documento",
    "celular",
    "correo",
    "cuenta_bancaria",
    "pct_comision",
    "base_comision",
    "pct_iva",
    "pct_retencion",
    "pct_retencion_ica",
    "es_agencia",
    "comisiones_por_anio",
)


# --- consultas ------------------------------------------------------------------------------


def _base() -> QuerySet:
    return Vendedor.objects.select_related("sede", "usuario").prefetch_related("comisiones_anuales")


def listar_vendedores(q: str | None = None, activo: bool | None = None) -> QuerySet:
    """CA-6: por nombre o documento, sin mayúsculas, acentos, puntos ni guiones."""
    vendedores = _base()
    if activo is not None:
        vendedores = vendedores.filter(activo=activo)
    termino = normalizar(q)
    if termino:
        condicion = Q(nombre_normalizado__contains=termino)
        documento = documento_para_buscar(q)
        if any(c.isdigit() for c in documento):
            condicion |= Q(documento_normalizado__contains=documento)
        vendedores = vendedores.filter(condicion)
    return vendedores.order_by("nombre_normalizado", "id")


def obtener_vendedor(vendedor_id: int) -> Vendedor:
    """El vendedor o `Vendedor.DoesNotExist` (404)."""
    return _base().get(pk=vendedor_id)


def conteos() -> dict:
    """Vendedores por pestaña (Activos / Inactivos)."""
    return {
        "activos": Vendedor.objects.filter(activo=True).count(),
        "inactivos": Vendedor.objects.filter(activo=False).count(),
    }


# --- porcentaje por año (D5) ----------------------------------------------------------------


def pct_para_anio(vendedor: Vendedor, anio: int) -> Decimal:
    """El % de comisión del vendedor para el año de vigencia `anio` (1 = emisión original).

    Sin "comisiones diferentes por año", el general. Con la marca, el del mayor año definido que
    no supere `anio`; antes del primero definido, el general.
    """
    if not vendedor.comisiones_por_anio:
        return vendedor.pct_comision
    definidos = [c for c in vendedor.comisiones_anuales.all() if c.anio <= anio]
    if not definidos:
        return vendedor.pct_comision
    return max(definidos, key=lambda c: c.anio).pct


# --- validación (D3) ------------------------------------------------------------------------


def _validar_documento(vendedor: Vendedor) -> None:
    errores = {}
    juridica = vendedor.tipo_persona == Vendedor.TipoPersona.JURIDICA
    es_nit = vendedor.tipo_documento == Vendedor.TipoDocumento.NIT
    if juridica and not es_nit:
        errores["tipo_documento"] = MENSAJE_JURIDICA_NIT
    elif not juridica and es_nit:
        errores["tipo_documento"] = MENSAJE_NATURAL_SIN_NIT
    elif es_nit and vendedor.documento.strip():
        try:
            vendedor.documento = normalizar_nit(vendedor.documento)
        except ValidationError as error:
            errores["documento"] = error.messages[0]
    if not vendedor.documento.strip():
        errores["documento"] = MENSAJE_OBLIGATORIO
    if vendedor.es_agencia and not juridica:
        errores["es_agencia"] = MENSAJE_AGENCIA_JURIDICA
    if errores:
        raise ValidationError(errores)


def _verificar_documento_libre(vendedor: Vendedor) -> None:
    repetidos = Vendedor.objects.filter(
        documento_normalizado=documento_para_buscar(vendedor.documento)
    )
    if vendedor.pk is not None:
        repetidos = repetidos.exclude(pk=vendedor.pk)
    if repetidos.exists():
        raise ReglaDeNegocio("documento_duplicado", MENSAJE_DOCUMENTO_DUPLICADO, "documento")


def _anios(datos: dict) -> list[dict]:
    """Los porcentajes por año recibidos; con la marca activa, al menos uno y sin repetir."""
    if not datos.get("comisiones_por_anio"):
        return []
    anios = datos.get("comisiones_anuales") or []
    if not anios:
        raise ValidationError({"comisiones_anuales": MENSAJE_SIN_ANIOS})
    numeros = [a["anio"] for a in anios]
    if len(set(numeros)) != len(numeros):
        raise ValidationError({"comisiones_anuales": MENSAJE_ANIO_REPETIDO})
    return anios


def _sede(datos: dict) -> Sede:
    """RN-3: todo vendedor pertenece a una sede."""
    sede_id = datos.get("sede_id")
    if not sede_id:
        raise ValidationError({"sede_id": MENSAJE_OBLIGATORIO})
    sede = Sede.objects.filter(pk=sede_id).first()
    if sede is None:
        raise ValidationError({"sede_id": MENSAJE_SEDE})
    return sede


def _usuario(datos: dict, vendedor: Vendedor):
    """La cuenta enlazada (D1): opcional y de un solo vendedor."""
    usuario_id = datos.get("usuario_id")
    if not usuario_id:
        return None
    usuario = Usuario.objects.filter(pk=usuario_id).first()
    ocupado = Vendedor.objects.filter(usuario_id=usuario_id)
    if vendedor.pk is not None:
        ocupado = ocupado.exclude(pk=vendedor.pk)
    if usuario is None or ocupado.exists():
        raise ValidationError({"usuario_id": MENSAJE_USUARIO})
    return usuario


def _aplicar(vendedor: Vendedor, datos: dict) -> list[dict]:
    for campo in CAMPOS:
        if datos.get(campo) is not None:
            setattr(vendedor, campo, datos[campo])
    vendedor.sede = _sede(datos)
    vendedor.usuario = _usuario(datos, vendedor)
    anios = _anios(datos)
    _validar_documento(vendedor)
    _verificar_documento_libre(vendedor)
    return anios


def _guardar_anios(vendedor: Vendedor, anios: list[dict]) -> None:
    vendedor.comisiones_anuales.all().delete()
    for dato in anios:
        anual = ComisionAnualVendedor(vendedor=vendedor, anio=dato["anio"], pct=dato["pct"])
        anual.full_clean()
        anual.save()


def _foto(vendedor: Vendedor) -> dict:
    return {campo: getattr(vendedor, campo) for campo in CAMPOS}


# --- escrituras -----------------------------------------------------------------------------


@transaction.atomic
def crear_vendedor(usuario, datos: dict) -> Vendedor:
    vendedor = Vendedor(activo=datos.get("activo", True))
    anios = _aplicar(vendedor, datos)
    guardar(vendedor, usuario)
    _guardar_anios(vendedor, anios)
    registrar_evento(
        usuario, Bitacora.Accion.CREAR, vendedor, resumen=f"Creó el vendedor {vendedor.nombre}"
    )
    return obtener_vendedor(vendedor.pk)


@transaction.atomic
def editar_vendedor(usuario, vendedor_id: int, datos: dict) -> Vendedor:
    """Edita el esquema. Las pólizas ya emitidas conservan su comisión (HU-018 CA-5)."""
    vendedor = Vendedor.objects.select_for_update().get(pk=vendedor_id)
    antes = _foto(vendedor)
    anios = _aplicar(vendedor, datos)
    guardar(vendedor, usuario)
    _guardar_anios(vendedor, anios)
    despues = _foto(vendedor)
    cambios = {
        c: {"antes": antes[c], "despues": despues[c]} for c in CAMPOS if antes[c] != despues[c]
    }
    registrar_evento(
        usuario,
        Bitacora.Accion.EDITAR,
        vendedor,
        resumen=f"Editó el vendedor {vendedor.nombre}",
        datos={"cambios": cambios},
    )
    return obtener_vendedor(vendedor.pk)


@transaction.atomic
def cambiar_estado(usuario, vendedor_id: int, activo: bool) -> Vendedor:
    """D6: activar o desactivar. Las pólizas que ya tiene no cambian."""
    vendedor = Vendedor.objects.select_for_update().get(pk=vendedor_id)
    if vendedor.activo != activo:
        vendedor.activo = activo
        guardar(vendedor, usuario)
        registrar_evento(
            usuario,
            Bitacora.Accion.CAMBIAR_ESTADO,
            vendedor,
            resumen=f"{'Activó' if activo else 'Desactivó'} el vendedor {vendedor.nombre}",
            datos={"activo": activo},
        )
    return obtener_vendedor(vendedor.pk)


# --- asignación a pólizas (D1, RN-2) --------------------------------------------------------


def asignables(usuario) -> QuerySet:
    """Vendedores activos que `usuario` puede asignar: el Asesor sólo el enlazado a su cuenta.

    El de su propia cuenta va primero: es el que el asistente propone por defecto.
    """
    vendedores = Vendedor.objects.filter(activo=True).select_related("sede", "usuario")
    if usuario.rol != Usuario.Rol.ADMINISTRADOR:
        vendedores = vendedores.filter(usuario=usuario)
    propio = Case(
        When(usuario_id=usuario.pk, then=Value(0)), default=Value(1), output_field=IntegerField()
    )
    return vendedores.order_by(propio, "nombre_normalizado", "id")


def vendedor_de(usuario) -> Vendedor | None:
    """El vendedor activo enlazado a la cuenta, si lo hay."""
    return Vendedor.objects.filter(usuario=usuario, activo=True).first()
