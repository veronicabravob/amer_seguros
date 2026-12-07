"""HU-002 — matriz provisional de secciones y contrato de la sesión (tareas 1.1 y 1.2)."""

import json

import pytest

from apps.usuarios.models import Usuario
from apps.usuarios.permisos import (
    ACCIONES,
    SECCIONES,
    acciones_del_rol,
    secciones_de,
    secciones_del_rol,
)

TODAS = ["dashboard", "clientes", "polizas", "cobros", "configuracion"]
# HU-033: la sección Cobros sale de `cobros.ver`. HU-049: Configuración para quien gestiona
# alguna de sus tarjetas (Administrador, Cobros y Técnico); el asesor comercial no.
SIN_CONFIGURACION = ["dashboard", "clientes", "polizas", "cobros"]


# --- 1.1 matriz provisional ---------------------------------------------------


def test_las_secciones_siguen_el_orden_del_menu():
    assert list(SECCIONES) == TODAS


def test_hu002_ca5_administrador_ve_todas_las_secciones():
    assert secciones_del_rol(Usuario.Rol.ADMINISTRADOR) == TODAS


def test_hu002_ca5_el_asesor_no_ve_configuracion():
    assert secciones_del_rol(Usuario.Rol.ASESOR) == SIN_CONFIGURACION


@pytest.mark.parametrize("rol", [Usuario.Rol.COBROS, Usuario.Rol.TECNICO])
def test_hu049_cobros_y_el_tecnico_ven_todas_las_secciones(rol):
    assert secciones_del_rol(rol) == TODAS


def test_el_rol_se_acepta_tambien_como_texto():
    assert secciones_del_rol("Administrador") == TODAS


@pytest.mark.parametrize("rol", ["Desconocido", "", None])
def test_un_rol_desconocido_no_recibe_ninguna_seccion(rol):
    assert secciones_del_rol(rol) == []


def test_secciones_del_usuario_salen_de_su_rol(usuario_asesor):
    assert secciones_de(usuario_asesor) == SIN_CONFIGURACION


def test_secciones_de_sin_usuario_es_vacio():
    assert secciones_de(None) == []


def test_la_lista_devuelta_es_una_copia(usuario_admin):
    secciones_de(usuario_admin).append("intrusa")

    assert secciones_de(usuario_admin) == TODAS


# --- 1.2 contrato de /api/auth/me y del login ---------------------------------


def test_hu002_ca4_me_incluye_agencia_y_permisos_del_administrador(cliente_admin):
    respuesta = cliente_admin.get("/api/auth/me")
    cuerpo = respuesta.json()

    assert respuesta.status_code == 200
    assert set(cuerpo) == {
        "nombre",
        "correo",
        "rol",
        "sede",
        "estado",
        "iniciales",
        "agencia",
        "permisos",
        "acciones",
    }
    assert cuerpo["agencia"] == "AMER Seguros"
    assert cuerpo["permisos"] == TODAS
    # HU-020: el administrador tiene todas las acciones de la matriz.
    assert cuerpo["acciones"] == list(ACCIONES)


def test_hu002_ca5_me_del_asesor_no_trae_configuracion(cliente_asesor):
    cuerpo = cliente_asesor.get("/api/auth/me").json()

    assert cuerpo["permisos"] == SIN_CONFIGURACION
    assert "configuracion.ver" not in cuerpo["acciones"]
    # HU-049: el asesor comercial sólo consulta.
    assert "polizas.crear" not in cuerpo["acciones"]


def test_hu049_me_del_tecnico(cliente_tecnico):
    cuerpo = cliente_tecnico.get("/api/auth/me").json()

    assert cuerpo["rol"] == "Técnico"
    assert cuerpo["permisos"] == TODAS
    assert {"parametros.gestionar", "vendedores.gestionar"} <= set(cuerpo["acciones"])
    assert "usuarios.ver" not in cuerpo["acciones"]


def test_el_login_devuelve_el_usuario_con_la_misma_forma_que_me(cliente_api, usuario_asesor):
    respuesta = cliente_api.post(
        "/api/auth/login",
        json.dumps({"correo": usuario_asesor.correo, "password": "Amer2026*demo"}),
    )
    usuario = respuesta.json()["usuario"]

    assert respuesta.status_code == 200
    assert usuario["agencia"] == "AMER Seguros"
    assert usuario["permisos"] == SIN_CONFIGURACION
    assert usuario["acciones"] == acciones_del_rol("Asesor comercial")
    assert usuario == cliente_api.get("/api/auth/me").json()


def test_el_nombre_de_la_agencia_sale_de_la_configuracion(cliente_admin, settings):
    settings.AGENCIA_NOMBRE = "Agencia de Prueba"

    assert cliente_admin.get("/api/auth/me").json()["agencia"] == "Agencia de Prueba"
