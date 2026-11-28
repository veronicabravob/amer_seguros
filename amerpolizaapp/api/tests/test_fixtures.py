"""Las fixtures compartidas de `conftest.py` funcionan como prometen."""

from conftest import ClienteApi


def test_cliente_admin_tiene_sesion_de_administrador(cliente_admin):
    respuesta = cliente_admin.get("/api/auth/me")

    assert respuesta.status_code == 200
    assert respuesta.json()["rol"] == "Administrador"


def test_cliente_asesor_tiene_sesion_de_asesor(cliente_asesor):
    respuesta = cliente_asesor.get("/api/auth/me")

    assert respuesta.status_code == 200
    assert respuesta.json()["correo"] == "carlos.rincon@amerseguros.com"
    assert respuesta.json()["rol"] == "Asesor comercial"


def test_admin_y_asesor_conviven_en_la_misma_prueba(cliente_admin, cliente_asesor):
    assert cliente_admin.get("/api/auth/me").json()["rol"] == "Administrador"
    assert cliente_asesor.get("/api/auth/me").json()["rol"] == "Asesor comercial"


def test_usuario_admin_es_el_mismo_que_usuario(usuario, usuario_admin):
    assert usuario is usuario_admin


def test_cliente_de_sirve_para_cualquier_rol(crear_usuario, cliente_de):
    cobros = crear_usuario(correo="julian.castro@amerseguros.com", rol="Cobros")

    respuesta = cliente_de(cobros).get("/api/auth/me")

    assert respuesta.json()["rol"] == "Cobros"


def test_el_cliente_envia_el_encabezado_y_json_por_defecto(cliente_admin):
    respuesta = cliente_admin.post("/api/auth/logout")
    peticion = respuesta.wsgi_request

    assert respuesta.status_code == 200
    assert peticion.headers["X-AMER-Solicitud"] == "1"
    assert peticion.content_type == "application/json"


def test_un_dict_viaja_como_json(db):
    cliente = ClienteApi()

    respuesta = cliente.post("/api/auth/login", {"correo": "nadie@x.co", "password": "x" * 8})

    assert respuesta.status_code == 401
