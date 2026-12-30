"""HU-033 — aviso "cobro por vencer" conectado a las cuotas (HU-026 `hechos_de_cobro`).

Apagado por omisión (`NOTIFICACIONES_VENTANAS_COBRO_DIAS` vacío); cada prueba lo activa con
`settings`. El correo sale por el backend en memoria: nunca hay envío real.
"""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.core import mail

from apps.notificaciones import services
from apps.notificaciones.models import Notificacion
from apps.polizas import cuotas
from apps.polizas.models import Cuota, Poliza
from apps.polizas.tests.conftest import HOY

pytestmark = pytest.mark.django_db

CORREO = "cliente.cobro@ejemplo.test"


@pytest.fixture
def mensual(hoy_fijo, crear_poliza, crear_cliente_poliza):
    """Póliza Mensual que empezó hace 27 días: su primera cuota vence en 3 días."""

    def _crear(**cliente):
        titular = crear_cliente_poliza(**{"autoriza_datos": True, "correo": CORREO, **cliente})
        poliza = crear_poliza(inicio=-27, fin=338, cliente=titular)
        # HU-060 CA-7: el correo sólo sale en las líneas con aviso de cobro por correo.
        linea = poliza.ramo.ramo_principal
        linea.aviso_cobro_por_correo = True
        linea.save()
        poliza.periodicidad = Poliza.Periodicidad.MENSUAL
        poliza.save()
        cuotas.sincronizar(poliza)
        return poliza

    return _crear


def test_hu033_sin_ventana_configurada_no_hay_avisos_de_cobro(mensual):
    mensual()
    assert services.ventanas_cobro() == ()
    assert services.hechos_de_cobro(HOY) == []


def test_hu033_cuota_dentro_de_la_ventana_se_avisa_una_vez(mensual, settings):
    settings.NOTIFICACIONES_VENTANAS_COBRO_DIAS = [5]
    poliza = mensual()

    resumen = services.procesar(HOY, cliente_id=poliza.cliente_id)

    aviso = Notificacion.objects.get(tipo=Notificacion.Tipo.COBRO_POR_VENCER)
    assert (resumen.enviadas, aviso.ventana, aviso.estado) == (1, 5, "enviada")
    assert (
        aviso.asunto
        == f"Tu cuota 1 de 12 de la póliza {poliza.numero} vence el 18 de junio de 2026"
    )
    # HU-060 CA-7: ahora lleva el valor de la cuota (AMER lo pidió).
    assert "Valor a pagar: $ " in aviso.cuerpo
    assert mail.outbox[-1].to == [CORREO]
    otra_vez = services.procesar(HOY, cliente_id=poliza.cliente_id)
    assert (otra_vez.enviadas, otra_vez.ya_registradas) == (0, 1)


def test_hu033_respeta_la_preferencia_y_omite_pagadas_y_canceladas(mensual, settings):
    settings.NOTIFICACIONES_VENTANAS_COBRO_DIAS = [5]
    sin_preferencia = mensual(notif_cobros_por_vencer=False)
    assert services.procesar(HOY, cliente_id=sin_preferencia.cliente_id).sin_preferencia == 1

    pagada = mensual()
    Cuota.objects.filter(poliza=pagada, numero=1).update(valor_pagado=Decimal("99167"))
    cancelada = mensual()
    Poliza.objects.filter(pk=cancelada.pk).update(estado=Poliza.Estado.CANCELADA)
    assert services.hechos_de_cobro(HOY, pagada.cliente_id) == []
    assert services.hechos_de_cobro(HOY, cancelada.cliente_id) == []


def test_hu033_la_simulacion_y_las_ventanas_de_cobro(mensual, settings):
    settings.NOTIFICACIONES_VENTANAS_COBRO_DIAS = [7, 2]
    poliza = mensual()

    resumen = services.procesar(HOY, cliente_id=poliza.cliente_id, simular=True)

    assert resumen.detalle == [f"{poliza.numero}: cobro de 7 días"]
    assert not Notificacion.objects.exists()
    hechos = services.hechos_de_cobro(HOY + timedelta(days=2), poliza.cliente_id)
    assert [(h.ventana, h.dias) for h in hechos] == [(2, 1)]
    assert services.hechos_de_cobro(HOY + timedelta(days=2))[0].clave.startswith(
        "cobro_por_vencer:"
    )
