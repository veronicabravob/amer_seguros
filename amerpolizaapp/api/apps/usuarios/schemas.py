"""Esquemas de entrada y salida de la sesión.

Nunca se devuelve el modelo crudo: `UsuarioOut` fija exactamente qué sale, y por eso ni la
contraseña ni su hash pueden escaparse en una respuesta.
"""

from datetime import datetime

from django.conf import settings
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

    @staticmethod
    def resolve_sede(obj) -> str:
        return obj.nombre_sede

    @staticmethod
    def resolve_activo(obj) -> bool:
        return obj.esta_activo


class _UsuarioBaseIn(Schema):
    nombre: str = Field(max_length=120)
    correo: str = Field(max_length=254)
    nombre_usuario: str = Field(max_length=40)
    telefono: str = Field("", max_length=30)
    rol: Usuario.Rol
    sede_id: int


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
