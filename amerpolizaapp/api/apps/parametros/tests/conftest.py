"""Parametrización común: la misma batería corre contra los cuatro catálogos (HU-006)."""

import pytest

from apps.parametros.models import Cobertura, EstadoSiniestro, MotivoPoliza, TipoAfiliacion

# (modelo, ruta del API, campos propios mínimos válidos)
CATALOGOS = [
    pytest.param((Cobertura, "coberturas", {}), id="coberturas"),
    pytest.param((MotivoPoliza, "motivos", {"cancelacion": True}), id="motivos"),
    pytest.param((EstadoSiniestro, "estados-siniestro", {"color": "#1466D6"}), id="estados"),
    pytest.param((TipoAfiliacion, "tipos-afiliacion", {}), id="afiliacion"),
]


@pytest.fixture(params=CATALOGOS)
def catalogo(request):
    """`(modelo, ruta, extras)` de cada catálogo; las pruebas que la usan corren cuatro veces."""
    return request.param


@pytest.fixture
def datos(catalogo):
    """Fábrica de la entrada válida del catálogo: `datos("Nombre", **cambios)`."""
    _, _, extras = catalogo

    def _datos(nombre="Elemento de prueba", **cambios):
        return {"nombre": nombre, **extras, **cambios}

    return _datos
