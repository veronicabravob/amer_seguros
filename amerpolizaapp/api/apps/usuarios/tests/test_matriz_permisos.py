"""HU-020 — matriz de permisos (design.md D1, D2, D3), con la hoja de AMER de HU-049."""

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

A, S, C, R = "Administrador", "Asesor comercial", "Cobros", "Técnico"
T, P = Alcance.TODAS, Alcance.PROPIAS

# Tabla esperada, escrita a mano a partir de la HU-049 (hoja «Perfiles y permisos AMER»), no a
# partir del código: rol → alcance. `R` es el Técnico (antes Recepción).
ESPERADA = {
    "dashboard.ver": {A: T, S: P, C: T, R: T},
    "clientes.ver": {A: T, S: T, C: T, R: T},
    "clientes.crear": {A: T, C: T, R: T},
    "clientes.editar": {A: T, C: T, R: T},
    "polizas.ver": {A: T, S: T, C: T, R: T},
    "polizas.crear": {A: T, C: T, R: T},
    "polizas.editar": {A: T, C: T, R: T},
    # HU-045 D3 + HU-049 RN-6.
    "polizas.cancelar": {A: T, C: T, R: T},
    "cobros.ver": {A: T, S: T, C: T, R: T},
    "cobros.registrar": {A: T, C: T, R: T},
    # HU-034 D7 + HU-049: Cobros también anula recibos.
    "caja.cuadrar": {A: T, C: T},
    "caja.anular": {A: T, C: T},
    # HU-035 D7.
    "giros.registrar": {A: T, C: T},
    "giros.anular": {A: T},
    "comisiones.ver": {A: T},
    # HU-036 D7.
    "comisiones.cobrar": {A: T},
    "comisiones.anular": {A: T},
    "configuracion.ver": {A: T, C: T, R: T},
    "aseguradoras.ver": {A: T, S: T, C: T, R: T},
    "aseguradoras.gestionar": {A: T, R: T},
    "ramos.ver": {A: T, S: T, C: T, R: T},
    "ramos.gestionar": {A: T, R: T},
    "sedes.ver": {A: T, S: T, C: T, R: T},
    "sedes.gestionar": {A: T},
    "parametros.ver": {A: T, S: T, C: T, R: T},
    "parametros.gestionar": {A: T, R: T},
    # HU-049 RN-7.
    "afiliacion.ver": {A: T, S: T, C: T, R: T},
    "afiliacion.gestionar": {A: T},
    "usuarios.ver": {A: T},
    "usuarios.gestionar": {A: T},
    "notificaciones.enviar": {A: T, S: T, R: T},
    "notificaciones.procesar": {A: T},
    "vendedores.ver": {A: T, C: T, R: T},
    "vendedores.gestionar": {A: T, C: T, R: T},
}


def test_hu020_la_matriz_declara_exactamente_las_acciones_esperadas():
    assert set(MATRIZ) == set(ESPERADA)


@pytest.mark.parametrize("accion", list(ESPERADA))
@pytest.mark.parametrize("rol", [A, S, C, R])
def test_hu049_alcance_por_rol_y_accion(rol, accion):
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


def test_hu049_ca2_el_asesor_comercial_solo_consulta():
    acciones = set(acciones_del_rol(S))
    assert {"clientes.ver", "polizas.ver", "cobros.ver", "notificaciones.enviar"} <= acciones
    assert (
        not {
            "clientes.crear",
            "clientes.editar",
            "polizas.crear",
            "polizas.editar",
            "polizas.cancelar",
            "cobros.registrar",
            "configuracion.ver",
        }
        & acciones
    )
    # RN-4: conserva la lectura de catálogos para filtros y detalle.
    assert {"aseguradoras.ver", "ramos.ver", "sedes.ver", "parametros.ver"} <= acciones
    assert alcance(S, "dashboard.ver") is P


def test_hu049_ca3_cobros_opera_polizas_clientes_y_caja():
    acciones = set(acciones_del_rol(C))
    assert {
        "clientes.crear",
        "clientes.editar",
        "polizas.crear",
        "polizas.editar",
        "polizas.cancelar",
        "cobros.registrar",
        "caja.cuadrar",
        "caja.anular",
        "giros.registrar",
        "vendedores.gestionar",
    } <= acciones
    assert not {"giros.anular", "notificaciones.enviar", "usuarios.ver", "sedes.gestionar"} & (
        acciones
    )
    assert alcance(C, "polizas.editar") is T


def test_hu049_ca4_el_tecnico_opera_y_gestiona_los_catalogos_de_polizas():
    acciones = set(acciones_del_rol(R))
    assert {
        "clientes.editar",
        "polizas.crear",
        "polizas.cancelar",
        "notificaciones.enviar",
        "cobros.registrar",
        "aseguradoras.gestionar",
        "ramos.gestionar",
        "parametros.gestionar",
        "vendedores.gestionar",
    } <= acciones
    assert (
        not {
            "caja.cuadrar",
            "caja.anular",
            "giros.registrar",
            "comisiones.ver",
            "usuarios.ver",
            "sedes.gestionar",
            "afiliacion.gestionar",
            "notificaciones.procesar",
        }
        & acciones
    )


def test_hu049_ca1_recepcion_ya_no_es_un_perfil():
    assert "Recepción" not in Usuario.Rol.values
    assert acciones_del_rol("Recepción") == []
    assert secciones_del_rol("Recepción") == []


@pytest.mark.parametrize("rol", list(Usuario.Rol))
def test_hu049_rn2_configuracion_para_quien_gestiona_alguna_tarjeta(rol):
    acciones = set(acciones_del_rol(rol))
    gestiona_alguna = bool(acciones & set(permisos.ACCIONES_CONFIGURACION))
    assert ("configuracion.ver" in acciones) is gestiona_alguna


def test_las_acciones_de_configuracion_existen_en_la_matriz():
    for accion in permisos.ACCIONES_CONFIGURACION:
        validar_accion(accion)


def test_las_acciones_salen_en_el_orden_de_la_matriz():
    acciones = acciones_del_rol(S)
    assert acciones == [a for a in ACCIONES if a in acciones]


@pytest.mark.parametrize("rol", ["", None, "Gerente", "administrador", "Recepción"])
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
    todas = ["dashboard", "clientes", "polizas", "cobros", "configuracion"]
    assert secciones_del_rol(A) == todas
    # HU-033: Cobros sale de `cobros.ver`. HU-049: Configuración para Cobros y el Técnico.
    assert secciones_del_rol(S) == ["dashboard", "clientes", "polizas", "cobros"]
    for rol in (C, R):
        assert secciones_del_rol(rol) == todas


def test_cada_seccion_tiene_su_accion_ver():
    for seccion in permisos.SECCIONES:
        validar_accion(f"{seccion}.ver")


# --- alcance "propias" (D2) -----------------------------------------------------------
# HU-049 dejó al asesor sin `polizas.editar`; el alcance «Propias» sigue soportado y se prueba
# con la matriz simulada de la fixture `asesor_con_propias`.


def _u(rol, pk=7):
    return SimpleNamespace(rol=rol, pk=pk, is_authenticated=True)


def test_hu049_el_asesor_ya_no_edita_ni_sus_polizas():
    assert not puede(_u(S, pk=7), "polizas.editar", propietario_id=7)


def test_hu020_ca2_el_asesor_edita_la_poliza_donde_es_el_asesor(asesor_con_propias):
    assert puede(_u(S, pk=7), "polizas.editar", propietario_id=7)
    assert puede(_u(S, pk=7), "polizas.editar", propietario_id="7")


def test_hu020_ca2_el_asesor_no_edita_la_poliza_de_otro_asesor(asesor_con_propias):
    assert not puede(_u(S, pk=7), "polizas.editar", propietario_id=8)


def test_sin_registro_concreto_basta_con_tener_la_accion(asesor_con_propias):
    assert puede(_u(S), "polizas.editar")


def test_el_administrador_edita_cualquier_poliza():
    assert puede(_u(A, pk=1), "polizas.editar", propietario_id=99)


def test_cobros_y_el_tecnico_editan_cualquier_poliza():
    for rol in (C, R):
        assert puede(_u(rol, pk=1), "polizas.editar", propietario_id=99)


def test_sin_usuario_no_puede_nada():
    assert not puede(None, "dashboard.ver")
    assert acciones_de(None) == []
