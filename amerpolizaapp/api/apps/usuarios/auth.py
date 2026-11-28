"""Autenticador de Django Ninja.

El token llega en la cookie `HttpOnly` (design.md D2). `Authorization: Bearer` se acepta
sólo con `DEBUG` o con `SESION_ACEPTAR_BEARER` (configuración de pruebas), para probar el API
desde `/api/docs` y desde las pruebas; en producción la única vía es la cookie.

La defensa CSRF de las peticiones con cookie vive en `middleware.ProteccionCsrfMiddleware`.
"""

from django.conf import settings
from ninja.security import APIKeyCookie

from apps.core.excepciones import NoAutenticado

from . import services


def acepta_bearer() -> bool:
    return bool(settings.DEBUG or getattr(settings, "SESION_ACEPTAR_BEARER", False))


def token_de_la_peticion(request) -> str | None:
    """La cookie de sesión y, sólo en desarrollo o pruebas, el encabezado Bearer."""
    token = request.COOKIES.get(settings.SESION_COOKIE_NOMBRE)
    if not token and acepta_bearer():
        encabezado = request.headers.get("Authorization", "")
        if encabezado.lower().startswith("bearer "):
            token = encabezado[7:].strip()
    return token or None


class SesionAuth(APIKeyCookie):
    """Resuelve la sesión de la petición y la deja en `request.auth`."""

    param_name = settings.SESION_COOKIE_NOMBRE

    def __call__(self, request):
        # Ninja sólo mira la cookie; aquí se añade el encabezado como alternativa.
        token = token_de_la_peticion(request)
        if not token:
            return None
        return self.authenticate(request, token)

    def authenticate(self, request, key):
        try:
            activa = services.validar_token(key)
        except NoAutenticado:
            return None
        # El endpoint necesita la sesión para cerrarla y saber si toca reemitir la cookie.
        request.sesion_activa = activa
        return activa.usuario


sesion = SesionAuth()
