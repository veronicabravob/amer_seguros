"""Tarea 4.8 — el comando `purgar_sesiones`.

Las pruebas del `seed` (tarea 4.7) viven ahora con el orquestador, en
`apps/core/tests/test_seed.py`.
"""

from datetime import timedelta
from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.utils import timezone

from apps.usuarios import services
from apps.usuarios.models import ControlIngreso, IntentoIngreso, SesionToken, Usuario

# --- 4.8 purgar_sesiones ------------------------------------------------------


def test_borra_las_sesiones_revocadas_hace_mucho(usuario):
    _, sesion = services.emitir_token(usuario)
    services.cerrar_sesion(sesion.jti)
    SesionToken.objects.filter(pk=sesion.pk).update(revocado_en=timezone.now() - timedelta(days=40))

    call_command("purgar_sesiones", stdout=StringIO())

    assert not SesionToken.objects.filter(pk=sesion.pk).exists()


def test_borra_las_sesiones_caducadas_hace_mucho(usuario):
    _, sesion = services.emitir_token(usuario)
    SesionToken.objects.filter(pk=sesion.pk).update(ultimo_uso=timezone.now() - timedelta(days=40))

    call_command("purgar_sesiones", stdout=StringIO())

    assert not SesionToken.objects.filter(pk=sesion.pk).exists()


def test_conserva_las_sesiones_recientes(usuario):
    _, viva = services.emitir_token(usuario)
    _, revocada_hoy = services.emitir_token(usuario)
    services.cerrar_sesion(revocada_hoy.jti)

    call_command("purgar_sesiones", stdout=StringIO())

    assert SesionToken.objects.filter(pk=viva.pk).exists()
    assert SesionToken.objects.filter(pk=revocada_hoy.pk).exists()


def test_admite_otro_plazo_de_retencion(usuario):
    _, sesion = services.emitir_token(usuario)
    SesionToken.objects.filter(pk=sesion.pk).update(ultimo_uso=timezone.now() - timedelta(days=3))

    call_command("purgar_sesiones", "--dias", "2", stdout=StringIO())

    assert not SesionToken.objects.filter(pk=sesion.pk).exists()


def test_borra_los_intentos_de_ingreso_viejos_y_conserva_los_recientes(db):
    services.registrar_intento("vieja@amerseguros.com", exito=False)
    services.registrar_intento("reciente@amerseguros.com", exito=False)
    IntentoIngreso.objects.filter(correo_normalizado="vieja@amerseguros.com").update(
        creado_en=timezone.now() - timedelta(days=40)
    )

    call_command("purgar_sesiones", stdout=StringIO())

    restantes = set(IntentoIngreso.objects.values_list("correo_normalizado", flat=True))
    assert restantes == {"reciente@amerseguros.com"}


def test_borra_los_controles_de_ingreso_sin_uso_reciente(db):
    viejo = ControlIngreso.objects.create(correo_normalizado="vieja@amerseguros.com")
    reciente = ControlIngreso.objects.create(correo_normalizado="reciente@amerseguros.com")
    ControlIngreso.objects.filter(pk=viejo.pk).update(
        actualizado_en=timezone.now() - timedelta(days=40)
    )

    call_command("purgar_sesiones", stdout=StringIO())

    assert list(ControlIngreso.objects.values_list("pk", flat=True)) == [reciente.pk]


def test_informa_cuantas_borro(usuario):
    _, sesion = services.emitir_token(usuario)
    SesionToken.objects.filter(pk=sesion.pk).update(ultimo_uso=timezone.now() - timedelta(days=40))
    salida = StringIO()

    call_command("purgar_sesiones", stdout=salida)

    assert "Sesiones borradas: 1" in salida.getvalue()


# --- Despliegue: primer Administrador con `createsuperuser` ---------------------------------


def test_createsuperuser_crea_el_primer_administrador(db, monkeypatch):
    monkeypatch.setenv("DJANGO_SUPERUSER_PASSWORD", "Ficticia2026x")

    call_command(
        "createsuperuser",
        "--noinput",
        "--correo",
        "Admin.Inicial@Ejemplo.test",
        "--nombre",
        "Administración",
        stdout=StringIO(),
    )

    admin = Usuario.objects.get(correo="admin.inicial@ejemplo.test")
    assert admin.rol == Usuario.Rol.ADMINISTRADOR
    assert admin.estado == Usuario.Estado.ACTIVO
    assert admin.is_superuser and admin.check_password("Ficticia2026x")
    assert services.autenticar("ADMIN.inicial@ejemplo.test", "Ficticia2026x") == admin


def test_createsuperuser_no_duplica_un_correo_existente(usuario, monkeypatch):
    monkeypatch.setenv("DJANGO_SUPERUSER_PASSWORD", "Ficticia2026x")

    with pytest.raises(CommandError):
        call_command(
            "createsuperuser",
            "--noinput",
            "--correo",
            usuario.correo.upper(),
            "--nombre",
            "Otro",
            stdout=StringIO(),
            stderr=StringIO(),
        )
