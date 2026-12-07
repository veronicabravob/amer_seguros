"""HU-049 — endpoints que la nueva matriz permite o niega a cada perfil (contra el API real)."""

import pytest

from apps.usuarios.models import Usuario

PERSONA = {
    "tipo": "Persona",
    "tipo_documento": "C.C.",
    "documento": "1052999888",
    "nombres": "Prueba",
    "apellidos": "Ficticia Perfil",
    "telefono": "+57 311 000 0099",
}


@pytest.fixture
def cliente_cobros(cliente_de, crear_usuario):
    return cliente_de(
        crear_usuario(correo="cobros.perfil@amerseguros.com", nombre="Cobros", rol="Cobros")
    )


def _vendedor(sede_id, documento):
    return {
        "nombre": "Vendedor Ficticio Perfil",
        "tipo_persona": "Natural",
        "tipo_documento": "C.C.",
        "documento": documento,
        "sede_id": sede_id,
    }


# --- CA-2: el asesor comercial sólo consulta -------------------------------------------------


def test_hu049_ca2_el_asesor_consulta_pero_no_crea(cliente_asesor):
    assert cliente_asesor.get("/api/clientes").status_code == 200
    assert cliente_asesor.get("/api/polizas").status_code == 200
    assert cliente_asesor.get("/api/aseguradoras").status_code == 200  # RN-4
    r = cliente_asesor.post("/api/clientes", PERSONA)
    assert r.status_code == 403 and r.json()["codigo"] == "sin_permiso"
    assert cliente_asesor.get("/api/polizas/vendedores").status_code == 403
    assert cliente_asesor.get("/api/vendedores").status_code == 403


# --- CA-3: Cobros ------------------------------------------------------------------------------


def test_hu049_ca3_cobros_crea_clientes_y_vendedores(cliente_cobros, crear_sede):
    assert cliente_cobros.post("/api/clientes", PERSONA).status_code == 201
    r = cliente_cobros.post("/api/vendedores", _vendedor(crear_sede("Tunja").pk, "1052777666"))
    assert r.status_code == 201, r.content
    assert r.json()["pct_comision"] is None  # D5: sin `comisiones.ver`


def test_hu049_ca3_cobros_no_gestiona_catalogos_ni_usuarios(cliente_cobros):
    assert cliente_cobros.post("/api/parametros/coberturas", {"nombre": "X"}).status_code == 403
    assert cliente_cobros.patch("/api/ramos/999999/estado", {"activo": True}).status_code == 403
    assert cliente_cobros.get("/api/usuarios").status_code == 403
    assert cliente_cobros.get("/api/cobros/comisiones-por-cobrar").status_code == 403


# --- CA-4: Técnico -----------------------------------------------------------------------------


def test_hu049_ca4_el_tecnico_gestiona_catalogos_de_polizas(cliente_tecnico):
    r = cliente_tecnico.post("/api/parametros/coberturas", {"nombre": "Cobertura Ficticia"})
    assert r.status_code == 201, r.content
    r = cliente_tecnico.post(
        "/api/parametros/estados-siniestro", {"nombre": "Estado Ficticio", "color": "#2563EB"}
    )
    assert r.status_code == 201, r.content
    assert cliente_tecnico.patch("/api/ramos/999999/estado", {"activo": True}).status_code == 404


def test_hu049_ca4_el_tecnico_no_gestiona_sedes_usuarios_ni_afiliacion(cliente_tecnico):
    assert cliente_tecnico.get("/api/usuarios").status_code == 403
    r = cliente_tecnico.post("/api/parametros/tipos-afiliacion", {"nombre": "Afiliación X"})
    assert r.status_code == 403 and r.json()["codigo"] == "sin_permiso"
    # Leer los tipos de afiliación sí (el formulario de clientes los usa).
    assert cliente_tecnico.get("/api/parametros/tipos-afiliacion").status_code == 200
    assert cliente_tecnico.delete("/api/sedes/999999").status_code == 403


def test_hu049_ca4_el_tecnico_crea_vendedores(cliente_tecnico, crear_sede):
    r = cliente_tecnico.post("/api/vendedores", _vendedor(crear_sede("Tunja").pk, "1052555444"))
    assert r.status_code == 201, r.content


# --- CA-1: un perfil heredado no tiene nada ----------------------------------------------------


def test_hu049_ca1_un_perfil_recepcion_heredado_no_tiene_permisos(cliente_de, crear_usuario):
    heredado = cliente_de(crear_usuario(correo="heredado@amerseguros.com", rol="Recepción"))

    me = heredado.get("/api/auth/me").json()
    assert me["acciones"] == [] and me["permisos"] == []
    assert heredado.get("/api/clientes").status_code == 403
    assert "Recepción" not in Usuario.Rol.values
