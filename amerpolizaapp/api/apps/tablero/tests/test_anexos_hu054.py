"""HU-054 CA-5 — el tablero cuenta la prima inicial en el mes de la póliza y cada anexo en el mes
de su expedición (`HOY` = 2026-06-15; mes anterior 1–15 may)."""

from datetime import date, timedelta
from decimal import Decimal

import pytest

from apps.parametros.models import MotivoPoliza
from apps.polizas import anexos
from apps.polizas.models import Poliza
from apps.tablero import services

from .conftest import HOY, dias

pytestmark = pytest.mark.usefixtures("hoy_fijo")

D = Decimal


@pytest.fixture
def motivo(db):
    return MotivoPoliza.objects.create(nombre="Inclusión de riesgo", anexo=True)


def anexo(usuario, poliza, motivo, prima, expedido: date, tipo="cobro"):
    return anexos.registrar(
        usuario,
        poliza.pk,
        {
            "motivo_id": motivo.pk,
            "fecha_expedicion": expedido,
            "fecha_inicio": expedido,
            "descripcion": "Anexo de prueba",
            "tipo_movimiento": tipo,
            "prima_neta": D(prima),
        },
    )


def test_hu054_ca5_anexo_de_este_mes_sobre_una_poliza_de_otro_mes(admin, emitida, motivo):
    # Póliza de enero (fuera del mes) con un anexo expedido hoy: suma sólo el anexo.
    vieja = emitida(dias(date(2026, 1, 10)))
    anexo(admin, vieja, motivo, "380000", HOY)
    # Póliza de este mes con un anexo también de este mes: inicial + anexo.
    nueva = emitida(-5)
    anexo(admin, nueva, motivo, "100000", HOY)

    ind = services.resumen(admin)["indicadores"]
    # 1.190.000 (inicial de la nueva) + 452.200 + 119.000 (anexos con IVA).
    assert ind["primas_mes"]["valor"] == D("1761200.00")
    assert ind["primas_mes"]["polizas"] == 1
    # 150.000 + 57.000 + 15.000 (comisión del 15 %).
    assert ind["comisiones_mes"]["valor"] == D("222000.00")


def test_hu054_ca5_la_produccion_del_mes_de_la_poliza_no_cambia(admin, emitida, motivo):
    poliza = emitida(dias(date(2026, 4, 2)))
    anexo(admin, poliza, motivo, "380000", HOY)

    serie = services.resumen(admin)["produccion"]["serie"]
    abril, junio = serie[-3], serie[-1]
    assert abril["prima"] == D("1190000.00") and abril["comision"] == D("150000.00")
    assert junio["prima"] == D("452200.00") and junio["comision"] == D("57000.00")
    assert junio["polizas"] == 0
    assert services.resumen(admin)["produccion"]["prima_total"] == D("1642200.00")


def test_hu054_ca5_la_devolucion_resta_en_su_mes(admin, emitida, motivo):
    poliza = emitida(dias(date(2026, 5, 3)))
    anexo(admin, poliza, motivo, "100000", HOY, tipo="devolucion")

    ind = services.resumen(admin)["indicadores"]
    assert ind["primas_mes"]["valor"] == D("-119000.00")
    # El mes anterior (1–15 may) conserva la prima inicial de la póliza.
    assert ind["primas_mes"]["anterior"] == D("1190000.00")
    serie = services.resumen(admin)["produccion"]["serie"]
    assert serie[-2]["prima"] == D("1190000.00")
    assert serie[-1]["prima"] == D("-119000.00")


def test_hu054_ca5_los_anexos_de_canceladas_no_cuentan(admin, emitida, motivo):
    poliza = emitida(dias(date(2026, 2, 1)))
    anexo(admin, poliza, motivo, "380000", HOY)
    Poliza.objects.filter(pk=poliza.pk).update(estado=Poliza.Estado.CANCELADA)

    ind = services.resumen(admin)["indicadores"]
    assert ind["primas_mes"]["valor"] == D("0.00")
    assert services.resumen(admin)["produccion"]["serie"][-1]["prima"] == D("0.00")


def test_hu054_ca5_anexo_del_mes_anterior_en_la_comparacion(admin, emitida, motivo):
    poliza = emitida(dias(date(2026, 1, 10)))
    anexo(admin, poliza, motivo, "200000", HOY - timedelta(days=40))

    ind = services.resumen(admin)["indicadores"]
    assert ind["primas_mes"]["valor"] == D("0.00")
    assert ind["primas_mes"]["anterior"] == D("238000.00")
