"""HU-046 — el correo fuera de las transacciones, con una conexión y con tope por petición."""

import pytest
from django.core import mail
from django.core.mail import EmailMessage
from django.core.mail.backends.locmem import EmailBackend
from django.db import connection

from apps.notificaciones import services
from apps.notificaciones.models import Notificacion
from apps.polizas.tests.conftest import HOY

from .test_notificaciones import CORREO

pytestmark = pytest.mark.django_db

ABIERTAS = []


class BackendQueCuenta(EmailBackend):
    """Memoria, pero cuenta cuántas conexiones se abren."""

    def open(self):
        ABIERTAS.append(self)
        return super().open()


@pytest.fixture
def cuenta_conexiones(settings):
    ABIERTAS.clear()
    settings.EMAIL_BACKEND = f"{__name__}.BackendQueCuenta"
    return ABIERTAS


@pytest.fixture
def varias_por_vencer(hoy_fijo, crear_poliza, crear_cliente_poliza, usuario_asesor):
    def _crear(n):
        return [
            crear_poliza(
                fin=20,
                cliente=crear_cliente_poliza(autoriza_datos=True, correo=CORREO),
                asesor=usuario_asesor,
            )
            for _ in range(n)
        ]

    return _crear


def test_hu046_el_proceso_reutiliza_una_sola_conexion(varias_por_vencer, cuenta_conexiones):
    varias_por_vencer(3)

    resumen = services.procesar(HOY)

    assert resumen.enviadas == 3
    assert len(mail.outbox) == 3
    assert len({id(c) for c in cuenta_conexiones}) == 1


def test_hu046_con_tope_lo_demas_queda_pendiente_para_el_comando(varias_por_vencer):
    varias_por_vencer(3)

    primero = services.procesar(HOY, limite=2)
    segundo = services.procesar(HOY, limite=2)

    assert (primero.enviadas, primero.pendientes) == (2, 1)
    assert (segundo.enviadas, segundo.pendientes, segundo.ya_registradas) == (1, 0, 2)
    assert Notificacion.objects.filter(estado=Notificacion.Estado.ENVIADA).count() == 3


def test_hu046_el_endpoint_procesar_respeta_el_tope(cliente_admin, varias_por_vencer, settings):
    settings.NOTIFICACIONES_LIMITE_POR_PETICION = 1
    varias_por_vencer(2)

    r = cliente_admin.post("/api/notificaciones/procesar", {"fecha": HOY.isoformat()})

    assert r.status_code == 200
    assert (r.json()["enviadas"], r.json()["pendientes"]) == (1, 1)


def test_hu046_con_el_correo_caido_corta_y_deja_el_resto_pendiente(varias_por_vencer, monkeypatch):
    varias_por_vencer(5)
    intentos = []

    def falla(self, fail_silently=False):
        intentos.append(self.to)
        raise ConnectionError("SMTP no disponible")

    monkeypatch.setattr(EmailMessage, "send", falla)

    resumen = services.procesar(HOY)

    assert len(intentos) == services.FALLOS_PARA_CORTAR
    assert resumen.fallidas == services.FALLOS_PARA_CORTAR
    assert resumen.pendientes == 5 - services.FALLOS_PARA_CORTAR
    # Los pendientes no se registraron: la próxima corrida los retoma.
    assert Notificacion.objects.count() == services.FALLOS_PARA_CORTAR


def test_hu046_lote_envia_despues_de_confirmar_el_registro(
    cliente_asesor, varias_por_vencer, monkeypatch, cuenta_conexiones
):
    polizas = varias_por_vencer(2)
    original = EmailMessage.send
    niveles = []

    def send(self, fail_silently=False):
        niveles.append(len(connection.atomic_blocks))
        return original(self, fail_silently)

    monkeypatch.setattr(EmailMessage, "send", send)
    nivel_de_la_prueba = len(connection.atomic_blocks)

    r = cliente_asesor.post(
        "/api/polizas/acciones-masivas",
        {"accion": "enviar_aviso", "ids": [p.pk for p in polizas]},
    )

    assert r.status_code == 200, r.content
    assert r.json()["procesados"] == 2
    # Ningún envío dentro de la transacción del registro (ni la de la petición, que no hay).
    assert niveles == [nivel_de_la_prueba] * 2
    assert len({id(c) for c in cuenta_conexiones}) == 1


def test_hu046_un_aviso_manual_fallido_queda_registrado_sin_reintentos(
    cliente_asesor, varias_por_vencer, monkeypatch
):
    [poliza] = varias_por_vencer(1)

    def falla(self, fail_silently=False):
        raise ConnectionError("SMTP no disponible")

    monkeypatch.setattr(EmailMessage, "send", falla)

    r = cliente_asesor.post(
        "/api/polizas/acciones-masivas", {"accion": "enviar_aviso", "ids": [poliza.pk]}
    )

    assert r.json()["resultados"][0]["ok"] is False
    assert "SMTP no disponible" in r.json()["resultados"][0]["motivo"]
    notificacion = Notificacion.objects.get()
    assert notificacion.estado == Notificacion.Estado.AGOTADA
    assert notificacion.origen == Notificacion.Origen.MANUAL
    # El proceso diario no lo reintenta: lo decide quien lo pidió.
    assert services.procesar(HOY).reintentadas == 0
