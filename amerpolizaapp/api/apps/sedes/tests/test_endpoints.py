"""Contrato HTTP de `/api/sedes` (HU-007)."""

import pytest

from apps.sedes.models import Sede

URL = "/api/sedes"


def cuerpo(nombre="Tunja", **extra):
    return {
        "nombre": nombre,
        "correo": "tunja@amerseguros.com",
        "telefono": "+57 (608) 700 1002",
        "direccion": "Cll 20 # 11-15",
        "ciudad": "Tunja",
        "es_principal": False,
        **extra,
    }


@pytest.fixture
def sede(cliente_admin):
    r = cliente_admin.post(URL, cuerpo("Arcabuco"))
    assert r.status_code == 201, r.content
    return r.json()


def test_sin_sesion_responde_401(cliente_api, db):
    assert cliente_api.get(URL).status_code == 401


def test_ca1_crear_responde_201_con_cero_usuarios(cliente_admin):
    r = cliente_admin.post(URL, cuerpo())

    assert r.status_code == 201
    datos = r.json()
    assert datos["nombre"] == "Tunja"
    assert datos["usuarios"] == 0
    assert datos["es_principal"] is True  # es la primera
    assert set(datos) == {
        "id",
        "nombre",
        "correo",
        "telefono",
        "direccion",
        "ciudad",
        "es_principal",
        "usuarios",
        "creado_en",
    }


def test_no_acepta_el_conteo_de_usuarios_en_la_entrada(cliente_admin):
    r = cliente_admin.post(URL, cuerpo(usuarios=99))

    assert r.json()["usuarios"] == 0


def test_listar_lo_puede_cualquier_rol_con_sesion(cliente_asesor, usuario_asesor, db):
    tunja = Sede.objects.create(
        nombre="Tunja",
        correo="t@a.co",
        telefono="1",
        direccion="x",
        ciudad="Tunja",
        es_principal=True,
    )
    usuario_asesor.sede = tunja
    usuario_asesor.save()

    r = cliente_asesor.get(URL)

    assert r.status_code == 200
    # Carlos Rincón (el asesor de las fixtures) es de Tunja.
    assert r.json()[0]["usuarios"] == 1


@pytest.mark.parametrize("metodo", ["post", "put", "patch", "delete"])
def test_solo_el_administrador_escribe(cliente_asesor, metodo, db):
    sede = Sede.objects.create(
        nombre="Tunja", correo="t@a.co", telefono="1", direccion="x", ciudad="Tunja"
    )
    rutas = {
        "post": URL,
        "put": f"{URL}/{sede.pk}",
        "patch": f"{URL}/{sede.pk}/principal",
        "delete": f"{URL}/{sede.pk}",
    }

    r = getattr(cliente_asesor, metodo)(rutas[metodo], cuerpo())

    assert r.status_code == 403
    assert r.json()["codigo"] == "sin_permiso"


def test_ca3_correo_invalido_responde_422_con_el_campo(cliente_admin):
    r = cliente_admin.post(URL, cuerpo(correo="no-es-correo"))

    assert r.status_code == 422
    assert r.json()["codigo"] == "entrada_invalida"
    assert r.json()["campo"] == "correo"
    assert not Sede.objects.exists()


def test_rn2_nombre_repetido_responde_409_con_el_campo(cliente_admin, sede):
    r = cliente_admin.post(URL, cuerpo("ARCABUCO"))

    assert r.status_code == 409
    assert r.json() == {
        "codigo": "nombre_duplicado",
        "mensaje": "Ya existe una sede con ese nombre",
        "campo": "nombre",
    }


def test_editar_responde_200(cliente_admin, sede):
    r = cliente_admin.put(f"{URL}/{sede['id']}", cuerpo("Arcabuco", es_principal=True))

    assert r.status_code == 200
    assert r.json()["ciudad"] == "Tunja"


def test_editar_una_sede_que_no_existe_responde_404(cliente_admin, db):
    r = cliente_admin.put(f"{URL}/999", cuerpo())

    assert r.status_code == 404
    assert r.json()["codigo"] == "no_encontrado"


def test_rn1_desmarcar_la_principal_responde_409(cliente_admin, sede):
    r = cliente_admin.put(f"{URL}/{sede['id']}", cuerpo("Arcabuco", es_principal=False))

    assert r.status_code == 409
    assert r.json()["codigo"] == "sede_principal_requerida"


def test_ca2_patch_principal_traslada_la_marca(cliente_admin, sede):
    otra = cliente_admin.post(URL, cuerpo("Sogamoso")).json()

    r = cliente_admin.patch(f"{URL}/{otra['id']}/principal")

    assert r.status_code == 200
    assert r.json()["es_principal"] is True
    marcas = {s["nombre"]: s["es_principal"] for s in cliente_admin.get(URL).json()}
    assert marcas == {"Arcabuco": False, "Sogamoso": True}


def test_ca4_eliminar_con_usuarios_responde_409_con_el_conteo(cliente_admin, crear_usuario, sede):
    otra = cliente_admin.post(URL, cuerpo("Sogamoso")).json()
    crear_usuario(correo="x@amerseguros.com", sede="Sogamoso")

    r = cliente_admin.delete(f"{URL}/{otra['id']}")

    assert r.status_code == 409
    assert r.json()["codigo"] == "sede_con_usuarios"
    assert "1 usuario" in r.json()["mensaje"]


def test_eliminar_sin_usuarios_responde_204(cliente_admin, sede):
    otra = cliente_admin.post(URL, cuerpo("Sogamoso")).json()

    r = cliente_admin.delete(f"{URL}/{otra['id']}")

    assert r.status_code == 204
    assert [s["nombre"] for s in cliente_admin.get(URL).json()] == ["Arcabuco"]


def test_ca5_buscar_por_ciudad_sin_acentos(cliente_admin, sede):
    cliente_admin.post(URL, cuerpo("Centro", ciudad="Bogotá"))

    r = cliente_admin.get(URL, {"q": "bogota"})

    assert [s["nombre"] for s in r.json()] == ["Centro"]
