"""HU-058: el pago completo al peso deja la póliza Pagada.

Un total con centavos (p. ej. $ 350.199,60) se muestra redondeado ($ 350.200). Se puede pagar
ese valor redondeado y un saldo de menos de un peso no se cobra ni deja la póliza En mora.
"""

from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError

from apps.polizas import cobros, cuotas
from apps.polizas.models import Cuota, Poliza
from apps.usuarios.models import Usuario

from .conftest import HOY

pytestmark = pytest.mark.usefixtures("hoy_fijo")

D = Decimal


@pytest.fixture
def cobrador(crear_usuario):
    return crear_usuario(
        correo="cobros.prueba@amerseguros.com", nombre="Cobros Prueba", rol=Usuario.Rol.COBROS
    )


@pytest.fixture
def vencida_con_centavos(crear_poliza):
    """Póliza de cuota única ya vencida con total $ 350.199,60 (se ve como $ 350.200)."""
    poliza = crear_poliza(inicio=-60, fin=305)
    poliza.periodicidad = Poliza.Periodicidad.UNICA
    poliza.total_pagar = D("350199.60")
    poliza.save()
    cuotas.sincronizar(poliza)
    return poliza


def test_hu058_se_puede_pagar_el_valor_redondeado_que_se_ve(vencida_con_centavos, cobrador):
    assert cobros.estado_de_cobro(vencida_con_centavos, HOY).estado == cobros.ESTADO_MORA

    pago = cobros.registrar_pago(
        cobrador, vencida_con_centavos.pk, {"valor": D("350200"), "fecha": HOY}
    )

    estado = cobros.estado_de_cobro(vencida_con_centavos, HOY)
    assert (estado.estado, estado.saldo, estado.cuotas_vencidas) == (cobros.ESTADO_PAGADA, 0, 0)
    assert pago.valor == D("350200")
    assert [f["estado"] for f in cuotas.filas(vencida_con_centavos, HOY)] == ["Pagada"]
    # Los 40 centavos de más no quedan como pago pendiente de aplicar.
    assert not cuotas.pagos_sin_aplicar(vencida_con_centavos).exists()


def test_hu058_un_peso_mas_que_el_saldo_redondeado_se_rechaza(vencida_con_centavos, cobrador):
    with pytest.raises(ValidationError) as error:
        cobros.registrar_pago(cobrador, vencida_con_centavos.pk, {"valor": D("350201")})
    assert error.value.message_dict["valor"] == [
        "El pago no puede exceder el saldo pendiente ($ 350.200)"
    ]


def test_hu058_centavos_que_quedaron_pendientes_ya_no_dejan_la_poliza_en_mora(
    vencida_con_centavos, cobrador
):
    """Lo que pasó antes de HU-058: se pagó un peso menos y quedaron $ 0,60 pendientes."""
    cobros.registrar_pago(cobrador, vencida_con_centavos.pk, {"valor": D("350199")})
    cuota = Cuota.objects.get(poliza=vencida_con_centavos)
    assert cuota.valor - cuota.valor_pagado == D("0.60")

    estado = cobros.estado_de_cobro(vencida_con_centavos, HOY)
    assert (estado.estado, estado.saldo) == (cobros.ESTADO_PAGADA, 0)
    assert cuota.saldo == 0
    assert cuotas.saldo(vencida_con_centavos) == 0
    assert not Cuota.objects.filter(cuotas.CON_SALDO, poliza=vencida_con_centavos).exists()
    assert Cuota.objects.filter(
        cuotas.condicion_estado("pagada", HOY), poliza=vencida_con_centavos
    ).exists()
    polizas = Poliza.objects.filter(pk=vencida_con_centavos.pk)
    assert not cobros.con_cobro_pendiente(polizas, HOY).exists()
    with pytest.raises(ValidationError) as error:
        cobros.registrar_pago(cobrador, vencida_con_centavos.pk, {"valor": D("1")})
    assert error.value.message_dict["valor"] == [cobros.MENSAJE_SIN_SALDO]


def test_hu058_un_saldo_de_un_peso_o_mas_sigue_en_mora(vencida_con_centavos, cobrador):
    cobros.registrar_pago(cobrador, vencida_con_centavos.pk, {"valor": D("350198")})

    estado = cobros.estado_de_cobro(vencida_con_centavos, HOY)
    assert (estado.estado, estado.saldo) == (cobros.ESTADO_MORA, D("1.60"))


def test_hu058_sin_cuotas_el_saldo_de_centavos_tampoco_se_cobra(crear_poliza):
    poliza = crear_poliza()
    poliza.total_pagar = D("0.60")
    poliza.save()
    Cuota.objects.filter(poliza=poliza).delete()
    assert cobros.estado_de_cobro(poliza, HOY).saldo == 0
    assert cobros.saldo_de_fila(poliza) == 0
