"""Semilla de clientes (HU-008)."""

from io import StringIO

import pytest
from django.core.management import call_command

from apps.catalogos.nit import normalizar_nit
from apps.clientes import seed
from apps.clientes.models import Cliente
from apps.clientes.services import Filtros, listar_clientes


@pytest.fixture(autouse=True)
def seed_permitido(monkeypatch, settings):
    settings.DEBUG = False
    monkeypatch.setenv("AMER_PERMITIR_SEED", "1")


def _seed(*args):
    salida = StringIO()
    call_command("seed", *args, stdout=salida)
    return salida.getvalue()


def test_crea_los_12_clientes_del_prototipo(db):
    salida = _seed()

    assert Cliente.objects.count() == 12
    assert "clientes: creados 12" in salida
    pagina = listar_clientes(Filtros())
    assert pagina.resultados[0].nombre == "Andina Construcciones SAS"
    assert pagina.conteos == {"todos": 12, "Cliente": 9, "Prospecto": 2, "Inactivo": 1}


def test_los_nit_de_la_semilla_tienen_dv_valido(db):
    _seed()

    for nit in Cliente.objects.filter(tipo_documento="NIT").values_list("documento", flat=True):
        assert normalizar_nit(nit) == nit


def test_es_idempotente(db):
    _seed()
    Cliente.objects.filter(documento="79.512.334").update(telefono="000")

    salida = _seed()

    assert Cliente.objects.count() == 12
    assert "actualizados 12" in salida
    assert Cliente.objects.get(documento="79.512.334").telefono == "+57 310 200 1102"


def test_limpiar_borra_y_vuelve_a_sembrar(db):
    # Se llama al módulo directamente: `seed --limpiar` borra además los usuarios, y eso
    # revisa tablas de modelos que sólo existen en las pruebas de otras apps.
    _seed()
    # Como `seed --limpiar` (orden inverso): las pólizas antes que sus clientes (`PROTECT`).
    from apps.polizas import seed as polizas

    polizas.limpiar(StringIO())
    salida = StringIO()

    seed.limpiar(salida)

    assert "clientes: registros borrados 12" in salida.getvalue()
    assert Cliente.objects.count() == 0
    seed.sembrar(StringIO())
    assert Cliente.objects.count() == 12
