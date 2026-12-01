from django.http import JsonResponse
from django.urls import path
from django.views.defaults import page_not_found

from apps.core.salud import salud

from .api import api

urlpatterns = [
    # HU-046: chequeo de salud sin sesión (Docker HEALTHCHECK). Antes de `api/`.
    path("api/salud", salud, name="salud"),
    path("api/", api.urls),
]


def no_encontrado(request, exception=None):
    """404 de rutas que no existen: bajo `/api/` responde con el formato único de error.

    Django sólo usa este manejador con `DEBUG = False`; en desarrollo muestra su página.
    """
    if request.path.startswith("/api/"):
        return JsonResponse(
            {
                "codigo": "no_encontrado",
                "mensaje": "El recurso solicitado no existe",
                "campo": None,
            },
            status=404,
        )
    return page_not_found(request, exception)


handler404 = no_encontrado
