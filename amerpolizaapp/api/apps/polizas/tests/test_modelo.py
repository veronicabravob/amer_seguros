"""HU-012 design D1: reglas del modelo `Poliza` y su `QuerySet`."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.db.models import ProtectedError

from apps.polizas.models import Poliza

from .conftest import HOY


def test_numero_normalizado_y_espacios(crear_poliza):
    poliza = crear_poliza(numero="  AUT-4451   08 ")
    assert poliza.numero == "AUT-4451 08"
    assert poliza.numero_normalizado == "aut-4451 08"
    assert str(poliza) == "AUT-4451 08"


def test_str_sin_numero():
    assert str(Poliza(pk=7)) == "Póliza #7"


def test_hu013_rn1_expedicion_por_defecto_8_dias_antes_del_inicio(crear_poliza):
    poliza = crear_poliza(inicio=0, fecha_expedicion=None)
    assert poliza.fecha_expedicion == HOY - timedelta(days=8)


def test_hu014_ca4_fin_igual_o_anterior_al_inicio_se_rechaza(crear_poliza):
    with pytest.raises(ValidationError) as error:
        crear_poliza(inicio=0, fin=0)
    assert error.value.message_dict["fecha_fin"] == ["La fecha de fin debe ser posterior al inicio"]


def test_hu051_expedicion_posterior_al_inicio_se_acepta(crear_poliza):
    """HU-051 (ajuste 06-dic): la regla HU-014 RN-2 se retiró."""
    poliza = crear_poliza(inicio=0, fecha_expedicion=HOY + timedelta(days=5))
    assert poliza.fecha_expedicion == HOY + timedelta(days=5)


@pytest.mark.parametrize("prima", [Decimal("0"), Decimal("-1")])
def test_hu015_ca7_prima_neta_cero_o_negativa_se_rechaza(crear_poliza, prima):
    with pytest.raises(ValidationError) as error:
        crear_poliza(prima_neta=prima)
    assert "prima_neta" in error.value.message_dict


def test_valores_monetarios_negativos_se_rechazan(crear_poliza):
    with pytest.raises(ValidationError) as error:
        crear_poliza(valor_asegurado=Decimal("-5"))
    assert "valor_asegurado" in error.value.message_dict


def test_hu014_rn1_numero_unico_por_aseguradora_sin_mayusculas(crear_poliza, crear_aseguradora):
    primera = crear_poliza(numero="ABC-1")
    with pytest.raises(ValidationError) as error:
        crear_poliza(numero="abc-1", aseguradora=primera.aseguradora)
    assert "Ya existe una póliza con este número en la aseguradora" in str(error.value)
    otra = crear_aseguradora(nombre="Otra", nit="860.004.875-6")
    assert crear_poliza(numero="ABC-1", aseguradora=otra).pk


def test_asegurado_efectivo_es_el_tomador_si_no_hay_otro(crear_poliza, crear_cliente_poliza):
    sola = crear_poliza()
    assert sola.asegurado_efectivo == sola.cliente
    otro = crear_cliente_poliza(nombre="Asegurado Aparte SAS")
    con_otro = crear_poliza(asegurado=otro)
    assert con_otro.asegurado_efectivo == otro


def test_de_cliente_incluye_tomador_y_asegurado(crear_poliza, crear_cliente_poliza):
    cliente = crear_cliente_poliza()
    como_tomador = crear_poliza(cliente=cliente)
    como_asegurado = crear_poliza(asegurado=cliente)
    crear_poliza()
    assert set(Poliza.objects.de_cliente(cliente)) == {como_tomador, como_asegurado}


def test_en_vigor_excluye_vencidas_canceladas_y_renovadas(crear_poliza):
    vigente = crear_poliza(fin=100)
    por_vencer = crear_poliza(fin=0)
    crear_poliza(inicio=-100, fin=-1)
    crear_poliza(estado=Poliza.Estado.CANCELADA)
    crear_poliza(estado=Poliza.Estado.RENOVADA)
    assert set(Poliza.objects.en_vigor(HOY)) == {vigente, por_vencer}


def test_en_vigor_sin_fecha_usa_hoy(crear_poliza, hoy_fijo):
    vigente = crear_poliza(fin=10)
    assert list(Poliza.objects.en_vigor()) == [vigente]


def test_un_catalogo_con_polizas_no_se_borra_en_cascada(crear_poliza):
    poliza = crear_poliza()
    with pytest.raises(ProtectedError):
        poliza.ramo.delete()
