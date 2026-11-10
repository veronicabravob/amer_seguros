"""Helper de búsqueda sin mayúsculas ni acentos (HU-007 D4, reutilizado por HU-006)."""

import pytest

from apps.core.busqueda import buscar, normalizar
from apps.core.models import Bitacora


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("Bogotá", "bogota"),
        ("  CÓNYUGE  ", "conyuge"),
        ("Pérdida   total\tpor hurto", "perdida total por hurto"),
        ("Año", "ano"),
        ("", ""),
        (None, ""),
        ("   ", ""),
    ],
)
def test_normalizar(texto, esperado):
    assert normalizar(texto) == esperado


@pytest.fixture
def eventos(db):
    # `Bitacora.resumen` sirve como columna cualquiera para probar el filtro.
    for resumen in ["sogamoso", "tunja", "duitama centro"]:
        Bitacora.objects.create(accion="crear", entidad="x", resumen=resumen)
    return Bitacora.objects.all()


def test_buscar_sin_texto_no_filtra(eventos):
    assert buscar(eventos, "  ", "resumen").count() == 3
    assert buscar(eventos, None, "resumen").count() == 3


def test_buscar_normaliza_el_texto_buscado(eventos):
    resultado = buscar(eventos, "TÚNJA", "resumen")

    assert list(resultado.values_list("resumen", flat=True)) == ["tunja"]


def test_buscar_en_varios_campos_es_un_o(eventos):
    resultado = buscar(eventos, "dui", "entidad", "resumen")

    assert resultado.count() == 1


def test_buscar_exige_campos(eventos):
    with pytest.raises(ValueError):
        buscar(eventos, "x")
