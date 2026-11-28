"""Semilla de pólizas (HU-012 design D8)."""

from io import StringIO

import pytest
from django.core.management import call_command

from apps.clientes.models import Cliente
from apps.polizas import seed, services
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


def test_crea_las_12_polizas_con_los_cuatro_chips(db):
    salida = _seed()

    assert "polizas: creadas 12" in salida
    laura = Usuario.objects.get(correo=seed.LAURA)
    pagina = services.listar_polizas(laura, services.Filtros())
    assert pagina.total == 12
    conteos = pagina.conteos
    assert conteos["vigente"] > 0 and conteos["por_vencer"] > 0
    assert conteos["vencida"] > 0 and conteos["nueva"] > 0
    assert any(f["renovacion"] for f in pagina.resultados)


def test_la_liquidacion_es_coherente(db):
    _seed()

    for p in Poliza.objects.select_related("ramo"):
        iva_prima = p.prima_total - p.prima_neta
        assert abs(iva_prima - p.prima_neta * p.pct_iva / 100) <= 1
        assert p.total_pagar == p.prima_neta + p.gastos_expedicion + p.valor_iva
        iva_gastos = p.valor_iva - iva_prima
        esperado = p.gastos_expedicion * p.pct_iva / 100 if p.ramo.calcular_iva_gastos else 0
        assert abs(iva_gastos - esperado) <= 1
        assert abs(p.valor_comision - p.prima_neta * p.pct_comision / 100) <= 1
        assert p.pct_comision > 0


def test_es_idempotente_y_conserva_los_prospectos(db):
    _seed()
    salida = _seed()

    assert "polizas: creadas 0 · actualizadas 12" in salida
    assert Poliza.objects.count() == 12
    assert Cliente.objects.filter(estado=Cliente.Estado.PROSPECTO).count() == 2


def test_las_sedes_son_las_de_los_asesores(db):
    _seed()

    carlos = Usuario.objects.get(correo=seed.CARLOS)
    # Decisión del producto: todo perfil ve las pólizas de todas las sedes.
    assert services.polizas_visibles(carlos).count() == Poliza.objects.count() == 12
    assert Poliza.objects.filter(sede=carlos.sede).count() == 5
    assert set(Poliza.objects.values_list("sede__nombre", flat=True)) == {"Duitama", "Tunja"}


def test_limpiar_borra_las_polizas(db):
    _seed()
    salida = _seed("--limpiar")

    assert "polizas: registros borrados 12" in salida
    assert Poliza.objects.count() == 12  # y se vuelven a sembrar


def test_limpiar_borra_tambien_lo_que_cuelga_de_las_polizas_demo(db):
    """Integración E8 + E9: avisos (`PROTECT`) y bitácora de cobro no bloquean `--limpiar`."""
    from apps.notificaciones.models import Notificacion
    from apps.polizas.models import GestionCobro

    _seed()
    poliza = Poliza.objects.first()
    Notificacion.objects.create(
        tipo=Notificacion.Tipo.COBRO_POR_VENCER,
        cliente=poliza.cliente,
        poliza=poliza,
        asunto="Aviso",
        cuerpo="Cuerpo",
    )
    GestionCobro.objects.create(
        poliza=poliza, canal="llamada", resultado="no_contesta", observacion="Sin respuesta"
    )

    _seed("--limpiar")

    assert Poliza.objects.count() == 12
    assert not Notificacion.objects.exists()
    assert not GestionCobro.objects.exists()


def test_omite_las_polizas_sin_catalogos(db):
    salida = StringIO()
    seed.sembrar(salida)
    assert "omitidas 12" in salida.getvalue()
