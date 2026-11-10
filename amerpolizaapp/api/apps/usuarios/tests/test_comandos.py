"""Tarea 4.8 — el comando `purgar_sesiones`.

Las pruebas del `seed` (tarea 4.7) viven ahora con el orquestador, en
`apps/core/tests/test_seed.py`.
"""

from datetime import timedelta
from io import StringIO

from django.core.management import call_command
from django.utils import timezone

from apps.usuarios import services
from apps.usuarios.models import SesionToken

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


def test_informa_cuantas_borro(usuario):
    _, sesion = services.emitir_token(usuario)
    SesionToken.objects.filter(pk=sesion.pk).update(ultimo_uso=timezone.now() - timedelta(days=40))
    salida = StringIO()

    call_command("purgar_sesiones", stdout=salida)

    assert "Sesiones borradas: 1" in salida.getvalue()
