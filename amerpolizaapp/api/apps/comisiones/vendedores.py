"""Lógica de negocio de los vendedores (HU-017).

- D3: documento según el tipo de persona (Jurídica ⇒ NIT válido; sólo Jurídica es agencia).
- CA-2: documento único (sólo letras y dígitos).
- D5: porcentaje por año de vigencia (`pct_para_anio`), que consumen HU-018 y HU-016.
- D6: activar y desactivar; un inactivo no se asigna a pólizas nuevas (RN-2).
- HU-041: enlazar la cuenta de un comercial a un vendedor (existente o creado con sus datos).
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
from apps.usuarios.permisos import Alcance, alcance, puede

from .models import MENSAJE_DOCUMENTO_DUPLICADO, ComisionAnualVendedor, Vendedor

MENSAJE_OBLIGATORIO = "Este campo es obligatorio"
MENSAJE_JURIDICA_NIT = "Una persona jurídica se identifica con NIT"
MENSAJE_NATURAL_SIN_NIT = "Una persona natural no se identifica con NIT"
MENSAJE_AGENCIA_JURIDICA = "Sólo una persona jurídica puede ser agencia"
MENSAJE_SEDE = "La sede no existe"
MENSAJE_SIN_ANIOS = "Define el porcentaje de al menos un año"
MENSAJE_ANIO_REPETIDO = "Cada año se define una sola vez"
MENSAJE_USUARIO = "La cuenta no existe o ya está enlazada a otro vendedor"
MENSAJE_DOCUMENTO_CON_CUENTA = "El vendedor con este documento ya está enlazado a otra cuenta"
MENSAJE_DOCUMENTO_INACTIVO = (
    "El vendedor con este documento está inactivo: actívalo en Configuración › Vendedores"
)

# HU-049 D5: el esquema de comisión; sólo lo cambia quien tiene `comisiones.ver`.
CAMPOS_COMISION = ("pct_comision", "base_comision", "comisiones_por_anio", "comisiones_anuales")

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


def listar_vendedores(
    q: str | None = None, activo: bool | None = None, sin_cuenta: bool | None = None
) -> QuerySet:
    """CA-6: por nombre o documento, sin mayúsculas, acentos, puntos ni guiones.

    `sin_cuenta=True` deja sólo los que no tienen cuenta enlazada (HU-041 D3).
    """
    vendedores = _base()
    if activo is not None:
        vendedores = vendedores.filter(activo=activo)
    if sin_cuenta is not None:
        vendedores = vendedores.filter(usuario__isnull=sin_cuenta)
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


def _esquema_de_comision(usuario, vendedor: Vendedor, datos: dict) -> dict:
    """HU-049 D5: sin `comisiones.ver` se ignora el esquema de comisión recibido.

    Al editar se conserva el guardado (`None` no cambia el campo y los años se reponen); un
    vendedor nuevo queda con 0 % sobre la prima neta y sin porcentajes por año. Con
    `comisiones.ver`, el porcentaje general es obligatorio.
    """
    if puede(usuario, "comisiones.ver"):
        if datos.get("pct_comision") is None:
            raise ValidationError({"pct_comision": MENSAJE_OBLIGATORIO})
        return datos
    datos = {campo: valor for campo, valor in datos.items() if campo not in CAMPOS_COMISION}
    if vendedor.pk is None:
        return {**datos, "pct_comision": Decimal("0"), "comisiones_por_anio": False}
    return {
        **datos,
        "comisiones_por_anio": vendedor.comisiones_por_anio,
        "comisiones_anuales": [
            {"anio": c.anio, "pct": c.pct} for c in vendedor.comisiones_anuales.all()
        ],
    }


def _aplicar(vendedor: Vendedor, datos: dict, usuario=None) -> list[dict]:
    datos = _esquema_de_comision(usuario, vendedor, datos)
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
    anios = _aplicar(vendedor, datos, usuario)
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
    anios = _aplicar(vendedor, datos, usuario)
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
    """Vendedores activos que `usuario` puede asignar.

    HU-049 D6: quien edita pólizas con alcance «Todas» (Administrador, Cobros, Técnico) asigna
    cualquiera; cualquier otro perfil, sólo el enlazado a su cuenta. El de su propia cuenta va
    primero: es el que el asistente propone por defecto.
    """
    vendedores = Vendedor.objects.filter(activo=True).select_related("sede", "usuario")
    if alcance(usuario.rol, "polizas.editar") is not Alcance.TODAS:
        vendedores = vendedores.filter(usuario=usuario)
    propio = Case(
        When(usuario_id=usuario.pk, then=Value(0)), default=Value(1), output_field=IntegerField()
    )
    return vendedores.order_by(propio, "nombre_normalizado", "id")


def vendedor_de(usuario) -> Vendedor | None:
    """El vendedor activo enlazado a la cuenta, si lo hay."""
    return Vendedor.objects.filter(usuario=usuario, activo=True).first()


# --- vendedor de una cuenta (HU-041) --------------------------------------------------------


def _con_prefijo(error: ValidationError) -> ValidationError:
    """Los errores del vendedor, con la clave del formulario de la cuenta (`vendedor_<campo>`)."""
    if not hasattr(error, "error_dict"):
        return ValidationError({"vendedor_documento": error.messages})
    return ValidationError(
        {
            campo if campo.startswith("vendedor_") else f"vendedor_{campo}": mensajes
            for campo, mensajes in error.message_dict.items()
        }
    )


def vendedor_de_cuenta(cuenta) -> Vendedor | None:
    """El vendedor enlazado a la cuenta (activo o no), si lo hay."""
    return Vendedor.objects.filter(usuario=cuenta).first()


def _evento(actor, accion, vendedor: Vendedor, resumen: str, **datos) -> None:
    registrar_evento(actor, accion, vendedor, resumen=resumen, datos=datos)


def _desenlazar(actor, vendedor: Vendedor, cuenta) -> None:
    vendedor.usuario = None
    guardar(vendedor, actor)
    _evento(
        actor,
        Bitacora.Accion.EDITAR,
        vendedor,
        f"Desenlazó la cuenta de {cuenta.nombre} del vendedor {vendedor.nombre}",
        usuario_id=None,
        antes=cuenta.pk,
    )


def enlazar_vendedor(actor, vendedor: Vendedor, cuenta) -> Vendedor:
    vendedor.usuario = cuenta
    guardar(vendedor, actor)
    _evento(
        actor,
        Bitacora.Accion.EDITAR,
        vendedor,
        f"Enlazó la cuenta de {cuenta.nombre} al vendedor {vendedor.nombre}",
        usuario_id=cuenta.pk,
    )
    return vendedor


def _nuevo_para(cuenta, tipo: str, documento: str) -> Vendedor:
    """D2: nombre, sede, correo y celular de la cuenta; persona natural y comisión en 0 %."""
    vendedor = Vendedor(
        nombre=cuenta.nombre,
        tipo_persona=Vendedor.TipoPersona.NATURAL,
        tipo_documento=tipo,
        documento=documento,
        correo=cuenta.correo,
        celular=cuenta.telefono,
        sede=cuenta.sede,
        pct_comision=Decimal("0"),
        usuario=cuenta,
    )
    try:
        _validar_documento(vendedor)
    except ValidationError as error:
        raise _con_prefijo(error) from error
    return vendedor


def asegurar_vendedor(actor, cuenta, tipo: str | None, documento: str | None):
    """HU-041 D1–D3: deja la cuenta enlazada al vendedor de ese documento.

    - Hay un vendedor con ese documento y sin cuenta: se enlaza (no se duplica).
    - Lo tiene otra cuenta o está inactivo: error en `vendedor_documento`.
    - No hay ninguno: se crea con los datos de la cuenta y comisión en 0 %.

    Si la cuenta ya tenía otro vendedor, se desenlaza (una cuenta, un vendedor). Devuelve
    `(vendedor, creado)`. Se llama dentro de la transacción que guarda la cuenta: un error la
    deshace entera.
    """
    tipo = tipo or Vendedor.TipoDocumento.CC
    documento = " ".join((documento or "").split())
    if tipo not in Vendedor.TipoDocumento.values:
        raise ValidationError({"vendedor_tipo_documento": "Tipo de documento no válido"})
    if not documento:
        raise ValidationError({"vendedor_documento": MENSAJE_OBLIGATORIO})

    actual = Vendedor.objects.select_for_update().filter(usuario=cuenta).first()
    existente = (
        Vendedor.objects.select_for_update()
        .filter(documento_normalizado=documento_para_buscar(documento))
        .first()
    )
    if existente is not None and existente.pk == getattr(actual, "pk", None):
        return actual, False
    if existente is not None and existente.usuario_id is not None:
        raise ReglaDeNegocio(
            "vendedor_con_otra_cuenta", MENSAJE_DOCUMENTO_CON_CUENTA, "vendedor_documento"
        )
    if existente is not None and not existente.activo:
        raise ReglaDeNegocio("vendedor_inactivo", MENSAJE_DOCUMENTO_INACTIVO, "vendedor_documento")

    nuevo = existente if existente is not None else _nuevo_para(cuenta, tipo, documento)
    if actual is not None:
        _desenlazar(actor, actual, cuenta)
    if existente is not None:
        return enlazar_vendedor(actor, existente, cuenta), False
    try:
        guardar(nuevo, actor)
    except ValidationError as error:
        raise _con_prefijo(error) from error
    _evento(
        actor,
        Bitacora.Accion.CREAR,
        nuevo,
        f"Creó el vendedor {nuevo.nombre} para la cuenta de {cuenta.nombre}",
        usuario_id=cuenta.pk,
    )
    return nuevo, True


# Campos de la cuenta que se copian a su vendedor cuando cambian (D4).
SINCRONIZADOS = {"nombre": "nombre", "correo": "correo", "telefono": "celular", "sede": "sede"}


def sincronizar_con_cuenta(actor, cuenta, antes: dict) -> None:
    """D4: lo que cambió en la cuenta (nombre, correo, celular, sede) pasa a su vendedor.

    Sólo los campos que cambiaron y sólo si el vendedor es persona natural: los datos propios de
    un vendedor enlazado (p. ej. el de una agencia) no se pisan sin motivo.
    """
    vendedor = Vendedor.objects.select_for_update().filter(usuario=cuenta).first()
    if vendedor is None or vendedor.tipo_persona != Vendedor.TipoPersona.NATURAL:
        return
    cambios = {}
    for campo_cuenta, campo_vendedor in SINCRONIZADOS.items():
        nuevo = getattr(cuenta, campo_cuenta)
        if antes.get(campo_cuenta) != nuevo and getattr(vendedor, campo_vendedor) != nuevo:
            cambios[campo_vendedor] = {
                "antes": str(getattr(vendedor, campo_vendedor)),
                "despues": str(nuevo),
            }
            setattr(vendedor, campo_vendedor, nuevo)
    if not cambios:
        return
    try:
        guardar(vendedor, actor)
    except ValidationError as error:
        raise _con_prefijo(error) from error
    _evento(
        actor,
        Bitacora.Accion.EDITAR,
        vendedor,
        f"Actualizó el vendedor {vendedor.nombre} con los datos de su cuenta",
        cambios=cambios,
    )
