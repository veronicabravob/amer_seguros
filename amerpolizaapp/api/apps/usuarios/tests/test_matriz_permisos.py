"""HU-020 — matriz definitiva de permisos (design.md D1, D2, D3)."""

from types import SimpleNamespace

import pytest

from apps.usuarios import permisos
from apps.usuarios.models import Usuario
from apps.usuarios.permisos import (
    ACCIONES,
    MATRIZ,
    Alcance,
    acciones_de,
    acciones_del_rol,
    alcance,
    puede,
    secciones_del_rol,
    validar_accion,
)

A, S, C, R = "Administrador", "Asesor comercial", "Cobros", "Recepción"
T, P = Alcance.TODAS, Alcance.PROPIAS

# Tabla esperada, escrita a mano a partir de la HU (no a partir del código): rol → alcance.
ESPERADA = {
    "dashboard.ver": {A: T, S: P, C: T, R: T},
    "clientes.ver": {A: T, S: T, C: T, R: T},
    "clientes.crear": {A: T, S: T, R: T},
    "clientes.editar": {A: T, S: T},
    "polizas.ver": {A: T, S: T, C: T, R: T},
    "polizas.crear": {A: T, S: T},
    "polizas.editar": {A: T, S: P},
    # HU-045 D3.
    "polizas.cancelar": {A: T},
    "cobros.ver": {A: T, S: T, C: T},
    "cobros.registrar": {A: T, C: T},
    # HU-034 D7.
    "caja.cuadrar": {A: T, C: T},
    "caja.anular": {A: T},
    # HU-035 D7.
    "giros.registrar": {A: T, C: T},
    "giros.anular": {A: T},
    "comisiones.ver": {A: T},
    # HU-036 D7.
    "comisiones.cobrar": {A: T},
    "comisiones.anular": {A: T},
    "configuracion.ver": {A: T},
    "aseguradoras.ver": {A: T, S: T, C: T, R: T},
    "aseguradoras.gestionar": {A: T},
    "ramos.ver": {A: T, S: T, C: T, R: T},
    "ramos.gestionar": {A: T},
    "sedes.ver": {A: T, S: T, C: T, R: T},
    "sedes.gestionar": {A: T},
    "parametros.ver": {A: T, S: T, C: T, R: T},
    "parametros.gestionar": {A: T},
    "usuarios.ver": {A: T},
    "usuarios.gestionar": {A: T},
    "notificaciones.enviar": {A: T, S: T},
    "notificaciones.procesar": {A: T},
    "vendedores.ver": {A: T},
    "vendedores.gestionar": {A: T},
}


def test_hu020_la_matriz_declara_exactamente_las_acciones_esperadas():
    assert set(MATRIZ) == set(ESPERADA)


@pytest.mark.parametrize("accion", list(ESPERADA))
@pytest.mark.parametrize("rol", [A, S, C, R])
def test_hu020_alcance_por_rol_y_accion(rol, accion):
    assert alcance(rol, accion) == ESPERADA[accion].get(rol)


def test_hu020_ca1_el_administrador_tiene_todas_las_acciones():
    assert acciones_del_rol(Usuario.Rol.ADMINISTRADOR) == list(ACCIONES)


def test_hu020_rn2_solo_el_administrador_ve_comisiones():
    for rol in (S, C, R):
        assert "comisiones.ver" not in acciones_del_rol(rol)


@pytest.mark.parametrize("rol", list(Usuario.Rol))
def test_hu036_d7_cobrar_y_anular_comisiones_exigen_ver_comisiones(rol):
    acciones = acciones_del_rol(rol)
    if "comisiones.cobrar" in acciones or "comisiones.anular" in acciones:
        assert "comisiones.ver" in acciones


def test_hu020_ca3_cobros_registra_gestiones_pero_no_crea_ni_edita_polizas():
    acciones = acciones_del_rol(C)
    assert {"polizas.ver", "cobros.ver", "cobros.registrar"} <= set(acciones)
    assert "polizas.crear" not in acciones
    assert "polizas.editar" not in acciones


def test_hu020_ca4_recepcion_crea_clientes_y_solo_consulta_polizas():
    acciones = acciones_del_rol(R)
    assert {"clientes.crear", "clientes.ver", "polizas.ver"} <= set(acciones)
    assert not {"polizas.crear", "polizas.editar", "clientes.editar"} & set(acciones)


def test_las_acciones_salen_en_el_orden_de_la_matriz():
    acciones = acciones_del_rol(S)
    assert acciones == [a for a in ACCIONES if a in acciones]


@pytest.mark.parametrize("rol", ["", None, "Gerente", "administrador"])
def test_un_rol_desconocido_no_tiene_nada(rol):
    assert acciones_del_rol(rol) == []
    assert secciones_del_rol(rol) == []
    assert alcance(rol, "dashboard.ver") is None


def test_una_accion_desconocida_no_la_tiene_nadie():
    assert alcance(A, "polizas.borrar_todo") is None


def test_validar_accion_rechaza_las_desconocidas():
    assert validar_accion("polizas.ver") == "polizas.ver"
    with pytest.raises(ValueError, match="desconocida"):
        validar_accion("polizas.borrar_todo")


# --- secciones derivadas (D3) ---------------------------------------------------------


def test_hu020_las_secciones_salen_de_las_acciones_ver_en_el_orden_del_menu():
    assert secciones_del_rol(A) == ["dashboard", "clientes", "polizas", "cobros", "configuracion"]
    # HU-033: Cobros sale de `cobros.ver`; Recepción no lo tiene.
    for rol in (S, C):
        assert secciones_del_rol(rol) == ["dashboard", "clientes", "polizas", "cobros"]
    assert secciones_del_rol(R) == ["dashboard", "clientes", "polizas"]


def test_cada_seccion_tiene_su_accion_ver():
    for seccion in permisos.SECCIONES:
        validar_accion(f"{seccion}.ver")


# --- alcance "propias" (D2) -----------------------------------------------------------


def _u(rol, pk=7):
    return SimpleNamespace(rol=rol, pk=pk, is_authenticated=True)


def test_hu020_ca2_el_asesor_edita_la_poliza_donde_es_el_asesor():
    assert puede(_u(S, pk=7), "polizas.editar", propietario_id=7)
    assert puede(_u(S, pk=7), "polizas.editar", propietario_id="7")


def test_hu020_ca2_el_asesor_no_edita_la_poliza_de_otro_asesor():
    assert not puede(_u(S, pk=7), "polizas.editar", propietario_id=8)


def test_sin_registro_concreto_basta_con_tener_la_accion():
    assert puede(_u(S), "polizas.editar")


def test_el_administrador_edita_cualquier_poliza():
    assert puede(_u(A, pk=1), "polizas.editar", propietario_id=99)


def test_quien_no_tiene_la_accion_no_puede_ni_sobre_lo_propio():
    assert not puede(_u(C, pk=7), "polizas.editar", propietario_id=7)


def test_sin_usuario_no_puede_nada():
    assert not puede(None, "dashboard.ver")
    assert acciones_de(None) == []
