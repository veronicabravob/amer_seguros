"""Cabeceras de las respuestas del API.

`no-store` evita que el navegador reutilice una respuesta con datos de la agencia después
de cerrar sesión (CA-5).
"""

import logging
import time

from django.conf import settings

logger_peticiones = logging.getLogger("amer.peticiones")


class SinCacheApiMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if request.path.startswith("/api/"):
            response["Cache-Control"] = "no-store"
        return response


class PeticionesLentasMiddleware:
    """HU-046: deja en el registro las peticiones que tardan más de `PETICION_LENTA_SEGUNDOS`.

    Registra el método, la ruta *declarada* (`api/polizas/<int:poliza_id>`, sin los valores) o,
    si no la hay, la ruta sin la consulta, el estado y la duración. Nunca la consulta (`?q=…`)
    ni el cuerpo: pueden llevar nombres, documentos o correos de clientes.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        inicio = time.monotonic()
        response = self.get_response(request)
        duracion = time.monotonic() - inicio
        limite = getattr(settings, "PETICION_LENTA_SEGUNDOS", 5.0)
        if limite and duracion > limite:
            coincidencia = getattr(request, "resolver_match", None)
            ruta = coincidencia.route if coincidencia is not None else ""
            logger_peticiones.warning(
                "Petición lenta: %s /%s → %s en %.1f s",
                request.method,
                ruta.lstrip("/") if ruta else request.path.lstrip("/"),
                response.status_code,
                duracion,
            )
        return response
