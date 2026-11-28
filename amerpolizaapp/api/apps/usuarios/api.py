"""Endpoints de sesión: ingreso, cierre y datos del usuario autenticado."""

from django.http import HttpResponse
from ninja import Router, Status

from . import services
from .auth import sesion, token_de_la_peticion
from .cookies import borrar_cookie, fijar_cookie
from .schemas import ErrorOut, LoginIn, LoginOut, MensajeOut, UsuarioOut

router = Router(tags=["auth"])


def _ip(request) -> str | None:
    return request.META.get("REMOTE_ADDR")


@router.post(
    "/login",
    auth=None,
    response={200: LoginOut, 401: ErrorOut, 403: ErrorOut, 429: ErrorOut},
    summary="Ingresar con correo y contraseña",
)
def login(request, data: LoginIn, response: HttpResponse):
    """Único endpoint del API que no exige sesión."""
    usuario = services.autenticar(data.correo, data.password, ip=_ip(request))
    token, _ = services.emitir_token(usuario, user_agent=request.headers.get("User-Agent", ""))
    fijar_cookie(response, token)
    return Status(200, {"usuario": usuario})


@router.post(
    "/logout",
    auth=None,
    response={200: MensajeOut},
    summary="Cerrar la sesión actual",
)
def logout(request, response: HttpResponse):
    """Idempotente: con token caducado, inválido o sin token responde 200 y borra la cookie.

    No exige sesión para que el navegador siempre pueda deshacerse de una cookie que ya no
    sirve. Si el token trae una firma válida (aunque esté vencido), su sesión se revoca.
    """
    services.cerrar_sesion_por_token(token_de_la_peticion(request))
    borrar_cookie(response)
    return Status(200, {"mensaje": "Sesión cerrada"})


@router.get(
    "/me",
    auth=sesion,
    response={200: UsuarioOut, 401: ErrorOut},
    summary="Datos del usuario autenticado",
)
def me(request):
    return Status(200, request.auth)
