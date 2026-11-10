"""Semilla de los catálogos simples (HU-006)."""

from io import StringIO

import pytest
from django.core.management import call_command

from apps.parametros.models import Cobertura, EstadoSiniestro, MotivoPoliza, TipoAfiliacion


@pytest.fixture(autouse=True)
def seed_permitido(monkeypatch, settings):
    settings.DEBUG = False
    monkeypatch.setenv("AMER_PERMITIR_SEED", "1")


def _seed(*args):
    salida = StringIO()
    call_command("seed", *args, stdout=salida)
    return salida.getvalue()


def test_siembra_los_cuatro_catalogos_del_prototipo(db):
    salida = _seed()

    assert Cobertura.objects.count() == 10
    assert MotivoPoliza.objects.count() == 6
    assert EstadoSiniestro.objects.count() == 4
    assert TipoAfiliacion.objects.count() == 5
    assert "parametros · coberturas: creados 10" in salida
    assert MotivoPoliza.objects.get(nombre="Cambio de asesor").no_renovacion is True
    assert EstadoSiniestro.objects.get(nombre="Pagado").color == "#0E9F6E"


def test_es_idempotente_y_reactiva(db):
    _seed()
    Cobertura.objects.filter(nombre="Responsabilidad civil").update(activo=False)

    salida = _seed()

    assert Cobertura.objects.count() == 10
    assert Cobertura.objects.get(nombre="Responsabilidad civil").activo is True
    assert "actualizados 10" in salida


def test_limpiar_borra_solo_los_de_demostracion(db):
    _seed()
    Cobertura.objects.create(nombre="Propia del usuario")

    salida = _seed("--limpiar")

    assert "parametros: registros borrados 25" in salida
    assert Cobertura.objects.filter(nombre="Propia del usuario").exists()
    assert Cobertura.objects.count() == 11
