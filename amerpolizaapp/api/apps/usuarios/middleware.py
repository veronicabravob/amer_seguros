"""Renovación de la cookie de sesión.

Cada vez que la petición actualiza `ultimo_uso` (como mucho una vez por minuto) se reemiten
el JWT y la cookie con 8 h más. Así la caducidad efectiva es la inactividad de RN-3 y no la
vigencia del JWT emitido en el login.
"""

from django.conf import settings
from django.http import JsonResponse

from . import services
from .cookies import fijar_cookie

METODOS_SEGUROS = frozenset({"GET", "HEAD", "OPTIONS"})
ENCABEZADO_SOLICITUD = "X-AMER-Solicitud"
RUTA_LOGIN = "/api/auth/login"
ERROR_CSRF = {"codigo": "csrf", "mensaje": "Solicitud no permitida", "campo": None}


class ProteccionCsrfMiddleware:
    """Defensa CSRF del API sin token de formulario.

    La cookie de sesión viaja sola en cualquier petición del navegador, así que una página
    ajena podría disparar un `POST` con ella. Se exige lo que un sitio ajeno no puede mandar
    sin un *preflight* CORS (que el API no concede):

    - el encabezado `X-AMER-Solicitud: 1`, y
    - `Content-Type: application/json` cuando la petición lleva cuerpo.

    Aplica a los métodos distintos de GET/HEAD/OPTIONS bajo `/api/` que llevan la cookie de
    sesión, y siempre a `POST /api/auth/login`, para impedir el *login CSRF* (que un sitio
    ajeno abra una sesión con una cuenta del atacante en el navegador de la víctima).
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if self._debe_revisarse(request) and not self._es_legitima(request):
            return JsonResponse(ERROR_CSRF, status=403)
        return self.get_response(request)

    @staticmethod
    def _debe_revisarse(request) -> bool:
        if request.method in METODOS_SEGUROS or not request.path.startswith("/api/"):
            return False
        if request.path.rstrip("/") == RUTA_LOGIN:
            return True
        return settings.SESION_COOKIE_NOMBRE in request.COOKIES

    @staticmethod
    def _es_legitima(request) -> bool:
        if request.headers.get(ENCABEZADO_SOLICITUD) != "1":
            return False
        if request.body:
            tipo = request.content_type or ""
            return tipo.lower() == "application/json"
        return True


class ReemisionSesionMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        activa = getattr(request, "sesion_activa", None)
        if activa is not None and activa.reemitir and not activa.sesion.esta_revocada:
            fijar_cookie(response, services.reemitir_token(activa.sesion))
        return response
