"""Formato único de errores: todo error del API responde {codigo, mensaje, campo, detalle?}."""

import pytest

from apps.core.schemas import ErrorOut
from config.api import MANEJADORES, api


@pytest.fixture
def cliente(settings, cliente_api):
    settings.ROOT_URLCONF = "apps.core.tests.api_de_prueba"
    return cliente_api


def _cuerpo(respuesta):
    cuerpo = respuesta.json()
    assert {"codigo", "mensaje", "campo"} <= set(cuerpo)
    return cuerpo


def test_http_error_conserva_estado_y_mensaje(cliente):
    respuesta = cliente.get("/api/errores/http")
    cuerpo = _cuerpo(respuesta)

    assert respuesta.status_code == 400
    assert cuerpo == {
        "codigo": "solicitud_invalida",
        "mensaje": "Petición mal formada",
        "campo": None,
    }


def test_http_error_con_estado_sin_codigo_conocido(cliente):
    respuesta = cliente.get("/api/errores/http-raro")

    assert respuesta.status_code == 418
    assert _cuerpo(respuesta)["codigo"] == "error_http"


@pytest.mark.parametrize("ruta", ["/api/errores/404", "/api/errores/no-existe"])
def test_lo_que_no_existe_responde_404_no_encontrado(cliente, db, ruta):
    respuesta = cliente.get(ruta)

    assert respuesta.status_code == 404
    assert _cuerpo(respuesta)["codigo"] == "no_encontrado"


def test_validacion_de_django_responde_422_con_el_campo(cliente):
    respuesta = cliente.get("/api/errores/validacion")
    cuerpo = _cuerpo(respuesta)

    assert respuesta.status_code == 422
    assert cuerpo["codigo"] == "entrada_invalida"
    assert cuerpo["campo"] == "nombre"
    assert cuerpo["mensaje"] == "El nombre es obligatorio."
    assert cuerpo["detalle"] == {
        "nombre": ["El nombre es obligatorio."],
        "sede": ["Sede inválida."],
    }


def test_validacion_general_no_tiene_campo(cliente):
    respuesta = cliente.get("/api/errores/validacion-general")
    cuerpo = _cuerpo(respuesta)

    assert respuesta.status_code == 422
    assert cuerpo["campo"] is None
    assert cuerpo["mensaje"] == "Las fechas no cuadran."


def test_validacion_con_mensaje_suelto(cliente):
    respuesta = cliente.get("/api/errores/validacion-lista")
    cuerpo = _cuerpo(respuesta)

    assert respuesta.status_code == 422
    assert cuerpo["mensaje"] == "Mensaje suelto"
    assert cuerpo["detalle"] == ["Mensaje suelto"]


def test_integridad_responde_409_conflicto_sin_filtrar_el_motor(cliente):
    respuesta = cliente.get("/api/errores/integridad")
    cuerpo = _cuerpo(respuesta)

    assert respuesta.status_code == 409
    assert cuerpo["codigo"] == "conflicto"
    assert "tabla_secreta" not in respuesta.content.decode()


def test_error_no_controlado_responde_500_con_el_formato(cliente):
    respuesta = cliente.get("/api/errores/interno")

    assert respuesta.status_code == 500
    assert _cuerpo(respuesta)["codigo"] == "error_interno"
    assert "se rompió" not in respuesta.content.decode()


def test_en_desarrollo_el_error_no_controlado_se_deja_ver(cliente, settings):
    settings.DEBUG = True

    with pytest.raises(RuntimeError, match="se rompió"):
        cliente.get("/api/errores/interno")


def test_ruta_inexistente_del_api_real_responde_404_con_formato(cliente_api, db):
    respuesta = cliente_api.get("/api/auth/no-existe")

    assert respuesta.status_code == 404
    assert respuesta.json() == {
        "codigo": "no_encontrado",
        "mensaje": "El recurso solicitado no existe",
        "campo": None,
    }


def test_fuera_del_api_el_404_es_el_de_django(cliente_api, db):
    respuesta = cliente_api.get("/otra-cosa")

    assert respuesta.status_code == 404
    assert respuesta["Content-Type"].startswith("text/html")


def test_la_instancia_real_tiene_todos_los_manejadores():
    for clase, manejador in MANEJADORES:
        assert api._exception_handlers[clase] is manejador


def test_el_esquema_comun_describe_el_cuerpo_de_error(cliente):
    cuerpo = cliente.get("/api/errores/validacion").json()

    assert ErrorOut(**cuerpo).campo == "nombre"
    assert ErrorOut(codigo="x", mensaje="y").detalle is None
