"""HU-046 — una fila con fechas absurdas no se importa y no tumba la importación."""

from datetime import date, datetime

from apps.importacion import cartera, polizas
from apps.importacion.contexto import ERROR
from apps.polizas import cuotas, vigencia

from .test_mapeos import _fila_poliza

HOY = date(2026, 6, 1)


def test_hu046_fila_con_anio_absurdo_queda_rechazada_con_mensaje():
    mapeo = polizas.mapear(_fila_poliza(**{"fecha fin": datetime(2207, 1, 1)}), hoy=HOY)

    assert not mapeo.valido
    [aviso] = mapeo.avisos
    assert aviso.nivel == ERROR
    assert aviso.motivo == vigencia.MENSAJE_ANIO_FUERA_DE_RANGO
    assert aviso.valor == date(2207, 1, 1)


def test_hu046_fila_con_vigencia_de_decadas_queda_rechazada():
    mapeo = polizas.mapear(_fila_poliza(**{"fecha fin": datetime(2060, 1, 1)}), hoy=HOY)

    assert not mapeo.valido
    assert mapeo.avisos[0].motivo == vigencia.MENSAJE_VIGENCIA_DEMASIADO_LARGA


def test_hu046_fila_normal_sigue_entrando():
    assert polizas.mapear(_fila_poliza(), hoy=HOY).valido


def test_hu046_cartera_no_acepta_planes_de_mas_de_120_cuotas():
    assert cartera._numero_de_pago("3/12") == (3, 12)
    assert cartera._numero_de_pago(f"1/{cuotas.MAX_CUOTAS}") == (1, cuotas.MAX_CUOTAS)
    assert cartera._numero_de_pago(f"1/{cuotas.MAX_CUOTAS + 1}") is None
