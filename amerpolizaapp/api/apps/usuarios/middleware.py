"""Renovación de la cookie de sesión.

Cada vez que la petición actualiza `ultimo_uso` (como mucho una vez por minuto) se reemiten
el JWT y la cookie con 8 h más. Así la caducidad efectiva es la inactividad de RN-3 y no la
vigencia del JWT emitido en el login.
"""

import re

from django.conf import settings
from django.http import JsonResponse

from . import services
from .cookies import fijar_cookie

METODOS_SEGUROS = frozenset({"GET", "HEAD", "OPTIONS"})
ENCABEZADO_SOLICITUD = "X-AMER-Solicitud"
RUTA_LOGIN = "/api/auth/login"
ERROR_CSRF = {"codigo": "csrf", "mensaje": "Solicitud no permitida", "campo": None}
# HU-028 D7 / HU-031 / HU-032 D3: únicas rutas que reciben `multipart/form-data` (carga de
# archivos de la póliza y del cliente, y emisión y renovación con sus documentos obligatorios).
# Siempre con `POST`; el resto del API sigue exigiendo JSON.
RUTAS_MULTIPART = (
    re.compile(r"^/api/polizas/\d+/archivos/?$"),
    re.compile(r"^/api/clientes/\d+/archivos/?$"),
    re.compile(r"^/api/polizas/con-documentos/?$"),
    re.compile(r"^/api/polizas/\d+/renovar/con-documentos/?$"),
    # HU-050 D6: la tarjeta de propiedad de un riesgo de la colectiva.
    re.compile(r"^/api/riesgos/\d+/tarjeta/?$"),
)


class ProteccionCsrfMiddleware:
    """Defensa CSRF del API sin token de formulario.

    La cookie de sesión viaja sola en cualquier petición del navegador, así que una página
    ajena podría disparar un `POST` con ella. Se exige lo que un sitio ajeno no puede mandar
    sin un *preflight* CORS (que el API no concede):

    - el encabezado `X-AMER-Solicitud: 1`, y
    - `Content-Type: application/json` cuando la petición lleva cuerpo, salvo la carga de
      archivos de HU-028 y HU-031 y la emisión con documentos de HU-032 (`multipart/form-data`
      sólo en `RUTAS_MULTIPART` y con `POST`).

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
        tipo = (request.content_type or "").lower()
        if tipo == "multipart/form-data":
            # Sin leer `request.body`: un archivo grande superaría DATA_UPLOAD_MAX_MEMORY_SIZE.
            return request.method == "POST" and any(r.match(request.path) for r in RUTAS_MULTIPART)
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
