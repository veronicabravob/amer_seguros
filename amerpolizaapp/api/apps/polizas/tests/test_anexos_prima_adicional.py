"""HU-054 — la prima del anexo es un valor adicional (design D1–D6)."""

from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

import pytest
from django.core.exceptions import ValidationError

from apps.parametros.models import MotivoPoliza
from apps.polizas import anexos, cancelacion, cobros, cuotas
from apps.polizas.models import Poliza
from apps.usuarios.models import Usuario

from .conftest import HOY

pytestmark = pytest.mark.usefixtures("hoy_fijo")

D = Decimal
P = Poliza.Periodicidad


def r(valor: Decimal) -> Decimal:
    return valor.quantize(D("0.01"), rounding=ROUND_HALF_UP)


@pytest.fixture
def motivo(db):
    return MotivoPoliza.objects.create(nombre="Inclusión de riesgo", anexo=True)


@pytest.fixture
def cobrador(crear_usuario):
    return crear_usuario(
        correo="julian.castro@amerseguros.com", nombre="Julián Castro", rol=Usuario.Rol.COBROS
    )


def datos(motivo, **extra):
    return {
        "motivo_id": motivo.pk,
        "fecha_expedicion": HOY,
        "fecha_inicio": HOY,
        "descripcion": "Incluye un vehículo",
        **extra,
    }


def con_plan(poliza: Poliza, periodicidad=P.UNICA) -> Poliza:
    poliza.periodicidad = periodicidad
    poliza.save()
    cuotas.sincronizar(poliza)
    return poliza


def plan_de(poliza: Poliza) -> list[tuple]:
    return list(
        poliza.cuotas.order_by("numero").values_list("fecha_vencimiento", "valor", "valor_pagado")
    )


# --- CA-1: ejemplo de AMER ------------------------------------------------------------------


def test_hu054_ca1_ejemplo_de_amer_prima_inicial_mas_anexo(crear_poliza, motivo, usuario_admin):
    poliza = crear_poliza(
        inicio=-150,
        fin=215,
        prima_neta=D("50000"),
        valor_iva=D("9500"),
        prima_total=D("59500"),
        total_pagar=D("59500"),
        valor_comision=D("7500"),
    )
    anexo = anexos.registrar(usuario_admin, poliza.pk, datos(motivo, prima_neta=D("380000")))

    poliza.refresh_from_db()
    assert (anexo.prima_neta, anexo.valor_iva, anexo.prima_total) == (
        D("380000"),
        D("72200"),
        D("452200"),
    )
    assert poliza.prima_neta == D("430000")
    assert poliza.prima_total == D("511700")
    assert anexos.resumen_valores(poliza) == {
        "cantidad": 1,
        "prima_neta_inicial": D("50000"),
        "prima_neta_anexos": D("380000"),
        "prima_total_inicial": D("59500"),
        "prima_total_anexos": D("452200"),
    }
    assert anexos.valores_iniciales(poliza)["valor_comision"] == D("7500")


def test_hu054_sin_anexos_con_prima_no_hay_resumen(crear_poliza, motivo, usuario_admin):
    poliza = crear_poliza()
    assert anexos.resumen_valores(poliza) is None
    anexos.registrar(usuario_admin, poliza.pk, datos(motivo))
    assert anexos.resumen_valores(poliza) is None


# --- CA-2: devolución -----------------------------------------------------------------------


def test_hu054_ca2_devolucion_resta_con_signo(crear_poliza, motivo, usuario_admin):
    poliza = crear_poliza()
    anexo = anexos.registrar(
        usuario_admin,
        poliza.pk,
        datos(motivo, tipo_movimiento="devolucion", prima_neta=D("100000")),
    )

    assert anexo.tipo_movimiento == "devolucion"
    assert (anexo.prima_neta, anexo.valor_iva, anexo.prima_total, anexo.valor_comision) == (
        D("-100000"),
        D("-19000"),
        D("-119000"),
        D("-15000"),
    )
    poliza.refresh_from_db()
    assert (poliza.prima_neta, poliza.prima_total, poliza.total_pagar) == (
        D("900000"),
        D("1071000"),
        D("1071000"),
    )
    assert poliza.valor_comision == D("135000")
    assert anexos.resumen_valores(poliza)["prima_neta_anexos"] == D("-100000")


@pytest.mark.parametrize("prima", [D("1000000"), D("1500000")])
def test_hu054_ca2_la_devolucion_no_puede_dejar_la_poliza_sin_prima(
    crear_poliza, motivo, usuario_admin, prima
):
    poliza = crear_poliza()
    with pytest.raises(ValidationError) as error:
        anexos.registrar(
            usuario_admin,
            poliza.pk,
            datos(motivo, tipo_movimiento="devolucion", prima_neta=prima),
        )
    assert error.value.message_dict["prima_neta"][0].startswith("La devolución debe ser menor")
    assert not poliza.anexos.exists()


def test_hu054_ca2_devolucion_sin_prima_y_tipo_desconocido(crear_poliza, motivo, usuario_admin):
    poliza = crear_poliza()
    with pytest.raises(ValidationError) as error:
        anexos.registrar(usuario_admin, poliza.pk, datos(motivo, tipo_movimiento="devolucion"))
    assert error.value.message_dict["prima_neta"] == [anexos.MENSAJE_PRIMA_DEVOLUCION]
    with pytest.raises(ValidationError) as error:
        anexos.registrar(
            usuario_admin, poliza.pk, datos(motivo, tipo_movimiento="otro", prima_neta=D("1"))
        )
    assert "tipo_movimiento" in error.value.message_dict


# --- CA-3: fechas ---------------------------------------------------------------------------


def test_hu054_ca3_la_fecha_de_expedicion_es_obligatoria(crear_poliza, motivo, usuario_admin):
    poliza = crear_poliza()
    with pytest.raises(ValidationError) as error:
        anexos.registrar(usuario_admin, poliza.pk, datos(motivo, fecha_expedicion=None))
    assert error.value.message_dict["fecha_expedicion"] == [anexos.MENSAJE_EXPEDICION]


def test_hu054_ca3_expedicion_no_posterior_al_inicio(crear_poliza, motivo, usuario_admin):
    poliza = crear_poliza()
    with pytest.raises(ValidationError) as error:
        anexos.registrar(
            usuario_admin,
            poliza.pk,
            datos(motivo, fecha_expedicion=HOY + timedelta(days=1)),
        )
    assert error.value.message_dict["fecha_expedicion"] == [anexos.MENSAJE_EXPEDICION_POSTERIOR]


def test_hu054_ca3_expedicion_no_anterior_a_la_de_la_poliza(crear_poliza, motivo, usuario_admin):
    poliza = crear_poliza(fecha_expedicion=HOY - timedelta(days=40))
    with pytest.raises(ValidationError) as error:
        anexos.registrar(
            usuario_admin, poliza.pk, datos(motivo, fecha_expedicion=HOY - timedelta(days=41))
        )
    assert error.value.message_dict["fecha_expedicion"][0].startswith(
        "La fecha de expedición no puede ser anterior"
    )


def test_hu054_ca3_fechas_fuera_de_los_anios_razonables(crear_poliza, motivo, usuario_admin):
    poliza = crear_poliza()
    with pytest.raises(ValidationError) as error:
        anexos.registrar(
            usuario_admin,
            poliza.pk,
            datos(motivo, fecha_expedicion=date(1, 1, 1), fecha_inicio=date(9999, 1, 1)),
        )
    assert "1900" in error.value.message_dict["fecha_expedicion"][0]
    assert "1900" in error.value.message_dict["fecha_inicio"][0]


def test_hu054_ca3_guarda_las_dos_fechas(crear_poliza, motivo, usuario_admin):
    poliza = crear_poliza()
    anexo = anexos.registrar(
        usuario_admin,
        poliza.pk,
        datos(motivo, fecha_expedicion=HOY - timedelta(days=3), fecha_inicio=HOY),
    )
    assert (anexo.fecha_expedicion, anexo.fecha_inicio) == (HOY - timedelta(days=3), HOY)


# --- CA-4: lo que se cobra (D4) --------------------------------------------------------------


def test_hu054_ca4_poliza_pagada_recibe_una_cuota_por_el_anexo(
    crear_poliza, motivo, usuario_admin, cobrador
):
    poliza = con_plan(crear_poliza(inicio=-150, fin=215), P.UNICA)
    cobros.registrar_pago(cobrador, poliza.pk, {"valor": D("1190000"), "fecha": HOY})
    assert cuotas.saldo(poliza) == 0

    inicio = HOY + timedelta(days=5)
    anexos.registrar(
        usuario_admin, poliza.pk, datos(motivo, prima_neta=D("380000"), fecha_inicio=inicio)
    )

    plan = plan_de(poliza)
    assert plan[0][1:] == (D("1190000"), D("1190000"))
    assert plan[1] == (inicio + timedelta(days=30), D("452200"), D("0"))
    assert cuotas.saldo(poliza) == D("452200")


def test_hu054_ca4_poliza_mensual_reparte_el_anexo_en_las_pendientes(
    crear_poliza, motivo, usuario_admin, cobrador
):
    poliza = con_plan(crear_poliza(inicio=0, fin=365), P.MENSUAL)
    cobros.registrar_pago(cobrador, poliza.pk, {"valor": D("99167"), "fecha": HOY})

    anexos.registrar(usuario_admin, poliza.pk, datos(motivo, prima_neta=D("200000")))

    plan = plan_de(poliza)
    assert len(plan) == 12
    assert plan[0][2] == D("99167")
    assert sum(v for _f, v, _p in plan) == D("1428000")


def test_hu054_ca4_devolucion_con_todo_pagado_deja_saldo_a_favor(
    crear_poliza, motivo, usuario_admin, cobrador
):
    poliza = con_plan(crear_poliza(), P.UNICA)
    cobros.registrar_pago(cobrador, poliza.pk, {"valor": D("1190000"), "fecha": HOY})

    anexos.registrar(
        usuario_admin,
        poliza.pk,
        datos(motivo, tipo_movimiento="devolucion", prima_neta=D("100000")),
    )

    assert plan_de(poliza) == [(plan_de(poliza)[0][0], D("1190000"), D("1190000"))]
    assert cuotas.saldo(poliza) == 0


# --- CA-8: cancelación a prorrata (D6) -------------------------------------------------------


def test_hu054_ca8_la_devolucion_prorratea_cada_anexo_sobre_su_periodo(
    crear_poliza, motivo, usuario_admin
):
    poliza = crear_poliza(inicio=-200, fin=165)  # 365 días
    anexos.registrar(
        usuario_admin,
        poliza.pk,
        datos(
            motivo,
            prima_neta=D("365000"),
            fecha_inicio=HOY - timedelta(days=100),
            fecha_expedicion=HOY - timedelta(days=100),
        ),
    )
    poliza.refresh_from_db()

    calculo = cancelacion.devolucion(poliza, HOY)
    # Inicial: 1.000.000 × 165/365; anexo (265 días desde su inicio): 365.000 × 165/265.
    inicial = D("1000000") * 165 / 365
    del_anexo = D("365000") * 165 / 265
    assert calculo["dias_no_causados"] == 165
    assert calculo["prima_neta_no_causada"] == r(inicial + del_anexo)
    assert calculo["iva_no_causado"] == r(D("190000") * 165 / 365 + D("69350") * 165 / 265)


def test_hu054_ca8_sin_anexos_la_devolucion_no_cambia(crear_poliza):
    poliza = crear_poliza(inicio=-200, fin=165)
    calculo = cancelacion.devolucion(poliza, HOY)
    assert calculo["total_devolver"] == r(D("1000000") * 165 / 365) + r(D("190000") * 165 / 365)
