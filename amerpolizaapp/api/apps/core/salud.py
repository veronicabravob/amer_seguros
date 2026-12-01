"""`GET /api/salud`: chequeo de salud para Docker y el balanceador (HU-046).

Sin sesión y sin datos: responde `200 {"estado": "ok"}` si el proceso atiende y la base de datos
contesta un `SELECT 1`, y `503 {"estado": "sin_base_de_datos"}` si no. No pasa por Ninja (no es
parte del contrato del API ni exige permiso); se monta en `config/urls.py` antes de `api/`.
"""

import logging

from django.db import connection
from django.http import HttpResponseNotAllowed, JsonResponse

logger = logging.getLogger(__name__)


def salud(request):
    if request.method not in ("GET", "HEAD"):
        return HttpResponseNotAllowed(["GET", "HEAD"])
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception as error:  # cualquier fallo de la base es "no sano"
        logger.warning("Chequeo de salud: la base de datos no responde (%s)", type(error).__name__)
        return JsonResponse({"estado": "sin_base_de_datos"}, status=503)
    return JsonResponse({"estado": "ok"})
