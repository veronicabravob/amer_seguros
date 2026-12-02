"""Instancia de Django Ninja y traducción de errores.

Todos los routers exigen sesión por defecto (RN-4); los endpoints públicos lo declaran
explícitamente con `auth=None`.

Formato único de error
----------------------
Todo error del API responde el mismo cuerpo (esquema `apps.core.schemas.ErrorOut`)::

    {"codigo": "no_encontrado", "mensaje": "…", "campo": null, "detalle": …}

`detalle` sólo aparece cuando aporta algo (errores de validación). Los servicios lanzan
excepciones (`ReglaDeNegocio` y sus subclases, `ValidationError` de Django, `DoesNotExist`,
`IntegrityError`, `HttpError` de Ninja) y los manejadores de este módulo las traducen; los
endpoints nunca arman respuestas de error a mano.
"""

import logging
from decimal import InvalidOperation

from django.conf import settings
from django.core.exceptions import NON_FIELD_ERRORS, ObjectDoesNotExist
from django.core.exceptions import ValidationError as ErrorDeModelo
from django.db import DataError, IntegrityError
from django.http import Http404
from ninja import NinjaAPI
from ninja.errors import AuthenticationError, HttpError, ValidationError

from apps.catalogos.api import aseguradoras_router, ramos_router
from apps.clientes.api import router as clientes_router
from apps.cobros.api import router as cobros_router
from apps.comisiones.api import comisiones_router
from apps.comisiones.api import router as vendedores_router
from apps.core.excepciones import ReglaDeNegocio
from apps.exportaciones.api import router as exportar_router
from apps.notificaciones.api import router as notificaciones_router
from apps.parametros.api import router as parametros_router
from apps.polizas.api import router as polizas_router
from apps.polizas.api_expediente import archivos_router, siniestros_router
from apps.polizas.api_expediente import router as expediente_router
from apps.polizas.api_riesgos import riesgos_router
from apps.polizas.api_riesgos import router as riesgos_poliza_router
from apps.sedes.api import router as sedes_router
from apps.tablero.api import router as tablero_router
from apps.usuarios.api import router as auth_router
from apps.usuarios.api_gestion import router as usuarios_router
from apps.usuarios.auth import sesion

logger = logging.getLogger(__name__)

api = NinjaAPI(
    title="AMER Pólizas API",
    version="1.0.0",
    description="API de la agencia. Toda petición sin sesión válida responde 401.",
    auth=sesion,
    # En producción la documentación interactiva y el esquema no se publican.
    docs_url="/docs" if settings.API_DOCS_HABILITADOS else None,
    openapi_url="/openapi.json" if settings.API_DOCS_HABILITADOS else None,
)

api.add_router("/auth", auth_router)
api.add_router("/aseguradoras", aseguradoras_router)
api.add_router("/ramos", ramos_router)
api.add_router("/sedes", sedes_router)
api.add_router("/parametros", parametros_router)
api.add_router("/clientes", clientes_router)
api.add_router("/usuarios", usuarios_router)
api.add_router("/polizas", polizas_router)
api.add_router("/dashboard", tablero_router)
api.add_router("/exportar", exportar_router)
api.add_router("/notificaciones", notificaciones_router)
# E9: anexos, archivos, cobros, siniestros e historial bajo `/api/polizas/{id}/…`.
api.add_router("/polizas", expediente_router)
api.add_router("/archivos", archivos_router)
api.add_router("/siniestros", siniestros_router)
api.add_router("/polizas", riesgos_poliza_router)  # HU-050
api.add_router("/riesgos", riesgos_router)
api.add_router("/vendedores", vendedores_router)
api.add_router("/comisiones", comisiones_router)
# HU-033: módulo Cobros de la agencia (Por cobrar; HU-034 a HU-037 agregan sus rutas).
api.add_router("/cobros", cobros_router)


def _error(request, estado: int, codigo: str, mensaje: str, campo=None, detalle=None):
    cuerpo = {"codigo": codigo, "mensaje": mensaje, "campo": campo}
    if detalle is not None:
        cuerpo["detalle"] = detalle
    return api.create_response(request, cuerpo, status=estado)


def regla_de_negocio(request, exc: ReglaDeNegocio):
    """Una regla del dominio impidió la operación: 409, o el estado que fije la subclase."""
    return api.create_response(request, exc.como_dict(), status=exc.estado)


def sin_sesion(request, exc):
    """RN-4: toda petición sin token válido responde 401."""
    return _error(request, 401, "sin_sesion", "Sesión no válida")


def entrada_invalida(request, exc: ValidationError):
    """La entrada no cumple el esquema: 422 con el detalle de Ninja."""
    return _error(request, 422, "entrada_invalida", "Revisa los datos enviados", detalle=exc.errors)


# Código por estado para los `HttpError` que lanza Ninja o algún endpoint.
CODIGOS_HTTP = {
    400: "solicitud_invalida",
    401: "sin_sesion",
    403: "sin_permiso",
    404: "no_encontrado",
    405: "metodo_no_permitido",
    409: "conflicto",
    422: "entrada_invalida",
    429: "demasiadas_solicitudes",
}


def error_http(request, exc: HttpError):
    """`HttpError(estado, mensaje)` de Ninja: conserva el estado y el mensaje."""
    codigo = CODIGOS_HTTP.get(exc.status_code, "error_http")
    return _error(request, exc.status_code, codigo, str(exc))


def no_encontrado(request, exc: Exception):
    """`Http404`, `get_object_or_404` o `Modelo.DoesNotExist`: 404 `no_encontrado`."""
    return _error(request, 404, "no_encontrado", "El recurso solicitado no existe")


def validacion_de_modelo(request, exc: ErrorDeModelo):
    """`ValidationError` de Django (p. ej. de `full_clean()`): 422 con el primer campo.

    `detalle` lleva todos los mensajes por campo (`{"campo": ["msg", …]}`) o la lista de
    mensajes cuando el error no es de un campo concreto.
    """
    if hasattr(exc, "error_dict"):
        detalle = exc.message_dict
        campos = [c for c in detalle if c != NON_FIELD_ERRORS]
        campo = campos[0] if campos else None
        clave = campo if campo is not None else next(iter(detalle))
        mensaje = detalle[clave][0]
    else:
        detalle = exc.messages
        campo = None
        mensaje = detalle[0] if detalle else "Revisa los datos enviados"
    return _error(request, 422, "entrada_invalida", mensaje, campo=campo, detalle=detalle)


def conflicto(request, exc: IntegrityError):
    """La base de datos rechazó la escritura (único, llave foránea…): 409 `conflicto`.

    El texto del motor no se devuelve: puede revelar nombres de tablas y columnas.
    """
    logger.warning("IntegrityError en %s: %s", request.path, exc)
    return _error(request, 409, "conflicto", "La operación entra en conflicto con datos existentes")


MENSAJE_FUERA_DE_RANGO = (
    "Algún dato es demasiado largo o está fuera del rango permitido. Revisa los datos enviados"
)


def fuera_de_rango(request, exc: Exception):
    """HU-048: un dato que no cabe en su columna o un número desbordado: 422 `entrada_invalida`.

    `DataError` (PostgreSQL: texto más largo que la columna, número con demasiados dígitos,
    entero fuera de rango), `OverflowError` y `decimal.InvalidOperation`. Al log va sólo el
    tipo de error y la ruta: el texto del motor puede incluir el valor enviado (datos
    personales) y nombres de tablas.
    """
    logger.warning(
        "Dato fuera de rango en %s %s: %s", request.method, request.path, type(exc).__name__
    )
    return _error(request, 422, "entrada_invalida", MENSAJE_FUERA_DE_RANGO)


def error_interno(request, exc: Exception):
    """Cualquier otra excepción: 500 `error_interno` con el formato único.

    En desarrollo (`DEBUG`) se deja pasar para ver la traza completa.
    """
    if settings.DEBUG:
        raise exc
    logger.exception("Error no controlado en %s", request.path)
    return _error(request, 500, "error_interno", "Ocurrió un error inesperado")


MANEJADORES = [
    (Exception, error_interno),
    (ReglaDeNegocio, regla_de_negocio),
    (AuthenticationError, sin_sesion),
    (ValidationError, entrada_invalida),
    (HttpError, error_http),
    (Http404, no_encontrado),
    (ObjectDoesNotExist, no_encontrado),
    (ErrorDeModelo, validacion_de_modelo),
    (IntegrityError, conflicto),
    (DataError, fuera_de_rango),
    (OverflowError, fuera_de_rango),
    (InvalidOperation, fuera_de_rango),
]


def registrar_manejadores(destino: NinjaAPI) -> None:
    """Instala los manejadores del formato único en una instancia de Ninja.

    Se usa con la instancia principal y con las que se arman en las pruebas.
    """
    for clase, manejador in MANEJADORES:
        destino.add_exception_handler(clase, manejador)


registrar_manejadores(api)
