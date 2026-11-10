"""Fixtures comunes de las pruebas del backend.

Para probar endpoints protegidos, usa los clientes ya autenticados::

    def test_admin_crea_aseguradora(cliente_admin):
        r = cliente_admin.post("/api/aseguradoras/", {"nombre": "Sura"})  # JSON por defecto
        assert r.status_code == 201

    def test_asesor_no_puede(cliente_asesor):
        assert cliente_asesor.post("/api/aseguradoras/", {}).status_code == 403

Y para otro usuario cualquiera: `cliente_de(crear_usuario(correo=..., rol=...))`.
"""

import json

import pytest
from django.test import Client

from apps.usuarios.models import Usuario

PASSWORD = "Amer2026*demo"

# Encabezado que el API exige en métodos no seguros con cookie (protección CSRF).
ENCABEZADOS_API = {"HTTP_X_AMER_SOLICITUD": "1"}


class ClienteApi(Client):
    """`django.test.Client` pensado para el API.

    - Envía siempre `X-AMER-Solicitud: 1`.
    - En POST/PUT/PATCH/DELETE el `content_type` por defecto es `application/json`, así
      que basta con pasar un `dict` como `data` (Django lo serializa).
    """

    def __init__(self, *args, **defaults):
        super().__init__(*args, **{**ENCABEZADOS_API, **defaults})

    def post(self, path, data=None, content_type="application/json", **extra):
        return super().post(path, data, content_type=content_type, **extra)

    def put(self, path, data="", content_type="application/json", **extra):
        return super().put(path, data, content_type=content_type, **extra)

    def patch(self, path, data="", content_type="application/json", **extra):
        return super().patch(path, data, content_type=content_type, **extra)

    def delete(self, path, data="", content_type="application/json", **extra):
        return super().delete(path, data, content_type=content_type, **extra)


@pytest.fixture
def crear_usuario(db):
    def _crear(correo="laura.gomez@amerseguros.com", password=PASSWORD, **extra):
        extra.setdefault("nombre", "Laura Gómez")
        extra.setdefault("rol", Usuario.Rol.ADMINISTRADOR)
        extra.setdefault("sede", "Duitama")
        extra.setdefault("estado", Usuario.Estado.ACTIVO)
        return Usuario.objects.create_user(correo=correo, password=password, **extra)

    return _crear


@pytest.fixture
def usuario(crear_usuario):
    return crear_usuario()


@pytest.fixture
def usuario_inactivo(crear_usuario):
    return crear_usuario(
        correo="paula.ruiz@amerseguros.com",
        nombre="Paula Ruiz",
        rol=Usuario.Rol.RECEPCION,
        estado=Usuario.Estado.INACTIVO,
    )


@pytest.fixture
def usuario_admin(usuario):
    """Laura Gómez, Administrador (es el mismo objeto que la fixture `usuario`)."""
    return usuario


@pytest.fixture
def usuario_asesor(crear_usuario):
    """Carlos Rincón, Asesor comercial de la sede Tunja."""
    return crear_usuario(
        correo="carlos.rincon@amerseguros.com",
        nombre="Carlos Rincón",
        rol=Usuario.Rol.ASESOR,
        sede="Tunja",
    )


@pytest.fixture
def cliente_api():
    """`ClienteApi` sin sesión."""
    return ClienteApi()


@pytest.fixture
def cliente_de(db):
    """Fábrica: `cliente_de(usuario, password=PASSWORD)` devuelve un `ClienteApi` con sesión.

    Ingresa por `/api/auth/login`, igual que la SPA, y conserva la cookie de sesión.
    """

    def _cliente(usuario, password=PASSWORD):
        cliente = ClienteApi()
        respuesta = cliente.post(
            "/api/auth/login",
            json.dumps({"correo": usuario.correo, "password": password}),
        )
        assert respuesta.status_code == 200, respuesta.content
        return cliente

    return _cliente


@pytest.fixture
def cliente_admin(cliente_de, usuario_admin):
    return cliente_de(usuario_admin)


@pytest.fixture
def cliente_asesor(cliente_de, usuario_asesor):
    return cliente_de(usuario_asesor)
