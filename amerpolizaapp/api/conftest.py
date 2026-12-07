"""Fixtures comunes de las pruebas del backend.

Para probar endpoints protegidos, usa los clientes ya autenticados::

    def test_admin_crea_aseguradora(cliente_admin):
        r = cliente_admin.post("/api/aseguradoras/", {"nombre": "Sura"})  # JSON por defecto
        assert r.status_code == 201

    def test_asesor_no_puede(cliente_asesor):
        assert cliente_asesor.post("/api/aseguradoras/", {}).status_code == 403

Y para otro usuario cualquiera: `cliente_de(crear_usuario(correo=..., rol=...))`.
"""

import itertools
import json
from decimal import Decimal

import pytest
from django.test import Client

from apps.core.busqueda import normalizar
from apps.sedes.models import Sede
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


def sede_por_nombre(sede):
    """`Sede` tal cual, o la sede existente con ese nombre (sin mayúsculas ni acentos).

    Si no existe ninguna sede con ese nombre devuelve `None`: las fixtures no crean sedes por
    su cuenta para no alterar las pruebas de HU-007 (la primera sede creada queda principal).
    """
    if sede is None or isinstance(sede, Sede):
        return sede
    return Sede.objects.filter(nombre_normalizado=normalizar(sede)).first()


@pytest.fixture
def crear_sede(db):
    """Fábrica de sedes: `crear_sede("Tunja")` devuelve la existente o crea una mínima.

    La primera sede que se crea queda principal (RN-1 de HU-007).
    """

    def _crear(nombre="Duitama", **extra):
        existente = sede_por_nombre(nombre)
        if existente is not None:
            return existente
        datos = {
            "correo": f"{normalizar(nombre).replace(' ', '')}@amerseguros.com",
            "telefono": "+57 (608) 700 1000",
            "direccion": "Cra 1 # 2-3",
            "ciudad": nombre,
            "es_principal": not Sede.objects.exists(),
            **extra,
        }
        return Sede.objects.create(nombre=nombre, **datos)

    return _crear


@pytest.fixture
def crear_usuario(db):
    """Fábrica de usuarios. `sede` admite una `Sede` o su nombre (ver `sede_por_nombre`)."""

    def _crear(correo="laura.gomez@amerseguros.com", password=PASSWORD, **extra):
        extra.setdefault("nombre", "Laura Gómez")
        extra.setdefault("rol", Usuario.Rol.ADMINISTRADOR)
        extra["sede"] = sede_por_nombre(extra.get("sede", "Duitama"))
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
        rol=Usuario.Rol.TECNICO,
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
def usuario_tecnico(crear_usuario):
    """Sofía Téllez, Técnico de la sede Tunja (HU-049: opera clientes, pólizas y catálogos)."""
    return crear_usuario(
        correo="sofia.tellez@amerseguros.com",
        nombre="Sofía Téllez",
        rol=Usuario.Rol.TECNICO,
        sede="Tunja",
    )


@pytest.fixture
def asesor_con_propias(monkeypatch):
    """El Asesor comercial con los derechos previos a HU-049 (crear y editar sus pólizas).

    HU-049 dejó al asesor sólo en consulta, pero el alcance «Propias» sigue soportado por la
    matriz (`apps.usuarios.permisos`). Las pruebas del alcance lo usan con esta matriz simulada.
    """
    from apps.usuarios import permisos

    asesor, propias, todas = permisos.ASESOR, permisos.Alcance.PROPIAS, permisos.Alcance.TODAS
    for accion, nivel in (
        ("clientes.crear", todas),
        ("clientes.editar", todas),
        ("polizas.crear", todas),
        ("polizas.editar", propias),
    ):
        monkeypatch.setitem(permisos.MATRIZ, accion, {**permisos.MATRIZ[accion], asesor: nivel})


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


@pytest.fixture
def cliente_tecnico(cliente_de, usuario_tecnico):
    return cliente_de(usuario_tecnico)


@pytest.fixture
def crear_vendedor(db, crear_sede):
    """Fábrica de vendedores (HU-017). Con `usuario`, lo enlaza y toma su nombre y su sede.

    `crear_vendedor(usuario=asesor)`, `crear_vendedor("Agencia X", pct_comision=Decimal("30"))`.
    """
    from apps.comisiones.models import Vendedor

    documentos = itertools.count(1)

    def _crear(nombre=None, usuario=None, **extra):
        extra.setdefault("documento", f"10{next(documentos):08d}")
        sede = extra.pop("sede", None)
        if sede is None:
            sede = (
                usuario.sede if usuario is not None and usuario.sede_id else crear_sede("Duitama")
            )
        extra.setdefault("pct_comision", Decimal("10"))
        nombre = nombre or (usuario.nombre if usuario is not None else "Vendedor de Prueba")
        return Vendedor.objects.create(nombre=nombre, usuario=usuario, sede=sede, **extra)

    return _crear
