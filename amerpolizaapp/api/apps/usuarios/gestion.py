"""Gestión de las cuentas del equipo (HU-019).

Lo usan los endpoints de `api_gestion.py`. Reglas:

- RN-2 / D3: política de contraseña (`validate_password` con los validadores del proyecto) y
  confirmación al crear; la contraseña nunca sale en una respuesta ni en la bitácora.
- CA-3: correo y nombre de usuario únicos, con error que dice cuál está repetido (409).
- RN-3: toda cuenta pertenece a una sede.
- CA-6 / D5: nunca se queda la agencia sin un Administrador activo.
- CA-5 / D6: desactivar revoca las sesiones vivas y conserva todo lo demás.
- HU-041 D1: la cuenta «Asesor comercial» queda enlazada a su vendedor (se crea o se enlaza el
  del documento) en la misma transacción; lo que cambia en la cuenta pasa al vendedor (D4).
"""

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q, QuerySet
from django.utils import timezone

from apps.comisiones.vendedores import (
    asegurar_vendedor,
    sincronizar_con_cuenta,
    vendedor_de_cuenta,
)
from apps.core.busqueda import normalizar
from apps.core.excepciones import ReglaDeNegocio
from apps.core.filtros import aplicar
from apps.core.models import Bitacora
from apps.core.services import registrar_evento
from apps.sedes.models import Sede

from .models import SesionToken, Usuario, normalizar_correo, normalizar_nombre_usuario

ADMIN = Usuario.Rol.ADMINISTRADOR
ASESOR = Usuario.Rol.ASESOR
ACTIVO = Usuario.Estado.ACTIVO
INACTIVO = Usuario.Estado.INACTIVO

MENSAJE_CONFIRMACION = "La confirmación no coincide con la contraseña"
MENSAJE_ULTIMO_ADMIN = (
    "Es el único administrador activo: asigna otro administrador antes de desactivarlo o "
    "cambiarle el perfil"
)

# Lo que se compara en la bitácora al editar (nunca la contraseña).
CAMPOS_AUDITADOS = ("nombre", "correo", "nombre_usuario", "telefono", "rol", "sede")


# --- consultas ------------------------------------------------------------------------------


def listar_usuarios(
    q: str | None = None,
    rol: list[str] | str | None = None,
    estado: list[str] | str | None = None,
    rol_excluir: list[str] | str | None = None,
) -> QuerySet:
    """Cuentas por nombre, filtradas por texto (nombre sin acentos, correo o usuario) y perfil.

    HU-047: `rol` y `estado` admiten uno o varios valores; `rol_excluir` deja fuera perfiles.
    """
    usuarios = Usuario.objects.select_related("sede", "vendedor")
    usuarios = aplicar(usuarios, "rol", rol, rol_excluir)
    usuarios = aplicar(usuarios, "estado", estado)
    termino = normalizar(q)
    if termino:
        crudo = (q or "").strip().lower()
        usuarios = usuarios.filter(
            Q(nombre_normalizado__contains=termino)
            | Q(correo__contains=crudo)
            | Q(nombre_usuario__contains=crudo)
        )
    return usuarios.order_by("nombre", "pk")


def obtener_usuario(usuario_id: int) -> Usuario:
    """La cuenta con su sede; `Usuario.DoesNotExist` se traduce a 404."""
    return Usuario.objects.select_related("sede", "vendedor").get(pk=usuario_id)


# --- validaciones ---------------------------------------------------------------------------


def validar_politica(password: str, usuario: Usuario | None = None) -> None:
    """RN-2: la política completa de contraseña; el error marca el campo `password`."""
    try:
        validate_password(password or "", user=usuario)
    except ValidationError as error:
        raise ValidationError({"password": error.messages}) from error


def _verificar_confirmacion(password: str, confirmacion: str | None) -> None:
    if password != (confirmacion or ""):
        raise ValidationError({"password_confirmacion": MENSAJE_CONFIRMACION})


def _verificar_unicos(correo: str, nombre_usuario: str, excluir_id: int | None = None) -> None:
    """CA-3: dice cuál de los dos está repetido."""
    otros = Usuario.objects.exclude(pk=excluir_id) if excluir_id else Usuario.objects.all()
    if otros.filter(correo=normalizar_correo(correo)).exists():
        raise ReglaDeNegocio("correo_duplicado", "Ya existe una cuenta con ese correo", "correo")
    if otros.filter(nombre_usuario=normalizar_nombre_usuario(nombre_usuario)).exists():
        raise ReglaDeNegocio(
            "usuario_duplicado", "Ya existe una cuenta con ese nombre de usuario", "nombre_usuario"
        )


def _sede(sede_id: int | None) -> Sede:
    sede = Sede.objects.filter(pk=sede_id).first() if sede_id else None
    if sede is None:
        raise ValidationError({"sede_id": "Selecciona una sede válida"})
    return sede


def _proteger_ultimo_admin(usuario: Usuario, campo: str) -> None:
    """D5: si `usuario` es el único Administrador activo, no puede dejar de serlo.

    Se bloquean todas las filas de administradores activos para que dos desactivaciones
    simultáneas de administradores distintos no dejen a la agencia sin ninguno.
    """
    activos = list(
        Usuario.objects.select_for_update()
        .filter(rol=ADMIN, estado=ACTIVO)
        .values_list("pk", flat=True)
    )
    if not any(pk != usuario.pk for pk in activos):
        raise ReglaDeNegocio("ultimo_administrador", MENSAJE_ULTIMO_ADMIN, campo)


def _foto(usuario: Usuario) -> dict:
    datos = {campo: getattr(usuario, campo) for campo in CAMPOS_AUDITADOS if campo != "sede"}
    datos["sede"] = usuario.nombre_sede
    return datos


def _con_aviso(usuario: Usuario, vendedor_creado: bool) -> Usuario:
    """HU-041: marca si se creó el vendedor, para que la pantalla avise completar su comisión."""
    usuario.vendedor_creado = vendedor_creado
    return usuario


# --- escrituras -----------------------------------------------------------------------------


@transaction.atomic
def crear_usuario(actor: Usuario, datos: dict) -> Usuario:
    """CA-1: alta de una cuenta, activa salvo que se pida lo contrario."""
    password = datos.get("password") or ""
    _verificar_confirmacion(password, datos.get("password_confirmacion"))
    _verificar_unicos(datos.get("correo", ""), datos.get("nombre_usuario", ""))
    usuario = Usuario(
        nombre=datos.get("nombre", ""),
        correo=datos.get("correo", ""),
        nombre_usuario=datos.get("nombre_usuario", ""),
        telefono=datos.get("telefono") or "",
        rol=datos.get("rol"),
        sede=_sede(datos.get("sede_id")),
        estado=ACTIVO if datos.get("activo", True) else INACTIVO,
    )
    validar_politica(password, usuario)
    usuario.set_password(password)
    usuario.full_clean()
    usuario.save()
    vendedor, creado = None, False
    if usuario.rol == ASESOR:
        vendedor, creado = asegurar_vendedor(
            actor, usuario, datos.get("vendedor_tipo_documento"), datos.get("vendedor_documento")
        )
    registrar_evento(
        actor,
        Bitacora.Accion.CREAR,
        usuario,
        resumen=f"Creó la cuenta de {usuario.nombre}",
        datos={
            "despues": _foto(usuario),
            "estado": usuario.estado,
            "vendedor_id": vendedor.pk if vendedor else None,
        },
    )
    return _con_aviso(obtener_usuario(usuario.pk), creado)


@transaction.atomic
def editar_usuario(actor: Usuario, usuario_id: int, datos: dict) -> Usuario:
    """Edita los datos de la cuenta. La contraseña es opcional: vacía, se conserva (D2)."""
    usuario = Usuario.objects.select_for_update().get(pk=usuario_id)
    _verificar_unicos(datos.get("correo", ""), datos.get("nombre_usuario", ""), usuario.pk)
    sede = _sede(datos.get("sede_id"))
    nuevo_rol = datos.get("rol")
    if usuario.rol == ADMIN and nuevo_rol != ADMIN and usuario.esta_activo:
        _proteger_ultimo_admin(usuario, "rol")

    antes = _foto(usuario)
    antes_vendedor = {c: getattr(usuario, c) for c in ("nombre", "correo", "telefono", "sede")}
    usuario.nombre = datos.get("nombre", "")
    usuario.correo = datos.get("correo", "")
    usuario.nombre_usuario = datos.get("nombre_usuario", "")
    usuario.telefono = datos.get("telefono") or ""
    usuario.rol = nuevo_rol
    usuario.sede = sede

    password = datos.get("password") or ""
    if password:
        _verificar_confirmacion(password, datos.get("password_confirmacion"))
        validar_politica(password, usuario)
        usuario.set_password(password)

    usuario.full_clean()
    usuario.save()
    vendedor = vendedor_de_cuenta(usuario)
    vendedor_antes = vendedor.pk if vendedor else None
    creado = False
    if usuario.rol == ASESOR and (vendedor is None or datos.get("vendedor_documento")):
        # D3: al volverse comercial (o al cambiar su documento) queda con su vendedor.
        vendedor, creado = asegurar_vendedor(
            actor, usuario, datos.get("vendedor_tipo_documento"), datos.get("vendedor_documento")
        )
    sincronizar_con_cuenta(actor, usuario, antes_vendedor)
    registrar_evento(
        actor,
        Bitacora.Accion.EDITAR,
        usuario,
        resumen=f"Editó la cuenta de {usuario.nombre}",
        datos={
            "antes": {**antes, "vendedor_id": vendedor_antes},
            "despues": {**_foto(usuario), "vendedor_id": vendedor.pk if vendedor else None},
            "cambio_password": bool(password),
        },
    )
    return _con_aviso(obtener_usuario(usuario.pk), creado)


@transaction.atomic
def cambiar_estado(actor: Usuario, usuario_id: int, activo: bool) -> Usuario:
    """CA-5 y CA-6: activa o desactiva. Desactivar revoca las sesiones vivas (D6)."""
    usuario = Usuario.objects.select_for_update().get(pk=usuario_id)
    nuevo = ACTIVO if activo else INACTIVO
    if usuario.estado == nuevo:
        return obtener_usuario(usuario.pk)
    if nuevo == INACTIVO and usuario.rol == ADMIN:
        _proteger_ultimo_admin(usuario, "activo")

    usuario.estado = nuevo
    usuario.save(update_fields=["estado", "actualizado_en"])
    if nuevo == INACTIVO:
        SesionToken.objects.filter(usuario=usuario, revocado_en__isnull=True).update(
            revocado_en=timezone.now()
        )
    accion = "Activó" if activo else "Desactivó"
    registrar_evento(
        actor,
        Bitacora.Accion.CAMBIAR_ESTADO,
        usuario,
        resumen=f"{accion} la cuenta de {usuario.nombre}",
        datos={"estado": nuevo},
    )
    return obtener_usuario(usuario.pk)
