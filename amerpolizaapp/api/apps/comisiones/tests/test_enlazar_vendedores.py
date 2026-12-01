"""HU-041 D6 — `enlazar_vendedores`: comerciales que ya existían sin vendedor."""

from io import StringIO

import pytest
from django.core.management import call_command

from apps.comisiones.models import Vendedor
from apps.usuarios.models import Usuario


@pytest.fixture
def comercial(crear_usuario):
    def _crear(correo, nombre):
        return crear_usuario(correo=correo, nombre=nombre, rol=Usuario.Rol.ASESOR)

    return _crear


def correr(*args):
    salida = StringIO()
    call_command("enlazar_vendedores", *args, stdout=salida)
    return salida.getvalue()


def test_hu041_simula_sin_guardar(usuario_admin, comercial, crear_vendedor):
    cuenta = comercial("ana.ficticia@amerseguros.com", "Ana Ficticia")
    crear_vendedor("Ana Ficticia")

    salida = correr()

    assert "SIMULACIÓN" in salida
    assert "enlaza: Ana Ficticia" in salida
    assert not Vendedor.objects.filter(usuario=cuenta).exists()


def test_hu041_enlaza_por_correo_y_por_nombre_sin_acentos(usuario_admin, comercial, crear_vendedor):
    por_correo = comercial("ana.ficticia@amerseguros.com", "Ana Ficticia")
    por_nombre = comercial("jose.ficticio@amerseguros.com", "José Ficticio")
    v1 = crear_vendedor("Otro Nombre", correo="ana.ficticia@amerseguros.com")
    v2 = crear_vendedor("JOSE FICTICIO")

    salida = correr("--aplicar")

    assert "2 enlazadas" in salida
    v1.refresh_from_db()
    v2.refresh_from_db()
    assert v1.usuario == por_correo
    assert v2.usuario == por_nombre


def test_hu041_deja_pendientes_las_ambiguas_y_sin_coincidencia(
    usuario_admin, comercial, crear_vendedor
):
    comercial("ana.ficticia@amerseguros.com", "Ana Ficticia")
    comercial("luis.ficticio@amerseguros.com", "Luis Ficticio")
    comercial("luis.otro@amerseguros.com", "Luis Ficticio")
    comercial("sin.par@amerseguros.com", "Sin Par")
    crear_vendedor("Ana Ficticia")
    crear_vendedor("Ana Ficticia")
    crear_vendedor("Luis Ficticio")

    salida = correr("--aplicar")

    assert "Varios vendedores coinciden" in salida
    assert "El vendedor coincide también con otra cuenta" in salida
    assert "Ningún vendedor activo sin cuenta" in salida
    assert "0 enlazadas" in salida
    assert not Vendedor.objects.filter(usuario__isnull=False).exists()


def test_hu041_no_toca_vendedores_inactivos_ni_con_cuenta(
    usuario_admin, comercial, crear_vendedor, crear_usuario
):
    cuenta = comercial("ana.ficticia@amerseguros.com", "Ana Ficticia")
    otra = crear_usuario(correo="otra@amerseguros.com", nombre="Otra", rol=Usuario.Rol.COBROS)
    crear_vendedor("Ana Ficticia", activo=False)
    crear_vendedor("Ana Ficticia", usuario=otra)

    correr("--aplicar")

    assert not Vendedor.objects.filter(usuario=cuenta).exists()


def test_hu041_es_seguro_repetirlo(usuario_admin, comercial, crear_vendedor):
    comercial("ana.ficticia@amerseguros.com", "Ana Ficticia")
    crear_vendedor("Ana Ficticia")
    correr("--aplicar")

    salida = correr("--aplicar")

    assert "0 con coincidencia única, 0 pendientes" in salida
