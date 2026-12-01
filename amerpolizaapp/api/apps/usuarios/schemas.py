"""Esquemas de entrada y salida de la sesión.

Nunca se devuelve el modelo crudo: `UsuarioOut` fija exactamente qué sale, y por eso ni la
contraseña ni su hash pueden escaparse en una respuesta.
"""

from datetime import datetime

from django.conf import settings
from django.core.exceptions import ObjectDoesNotExist
from ninja import Schema
from pydantic import Field

from .models import Usuario
from .permisos import acciones_de, secciones_de


class LoginIn(Schema):
    # Límites para no hacer trabajo inútil (Argon2 sobre megabytes) con entradas absurdas:
    # 254 es el máximo de un correo (RFC 5321) y 128 sobra para cualquier contraseña real.
    correo: str = Field(max_length=254)
    password: str = Field(max_length=128)


class UsuarioOut(Schema):
    nombre: str
    correo: str
    rol: str
    sede: str
    estado: str
    iniciales: str
    # HU-002: nombre de la agencia (barra superior) y secciones que el rol puede ver (menú).
    agencia: str
    permisos: list[str]
    # HU-020: acciones "<modulo>.<accion>" del perfil, para mostrar sólo lo que puede hacer.
    acciones: list[str]

    @staticmethod
    def resolve_sede(obj) -> str:
        """HU-019 D4: la sede es una relación, pero la sesión la sigue entregando como texto."""
        return obj.nombre_sede

    @staticmethod
    def resolve_agencia(obj) -> str:
        return settings.AGENCIA_NOMBRE

    @staticmethod
    def resolve_permisos(obj) -> list[str]:
        return secciones_de(obj)

    @staticmethod
    def resolve_acciones(obj) -> list[str]:
        return acciones_de(obj)


class LoginOut(Schema):
    """El token NO va en el cuerpo: sólo viaja en la cookie `HttpOnly` (design.md D2)."""

    usuario: UsuarioOut


class ErrorOut(Schema):
    codigo: str
    mensaje: str
    campo: str | None = None


class MensajeOut(Schema):
    mensaje: str


# --- Gestión de cuentas (HU-019) ------------------------------------------------------------


def vendedor_enlazado(usuario):
    """El vendedor enlazado a la cuenta (HU-041), o `None`."""
    try:
        return usuario.vendedor
    except ObjectDoesNotExist:
        return None


class UsuarioGestionOut(Schema):
    """Una cuenta tal como la ve el Administrador. Nunca lleva la contraseña ni su hash."""

    id: int
    nombre: str
    correo: str
    nombre_usuario: str
    telefono: str
    rol: str
    sede_id: int | None
    sede: str
    estado: str
    activo: bool
    iniciales: str
    creado_en: datetime
    # HU-041: vendedor enlazado a la cuenta y si es un comercial que no puede emitir.
    vendedor_id: int | None = None
    vendedor: str | None = Field(None, description="Nombre del vendedor enlazado")
    vendedor_activo: bool | None = None
    sin_vendedor: bool = Field(
        False, description="Asesor comercial sin vendedor activo enlazado (no puede emitir)"
    )
    vendedor_creado: bool = Field(
        False, description="En esta operación se creó su vendedor (comisión en 0 %)"
    )

    @staticmethod
    def resolve_sede(obj) -> str:
        return obj.nombre_sede

    @staticmethod
    def resolve_activo(obj) -> bool:
        return obj.esta_activo

    @staticmethod
    def resolve_vendedor_id(obj) -> int | None:
        vendedor = vendedor_enlazado(obj)
        return vendedor.pk if vendedor else None

    @staticmethod
    def resolve_vendedor(obj) -> str | None:
        vendedor = vendedor_enlazado(obj)
        return vendedor.nombre if vendedor else None

    @staticmethod
    def resolve_vendedor_activo(obj) -> bool | None:
        vendedor = vendedor_enlazado(obj)
        return vendedor.activo if vendedor else None

    @staticmethod
    def resolve_vendedor_creado(obj) -> bool:
        return getattr(obj, "vendedor_creado", False)

    @staticmethod
    def resolve_sin_vendedor(obj) -> bool:
        vendedor = vendedor_enlazado(obj)
        return obj.rol == Usuario.Rol.ASESOR and (vendedor is None or not vendedor.activo)


class _UsuarioBaseIn(Schema):
    nombre: str = Field(max_length=120)
    correo: str = Field(max_length=254)
    nombre_usuario: str = Field(max_length=40)
    telefono: str = Field("", max_length=30)
    rol: Usuario.Rol
    sede_id: int
    # HU-041 D1: documento del vendedor. Obligatorio para un «Asesor comercial» sin vendedor;
    # con un vendedor ya enlazado, sólo si se cambia por el de otro documento.
    vendedor_tipo_documento: str | None = Field(None, max_length=12, examples=["C.C."])
    vendedor_documento: str | None = Field(None, max_length=20, examples=["1.098.100.201"])


class UsuarioCrearIn(_UsuarioBaseIn):
    password: str = Field(max_length=128)
    password_confirmacion: str = Field(max_length=128)
    activo: bool = True


class UsuarioEditarIn(_UsuarioBaseIn):
    """La contraseña es opcional: vacía o ausente, se conserva la actual."""

    password: str | None = Field(None, max_length=128)
    password_confirmacion: str | None = Field(None, max_length=128)


class EstadoUsuarioIn(Schema):
    activo: bool
