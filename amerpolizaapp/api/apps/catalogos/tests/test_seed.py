"""Semilla de los catálogos (design.md D10)."""

from decimal import Decimal
from io import StringIO

import pytest
from django.core.management import call_command

from apps.catalogos import seed
from apps.catalogos.models import Aseguradora, ComisionRamo, Ramo
from apps.catalogos.nit import normalizar_nit
from apps.catalogos.seed import ASEGURADORAS, RAMOS
from apps.catalogos.tests.lineas import Linea


@pytest.fixture(autouse=True)
def seed_permitido(monkeypatch, settings):
    settings.DEBUG = False
    monkeypatch.setenv("AMER_PERMITIR_SEED", "1")


def _sin_polizas():
    """Como hace `seed --limpiar` (orden inverso): las pólizas se borran antes que los catálogos
    que usan (`PROTECT`)."""
    from apps.polizas import seed as polizas

    polizas.limpiar(StringIO())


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
    _sin_polizas()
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


# --- ramos (HU-005 D12) -------------------------------------------------------------------


def test_siembra_los_diez_ramos_del_prototipo(db):
    salida = _seed()

    assert Ramo.objects.filter(activo=True).count() == 10
    assert "catalogos: ramos creados 10" in salida


@pytest.mark.parametrize(("principal", "subramo", "nit", "mas", "iva"), RAMOS)
def test_cada_ramo_tiene_su_principal_y_su_mas_n(db, principal, subramo, nit, mas, iva):
    _seed()

    ramo = Ramo.objects.get(ramo_principal__nombre=principal, subramo=subramo)
    comisiones = list(ramo.comisiones.all())
    assert comisiones[0].aseguradora.nit == nit
    assert len(comisiones) - 1 == min(mas, 9)
    assert ramo.calcular_iva_gastos is iva


def test_los_ramos_no_se_duplican(db):
    _seed()
    total = ComisionRamo.objects.count()

    salida = _seed()

    assert Ramo.objects.count() == 10
    assert ComisionRamo.objects.count() == total
    assert "ramos creados 0 · actualizados 10" in salida


def test_limpiar_borra_los_ramos_y_respeta_aseguradoras_con_ramos_propios(db, usuario_admin):
    from apps.catalogos import services

    _seed()
    _sin_polizas()
    allianz = Aseguradora.objects.get(nit="860.026.182-5")
    services.crear_ramo(
        usuario_admin,
        {
            "ramo_principal": Linea.SALUD,
            "subramo": "Propio",
            "comisiones": [{"aseguradora_id": allianz.pk, "pct": "10"}],
        },
    )

    seed.limpiar(StringIO())

    assert list(Ramo.objects.values_list("subramo", flat=True)) == ["Propio"]
    assert list(Aseguradora.objects.all()) == [allianz]


def test_hu015_vida_no_aplica_iva_y_berkley_tiene_retenciones(db):
    seed.sembrar(StringIO())

    assert not Ramo.objects.filter(ramo_principal__nombre=Linea.VIDA, aplica_iva=True).exists()
    assert Ramo.objects.filter(aplica_iva=True).exists()
    berkley = Aseguradora.objects.get(nit="900.814.916-1")
    assert (berkley.pct_retencion, berkley.pct_retencion_iva, berkley.pct_retencion_ica) == (
        Decimal("11.00"),
        Decimal("15.00"),
        Decimal("0.97"),
    )
