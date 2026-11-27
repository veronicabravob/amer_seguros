"""Formato del documento por tipo (HU-009 RN-1, design D2)."""

import pytest
from django.core.exceptions import ValidationError

from apps.catalogos.nit import MENSAJE_DV
from apps.clientes.documentos import (
    MENSAJE_CC,
    MENSAJE_CE,
    MENSAJE_OBLIGATORIO,
    MENSAJE_PASAPORTE,
    MENSAJE_TIPO,
    normalizar_documento,
)


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("79512334", "79.512.334"),
        ("79.512.334", "79.512.334"),
        (" 1 010 555 201 ", "1.010.555.201"),
        ("12345", "12.345"),
    ],
)
def test_hu009_cedula_se_guarda_con_puntos(texto, esperado):
    assert normalizar_documento("C.C.", texto) == esperado


@pytest.mark.parametrize("texto", ["1234", "12345678901", "79a12334", "0123456"])
def test_hu009_cedula_con_formato_invalido(texto):
    with pytest.raises(ValidationError) as error:
        normalizar_documento("C.C.", texto)

    assert error.value.messages == [MENSAJE_CC]


def test_hu009_nit_exige_digito_de_verificacion():
    assert normalizar_documento("NIT", "8004512232") == "800.451.223-2"
    with pytest.raises(ValidationError) as error:
        normalizar_documento("NIT", "800.451.223-1")
    assert error.value.messages == [MENSAJE_DV]


def test_hu009_cedula_de_extranjeria_y_pasaporte_alfanumericos_en_mayusculas():
    assert normalizar_documento("C.E.", "ce-98 765") == "CE98765"
    assert normalizar_documento("Pasaporte", "ab123456") == "AB123456"
    with pytest.raises(ValidationError) as error:
        normalizar_documento("C.E.", "x1")
    assert error.value.messages == [MENSAJE_CE]
    with pytest.raises(ValidationError) as error:
        normalizar_documento("Pasaporte", "ñ1234")
    assert error.value.messages == [MENSAJE_PASAPORTE]


@pytest.mark.parametrize("texto", ["", "   ", None])
def test_hu009_ca3_documento_vacio_es_obligatorio(texto):
    with pytest.raises(ValidationError) as error:
        normalizar_documento("C.C.", texto)

    assert error.value.messages == [MENSAJE_OBLIGATORIO]


def test_tipo_de_documento_desconocido():
    with pytest.raises(ValidationError) as error:
        normalizar_documento("RUT", "123456")

    assert error.value.messages == [MENSAJE_TIPO]
