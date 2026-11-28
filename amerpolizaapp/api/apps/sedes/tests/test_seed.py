"""Semilla de sedes (HU-007)."""

from io import StringIO

import pytest
from django.core.management import call_command

from apps.sedes import services
from apps.sedes.models import Sede


@pytest.fixture(autouse=True)
def seed_permitido(monkeypatch, settings):
    settings.DEBUG = False
    monkeypatch.setenv("AMER_PERMITIR_SEED", "1")


def _seed(*args):
    salida = StringIO()
    call_command("seed", *args, stdout=salida)
    return salida.getvalue()


def test_crea_las_tres_sedes_con_duitama_principal(db):
    salida = _seed()

    assert Sede.objects.count() == 3
    assert list(Sede.objects.filter(es_principal=True).values_list("nombre", flat=True)) == [
        "Duitama"
    ]
    assert "sedes: creadas 3" in salida


def test_cuenta_los_usuarios_de_demostracion(db):
    _seed()

    conteo = {s.nombre: s.usuarios for s in services.listar_sedes()}

    assert conteo == {"Duitama": 3, "Tunja": 1, "Sogamoso": 0}


def test_es_idempotente_y_repone_la_principal(db):
    _seed()
    Sede.objects.update(es_principal=False)
    Sede.objects.filter(nombre="Tunja").update(es_principal=True)

    _seed()

    assert Sede.objects.count() == 3
    assert Sede.objects.get(es_principal=True).nombre == "Duitama"


def test_limpiar_borra_y_vuelve_a_sembrar(db):
    _seed()
    Sede.objects.filter(nombre="Tunja").update(telefono="000")

    salida = _seed("--limpiar")

    assert "sedes: registros borrados 3" in salida
    assert Sede.objects.get(nombre="Tunja").telefono == "+57 (608) 700 1002"
