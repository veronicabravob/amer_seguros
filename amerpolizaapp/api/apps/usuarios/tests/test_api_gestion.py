"""HU-019 — contrato HTTP de `/api/usuarios`."""

import json

import pytest

from apps.usuarios.models import Usuario

URL = "/api/usuarios"
CLAVE = "Clave2026segura"


@pytest.fixture
def tunja(crear_sede, usuario_admin):
    usuario_admin.sede = crear_sede("Duitama")
    usuario_admin.save()
    return crear_sede("Tunja")


def cuerpo(sede, **extra):
    return {
        "nombre": "Andrea Pérez",
        "correo": "andrea.perez@amerseguros.com",
        "nombre_usuario": "andrea.perez",
        "telefono": "",
        "rol": "Asesor comercial",
        "sede_id": sede.pk,
        "password": CLAVE,
        "password_confirmacion": CLAVE,
        # HU-041: un Asesor comercial se crea con el documento de su vendedor.
        "vendedor_documento": "1000000001",
        **extra,
    }


def test_sin_sesion_responde_401(cliente_api, db):
    assert cliente_api.get(URL).status_code == 401


@pytest.mark.parametrize("metodo", ["get", "post"])
def test_un_asesor_recibe_403(cliente_asesor, metodo, tunja):
    r = getattr(cliente_asesor, metodo)(URL, cuerpo(tunja) if metodo == "post" else None)

    assert r.status_code == 403
    assert r.json()["codigo"] == "sin_permiso"


def test_ca1_alta_responde_201_sin_contrasena(cliente_admin, tunja):
    r = cliente_admin.post(URL, cuerpo(tunja))

    assert r.status_code == 201, r.content
    datos = r.json()
    assert datos["estado"] == "Activo"
    assert datos["activo"] is True
    assert datos["sede"] == "Tunja"
    assert datos["sede_id"] == tunja.pk
    assert datos["nombre_usuario"] == "andrea.perez"
    texto = json.dumps(datos)
    assert "password" not in texto
    assert CLAVE not in texto
    assert "argon2" not in texto


def test_ca1_la_cuenta_creada_aparece_en_el_listado_y_puede_ingresar(
    cliente_admin, cliente_api, tunja
):
    cliente_admin.post(URL, cuerpo(tunja))

    nombres = [u["nombre"] for u in cliente_admin.get(URL).json()]
    assert "Andrea Pérez" in nombres
    ingreso = cliente_api.post(
        "/api/auth/login", {"correo": "andrea.perez@amerseguros.com", "password": CLAVE}
    )
    assert ingreso.status_code == 200
    assert ingreso.json()["usuario"]["sede"] == "Tunja"


def test_ca2_confirmacion_distinta_responde_422_con_el_campo(cliente_admin, tunja):
    r = cliente_admin.post(URL, cuerpo(tunja, password_confirmacion="Otra2026clave"))

    assert r.status_code == 422
    assert r.json()["campo"] == "password_confirmacion"
    assert not Usuario.objects.filter(correo="andrea.perez@amerseguros.com").exists()


def test_rn2_contrasena_debil_responde_422_con_el_campo(cliente_admin, tunja):
    r = cliente_admin.post(
        URL, cuerpo(tunja, password="soloLetras", password_confirmacion="soloLetras")
    )

    assert r.status_code == 422
    assert r.json()["campo"] == "password"


@pytest.mark.parametrize(
    ("cambio", "campo", "codigo"),
    [
        ({"nombre_usuario": "otro"}, "correo", "correo_duplicado"),
        ({"correo": "otro@amerseguros.com"}, "nombre_usuario", "usuario_duplicado"),
    ],
)
def test_ca3_repetido_responde_409_indicando_cual(cliente_admin, tunja, cambio, campo, codigo):
    cliente_admin.post(URL, cuerpo(tunja))

    r = cliente_admin.post(URL, cuerpo(tunja, **cambio))

    assert r.status_code == 409
    assert r.json()["campo"] == campo
    assert r.json()["codigo"] == codigo


def test_rol_desconocido_responde_422(cliente_admin, tunja):
    assert cliente_admin.post(URL, cuerpo(tunja, rol="Gerente")).status_code == 422


def test_sede_inexistente_responde_422(cliente_admin, tunja):
    r = cliente_admin.post(URL, cuerpo(tunja, sede_id=999_999))

    assert r.status_code == 422
    assert r.json()["campo"] == "sede_id"


def test_ca4_filtro_por_perfil(cliente_admin, crear_usuario, tunja):
    crear_usuario(correo="a@amerseguros.com", nombre="Ana", rol=Usuario.Rol.ASESOR)
    crear_usuario(correo="c@amerseguros.com", nombre="Cata", rol=Usuario.Rol.COBROS)

    r = cliente_admin.get(URL, {"rol": "Asesor comercial"})

    assert r.status_code == 200
    assert {u["rol"] for u in r.json()} == {"Asesor comercial"}
    assert [u["nombre"] for u in r.json()] == ["Ana"]


def test_ca4_filtro_con_perfil_desconocido_responde_422(cliente_admin, db):
    assert cliente_admin.get(URL, {"rol": "Gerente"}).status_code == 422


def test_detalle_y_404(cliente_admin, usuario_admin):
    assert cliente_admin.get(f"{URL}/{usuario_admin.pk}").json()["correo"] == usuario_admin.correo
    assert cliente_admin.get(f"{URL}/999999").status_code == 404


def test_editar_responde_200(cliente_admin, tunja):
    creada = cliente_admin.post(URL, cuerpo(tunja)).json()

    r = cliente_admin.put(
        f"{URL}/{creada['id']}",
        cuerpo(tunja, nombre="Andrea P.", password=None, password_confirmacion=None),
    )

    assert r.status_code == 200, r.content
    assert r.json()["nombre"] == "Andrea P."


def test_ca5_desactivar_y_luego_no_puede_ingresar(cliente_admin, cliente_api, tunja):
    creada = cliente_admin.post(URL, cuerpo(tunja)).json()

    r = cliente_admin.patch(f"{URL}/{creada['id']}/estado", {"activo": False})

    assert r.status_code == 200
    assert r.json()["estado"] == "Inactivo"
    ingreso = cliente_api.post(
        "/api/auth/login", {"correo": "andrea.perez@amerseguros.com", "password": CLAVE}
    )
    assert ingreso.status_code == 403
    assert ingreso.json()["codigo"] == "cuenta_inactiva"


def test_ca5_la_sesion_abierta_deja_de_valer(cliente_admin, cliente_de, tunja):
    creada = cliente_admin.post(URL, cuerpo(tunja)).json()
    andrea = Usuario.objects.get(pk=creada["id"])
    cliente_andrea = cliente_de(andrea, password=CLAVE)

    cliente_admin.patch(f"{URL}/{creada['id']}/estado", {"activo": False})

    assert cliente_andrea.get("/api/auth/me").status_code == 401


def test_ca6_desactivar_al_ultimo_administrador_responde_409(cliente_admin, usuario_admin):
    r = cliente_admin.patch(f"{URL}/{usuario_admin.pk}/estado", {"activo": False})

    assert r.status_code == 409
    assert r.json()["codigo"] == "ultimo_administrador"
    usuario_admin.refresh_from_db()
    assert usuario_admin.esta_activo
