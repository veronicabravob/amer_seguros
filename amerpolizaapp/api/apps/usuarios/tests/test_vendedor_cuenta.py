"""HU-041 — la cuenta del comercial queda enlazada a un vendedor (`/api/usuarios`)."""

from decimal import Decimal

import pytest

from apps.comisiones.models import Vendedor
from apps.core.models import Bitacora
from apps.usuarios.models import Usuario

URL = "/api/usuarios"
CLAVE = "Clave2026segura"
CORREO = "mateo.ficticio@amerseguros.com"


@pytest.fixture
def tunja(crear_sede, usuario_admin):
    usuario_admin.sede = crear_sede("Duitama")
    usuario_admin.save()
    return crear_sede("Tunja")


def cuerpo(sede, **extra):
    return {
        "nombre": "Mateo Ficticio Ríos",
        "correo": CORREO,
        "nombre_usuario": "mateo.ficticio",
        "telefono": "3001234567",
        "rol": "Asesor comercial",
        "sede_id": sede.pk,
        "password": CLAVE,
        "password_confirmacion": CLAVE,
        "vendedor_tipo_documento": "C.C.",
        "vendedor_documento": "1.000.200.300",
        **extra,
    }


def edicion(usuario, **extra):
    return {
        "nombre": usuario.nombre,
        "correo": usuario.correo,
        "nombre_usuario": usuario.nombre_usuario,
        "telefono": usuario.telefono,
        "rol": usuario.rol,
        "sede_id": usuario.sede_id,
        **extra,
    }


def eventos_de(vendedor, accion):
    return Bitacora.objects.filter(
        entidad="comisiones.Vendedor", entidad_id=str(vendedor.pk), accion=accion
    )


# --- crear la cuenta del comercial -----------------------------------------------------------


def test_hu041_ca1_crear_comercial_crea_su_vendedor_con_los_datos_de_la_cuenta(
    cliente_admin, tunja
):
    r = cliente_admin.post(URL, cuerpo(tunja))

    assert r.status_code == 201, r.content
    datos = r.json()
    vendedor = Vendedor.objects.get(usuario__correo=CORREO)
    assert datos["vendedor_id"] == vendedor.pk
    assert datos["vendedor"] == "Mateo Ficticio Ríos"
    assert datos["vendedor_activo"] is True
    assert datos["vendedor_creado"] is True
    assert datos["sin_vendedor"] is False
    assert (vendedor.nombre, vendedor.sede, vendedor.tipo_persona, vendedor.documento) == (
        "Mateo Ficticio Ríos",
        tunja,
        "Natural",
        "1.000.200.300",
    )
    assert (vendedor.correo, vendedor.celular) == (CORREO, "3001234567")
    assert vendedor.pct_comision == Decimal("0")
    assert vendedor.activo is True
    assert eventos_de(vendedor, Bitacora.Accion.CREAR).exists()


def test_hu041_ca1_el_comercial_creado_puede_asignar_su_vendedor(
    cliente_admin, cliente_de, tunja, asesor_con_propias
):
    """Con la matriz previa a HU-049 (el asesor emitía): su vendedor es el único asignable."""
    cliente_admin.post(URL, cuerpo(tunja))
    cuenta = Usuario.objects.get(correo=CORREO)

    r = cliente_de(cuenta, CLAVE).get("/api/polizas/vendedores")

    assert r.status_code == 200, r.content
    assert [v["nombre"] for v in r.json()] == ["Mateo Ficticio Ríos"]


@pytest.mark.parametrize("documento", [None, "", "  "])
def test_hu041_ca1_el_documento_es_obligatorio_para_un_comercial(cliente_admin, tunja, documento):
    r = cliente_admin.post(URL, cuerpo(tunja, vendedor_documento=documento))

    assert r.status_code == 422
    assert r.json()["campo"] == "vendedor_documento"
    assert not Usuario.objects.filter(correo=CORREO).exists()


def test_hu041_otros_perfiles_no_crean_vendedor(cliente_admin, tunja):
    r = cliente_admin.post(URL, cuerpo(tunja, rol="Cobros", vendedor_documento=None))

    assert r.status_code == 201, r.content
    assert r.json()["vendedor_id"] is None
    assert r.json()["sin_vendedor"] is False
    assert not Vendedor.objects.exists()


def test_hu041_nit_no_sirve_para_el_vendedor_de_una_cuenta(cliente_admin, tunja):
    r = cliente_admin.post(
        URL, cuerpo(tunja, vendedor_tipo_documento="NIT", vendedor_documento="900100200")
    )

    assert r.status_code == 422
    assert r.json()["campo"] == "vendedor_tipo_documento"
    assert not Usuario.objects.filter(correo=CORREO).exists()


def test_hu041_tipo_de_documento_desconocido_422(cliente_admin, tunja):
    r = cliente_admin.post(URL, cuerpo(tunja, vendedor_tipo_documento="RUT"))

    assert r.status_code == 422
    assert r.json()["campo"] == "vendedor_tipo_documento"


# --- vendedor que ya existe con ese documento ------------------------------------------------


def test_hu041_ca2_documento_de_un_vendedor_sin_cuenta_lo_enlaza_sin_duplicar(
    cliente_admin, tunja, crear_vendedor
):
    existente = crear_vendedor("Mateo Ríos (vendedor)", documento="1000200300")

    r = cliente_admin.post(URL, cuerpo(tunja))

    assert r.status_code == 201, r.content
    assert r.json()["vendedor_id"] == existente.pk
    assert r.json()["vendedor_creado"] is False
    assert Vendedor.objects.count() == 1
    existente.refresh_from_db()
    assert existente.usuario.correo == CORREO
    assert existente.nombre == "Mateo Ríos (vendedor)"
    assert eventos_de(existente, Bitacora.Accion.EDITAR).exists()


def test_hu041_ca3_documento_de_un_vendedor_con_otra_cuenta_409_y_no_crea_la_cuenta(
    cliente_admin, tunja, crear_vendedor, crear_usuario
):
    otra = crear_usuario(correo="otra@amerseguros.com", rol=Usuario.Rol.ASESOR)
    crear_vendedor("Ajeno", documento="1000200300", usuario=otra)

    r = cliente_admin.post(URL, cuerpo(tunja))

    assert r.status_code == 409
    assert r.json() == {
        "codigo": "vendedor_con_otra_cuenta",
        "mensaje": "El vendedor con este documento ya está enlazado a otra cuenta",
        "campo": "vendedor_documento",
    }
    assert not Usuario.objects.filter(correo=CORREO).exists()


def test_hu041_documento_de_un_vendedor_inactivo_409(cliente_admin, tunja, crear_vendedor):
    crear_vendedor("Inactivo", documento="1000200300", activo=False)

    r = cliente_admin.post(URL, cuerpo(tunja))

    assert r.status_code == 409
    assert r.json()["codigo"] == "vendedor_inactivo"
    assert r.json()["campo"] == "vendedor_documento"
    assert not Usuario.objects.filter(correo=CORREO).exists()


# --- editar ----------------------------------------------------------------------------------


def test_hu041_ca4_cambiar_el_perfil_a_comercial_crea_su_vendedor(
    cliente_admin, crear_usuario, tunja
):
    cuenta = crear_usuario(
        correo="sofia.ficticia@amerseguros.com", nombre="Sofía Ficticia", rol=Usuario.Rol.COBROS
    )

    sin_documento = cliente_admin.put(f"{URL}/{cuenta.pk}", edicion(cuenta, rol="Asesor comercial"))
    r = cliente_admin.put(
        f"{URL}/{cuenta.pk}",
        edicion(cuenta, rol="Asesor comercial", vendedor_documento="52000111"),
    )

    assert sin_documento.status_code == 422
    assert sin_documento.json()["campo"] == "vendedor_documento"
    assert r.status_code == 200, r.content
    assert r.json()["vendedor"] == "Sofía Ficticia"
    assert r.json()["vendedor_creado"] is True


def test_hu041_editar_un_comercial_con_vendedor_no_pide_documento(
    cliente_admin, crear_usuario, crear_vendedor, tunja
):
    cuenta = crear_usuario(correo="sofia.ficticia@amerseguros.com", rol=Usuario.Rol.ASESOR)
    vendedor = crear_vendedor("Propio", usuario=cuenta)

    r = cliente_admin.put(f"{URL}/{cuenta.pk}", edicion(cuenta))

    assert r.status_code == 200, r.content
    assert r.json()["vendedor_id"] == vendedor.pk
    assert r.json()["vendedor_creado"] is False


def test_hu041_cambiar_el_documento_enlaza_otro_y_desenlaza_el_anterior(
    cliente_admin, crear_usuario, crear_vendedor, tunja
):
    cuenta = crear_usuario(correo="sofia.ficticia@amerseguros.com", rol=Usuario.Rol.ASESOR)
    anterior = crear_vendedor("Anterior", usuario=cuenta, documento="111")
    otro = crear_vendedor("Otro", documento="222")

    r = cliente_admin.put(f"{URL}/{cuenta.pk}", edicion(cuenta, vendedor_documento="222"))

    assert r.status_code == 200, r.content
    anterior.refresh_from_db()
    otro.refresh_from_db()
    assert anterior.usuario is None
    assert anterior.activo is True
    assert otro.usuario == cuenta


def test_hu041_reenviar_el_mismo_documento_no_cambia_nada(
    cliente_admin, crear_usuario, crear_vendedor, tunja
):
    cuenta = crear_usuario(correo="sofia.ficticia@amerseguros.com", rol=Usuario.Rol.ASESOR)
    vendedor = crear_vendedor("Propio", usuario=cuenta, documento="1000200300")
    eventos = Bitacora.objects.filter(entidad="comisiones.Vendedor").count()

    r = cliente_admin.put(f"{URL}/{cuenta.pk}", edicion(cuenta, vendedor_documento="1.000.200.300"))

    assert r.status_code == 200
    assert r.json()["vendedor_id"] == vendedor.pk
    assert Bitacora.objects.filter(entidad="comisiones.Vendedor").count() == eventos


def test_hu041_d4_editar_la_cuenta_actualiza_su_vendedor(
    cliente_admin, crear_usuario, crear_vendedor, crear_sede, tunja
):
    cuenta = crear_usuario(
        correo="sofia.ficticia@amerseguros.com", nombre="Sofía Ficticia", rol=Usuario.Rol.ASESOR
    )
    vendedor = crear_vendedor(usuario=cuenta, celular="3000000000", correo=cuenta.correo)
    paipa = crear_sede("Paipa")

    r = cliente_admin.put(
        f"{URL}/{cuenta.pk}",
        edicion(
            cuenta,
            nombre="Sofía Ficticia Mora",
            correo="sofia.mora@amerseguros.com",
            telefono="3109998888",
            sede_id=paipa.pk,
        ),
    )

    assert r.status_code == 200, r.content
    vendedor.refresh_from_db()
    assert (vendedor.nombre, vendedor.correo, vendedor.celular, vendedor.sede) == (
        "Sofía Ficticia Mora",
        "sofia.mora@amerseguros.com",
        "3109998888",
        paipa,
    )


def test_hu041_d4_lo_que_no_cambia_en_la_cuenta_no_pisa_al_vendedor(
    cliente_admin, crear_usuario, crear_vendedor, tunja
):
    cuenta = crear_usuario(
        correo="sofia.ficticia@amerseguros.com", nombre="Sofía Ficticia", rol=Usuario.Rol.ASESOR
    )
    vendedor = crear_vendedor("Nombre Propio del Vendedor", usuario=cuenta)

    r = cliente_admin.put(f"{URL}/{cuenta.pk}", edicion(cuenta, telefono="3109998888"))

    assert r.status_code == 200
    vendedor.refresh_from_db()
    assert vendedor.nombre == "Nombre Propio del Vendedor"
    assert vendedor.celular == "3109998888"


def test_hu041_d4_no_sincroniza_un_vendedor_juridico(
    cliente_admin, crear_usuario, crear_vendedor, tunja
):
    cuenta = crear_usuario(correo="sofia.ficticia@amerseguros.com", rol=Usuario.Rol.ASESOR)
    vendedor = crear_vendedor(
        "Agencia Ficticia SAS",
        usuario=cuenta,
        tipo_persona="Jurídica",
        tipo_documento="NIT",
        documento="900100200-1",
    )

    cliente_admin.put(f"{URL}/{cuenta.pk}", edicion(cuenta, nombre="Otro Nombre"))

    vendedor.refresh_from_db()
    assert vendedor.nombre == "Agencia Ficticia SAS"


def test_hu041_d5_desactivar_la_cuenta_deja_el_vendedor_activo(
    cliente_admin, crear_usuario, crear_vendedor, tunja
):
    cuenta = crear_usuario(correo="sofia.ficticia@amerseguros.com", rol=Usuario.Rol.ASESOR)
    vendedor = crear_vendedor(usuario=cuenta)

    r = cliente_admin.patch(f"{URL}/{cuenta.pk}/estado", {"activo": False})

    assert r.status_code == 200
    vendedor.refresh_from_db()
    assert vendedor.activo is True
    assert vendedor.usuario == cuenta


def test_hu041_dejar_de_ser_comercial_conserva_el_vendedor(
    cliente_admin, crear_usuario, crear_vendedor, tunja
):
    cuenta = crear_usuario(correo="sofia.ficticia@amerseguros.com", rol=Usuario.Rol.ASESOR)
    vendedor = crear_vendedor(usuario=cuenta)

    r = cliente_admin.put(f"{URL}/{cuenta.pk}", edicion(cuenta, rol="Cobros"))

    assert r.status_code == 200
    assert r.json()["vendedor_id"] == vendedor.pk


# --- listado y permisos ----------------------------------------------------------------------


def test_hu041_ca5_el_listado_senala_comerciales_sin_vendedor(
    cliente_admin, crear_usuario, crear_vendedor, tunja
):
    con = crear_usuario(correo="con@amerseguros.com", nombre="A Con", rol=Usuario.Rol.ASESOR)
    crear_vendedor("Vendedor Con", usuario=con)
    crear_usuario(correo="sin@amerseguros.com", nombre="B Sin", rol=Usuario.Rol.ASESOR)
    inactivo = crear_usuario(
        correo="inactivo@amerseguros.com", nombre="C Inactivo", rol=Usuario.Rol.ASESOR
    )
    crear_vendedor("Vendedor Inactivo", usuario=inactivo, activo=False)
    crear_usuario(correo="cobros@amerseguros.com", nombre="D Cobros", rol=Usuario.Rol.COBROS)

    filas = {u["nombre"]: u for u in cliente_admin.get(URL).json()}

    assert filas["A Con"]["sin_vendedor"] is False
    assert filas["B Sin"]["sin_vendedor"] is True
    assert filas["C Inactivo"]["sin_vendedor"] is True
    assert filas["C Inactivo"]["vendedor_activo"] is False
    assert filas["D Cobros"]["sin_vendedor"] is False


def test_hu041_el_listado_no_hace_una_consulta_por_fila(
    cliente_admin, crear_usuario, crear_vendedor, tunja, django_assert_max_num_queries
):
    for i in range(5):
        cuenta = crear_usuario(correo=f"c{i}@amerseguros.com", rol=Usuario.Rol.ASESOR)
        crear_vendedor(f"V{i}", usuario=cuenta)

    with django_assert_max_num_queries(8):
        assert cliente_admin.get(URL).status_code == 200


def test_hu041_un_asesor_no_puede_crear_vendedores_por_cuentas(
    cliente_asesor, usuario_asesor, crear_sede
):
    r = cliente_asesor.put(
        f"{URL}/{usuario_asesor.pk}",
        edicion(usuario_asesor, sede_id=crear_sede("Tunja").pk, vendedor_documento="1000200300"),
    )

    assert r.status_code == 403
    assert not Vendedor.objects.exists()
