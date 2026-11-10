"""Semilla de los catálogos (design.md D10)."""

from io import StringIO

import pytest
from django.core.management import call_command

from apps.catalogos import seed
from apps.catalogos.models import Aseguradora
from apps.catalogos.nit import normalizar_nit
from apps.catalogos.seed import ASEGURADORAS


@pytest.fixture(autouse=True)
def seed_permitido(monkeypatch, settings):
    settings.DEBUG = False
    monkeypatch.setenv("AMER_PERMITIR_SEED", "1")


def _seed(*args):
    salida = StringIO()
    call_command("seed", *args, stdout=salida)
    return salida.getvalue()


def test_siembra_las_diez_aseguradoras_del_prototipo(db):
    salida = _seed()

    assert Aseguradora.objects.filter(activa=True).count() == 10
    assert "catalogos: aseguradoras creadas 10" in salida


def test_los_nit_de_la_semilla_son_validos_y_ya_normalizados():
    for _, nit, _, _ in ASEGURADORAS:
        assert normalizar_nit(nit) == nit


def test_dos_corridas_no_duplican(db):
    _seed()
    salida = _seed()

    assert Aseguradora.objects.count() == 10
    assert "actualizadas 10" in salida


def test_limpiar_borra_solo_las_aseguradoras_de_demostracion(db, crear_aseguradora):
    # Se llama al módulo directamente: `seed --limpiar` borra además los usuarios, y eso
    # se prueba en apps/core/tests/test_seed.py.
    _seed()
    propia = crear_aseguradora(nombre="No es de demostración")
    salida = StringIO()

    seed.limpiar(salida)

    assert list(Aseguradora.objects.all()) == [propia]
    assert "catalogos: registros borrados 10" in salida.getvalue()


def test_sembrar_repone_los_datos_cambiados(db):
    _seed()
    Aseguradora.objects.filter(nit="860.026.182-5").update(nombre="Cambiada", activa=False)

    _seed()

    allianz = Aseguradora.objects.get(nit="860.026.182-5")
    assert allianz.nombre == "Allianz Seguros"
    assert allianz.activa is True
