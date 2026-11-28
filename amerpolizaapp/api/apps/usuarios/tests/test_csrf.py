"""Protección CSRF del API (cambio hu-001-correcciones-seguridad).

Contrato con el frontend: toda petición que no sea GET/HEAD/OPTIONS y viaje con la cookie de
sesión —y siempre `POST /api/auth/login`— lleva `X-AMER-Solicitud: 1` y, si tiene cuerpo,
`Content-Type: application/json`. Si no, `403 {"codigo": "csrf", ...}`.
"""

import json

import pytest
from django.conf import settings

from apps.usuarios import services
from apps.usuarios.models import SesionToken

PASSWORD = "Amer2026*demo"
CORREO = "laura.gomez@amerseguros.com"
COOKIE = settings.SESION_COOKIE_NOMBRE
ENCABEZADO = {"X-AMER-Solicitud": "1"}
ERROR_CSRF = {"codigo": "csrf", "mensaje": "Solicitud no permitida", "campo": None}
CREDENCIALES = json.dumps({"correo": CORREO, "password": PASSWORD})


def _con_sesion(client, usuario):
    token, sesion = services.emitir_token(usuario)
    client.cookies[COOKIE] = token
    return sesion


# --- login (evita el login CSRF) ----------------------------------------------


def test_login_sin_el_encabezado_responde_403_csrf(client, usuario):
    respuesta = client.post("/api/auth/login", CREDENCIALES, content_type="application/json")

    assert respuesta.status_code == 403
    assert respuesta.json() == ERROR_CSRF
    assert COOKIE not in respuesta.cookies


def test_login_con_el_encabezado_con_otro_valor_responde_403(client, usuario):
    respuesta = client.post(
        "/api/auth/login",
        CREDENCIALES,
        content_type="application/json",
        headers={"X-AMER-Solicitud": "si"},
    )

    assert respuesta.status_code == 403


@pytest.mark.parametrize(
    "tipo", ["text/plain", "application/x-www-form-urlencoded", "multipart/form-data"]
)
def test_login_con_un_cuerpo_que_no_es_json_responde_403(client, usuario, tipo):
    """Un formulario de otro sitio puede mandar estos tipos sin preflight."""
    respuesta = client.post("/api/auth/login", CREDENCIALES, content_type=tipo, headers=ENCABEZADO)

    assert respuesta.status_code == 403
    assert respuesta.json() == ERROR_CSRF


def test_login_con_encabezado_y_json_procede(client, usuario):
    respuesta = client.post(
        "/api/auth/login", CREDENCIALES, content_type="application/json", headers=ENCABEZADO
    )

    assert respuesta.status_code == 200


def test_json_con_charset_tambien_vale(client, usuario):
    respuesta = client.post(
        "/api/auth/login",
        CREDENCIALES,
        content_type="application/json; charset=utf-8",
        headers=ENCABEZADO,
    )

    assert respuesta.status_code == 200


def test_el_403_csrf_tampoco_se_guarda_en_cache(client, db):
    respuesta = client.post("/api/auth/login", CREDENCIALES, content_type="application/json")

    assert respuesta["Cache-Control"] == "no-store"


# --- peticiones con la cookie de sesión ---------------------------------------


def test_post_con_cookie_y_sin_encabezado_responde_403_y_no_ejecuta_nada(client, usuario):
    sesion = _con_sesion(client, usuario)

    respuesta = client.post("/api/auth/logout")

    assert respuesta.status_code == 403
    assert respuesta.json() == ERROR_CSRF
    assert not SesionToken.objects.get(pk=sesion.pk).esta_revocada


def test_post_con_cookie_y_encabezado_sin_cuerpo_procede(client, usuario):
    _con_sesion(client, usuario)

    respuesta = client.generic("POST", "/api/auth/logout", headers=ENCABEZADO)

    assert respuesta.status_code == 200


def test_post_con_cookie_encabezado_y_cuerpo_no_json_responde_403(client, usuario):
    _con_sesion(client, usuario)

    respuesta = client.generic(
        "POST", "/api/auth/logout", b"a=1", content_type="text/plain", headers=ENCABEZADO
    )

    assert respuesta.status_code == 403


@pytest.mark.parametrize("metodo", ["PUT", "PATCH", "DELETE"])
def test_otros_metodos_que_modifican_tambien_lo_exigen(client, usuario, metodo):
    _con_sesion(client, usuario)

    respuesta = client.generic(metodo, "/api/auth/me")

    assert respuesta.status_code == 403
    assert respuesta.json() == ERROR_CSRF


@pytest.mark.parametrize("metodo", ["GET", "HEAD", "OPTIONS"])
def test_los_metodos_seguros_no_lo_exigen(client, usuario, metodo):
    _con_sesion(client, usuario)

    respuesta = client.generic(metodo, "/api/auth/me")

    assert respuesta.status_code != 403


def test_sin_cookie_una_peticion_que_no_es_el_login_no_se_revisa(client, usuario):
    """Sin cookie no hay credencial ambiental que un sitio ajeno pueda aprovechar."""
    token, _ = services.emitir_token(usuario)

    respuesta = client.post("/api/auth/logout", headers={"Authorization": f"Bearer {token}"})

    assert respuesta.status_code == 200


def test_fuera_del_api_no_se_revisa(client, db):
    respuesta = client.post("/no-existe/")

    assert respuesta.status_code == 404
