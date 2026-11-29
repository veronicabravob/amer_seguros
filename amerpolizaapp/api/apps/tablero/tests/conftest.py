"""Fixtures del tablero: reutiliza las fábricas de pólizas (fechas relativas a `HOY`)."""

from datetime import date, timedelta

import pytest

from apps.polizas import cobros, cuotas
from apps.polizas.models import GestionCobro, Poliza
from apps.polizas.tests.conftest import (  # noqa: F401
    HOY,
    crear_aseguradora,
    crear_cliente_poliza,
    crear_poliza,
    crear_ramo,
    hoy_fijo,
)
from apps.usuarios.models import Usuario


def dias(d: date) -> int:
    """Días de `d` relativos a `HOY` (la fábrica recibe días, no fechas)."""
    return (d - HOY).days


@pytest.fixture
def admin(crear_usuario):
    return crear_usuario()


@pytest.fixture
def asesor(crear_usuario, crear_sede):
    crear_sede("Duitama")
    return crear_usuario(
        correo="carlos.rincon@amerseguros.com",
        nombre="Carlos Rincón",
        rol=Usuario.Rol.ASESOR,
        sede="Duitama",
    )


@pytest.fixture
def cobrador(crear_usuario):
    return crear_usuario(
        correo="julian.castro@amerseguros.com", nombre="Julián Castro", rol=Usuario.Rol.COBROS
    )


@pytest.fixture
def recepcion(crear_usuario):
    return crear_usuario(
        correo="paula.diaz@amerseguros.com", nombre="Paula Díaz", rol=Usuario.Rol.RECEPCION
    )


@pytest.fixture
def emitida(crear_poliza):  # noqa: F811
    """Póliza expedida `expedida` días respecto a `HOY` (inicio el mismo día, un año)."""

    def _crear(expedida: int = 0, **extra) -> Poliza:
        extra.setdefault("fin", expedida + 365)
        return crear_poliza(
            inicio=expedida, fecha_expedicion=HOY + timedelta(days=expedida), **extra
        )

    return _crear


@pytest.fixture
def con_plan():
    """Genera el plan de cuotas de la póliza con la periodicidad dada (como el alta)."""

    def _con_plan(poliza: Poliza, periodicidad=Poliza.Periodicidad.UNICA) -> Poliza:
        poliza.periodicidad = periodicidad
        poliza.save()
        cuotas.sincronizar(poliza)
        return poliza

    return _con_plan


def gestionar(cobrador, poliza, proximo):
    """Gestión de cobro con próximo contacto (HU-029).

    El servicio no admite un próximo contacto pasado; para uno que ya pasó (un compromiso que
    quedó atrás) se guarda el registro directamente, como habría quedado días antes.
    """
    if proximo < HOY:
        return GestionCobro.objects.create(
            poliza=poliza,
            canal="whatsapp",
            resultado="volver_a_llamar",
            observacion="Habló con el tomador",
            proximo_contacto=proximo,
            creado_por=cobrador,
        )
    datos = {
        "canal": "whatsapp",
        "resultado": "volver_a_llamar",
        "observacion": "Habló con el tomador",
        "proximo_contacto": proximo,
    }
    return cobros.registrar_gestion(cobrador, poliza.pk, datos)
