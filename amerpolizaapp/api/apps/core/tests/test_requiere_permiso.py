"""HU-020 — `requiere_permiso` / `verificar_permiso` y auditoría de denegaciones (D2, D4)."""

from types import SimpleNamespace

import pytest

from apps.core.excepciones import AccesoNegado, NoAutenticado
from apps.core.models import Bitacora
from apps.core.permisos import requiere_permiso, verificar_permiso
from apps.usuarios.models import Usuario


def _denegaciones():
    return Bitacora.objects.filter(accion=Bitacora.Accion.ACCESO_DENEGADO)


# --- contra el API real ---------------------------------------------------------------


def test_hu020_rn3_el_intento_denegado_queda_en_la_bitacora(cliente_asesor, usuario_asesor):
    sede = {
        "nombre": "Paipa",
        "correo": "paipa@amerseguros.com",
        "telefono": "1",
        "direccion": "x",
        "ciudad": "Paipa",
        "es_principal": False,
    }
    respuesta = cliente_asesor.post("/api/sedes", sede)

    assert respuesta.status_code == 403
    assert respuesta.json()["codigo"] == "sin_permiso"
    evento = _denegaciones().get()
    assert evento.usuario == usuario_asesor
    assert evento.entidad == "control_acceso"
    assert evento.entidad_id == "sedes.gestionar"
    assert evento.datos == {
        "accion": "sedes.gestionar",
        "rol": "Asesor comercial",
        "metodo": "POST",
        "ruta": "/api/sedes",
    }
    assert "sedes.gestionar" in evento.resumen


def test_el_acceso_permitido_no_deja_denegaciones(cliente_admin):
    assert cliente_admin.get("/api/sedes").status_code == 200

    assert not _denegaciones().exists()


def test_sin_sesion_responde_401_y_no_audita(cliente_api, db):
    respuesta = cliente_api.get("/api/usuarios")

    assert respuesta.status_code == 401
    assert not _denegaciones().exists()


def test_cada_denegacion_es_un_evento(cliente_asesor):
    cliente_asesor.get("/api/usuarios")
    cliente_asesor.get("/api/usuarios/1")

    assert _denegaciones().count() == 2


# --- unidad ---------------------------------------------------------------------------


def _u(rol, pk=None):
    return SimpleNamespace(rol=rol, pk=pk, is_authenticated=True)


def test_verificar_permiso_deja_pasar_a_quien_la_tiene():
    verificar_permiso(_u("Técnico"), "clientes.crear")


def test_verificar_permiso_niega_con_sin_permiso(crear_usuario):
    asesor = crear_usuario(correo="c@amerseguros.com", rol=Usuario.Rol.ASESOR)

    with pytest.raises(AccesoNegado) as error:
        verificar_permiso(asesor, "polizas.crear")

    assert error.value.codigo == "sin_permiso"
    assert _denegaciones().get().datos == {"accion": "polizas.crear", "rol": "Asesor comercial"}


def test_hu020_ca2_verificar_permiso_aplica_el_alcance_propias(crear_usuario, asesor_con_propias):
    asesor = crear_usuario(correo="a@amerseguros.com", rol=Usuario.Rol.ASESOR)

    verificar_permiso(asesor, "polizas.editar", propietario_id=asesor.pk)
    with pytest.raises(AccesoNegado):
        verificar_permiso(asesor, "polizas.editar", propietario_id=asesor.pk + 1)


def test_verificar_permiso_sin_usuario_es_no_autenticado():
    with pytest.raises(NoAutenticado):
        verificar_permiso(None, "dashboard.ver")


def test_una_accion_desconocida_falla_al_declarar_el_endpoint():
    with pytest.raises(ValueError, match="desconocida"):
        requiere_permiso("polizas.borrar_todo")


def test_el_decorador_conserva_la_vista_y_expone_la_accion():
    @requiere_permiso("sedes.ver")
    def vista(request, sede_id: int):
        """Documentación original."""
        return sede_id

    assert vista.accion_requerida == "sedes.ver"
    assert vista.__doc__ == "Documentación original."
    assert vista(SimpleNamespace(auth=_u("Cobros"), method="GET", path="/x"), 3) == 3
