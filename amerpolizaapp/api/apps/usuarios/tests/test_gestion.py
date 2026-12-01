"""HU-019 — reglas de la gestión de cuentas (servicios)."""

import pytest
from django.core.exceptions import ValidationError

from apps.core.excepciones import ReglaDeNegocio
from apps.core.models import Bitacora
from apps.usuarios import gestion
from apps.usuarios.models import SesionToken, Usuario
from apps.usuarios.services import autenticar, emitir_token
from apps.usuarios.validadores import LetrasYNumerosValidator

CLAVE = "Clave2026segura"


@pytest.fixture
def sedes(crear_sede):
    return {"Duitama": crear_sede("Duitama"), "Tunja": crear_sede("Tunja")}


@pytest.fixture
def admin(usuario_admin, sedes):
    usuario_admin.sede = sedes["Duitama"]
    usuario_admin.save()
    return usuario_admin


def datos(sedes, **extra):
    base = {
        "nombre": "Andrea Pérez",
        "correo": "andrea.perez@amerseguros.com",
        "nombre_usuario": "andrea.perez",
        "telefono": "+57 300 000 0000",
        "rol": Usuario.Rol.ASESOR,
        "sede_id": sedes["Tunja"].pk,
        "password": CLAVE,
        "password_confirmacion": CLAVE,
        # HU-041: un Asesor comercial se crea con el documento de su vendedor.
        "vendedor_documento": "1000000001",
    }
    return {**base, **extra}


# --- CA-1 creación ------------------------------------------------------------------------


def test_ca1_crea_la_cuenta_activa_con_su_sede(admin, sedes):
    creada = gestion.crear_usuario(admin, datos(sedes))

    assert creada.esta_activo
    assert creada.sede == sedes["Tunja"]
    assert creada.rol == Usuario.Rol.ASESOR
    assert creada.check_password(CLAVE)
    assert autenticar("andrea.perez@amerseguros.com", CLAVE) == creada


def test_ca1_normaliza_correo_y_nombre_de_usuario(admin, sedes):
    creada = gestion.crear_usuario(
        admin, datos(sedes, correo=" Andrea.Perez@AmerSeguros.com ", nombre_usuario=" Andrea.P ")
    )

    assert creada.correo == "andrea.perez@amerseguros.com"
    assert creada.nombre_usuario == "andrea.p"


def test_ca1_se_puede_crear_inactiva(admin, sedes):
    creada = gestion.crear_usuario(admin, datos(sedes, activo=False))

    assert creada.estado == Usuario.Estado.INACTIVO


def test_d7_el_alta_deja_evento_sin_contrasena(admin, sedes):
    creada = gestion.crear_usuario(admin, datos(sedes))

    evento = Bitacora.objects.get(accion=Bitacora.Accion.CREAR, entidad="usuarios.Usuario")
    assert evento.entidad_id == str(creada.pk)
    assert evento.usuario == admin
    assert CLAVE not in str(evento.datos)
    assert "password" not in str(evento.datos)


def test_rn3_la_sede_es_obligatoria_y_debe_existir(admin, sedes):
    with pytest.raises(ValidationError) as error:
        gestion.crear_usuario(admin, datos(sedes, sede_id=999_999))

    assert "sede_id" in error.value.message_dict


def test_el_nombre_es_obligatorio(admin, sedes):
    with pytest.raises(ValidationError) as error:
        gestion.crear_usuario(admin, datos(sedes, nombre="   "))

    assert "nombre" in error.value.message_dict


@pytest.mark.parametrize("nombre_usuario", ["ab", "con espacio", "tildé", "x" * 41])
def test_el_nombre_de_usuario_respeta_el_formato(admin, sedes, nombre_usuario):
    with pytest.raises(ValidationError) as error:
        gestion.crear_usuario(admin, datos(sedes, nombre_usuario=nombre_usuario))

    assert "nombre_usuario" in error.value.message_dict


def test_el_correo_debe_tener_formato_valido(admin, sedes):
    with pytest.raises(ValidationError) as error:
        gestion.crear_usuario(admin, datos(sedes, correo="no-es-correo"))

    assert "correo" in error.value.message_dict


# --- CA-2 y RN-2 contraseña ---------------------------------------------------------------


def test_ca2_confirmacion_distinta_no_crea_la_cuenta(admin, sedes):
    with pytest.raises(ValidationError) as error:
        gestion.crear_usuario(admin, datos(sedes, password_confirmacion="Otra2026clave"))

    assert "password_confirmacion" in error.value.message_dict
    assert not Usuario.objects.filter(correo="andrea.perez@amerseguros.com").exists()


@pytest.mark.parametrize(
    "password",
    [
        "Corta1",  # menos de 8
        "SoloLetrasLargas",  # sin números
        "1234567890",  # sin letras (y común)
        "password1",  # común
    ],
)
def test_rn2_politica_de_contrasena(admin, sedes, password):
    with pytest.raises(ValidationError) as error:
        gestion.crear_usuario(
            admin, datos(sedes, password=password, password_confirmacion=password)
        )

    assert "password" in error.value.message_dict
    assert not Usuario.objects.filter(correo="andrea.perez@amerseguros.com").exists()


def test_rn2_el_validador_acepta_letras_y_numeros():
    LetrasYNumerosValidator().validate("abc12345")
    assert "letras y números" in LetrasYNumerosValidator().get_help_text()


def test_rn1_hu001_la_contrasena_se_guarda_con_hash(admin, sedes):
    creada = gestion.crear_usuario(admin, datos(sedes))

    assert creada.password.startswith("argon2$")
    assert CLAVE not in creada.password


# --- CA-3 unicidad --------------------------------------------------------------------------


def test_ca3_correo_repetido_sin_distinguir_mayusculas(admin, sedes):
    gestion.crear_usuario(admin, datos(sedes))

    with pytest.raises(ReglaDeNegocio) as error:
        gestion.crear_usuario(
            admin, datos(sedes, correo="ANDREA.PEREZ@amerseguros.com", nombre_usuario="otra")
        )

    assert error.value.codigo == "correo_duplicado"
    assert error.value.campo == "correo"


def test_ca3_nombre_de_usuario_repetido(admin, sedes):
    gestion.crear_usuario(admin, datos(sedes))

    with pytest.raises(ReglaDeNegocio) as error:
        gestion.crear_usuario(
            admin, datos(sedes, correo="otra@amerseguros.com", nombre_usuario="ANDREA.PEREZ")
        )

    assert error.value.codigo == "usuario_duplicado"
    assert error.value.campo == "nombre_usuario"


def test_ca3_editar_conservando_sus_propios_valores_no_es_repetido(admin, sedes):
    creada = gestion.crear_usuario(admin, datos(sedes))

    editada = gestion.editar_usuario(admin, creada.pk, datos(sedes, nombre="Andrea P. Pérez"))

    assert editada.nombre == "Andrea P. Pérez"


def test_ca3_editar_con_el_correo_de_otra_cuenta(admin, sedes):
    creada = gestion.crear_usuario(admin, datos(sedes))

    with pytest.raises(ReglaDeNegocio) as error:
        gestion.editar_usuario(admin, creada.pk, datos(sedes, correo=admin.correo))

    assert error.value.campo == "correo"


# --- CA-4 listado y filtro ----------------------------------------------------------------


def test_ca4_filtra_por_perfil(admin, sedes, crear_usuario):
    crear_usuario(correo="a@amerseguros.com", nombre="Ana", rol=Usuario.Rol.ASESOR)
    crear_usuario(correo="c@amerseguros.com", nombre="Cata", rol=Usuario.Rol.COBROS)

    asesores = gestion.listar_usuarios(rol=Usuario.Rol.ASESOR)

    assert [u.nombre for u in asesores] == ["Ana"]


def test_ca4_busca_por_nombre_sin_acentos_correo_o_usuario(admin, sedes, crear_usuario):
    crear_usuario(correo="jose@amerseguros.com", nombre="José Núñez", nombre_usuario="jnunez")

    assert [u.nombre for u in gestion.listar_usuarios("jose nunez")] == ["José Núñez"]
    assert [u.nombre for u in gestion.listar_usuarios("JNUNEZ")] == ["José Núñez"]
    assert [u.nombre for u in gestion.listar_usuarios("jose@amer")] == ["José Núñez"]
    assert gestion.listar_usuarios("   ").count() == 2


def test_listado_filtra_por_estado(admin, sedes, usuario_inactivo):
    inactivos = gestion.listar_usuarios(estado=Usuario.Estado.INACTIVO)

    assert [u.correo for u in inactivos] == [usuario_inactivo.correo]


# --- edición ---------------------------------------------------------------------------------


def test_editar_cambia_sede_y_perfil_y_conserva_la_contrasena(admin, sedes):
    creada = gestion.crear_usuario(admin, datos(sedes))

    editada = gestion.editar_usuario(
        admin,
        creada.pk,
        datos(
            sedes,
            sede_id=sedes["Duitama"].pk,
            rol=Usuario.Rol.COBROS,
            password="",
            password_confirmacion="",
        ),
    )

    assert editada.sede == sedes["Duitama"]
    assert editada.rol == Usuario.Rol.COBROS
    assert editada.check_password(CLAVE)
    evento = Bitacora.objects.get(accion=Bitacora.Accion.EDITAR, entidad="usuarios.Usuario")
    assert evento.datos["antes"]["sede"] == "Tunja"
    assert evento.datos["despues"]["sede"] == "Duitama"
    assert evento.datos["cambio_password"] is False


def test_editar_con_contrasena_nueva_aplica_la_politica(admin, sedes):
    creada = gestion.crear_usuario(admin, datos(sedes))

    with pytest.raises(ValidationError) as error:
        gestion.editar_usuario(
            admin, creada.pk, datos(sedes, password="debil", password_confirmacion="debil")
        )
    assert "password" in error.value.message_dict

    with pytest.raises(ValidationError) as error:
        gestion.editar_usuario(
            admin, creada.pk, datos(sedes, password="Nueva2026x", password_confirmacion="x")
        )
    assert "password_confirmacion" in error.value.message_dict

    editada = gestion.editar_usuario(
        admin, creada.pk, datos(sedes, password="Nueva2026x", password_confirmacion="Nueva2026x")
    )
    assert editada.check_password("Nueva2026x")


def test_editar_una_cuenta_inexistente(admin, sedes):
    with pytest.raises(Usuario.DoesNotExist):
        gestion.editar_usuario(admin, 999_999, datos(sedes))


# --- CA-5 desactivación ---------------------------------------------------------------------


def test_ca5_desactivar_impide_el_ingreso_y_revoca_sesiones(admin, sedes):
    creada = gestion.crear_usuario(admin, datos(sedes))
    _, sesion = emitir_token(creada)

    gestion.cambiar_estado(admin, creada.pk, activo=False)

    sesion.refresh_from_db()
    assert sesion.esta_revocada
    with pytest.raises(ReglaDeNegocio) as error:
        autenticar(creada.correo, CLAVE)
    assert error.value.codigo == "cuenta_inactiva"
    # Se conserva la cuenta y su historial.
    assert Usuario.objects.filter(pk=creada.pk).exists()
    assert Bitacora.objects.filter(entidad_id=str(creada.pk)).count() == 2


def test_ca5_reactivar_permite_el_ingreso(admin, sedes):
    creada = gestion.crear_usuario(admin, datos(sedes, activo=False))

    gestion.cambiar_estado(admin, creada.pk, activo=True)

    assert autenticar(creada.correo, CLAVE) == creada


def test_cambiar_al_mismo_estado_no_registra_evento(admin, sedes):
    creada = gestion.crear_usuario(admin, datos(sedes))

    gestion.cambiar_estado(admin, creada.pk, activo=True)

    assert not Bitacora.objects.filter(accion=Bitacora.Accion.CAMBIAR_ESTADO).exists()
    assert SesionToken.objects.count() == 0


# --- CA-6 último administrador ---------------------------------------------------------------


def test_ca6_no_desactiva_al_unico_administrador_activo(admin):
    with pytest.raises(ReglaDeNegocio) as error:
        gestion.cambiar_estado(admin, admin.pk, activo=False)

    assert error.value.codigo == "ultimo_administrador"
    admin.refresh_from_db()
    assert admin.esta_activo


def test_ca6_no_cambia_de_perfil_al_unico_administrador_activo(admin, sedes):
    cambio = datos(
        sedes,
        nombre=admin.nombre,
        correo=admin.correo,
        nombre_usuario=admin.nombre_usuario,
        rol=Usuario.Rol.ASESOR,
        password="",
    )

    with pytest.raises(ReglaDeNegocio) as error:
        gestion.editar_usuario(admin, admin.pk, cambio)

    assert error.value.codigo == "ultimo_administrador"
    assert error.value.campo == "rol"


def test_ca6_un_administrador_inactivo_no_cuenta(admin, crear_usuario):
    crear_usuario(
        correo="otra.admin@amerseguros.com",
        rol=Usuario.Rol.ADMINISTRADOR,
        estado=Usuario.Estado.INACTIVO,
    )

    with pytest.raises(ReglaDeNegocio):
        gestion.cambiar_estado(admin, admin.pk, activo=False)


def test_ca6_con_otro_administrador_activo_si_se_puede(admin, crear_usuario):
    crear_usuario(correo="otra.admin@amerseguros.com", rol=Usuario.Rol.ADMINISTRADOR)

    gestion.cambiar_estado(admin, admin.pk, activo=False)

    admin.refresh_from_db()
    assert not admin.esta_activo


def test_hu047_varios_perfiles_o_todos_menos_uno(crear_usuario, cliente_de):
    admin = crear_usuario()
    crear_usuario(correo="a1@amerseguros.com", nombre="Ana Asesora", rol=Usuario.Rol.ASESOR)
    crear_usuario(correo="c1@amerseguros.com", nombre="Ciro Cobros", rol=Usuario.Rol.COBROS)
    roles = {Usuario.Rol.ASESOR, Usuario.Rol.COBROS}
    assert {u.rol for u in gestion.listar_usuarios(rol=list(roles))} == roles
    sin_admin = gestion.listar_usuarios(rol_excluir=[Usuario.Rol.ADMINISTRADOR])
    assert Usuario.Rol.ADMINISTRADOR not in {u.rol for u in sin_admin}

    api = cliente_de(admin)
    r = api.get("/api/usuarios?rol=Asesor%20comercial&rol=Cobros")
    assert r.status_code == 200 and len(r.json()) == 2
    assert api.get("/api/usuarios?rol=Nadie").status_code == 422
