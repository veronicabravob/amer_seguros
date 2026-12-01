"""HU-048: fechas razonables, documento y observaciones dentro de los límites del cliente."""

from datetime import date, timedelta

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.clientes import services
from apps.clientes.models import LIMITE_OBSERVACIONES, MARCA_RECORTE, Cliente
from apps.clientes.unificacion import unificar
from apps.core.limites import MENSAJE_ANIO, MENSAJE_FUTURA

URL = "/api/clientes"


def _datos(cliente: Cliente, **cambios) -> dict:
    datos = {campo: getattr(cliente, campo) for campo in services.CAMPOS_EDITABLES}
    datos.update(cambios)
    return datos


@pytest.fixture
def persona(crear_cliente):
    return crear_cliente(nombres="Ana", documento="52.111.222", estado="Cliente")


@pytest.mark.parametrize(
    ("fecha", "mensaje"),
    [
        (date(1850, 5, 1), MENSAJE_ANIO),
        (date(1, 1, 1), MENSAJE_ANIO),
        (timezone.localdate() + timedelta(days=1), MENSAJE_FUTURA),
    ],
)
def test_hu048_ca9_fecha_de_nacimiento_fuera_de_rango(persona, usuario_asesor, fecha, mensaje):
    with pytest.raises(ValidationError) as error:
        services.editar_cliente(usuario_asesor, persona.pk, _datos(persona, fecha_nacimiento=fecha))
    assert error.value.message_dict["fecha_nacimiento"] == [mensaje]


def test_hu048_ca9_fecha_de_nacimiento_valida(persona, usuario_asesor):
    ficha = services.editar_cliente(
        usuario_asesor, persona.pk, _datos(persona, fecha_nacimiento=date(1980, 2, 29))
    )
    assert ficha.fecha_nacimiento == date(1980, 2, 29)


def test_hu048_ca9_api_responde_422_con_el_campo(persona, cliente_admin):
    datos = _datos(persona, fecha_nacimiento="0001-01-01", tipo_documento="C.C.")
    respuesta = cliente_admin.put(f"{URL}/{persona.pk}", datos)
    assert respuesta.status_code == 422
    assert respuesta.json()["campo"] == "fecha_nacimiento"


def test_hu048_ca8_documento_de_mas_de_20_caracteres_es_422_del_esquema(persona, cliente_admin):
    datos = _datos(persona, documento="1" * 21)
    respuesta = cliente_admin.put(f"{URL}/{persona.pk}", datos)
    assert respuesta.status_code == 422
    assert respuesta.json()["detalle"][0]["loc"][-1] == "documento"


def test_hu048_ca7_unificar_no_deja_observaciones_de_mas_de_2000(crear_cliente, usuario_asesor):
    conservar = crear_cliente(nombres="Ana", documento="52.111.222", observaciones="a" * 1500)
    otro = crear_cliente(nombres="Ana", documento="", observaciones="b" * 1500, telefono="3001")
    unificar(conservar.pk, [otro.pk], usuario_asesor, aplicar=True)

    conservar.refresh_from_db()
    assert len(conservar.observaciones) == LIMITE_OBSERVACIONES
    assert conservar.observaciones.endswith(MARCA_RECORTE)
    # …y el cliente se sigue pudiendo editar (antes: 422 en toda edición posterior).
    ficha = services.editar_cliente(usuario_asesor, conservar.pk, _datos(conservar, ciudad="Tunja"))
    assert ficha.ciudad == "Tunja"


def test_hu048_ca7_observaciones_de_mas_de_2000_no_se_guardan(persona, usuario_asesor):
    persona.observaciones = "x" * (LIMITE_OBSERVACIONES + 1)
    with pytest.raises(ValidationError) as error:
        persona.full_clean()
    assert "observaciones" in error.value.message_dict
