"""Permisos por rol: `requiere_rol` y `verificar_rol`."""

from types import SimpleNamespace

import pytest

from apps.core.excepciones import AccesoNegado, NoAutenticado
from apps.core.permisos import requiere_rol, verificar_rol
from apps.usuarios.models import Usuario


@pytest.fixture(autouse=True)
def api_de_prueba(settings):
    settings.ROOT_URLCONF = "apps.core.tests.api_de_prueba"


# --- contra un API real ---------------------------------------------------------------


def test_el_rol_permitido_pasa(cliente_admin):
    respuesta = cliente_admin.get("/api/protegido/solo-admin")

    assert respuesta.status_code == 200
    assert respuesta.json() == {"ok": True, "quien": "laura.gomez@amerseguros.com"}


def test_otro_rol_recibe_403_sin_permiso(cliente_asesor):
    respuesta = cliente_asesor.get("/api/protegido/solo-admin")

    assert respuesta.status_code == 403
    assert respuesta.json() == {
        "codigo": "sin_permiso",
        "mensaje": "Tu rol no tiene permiso para esta operación",
        "campo": None,
    }


def test_admite_varios_roles_y_texto(cliente_asesor):
    assert cliente_asesor.get("/api/protegido/admin-o-asesor").status_code == 200


def test_sin_sesion_sigue_siendo_401(cliente_api, db):
    respuesta = cliente_api.get("/api/protegido/solo-admin")

    assert respuesta.status_code == 401
    assert respuesta.json()["codigo"] == "sin_sesion"


def test_conserva_la_firma_del_endpoint(cliente_admin):
    respuesta = cliente_admin.post("/api/protegido/solo-admin", {"nombre": "Sura"})

    assert respuesta.status_code == 200
    assert respuesta.json() == {"nombre": "Sura"}


def test_un_post_de_otro_rol_recibe_403(cliente_asesor):
    respuesta = cliente_asesor.post("/api/protegido/solo-admin", {"nombre": "Sura"})

    assert respuesta.status_code == 403


def test_el_esquema_openapi_conserva_los_parametros(cliente_api):
    esquema = cliente_api.get("/api/openapi.json").json()

    operacion = esquema["paths"]["/api/protegido/solo-admin"]["post"]
    assert "requestBody" in operacion


# --- unidad ---------------------------------------------------------------------------


def _usuario(rol):
    return SimpleNamespace(rol=rol, is_authenticated=True)


def test_verificar_rol_acepta_miembros_del_enum():
    verificar_rol(_usuario("Cobros"), Usuario.Rol.COBROS)


def test_verificar_rol_niega_con_sin_permiso():
    with pytest.raises(AccesoNegado) as error:
        verificar_rol(_usuario("Recepción"), Usuario.Rol.ADMINISTRADOR)

    assert error.value.codigo == "sin_permiso"
    assert error.value.estado == 403


def test_verificar_rol_sin_usuario_es_no_autenticado():
    with pytest.raises(NoAutenticado):
        verificar_rol(None, Usuario.Rol.ADMINISTRADOR)


def test_exige_al_menos_un_rol():
    with pytest.raises(ValueError):
        requiere_rol()
    with pytest.raises(ValueError):
        verificar_rol(_usuario("Cobros"))


def test_el_decorador_expone_los_roles():
    @requiere_rol(Usuario.Rol.ADMINISTRADOR, Usuario.Rol.COBROS)
    def vista(request):
        return "ok"

    assert vista.roles_permitidos == ("Administrador", "Cobros")
    assert vista.__name__ == "vista"
    assert vista(SimpleNamespace(auth=_usuario("Cobros"))) == "ok"
