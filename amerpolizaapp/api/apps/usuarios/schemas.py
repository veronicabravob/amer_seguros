"""Esquemas de entrada y salida de la sesión.

Nunca se devuelve el modelo crudo: `UsuarioOut` fija exactamente qué sale, y por eso ni la
contraseña ni su hash pueden escaparse en una respuesta.
"""

from django.conf import settings
from ninja import Schema
from pydantic import Field

from .permisos import secciones_de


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

    @staticmethod
    def resolve_agencia(obj) -> str:
        return settings.AGENCIA_NOMBRE

    @staticmethod
    def resolve_permisos(obj) -> list[str]:
        return secciones_de(obj)


class LoginOut(Schema):
    """El token NO va en el cuerpo: sólo viaja en la cookie `HttpOnly` (design.md D2)."""

    usuario: UsuarioOut


class ErrorOut(Schema):
    codigo: str
    mensaje: str
    campo: str | None = None


class MensajeOut(Schema):
    mensaje: str
