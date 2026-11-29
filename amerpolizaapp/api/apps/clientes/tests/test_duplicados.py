"""HU-040 — reglas puras para reconocer clientes duplicados (datos inventados)."""

import pytest

from apps.clientes.duplicados import (
    documento_en_nombre,
    documento_plausible,
    limpiar_nombre,
    nombre_clave,
    parece_celular,
    tiene_sobrante,
    un_error_de_digitacion,
)


@pytest.mark.parametrize(
    ("crudo", "limpio"),
    [
        ("- ANA PRUEBA", "ANA PRUEBA"),
        ("  -  ANA   PRUEBA  ", "ANA PRUEBA"),
        (". ANA PRUEBA", "ANA PRUEBA"),
        ("* ANA PRUEBA -", "ANA PRUEBA"),
        ("--ANA PRUEBA,", "ANA PRUEBA"),
        ("ANA PRUEBA .", "ANA PRUEBA"),
        ("ACME S.A.S.", "ACME S.A.S."),  # el punto final de una sigla se respeta
        ("ANA-MARIA PRUEBA", "ANA-MARIA PRUEBA"),  # el guion interno también
        ("", ""),
        (None, ""),
    ],
)
def test_limpiar_nombre(crudo, limpio):
    assert limpiar_nombre(crudo) == limpio


def test_tiene_sobrante():
    assert tiene_sobrante("- ANA PRUEBA")
    assert not tiene_sobrante("ANA  PRUEBA")
    assert not tiene_sobrante("ACME S.A.S.")


def test_nombre_clave_compara_sin_mayusculas_acentos_ni_siglas():
    assert nombre_clave("- Ana María", "Prueba Ñuñez") == "ana maria prueba nunez"
    assert nombre_clave("ANA", "- PRUEBA") == nombre_clave("Ana Prueba")  # cada parte se limpia
    assert nombre_clave("ACME S.A.S.") == nombre_clave("ACME S A S") == nombre_clave("Acme SAS")
    assert nombre_clave("ACME SAS 900.123.456-7") == "acme sas"
    assert nombre_clave("J.L. Ingeniería") == nombre_clave("JL INGENIERIA") == "jl ingenieria"
    assert nombre_clave(None, "") == ""


def test_documento_en_nombre():
    assert documento_en_nombre("ACME SAS 900.123.456-7") == "900.123.456-7"
    assert documento_en_nombre("ACME SAS") == ""
    assert documento_en_nombre("CONSORCIO VIAL 2026") == ""  # un año no es un documento


@pytest.mark.parametrize(
    ("documento", "telefonos", "plausible"),
    [
        ("52.111.222", (), True),
        ("1052333444", (), True),
        ("12345", (), True),
        ("", (), False),
        ("1234", (), False),  # muy corto
        ("01234567", (), False),  # cero inicial
        ("12345678901", (), False),  # muy largo
        ("3001234567", (), False),  # parece un celular
        ("AB123456", (), False),  # con letras no es una cédula
        ("52111222", ("52111222",), False),  # es el teléfono
        ("6012345", ("+57 6012345",), False),  # el fijo con el indicativo
        ("52111222", ("3001234567",), True),
        ("9990011", ("3119990011",), True),  # un sufijo del celular no es el celular
    ],
)
def test_documento_plausible(documento, telefonos, plausible):
    assert documento_plausible(documento, telefonos) is plausible


def test_parece_celular():
    assert parece_celular("3.119.990.011")
    assert not parece_celular("1052333444")


@pytest.mark.parametrize(
    ("a", "b", "error"),
    [
        ("41.235.765", "41235675", True),  # dos vecinos intercambiados
        ("52111222", "52111223", True),  # un dígito
        ("52111222", "52111222", False),  # iguales
        ("52111222", "25111222", True),  # los dos primeros intercambiados
        ("52111222", "52112221", False),  # dos dígitos no vecinos
        ("52111222", "5211122", False),  # distinta longitud
        ("", "52111222", False),
        ("12345678", "87654321", False),
    ],
)
def test_un_error_de_digitacion(a, b, error):
    assert un_error_de_digitacion(a, b) is error
