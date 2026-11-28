"""HU-012 RN-1..RN-3 y design D2/D3: estado, avance y etiqueta de días (funciones puras)."""

from datetime import date, timedelta
from types import SimpleNamespace

import pytest

from apps.polizas import vigencia

HOY = date(2026, 6, 15)


def d(dias: int) -> date:
    return HOY + timedelta(days=dias)


@pytest.mark.parametrize(
    ("dias", "estado"),
    [
        (-365, "Vencida"),
        (-1, "Vencida"),
        (0, "Por vencer"),
        (1, "Por vencer"),
        (30, "Por vencer"),
        (31, "Vigente"),
        (400, "Vigente"),
    ],
)
def test_hu012_rn1_estado_por_fechas(dias, estado):
    assert vigencia.estado_por_fechas(d(dias), HOY) == estado


@pytest.mark.parametrize(
    ("dias", "texto"),
    [
        (-26, "Vencida hace 26 días"),
        (-1, "Vencida hace 1 día"),
        (0, "Vence hoy"),
        (1, "Vence en 1 día"),
        (12, "Vence en 12 días"),
        (30, "Vence en 30 días"),
        (31, "31 días restantes"),
        (245, "245 días restantes"),
    ],
)
def test_hu012_ca1_etiqueta_de_dias(dias, texto):
    assert vigencia.etiqueta_dias(dias) == texto


def test_hu012_rn2_avance_a_mitad_de_vigencia():
    assert vigencia.avance(d(-50), d(50), HOY) == 50


def test_hu012_rn2_avance_acotado_antes_del_inicio_y_despues_del_fin():
    assert vigencia.avance(d(10), d(100), HOY) == 0
    assert vigencia.avance(d(-100), d(-10), HOY) == 100


def test_hu012_rn2_avance_redondeado():
    # 1 de 3 días = 33,3 % → 33; 2 de 3 = 66,7 % → 67.
    assert vigencia.avance(d(-1), d(2), HOY) == 33
    assert vigencia.avance(d(-2), d(1), HOY) == 67


def test_hu012_rn2_vigencia_de_un_solo_dia():
    inicio = HOY
    assert vigencia.avance(inicio, inicio + timedelta(days=1), HOY) == 0
    assert vigencia.avance(inicio, inicio + timedelta(days=1), HOY + timedelta(days=1)) == 100


def test_hu012_rn2_vigencia_sin_dias_no_divide_por_cero():
    assert vigencia.avance(HOY, HOY, HOY) == 100
    assert vigencia.avance(HOY, HOY, HOY - timedelta(days=1)) == 0


def test_hu012_rn3_ano_bisiesto_cuenta_366_dias():
    inicio, fin = date(2028, 1, 1), date(2029, 1, 1)  # 2028 es bisiesto
    assert (fin - inicio).days == 366
    # El 29 de febrero es el día 59 transcurrido: 59 / 366 = 16,1 %.
    assert vigencia.avance(inicio, fin, date(2028, 2, 29)) == 16
    assert vigencia.estado_por_fechas(fin, date(2028, 12, 2)) == "Por vencer"
    assert vigencia.etiqueta_dias((fin - date(2028, 2, 28)).days) == "308 días restantes"


@pytest.mark.parametrize(
    ("expedicion", "renovacion", "nueva"),
    [
        (0, False, True),
        (-30, False, True),
        (-31, False, False),
        (1, False, False),
        (-5, True, False),
        (None, False, False),
    ],
)
def test_hu012_ca5_marca_nueva(expedicion, renovacion, nueva):
    fecha = None if expedicion is None else d(expedicion)
    assert vigencia.es_nueva(fecha, renovacion, HOY) is nueva


def test_calcular_combina_estado_dias_avance_y_etiqueta():
    poliza = SimpleNamespace(estado="Vigente", fecha_inicio=d(-353), fecha_fin=d(12))
    calculo = vigencia.calcular(poliza, HOY)
    assert calculo == vigencia.Vigencia("Por vencer", 12, 97, "Vence en 12 días")


def test_calcular_respeta_el_estado_almacenado_de_cancelada_o_renovada():
    poliza = SimpleNamespace(estado="Cancelada", fecha_inicio=d(-10), fecha_fin=d(5))
    assert vigencia.calcular(poliza, HOY).estado == "Cancelada"
