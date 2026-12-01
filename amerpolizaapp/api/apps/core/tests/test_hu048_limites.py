"""HU-048: datos fuera de rango → 422 entendible, nunca 500; límites comunes."""

import logging
from datetime import date, timedelta

import pytest
from django.apps import apps
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.core.limites import (
    MENSAJE_ANIO,
    MENSAJE_FUTURA,
    ajustar_normalizados,
    es_columna_normalizada,
    fecha_razonable,
    recortar,
    validar_anio_razonable,
    validar_no_futura,
)
from apps.usuarios.models import normalizar_correo
from config.api import MENSAJE_FUERA_DE_RANGO

# --- CA-1: manejador global -------------------------------------------------------------------


@pytest.fixture
def cliente(settings, cliente_api):
    settings.ROOT_URLCONF = "apps.core.tests.api_de_prueba"
    return cliente_api


@pytest.mark.parametrize(
    "ruta",
    ["/api/errores/dato-largo", "/api/errores/desborde", "/api/errores/decimal",
     "/api/errores/decimal-explicito"],
)  # fmt: skip
def test_hu048_ca1_dato_fuera_de_rango_responde_422_entendible(cliente, ruta, caplog):
    with caplog.at_level(logging.WARNING, logger="config.api"):
        respuesta = cliente.get(ruta)

    assert respuesta.status_code == 422
    assert respuesta.json() == {
        "codigo": "entrada_invalida",
        "mensaje": MENSAJE_FUERA_DE_RANGO,
        "campo": None,
    }
    assert any(ruta in r.getMessage() for r in caplog.records)


def test_hu048_ca1_ni_la_respuesta_ni_el_log_llevan_el_valor_enviado(cliente, caplog):
    with caplog.at_level(logging.DEBUG):
        respuesta = cliente.get("/api/errores/dato-largo")

    assert "DOC-SINTETICO" not in respuesta.content.decode()
    assert "character varying" not in respuesta.content.decode()
    assert not any("DOC-SINTETICO" in r.getMessage() for r in caplog.records)


# --- CA-9: fechas razonables ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("fecha", "esperado"),
    [
        (None, True),
        (date(1900, 1, 1), True),
        (date(2100, 12, 31), True),
        (date(1899, 12, 31), False),
        (date(2101, 1, 1), False),
        (date(1, 1, 1), False),
        (date(9999, 12, 31), False),
    ],
)
def test_hu048_ca9_anio_razonable(fecha, esperado):
    assert fecha_razonable(fecha) is esperado
    if esperado:
        validar_anio_razonable(fecha)
    else:
        with pytest.raises(ValidationError, match=MENSAJE_ANIO):
            validar_anio_razonable(fecha)


def test_hu048_ca9_no_futura():
    hoy = timezone.localdate()
    validar_no_futura(None)
    validar_no_futura(hoy)
    with pytest.raises(ValidationError, match=MENSAJE_FUTURA):
        validar_no_futura(hoy + timedelta(days=1))


# --- CA-5: columnas normalizadas --------------------------------------------------------------


def test_hu048_recortar():
    assert recortar("abc", 5) == "abc"
    assert recortar("abcdef", 4) == "abcd"
    assert recortar("abcdef", 4, marca="…") == "abc…"
    assert recortar(None, 4) == ""


# Texto que se alarga al normalizarse: «ß» → «ss» (y es letra, así que sobrevive a los filtros de
# documento que sólo dejan [0-9a-z]).
EXPANSIVO = "ß"

# Modelos con columnas normalizadas que no las derivan en `_normalizar_campos()`/`_normalizar()`:
# el servicio que las escribe ya las recorta (se prueba aparte).
SIN_METODO = {"usuarios.IntentoIngreso", "usuarios.ControlIngreso"}


def _modelos_con_normalizadas():
    for modelo in apps.get_models():
        campos = [c for c in modelo._meta.concrete_fields if es_columna_normalizada(c)]
        if campos:
            yield pytest.param(modelo, campos, id=modelo._meta.label)


@pytest.mark.parametrize(("modelo", "normalizadas"), list(_modelos_con_normalizadas()))
def test_hu048_ca5_ninguna_columna_normalizada_pasa_de_su_ancho(modelo, normalizadas):
    """Cada texto de origen al máximo de su columna y con caracteres que se alargan: la columna
    normalizada sigue cabiendo (en PostgreSQL, si no, el `INSERT` falla con `DataError`)."""
    if modelo._meta.label in SIN_METODO:
        pytest.skip("Se rellena en el servicio con normalizar_correo (ver la prueba siguiente)")
    instancia = modelo()
    for campo in modelo._meta.concrete_fields:
        if campo in normalizadas or campo.is_relation or not getattr(campo, "max_length", None):
            continue
        if campo.get_internal_type() in ("CharField", "TextField", "EmailField"):
            setattr(instancia, campo.attname, EXPANSIVO * campo.max_length)
    normalizar = getattr(instancia, "_normalizar_campos", None) or instancia._normalizar
    normalizar()
    for campo in normalizadas:
        valor = getattr(instancia, campo.attname)
        assert valor, f"{campo.name} quedó vacío: la prueba no ejercita la normalización"
        assert len(valor) <= campo.max_length, campo.name


def test_hu048_ca5_ajustar_normalizados_no_toca_lo_que_cabe():
    from apps.sedes.models import Sede

    sede = Sede(nombre="Duitama", ciudad="Duitama")
    sede.nombre_normalizado = "duitama"
    ajustar_normalizados(sede)
    assert sede.nombre_normalizado == "duitama"


def test_hu048_ca5_el_correo_normalizado_cabe_en_su_columna():
    # «İ».lower() son dos caracteres: 254 se volverían 508.
    assert len(normalizar_correo("İ" * 254)) == 254
    assert normalizar_correo("  Ana@Ejemplo.TEST ") == "ana@ejemplo.test"
