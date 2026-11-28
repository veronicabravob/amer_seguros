"""HU-024 — `POST /api/clientes/acciones-masivas` con una acción de prueba."""

import pytest

from apps.clientes import services
from apps.clientes.models import Cliente
from apps.core import lotes
from apps.core.excepciones import ReglaDeNegocio

pytestmark = pytest.mark.django_db

URL = "/api/clientes/acciones-masivas"


def _categorizar(usuario, cliente, lote):
    if cliente.estado == Cliente.Estado.INACTIVO:
        raise ReglaDeNegocio("inactivo", "El cliente está inactivo")
    cliente.categoria = Cliente.Categoria.VIP
    cliente.save(update_fields=["categoria"])


@pytest.fixture
def accion_de_prueba():
    accion = lotes.registrar(
        lotes.AccionMasiva(
            "clientes",
            "vip",
            "Marcar VIP",
            "clientes.editar",
            services.clientes_visibles,
            _categorizar,
        )
    )
    yield accion
    lotes.quitar("clientes", "vip")


def test_hu024_lote_de_clientes_con_resultado_parcial(
    accion_de_prueba, cliente_admin, crear_cliente
):
    activo = crear_cliente()
    inactivo = crear_cliente(estado=Cliente.Estado.INACTIVO)
    borrador = crear_cliente(es_borrador=True)

    r = cliente_admin.post(URL, {"accion": "vip", "ids": [activo.pk, inactivo.pk, borrador.pk]})

    assert r.status_code == 200, r.content
    cuerpo = r.json()
    assert (cuerpo["procesados"], cuerpo["fallidos"]) == (1, 2)
    assert [x["motivo"] for x in cuerpo["resultados"]] == [
        None,
        "El cliente está inactivo",
        lotes.MOTIVO_NO_DISPONIBLE,  # un borrador no es un cliente registrado
    ]
    assert cuerpo["etiqueta"] == "Marcar VIP"


def test_clientes_visibles_excluye_borradores(crear_cliente):
    registrado = crear_cliente()
    crear_cliente(es_borrador=True)
    assert list(services.clientes_visibles()) == [registrado]
