"""Contrato HTTP de `/api/parametros/<catalogo>` (HU-006), parametrizado por catálogo."""

import pytest

from apps.parametros import usos

BASE = "/api/parametros"


@pytest.fixture
def url(catalogo):
    return f"{BASE}/{catalogo[1]}"


@pytest.fixture
def elemento(cliente_admin, url, datos):
    r = cliente_admin.post(url, datos("Alfa"))
    assert r.status_code == 201, r.content
    return r.json()


def test_sin_sesion_responde_401(cliente_api, url, db):
    assert cliente_api.get(url).status_code == 401


def test_ca1_crear_responde_201_con_la_fecha_de_creacion(cliente_admin, url, datos):
    r = cliente_admin.post(url, datos("Nuevo elemento"))

    assert r.status_code == 201
    cuerpo = r.json()
    assert cuerpo["nombre"] == "Nuevo elemento"
    assert cuerpo["activo"] is True
    assert cuerpo["creado_en"]
    assert {"id", "nombre", "activo", "creado_en"} <= set(cuerpo)


def test_listar_lo_puede_cualquier_rol_con_sesion(
    cliente_asesor, cliente_de, usuario_admin, url, datos
):
    cliente_de(usuario_admin).post(url, datos("Alfa"))

    r = cliente_asesor.get(url)

    assert r.status_code == 200
    assert [e["nombre"] for e in r.json()] == ["Alfa"]


@pytest.mark.parametrize("metodo", ["post", "put", "patch", "delete"])
def test_solo_el_administrador_escribe(
    cliente_asesor, cliente_de, usuario_admin, url, datos, metodo
):
    existente = cliente_de(usuario_admin).post(url, datos("Alfa")).json()
    rutas = {
        "post": url,
        "put": f"{url}/{existente['id']}",
        "patch": f"{url}/{existente['id']}/estado",
        "delete": f"{url}/{existente['id']}",
    }
    cuerpo = {"activo": False} if metodo == "patch" else datos("Beta")

    r = getattr(cliente_asesor, metodo)(rutas[metodo], cuerpo)

    assert r.status_code == 403


def test_ca2_nombre_vacio_responde_422_con_el_campo(cliente_admin, url, datos):
    r = cliente_admin.post(url, datos("   "))

    assert r.status_code == 422
    assert r.json()["campo"] == "nombre"


def test_ca2_nombre_repetido_responde_409_con_el_campo(cliente_admin, url, datos, elemento):
    r = cliente_admin.post(url, datos("  ALFA "))

    assert r.status_code == 409
    assert r.json()["codigo"] == "nombre_duplicado"
    assert r.json()["campo"] == "nombre"


def test_ca3_buscar(cliente_admin, url, datos, elemento):
    cliente_admin.post(url, datos("Pérdida total"))

    r = cliente_admin.get(url, {"q": "perdida"})

    assert [e["nombre"] for e in r.json()] == ["Pérdida total"]


def test_editar_responde_200(cliente_admin, url, datos, elemento):
    r = cliente_admin.put(f"{url}/{elemento['id']}", datos("Alfa corregido"))

    assert r.status_code == 200
    assert r.json()["nombre"] == "Alfa corregido"


def test_editar_inexistente_responde_404(cliente_admin, url, datos):
    assert cliente_admin.put(f"{url}/999", datos()).status_code == 404


def test_inactivar_y_filtrar_por_activo(cliente_admin, url, datos, elemento):
    r = cliente_admin.patch(f"{url}/{elemento['id']}/estado", {"activo": False})

    assert r.status_code == 200
    assert r.json()["activo"] is False
    assert cliente_admin.get(url, {"activo": "true"}).json() == []
    assert len(cliente_admin.get(url).json()) == 1


def test_eliminar_sin_usos_responde_204(cliente_admin, url, elemento):
    r = cliente_admin.delete(f"{url}/{elemento['id']}")

    assert r.status_code == 204
    assert cliente_admin.get(url).json() == []


def test_rn3_eliminar_en_uso_responde_409(cliente_admin, url, elemento, catalogo, monkeypatch):
    monkeypatch.setitem(usos.CONTADORES_DE_USO, catalogo[0], [lambda e: 2])

    r = cliente_admin.delete(f"{url}/{elemento['id']}")

    assert r.status_code == 409
    assert r.json()["codigo"] == "en_uso"
    assert len(cliente_admin.get(url).json()) == 1


# --- propios de cada catálogo ---------------------------------------------------------------------


def test_ca4_motivos_por_accion(cliente_admin, db):
    url = f"{BASE}/motivos"
    cliente_admin.post(url, {"nombre": "Vendió el objeto", "cancelacion": True})
    cliente_admin.post(url, {"nombre": "Prórroga", "anexo": True})

    cancelar = cliente_admin.get(url, {"accion": "cancelacion"}).json()
    anexo = cliente_admin.get(url, {"accion": "anexo"}).json()

    assert [m["nombre"] for m in cancelar] == ["Vendió el objeto"]
    assert (
        cancelar[0] | {"cancelacion": True, "no_renovacion": False, "anexo": False} == cancelar[0]
    )
    assert [m["nombre"] for m in anexo] == ["Prórroga"]


def test_motivos_accion_desconocida_responde_422(cliente_admin, db):
    r = cliente_admin.get(f"{BASE}/motivos", {"accion": "borrar"})

    assert r.status_code == 422


def test_motivo_sin_marcas_responde_422(cliente_admin, db):
    r = cliente_admin.post(f"{BASE}/motivos", {"nombre": "Sin acción"})

    assert r.status_code == 422
    assert r.json()["campo"] == "cancelacion"


def test_ca5_estado_con_color(cliente_admin, db):
    r = cliente_admin.post(f"{BASE}/estados-siniestro", {"nombre": "Pagado", "color": "#0e9f6e"})

    assert r.status_code == 201
    assert r.json()["color"] == "#0E9F6E"


def test_rn2_color_invalido_responde_422(cliente_admin, db):
    r = cliente_admin.post(f"{BASE}/estados-siniestro", {"nombre": "Pagado", "color": "verde"})

    assert r.status_code == 422
    assert r.json()["campo"] == "color"
