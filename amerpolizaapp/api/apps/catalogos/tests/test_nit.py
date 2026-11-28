"""HU-004 RN-1 — formato, normalización y dígito de verificación del NIT."""

import pytest
from django.core.exceptions import ValidationError

from apps.catalogos.nit import MENSAJE_DV, MENSAJE_FORMATO, digito_verificacion, normalizar_nit

# NIT públicos de aseguradoras del prototipo: todos con DV correcto.
NITS_DEL_PROTOTIPO = [
    "860.026.182-5",
    "860.002.184-6",
    "900.814.916-1",
    "891.700.037-9",
    "860.002.503-2",
]


@pytest.mark.parametrize("nit", NITS_DEL_PROTOTIPO)
def test_hu004_rn1_los_nit_del_prototipo_tienen_dv_valido(nit):
    base, dv = nit.replace(".", "").split("-")

    assert digito_verificacion(base) == int(dv)


def test_dv_cuando_el_residuo_es_cero_o_uno_es_el_propio_residuo():
    assert digito_verificacion("000000015") == 0  # residuo 0
    assert digito_verificacion("000000004") == 1  # residuo 1


def test_dv_cuando_el_residuo_es_mayor_que_uno_es_once_menos_el_residuo():
    assert digito_verificacion("000000001") == 8  # 1 × 3 = 3 → 11 − 3
    assert digito_verificacion("900123456") == 8


@pytest.mark.parametrize(
    "entrada",
    ["900.123.456-8", "900123456-8", "9001234568", " 900.123.456 - 8 ", "900 123 456-8"],
)
def test_hu004_rn1_acepta_el_nit_con_o_sin_puntos_y_lo_normaliza(entrada):
    assert normalizar_nit(entrada) == "900.123.456-8"


@pytest.mark.parametrize(
    "entrada",
    ["", "900.123.456", "90012345-6", "9001234567-8", "900.123.456-87", "ABC.123.456-7", "123"],
)
def test_hu004_rn1_rechaza_un_nit_mal_formado(entrada):
    with pytest.raises(ValidationError) as error:
        normalizar_nit(entrada)

    assert error.value.messages == [MENSAJE_FORMATO]


def test_hu004_rn1_rechaza_un_dv_incorrecto():
    with pytest.raises(ValidationError) as error:
        normalizar_nit("900.123.456-7")

    assert error.value.messages == [MENSAJE_DV]
