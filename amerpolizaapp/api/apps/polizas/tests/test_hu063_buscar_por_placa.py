"""HU-063: buscar pólizas por placa (en el riesgo o en un vehículo de una colectiva)."""

from decimal import Decimal

import pytest

from apps.polizas import services
from apps.polizas.models import Poliza, RiesgoPoliza, texto_sin_separadores

from .conftest import HOY

pytestmark = pytest.mark.usefixtures("hoy_fijo")


@pytest.fixture
def autos(crear_poliza):
    colectiva = crear_poliza(numero="COL-1")
    for placa in ("XYZ987", "XYZ988"):
        RiesgoPoliza.objects.create(
            poliza=colectiva,
            fecha_ingreso=HOY,
            placa=placa,
            nombre_asegurado="Asegurado de prueba",
            numero_identificacion="1000000",
            prima_neta=Decimal("100000"),
        )
    return {
        "individual": crear_poliza(numero="AUT-1", riesgo="ABC-123 Mazda 3"),
        "otra_placa": crear_poliza(numero="AUT-2", riesgo="DEF456"),
        "hogar": crear_poliza(numero="HOG-1", riesgo="Apartamento calle 10"),
        "colectiva": colectiva,
    }


def numeros(q):
    return [p.numero for p in services.buscar_texto(Poliza.objects.order_by("numero"), q)]


def test_hu063_normaliza_sin_espacios_guiones_ni_mayusculas():
    assert texto_sin_separadores(" abc - 123 Mazdá ") == "abc123mazda"
    assert texto_sin_separadores(None) == ""


def test_hu063_el_riesgo_normalizado_se_guarda_con_la_poliza(autos):
    assert autos["individual"].riesgo_normalizado == "abc123mazda3"


@pytest.mark.parametrize("q", ["ABC123", "abc 123", "abc-123", "Abc123"])
def test_hu063_ca1_encuentra_la_placa_del_riesgo_como_se_escriba(autos, q):
    assert numeros(q) == ["AUT-1"]


def test_hu063_ca2_encuentra_la_colectiva_por_la_placa_de_un_vehiculo_sin_repetirla(autos):
    assert numeros("xyz-98") == ["COL-1"]
    assert numeros("XYZ988") == ["COL-1"]


def test_hu063_ca3_sigue_buscando_por_numero_y_cliente(autos):
    assert numeros("AUT-2") == ["AUT-2"]
    assert "HOG-1" in numeros(autos["hogar"].cliente.nombre)


def test_hu063_con_menos_de_tres_letras_o_digitos_no_busca_por_placa(autos):
    assert "AUT-1" not in numeros("c1")
