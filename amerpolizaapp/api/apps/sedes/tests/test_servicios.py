"""Reglas de negocio de las sedes (HU-007)."""

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from apps.core.busqueda import normalizar
from apps.core.excepciones import ReglaDeNegocio
from apps.core.models import Bitacora
from apps.sedes import services
from apps.sedes.models import Sede


def datos(nombre="Tunja", **extra):
    base = {
        "nombre": nombre,
        "correo": f"{normalizar(nombre).replace(' ', '')}@amerseguros.com",
        "telefono": "+57 (608) 700 1002",
        "direccion": "Cll 20 # 11-15",
        "ciudad": nombre,
        "es_principal": False,
    }
    return {**base, **extra}


@pytest.fixture
def crear(usuario_admin):
    def _crear(nombre="Tunja", **extra):
        return services.crear_sede(usuario_admin, datos(nombre, **extra))

    return _crear


def principales():
    return list(Sede.objects.filter(es_principal=True).values_list("nombre", flat=True))


# --- RN-1: sede principal única -------------------------------------------------------------


def test_hu007_rn1_la_primera_sede_queda_principal_aunque_no_se_pida(crear):
    sede = crear("Duitama", es_principal=False)

    assert sede.es_principal is True


def test_hu007_rn1_las_siguientes_no_son_principales_si_no_se_pide(crear):
    crear("Duitama")
    tunja = crear("Tunja")

    assert tunja.es_principal is False
    assert principales() == ["Duitama"]


def test_hu007_ca2_crear_una_principal_traslada_la_marca(crear):
    crear("Duitama")

    crear("Tunja", es_principal=True)

    assert principales() == ["Tunja"]


def test_hu007_ca2_editar_marcando_principal_traslada_la_marca(crear, usuario_admin):
    crear("Duitama")
    tunja = crear("Tunja")

    services.editar_sede(usuario_admin, tunja.pk, datos("Tunja", es_principal=True))

    assert principales() == ["Tunja"]


def test_hu007_ca2_marcar_principal_traslada_la_marca(crear, usuario_admin):
    crear("Duitama")
    sogamoso = crear("Sogamoso")

    resultado = services.marcar_principal(usuario_admin, sogamoso.pk)

    assert resultado.es_principal is True
    assert principales() == ["Sogamoso"]
    assert Bitacora.objects.filter(accion=Bitacora.Accion.CAMBIAR_ESTADO).count() == 1


def test_hu007_marcar_principal_es_idempotente(crear, usuario_admin):
    duitama = crear("Duitama")

    services.marcar_principal(usuario_admin, duitama.pk)

    assert principales() == ["Duitama"]
    assert not Bitacora.objects.filter(accion=Bitacora.Accion.CAMBIAR_ESTADO).exists()


def test_hu007_rn1_no_se_puede_desmarcar_la_unica_principal(crear, usuario_admin):
    duitama = crear("Duitama")

    with pytest.raises(ReglaDeNegocio) as error:
        services.editar_sede(usuario_admin, duitama.pk, datos("Duitama", es_principal=False))

    assert error.value.codigo == "sede_principal_requerida"
    assert principales() == ["Duitama"]


def test_hu007_rn1_la_base_rechaza_dos_principales(crear):
    crear("Duitama")
    tunja = crear("Tunja")

    with pytest.raises(IntegrityError), transaction.atomic():
        Sede.objects.filter(pk=tunja.pk).update(es_principal=True)


# --- RN-2 y CA-3: nombre único y correo válido ------------------------------------------------


@pytest.mark.parametrize("repetido", ["tunja", "  TUNJA ", "Túnja"])
def test_hu007_rn2_nombre_unico_sin_mayusculas_acentos_ni_espacios(crear, repetido):
    crear("Tunja")

    with pytest.raises(ReglaDeNegocio) as error:
        crear(repetido)

    assert error.value.codigo == "nombre_duplicado"
    assert error.value.campo == "nombre"
    assert Sede.objects.count() == 1


def test_hu007_rn2_editar_conservando_el_propio_nombre_no_es_duplicado(crear, usuario_admin):
    tunja = crear("Tunja")

    editada = services.editar_sede(
        usuario_admin, tunja.pk, datos("Tunja", es_principal=True, telefono="123")
    )

    assert editada.telefono == "123"


def test_hu007_rn2_editar_con_el_nombre_de_otra_es_duplicado(crear, usuario_admin):
    crear("Duitama")
    tunja = crear("Tunja")

    with pytest.raises(ReglaDeNegocio):
        services.editar_sede(usuario_admin, tunja.pk, datos("duitama"))


def test_hu007_ca3_correo_invalido_no_guarda(crear):
    with pytest.raises(ValidationError) as error:
        crear("Tunja", correo="tunja-sin-arroba")

    assert "correo" in error.value.message_dict
    assert not Sede.objects.exists()


@pytest.mark.parametrize("campo", ["nombre", "correo", "telefono", "direccion", "ciudad"])
def test_hu007_campos_obligatorios(crear, campo):
    with pytest.raises(ValidationError) as error:
        crear("Tunja", **{campo: "   "}) if campo != "nombre" else crear("   ")

    assert campo in error.value.message_dict


def test_hu007_un_error_de_validacion_no_quita_la_principal_anterior(crear):
    crear("Duitama")

    with pytest.raises(ValidationError):
        crear("Tunja", es_principal=True, correo="malo")

    assert principales() == ["Duitama"]


def test_hu007_normaliza_espacios_y_correo(crear):
    sede = crear("  Villa   de Leyva ", correo=" Villa@AmerSeguros.com ")

    assert sede.nombre == "Villa de Leyva"
    assert sede.correo == "villa@amerseguros.com"
    assert str(sede) == "Villa de Leyva"


# --- RN-3 y CA-4: conteo de usuarios y borrado protegido ---------------------------------------


def test_hu007_ca1_una_sede_nueva_tiene_cero_usuarios(crear):
    assert crear("Villa de Leyva").usuarios == 0


def test_hu007_rn3_el_conteo_se_calcula_desde_los_usuarios(crear, crear_usuario, usuario_admin):
    usuario_admin.sede = crear("Duitama")
    usuario_admin.save()
    crear("Tunja")
    crear_usuario(correo="a@amerseguros.com", sede="Tunja")
    crear_usuario(correo="b@amerseguros.com", sede="tunja")
    crear_usuario(correo="c@amerseguros.com", sede="Duitama")

    conteo = {s.nombre: s.usuarios for s in services.listar_sedes()}

    # Laura Gómez (la administradora de las fixtures) también es de Duitama.
    assert conteo == {"Duitama": 2, "Tunja": 2}
    assert services.contar_usuarios(Sede.objects.get(nombre="Tunja")) == 2


def test_hu007_ca4_no_elimina_una_sede_con_usuarios_e_indica_cuantos(
    crear, crear_usuario, usuario_admin
):
    crear("Duitama")
    tunja = crear("Tunja")
    crear_usuario(correo="a@amerseguros.com", sede="Tunja")
    crear_usuario(correo="b@amerseguros.com", sede="Tunja")

    with pytest.raises(ReglaDeNegocio) as error:
        services.eliminar_sede(usuario_admin, tunja.pk)

    assert error.value.codigo == "sede_con_usuarios"
    assert "2 usuarios" in error.value.mensaje
    assert Sede.objects.filter(pk=tunja.pk).exists()


def test_hu007_ca4_mensaje_en_singular_con_un_usuario(crear, crear_usuario, usuario_admin):
    crear("Duitama")
    tunja = crear("Tunja")
    crear_usuario(correo="a@amerseguros.com", sede="Tunja")

    with pytest.raises(ReglaDeNegocio) as error:
        services.eliminar_sede(usuario_admin, tunja.pk)

    assert "1 usuario asignado" in error.value.mensaje


def test_hu007_elimina_una_sede_sin_usuarios(crear, usuario_admin):
    crear("Duitama")
    tunja = crear("Tunja")

    services.eliminar_sede(usuario_admin, tunja.pk)

    assert not Sede.objects.filter(pk=tunja.pk).exists()
    assert Bitacora.objects.filter(accion=Bitacora.Accion.ELIMINAR).count() == 1


def test_hu007_rn1_no_elimina_la_principal_si_hay_otras(crear, usuario_admin):
    principal = crear("Arcabuco")
    crear("Tunja")

    with pytest.raises(ReglaDeNegocio) as error:
        services.eliminar_sede(usuario_admin, principal.pk)

    assert error.value.codigo == "sede_principal"


def test_hu007_puede_eliminar_la_unica_sede(crear, usuario_admin):
    unica = crear("Arcabuco")

    services.eliminar_sede(usuario_admin, unica.pk)

    assert not Sede.objects.exists()


def test_hu019_renombrar_conserva_los_usuarios_por_la_relacion(crear, crear_usuario, usuario_admin):
    crear("Duitama")
    tunja = crear("Tunja")
    carlos = crear_usuario(correo="a@amerseguros.com", sede="Tunja")

    editada = services.editar_sede(usuario_admin, tunja.pk, datos("Tunja Centro"))

    carlos.refresh_from_db()
    assert carlos.sede_id == tunja.pk
    assert carlos.nombre_sede == "Tunja Centro"
    assert editada.usuarios == 1


# --- CA-5: búsqueda ----------------------------------------------------------------------------


def test_hu007_ca5_busca_por_nombre_o_ciudad_sin_mayusculas_ni_acentos(crear):
    crear("Duitama")
    crear("Centro", ciudad="Bogotá")
    crear("Norte", ciudad="Tunja")

    assert [s.nombre for s in services.listar_sedes("BOGOTA")] == ["Centro"]
    assert [s.nombre for s in services.listar_sedes("dui")] == ["Duitama"]
    assert len(services.listar_sedes("")) == 3


def test_hu007_el_listado_pone_la_principal_primero(crear):
    crear("Zipaquirá")
    crear("Arcabuco")

    assert [s.nombre for s in services.listar_sedes()] == ["Zipaquirá", "Arcabuco"]


# --- auditoría ---------------------------------------------------------------------------------


def test_hu007_alta_y_edicion_quedan_auditadas(crear, usuario_admin):
    sede = crear("Duitama")
    services.editar_sede(usuario_admin, sede.pk, datos("Duitama", es_principal=True, telefono="1"))

    sede.refresh_from_db()
    assert sede.creado_por == usuario_admin
    assert sede.actualizado_por == usuario_admin
    acciones = list(Bitacora.objects.order_by("id").values_list("accion", flat=True))
    assert acciones == [Bitacora.Accion.CREAR, Bitacora.Accion.EDITAR]
