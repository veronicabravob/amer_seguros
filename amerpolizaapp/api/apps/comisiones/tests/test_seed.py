"""Semilla de vendedores (HU-017 design D8)."""

from decimal import Decimal
from io import StringIO

import pytest
from django.core.management import call_command

from apps.comisiones import seed, vendedores
from apps.comisiones.models import Vendedor
from apps.polizas import seed as polizas_seed
from apps.polizas.models import Poliza
from apps.usuarios.models import Usuario


@pytest.fixture(autouse=True)
def seed_permitido(monkeypatch, settings):
    settings.DEBUG = False
    monkeypatch.setenv("AMER_PERMITIR_SEED", "1")


def _seed(*args):
    salida = StringIO()
    call_command("seed", *args, stdout=salida)
    return salida.getvalue()


def test_hu017_siembra_los_vendedores_y_enlaza_las_cuentas(db):
    salida = _seed()

    assert f"comisiones: vendedores creados {len(seed.VENDEDORES)}" in salida
    carlos = Usuario.objects.get(correo="carlos.rincon@amerseguros.com")
    assert carlos.vendedor.nombre == "Carlos Rincón"
    assert carlos.vendedor.sede.nombre == "Tunja"
    assert Vendedor.objects.filter(activo=False).count() == 1
    agencia = Vendedor.objects.get(es_agencia=True)
    assert agencia.tipo_persona == Vendedor.TipoPersona.JURIDICA
    jair = Vendedor.objects.get(nombre="Jair Alexis Suescún Rojas")
    assert vendedores.pct_para_anio(jair, 2) == Decimal("8")


def test_hu017_las_polizas_de_la_semilla_tienen_el_vendedor_de_su_asesor(db):
    _seed()

    for poliza in Poliza.objects.select_related("vendedor", "asesor"):
        assert poliza.vendedor is not None
        assert poliza.vendedor.usuario == poliza.asesor
        # HU-018: la semilla congela la comisión del vendedor.
        assert poliza.vendedor_base == poliza.vendedor.base_comision
        assert poliza.vendedor_valor_comision > 0


def test_hu017_es_idempotente_y_limpiar_borra_los_vendedores(db):
    _seed()
    salida = _seed()
    assert "comisiones: vendedores creados 0" in salida
    assert Vendedor.objects.count() == len(seed.VENDEDORES)

    # `limpiar` de las pólizas y de los vendedores, en el orden del comando (pólizas primero).
    # No se usa `seed --limpiar` completo: borra usuarios y, en esta app (que corre antes que
    # `apps/core`), toparía con la tabla del modelo de prueba `CosaAuditada` aún sin crear.
    salida = StringIO()
    polizas_seed.limpiar(salida)
    seed.limpiar(salida)
    assert f"comisiones: registros borrados {len(seed.VENDEDORES)}" in salida.getvalue()
    assert not Vendedor.objects.exists()


def test_hu017_la_cuenta_se_suelta_de_otro_vendedor(db, crear_vendedor):
    _seed()
    carlos = Usuario.objects.get(correo="carlos.rincon@amerseguros.com")
    propio = carlos.vendedor
    propio.usuario = None
    propio.save()
    otro = crear_vendedor("Otro", usuario=carlos)

    _seed()

    otro.refresh_from_db()
    assert otro.usuario is None
    assert Usuario.objects.get(pk=carlos.pk).vendedor.nombre == "Carlos Rincón"


def test_hu017_omite_vendedores_sin_sede(db):
    salida = StringIO()
    seed.sembrar(salida)

    assert f"omitidos {len(seed.VENDEDORES)}" in salida.getvalue()
