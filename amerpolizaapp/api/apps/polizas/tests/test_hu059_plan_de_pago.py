"""HU-059: plan de pago — forma de pago, número de cuotas, día de pago y valores del acuerdo."""

from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError

from apps.core.models import Bitacora
from apps.polizas import cobros, cuotas, edicion, emision, plan_pago
from apps.polizas.models import Poliza

from .conftest import HOY
from .test_cartera import admin, cobrador, datos_emision, mensual  # noqa: F401

pytestmark = pytest.mark.usefixtures("hoy_fijo")

D = Decimal
P = Poliza.Periodicidad
F = Poliza.FormaPago


def fechas(periodicidad, inicio, dia=None, numero=None, fin=None):
    fin = fin or inicio + timedelta(days=365)
    return cuotas.fechas_de_vencimiento(periodicidad, inicio, fin, dia, numero)


# --- fechas (CA-1) --------------------------------------------------------------------------


def test_hu059_mensual_el_dia_de_pago_desde_el_mismo_mes():
    resultado = fechas(P.MENSUAL, date(2026, 1, 3), dia=16)
    assert resultado[:3] == [date(2026, 1, 16), date(2026, 2, 16), date(2026, 3, 16)]
    assert len(resultado) == 12


def test_hu059_si_el_dia_ya_paso_la_primera_vence_a_los_15_dias():
    resultado = fechas(P.MENSUAL, date(2026, 12, 10), dia=5, numero=3)
    assert resultado == [date(2026, 12, 25), date(2027, 1, 5), date(2027, 2, 5)]


def test_hu059_la_segunda_nunca_queda_antes_de_la_primera():
    resultado = fechas(P.MENSUAL, date(2026, 12, 30), dia=5, numero=3)
    assert resultado == [date(2027, 1, 14), date(2027, 2, 5), date(2027, 3, 5)]


def test_hu059_dia_31_en_meses_cortos_vence_el_ultimo_dia():
    resultado = fechas(P.MENSUAL, date(2027, 1, 1), dia=31, numero=3)
    assert resultado == [date(2027, 1, 31), date(2027, 2, 28), date(2027, 3, 31)]


def test_hu059_trimestral_con_dia_y_numero_de_cuotas():
    resultado = fechas(P.TRIMESTRAL, date(2026, 1, 3), dia=16, numero=4)
    assert resultado == [
        date(2026, 1, 16),
        date(2026, 4, 16),
        date(2026, 7, 16),
        date(2026, 10, 16),
    ]


def test_hu059_sin_dia_se_conserva_la_regla_de_30_dias():
    inicio = date(2026, 1, 3)
    assert fechas(P.MENSUAL, inicio, numero=2) == [
        inicio + timedelta(days=30),
        date(2026, 2, 3) + timedelta(days=30),
    ]


# --- validación (CA-2, RN-1, RN-3b) ---------------------------------------------------------


def normalizar(**datos):
    inicio = date(2026, 1, 3)
    return plan_pago.normalizar(datos, inicio, inicio + timedelta(days=365), D("1200000"))


def test_hu059_contado_es_una_sola_cuota_sin_dia_ni_numero():
    plan = normalizar(forma_pago=F.CONTADO, periodicidad=P.MENSUAL, numero_cuotas=5, dia_pago=9)
    assert (plan["periodicidad"], plan["numero_cuotas"], plan["dia_pago"]) == (P.UNICA, None, None)


@pytest.mark.parametrize(
    ("datos", "campo"),
    [
        ({"forma_pago": "Otra", "periodicidad": P.MENSUAL}, "forma_pago"),
        ({"forma_pago": F.FINANCIADO, "periodicidad": P.UNICA}, "periodicidad"),
        (
            {"forma_pago": F.FINANCIADO, "periodicidad": P.MENSUAL, "numero_cuotas": 13},
            "numero_cuotas",
        ),
        ({"forma_pago": F.ACUERDO, "periodicidad": P.MENSUAL, "dia_pago": 32}, "dia_pago"),
    ],
)
def test_hu059_rechaza_planes_invalidos(datos, campo):
    with pytest.raises(ValidationError) as error:
        normalizar(**datos)
    assert campo in error.value.message_dict


def test_hu059_los_valores_del_acuerdo_deben_sumar_el_total():
    with pytest.raises(ValidationError) as error:
        normalizar(
            forma_pago=F.ACUERDO,
            periodicidad=P.MENSUAL,
            numero_cuotas=3,
            valores_cuotas=["500000", "300000", "300000"],
        )
    assert error.value.message_dict["valores_cuotas"] == [
        "Las cuotas suman $ 1.100.000; faltan $ 100.000"
    ]
    plan = normalizar(
        forma_pago=F.ACUERDO,
        periodicidad=P.MENSUAL,
        numero_cuotas=3,
        valores_cuotas=["500000", "350000", "350000"],
    )
    assert plan["valores_cuotas"] == ["500000.00", "350000.00", "350000.00"]


def test_hu059_los_valores_solo_aplican_al_acuerdo_de_pago():
    plan = normalizar(forma_pago=F.FINANCIADO, periodicidad=P.MENSUAL, valores_cuotas=["1", "2"])
    assert plan["valores_cuotas"] == []


# --- pestaña Cobros (CA-3, CA-4, CA-5) ------------------------------------------------------


@pytest.fixture(autouse=True)
def _mensual_fraccionada(request):
    """La póliza `mensual` de HU-033 como la deja la emisión: Mensual → Fraccionado."""
    if "mensual" in request.fixturenames:
        poliza = request.getfixturevalue("mensual")
        Poliza.objects.filter(pk=poliza.pk).update(forma_pago=F.FRACCIONADO)
        poliza.forma_pago = F.FRACCIONADO


def plan_financiado(**extra):
    return {
        "forma_pago": "Financiado",
        "periodicidad": "Mensual",
        "numero_cuotas": 10,
        "dia_pago": 20,
        **extra,
    }


def test_hu059_cobros_cambia_el_plan_y_queda_en_la_actividad(mensual, cobrador, cliente_de):  # noqa: F811
    respuesta = cliente_de(cobrador).put(
        f"/api/polizas/{mensual.pk}/plan-de-pago", plan_financiado()
    )

    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert cuerpo["plan_texto"] == "Financiado · Mensual · 10 cuotas · día 20"
    assert (cuerpo["forma_pago"], cuerpo["numero_cuotas"], cuerpo["dia_pago"]) == (
        "Financiado",
        10,
        20,
    )
    assert cuerpo["puede_cambiar_plan"]
    vencimientos = [c["fecha_vencimiento"] for c in cuerpo["cuotas"]]
    # HOY = 15-jun: el 20 aún no pasa, la primera vence ese mismo mes.
    assert vencimientos[:2] == ["2026-06-20", "2026-07-20"] and len(vencimientos) == 10
    assert sum(D(c["valor"]) for c in cuerpo["cuotas"]) == D("1200000")
    evento = Bitacora.objects.filter(entidad_id=str(mensual.pk)).first()
    assert evento.datos["tipo"] == "plan_de_pago"
    assert evento.resumen == (
        "Cambió el plan de pago de «Fraccionado · Mensual» a "
        "«Financiado · Mensual · 10 cuotas · día 20»"
    )


def test_hu059_sin_cobros_ni_edicion_no_cambia_el_plan(mensual, usuario_asesor, cliente_de):  # noqa: F811
    respuesta = cliente_de(usuario_asesor).put(
        f"/api/polizas/{mensual.pk}/plan-de-pago", plan_financiado()
    )
    assert respuesta.status_code == 403


def test_hu059_vista_previa_no_guarda_y_avisa_lo_pagado(mensual, cobrador, cliente_de):  # noqa: F811
    cobros.registrar_pago(
        cobrador,
        mensual.pk,
        {"valor": D("100000"), "fecha": HOY, "recibido_por": "amer", "medio": "efectivo"},
    )
    antes = list(mensual.cuotas.order_by("numero").values_list("fecha_vencimiento", "valor"))

    respuesta = cliente_de(cobrador).post(
        f"/api/polizas/{mensual.pk}/plan-de-pago/vista-previa", plan_financiado(numero_cuotas=6)
    )

    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert (
        cuerpo["aviso"]
        == "Ya hay $ 100.000 pagados; el plan nuevo reparte los $ 1.100.000 pendientes"
    )
    # La cuota pagada cuenta como una de las 6 (CA-4) y no cambia.
    assert len(cuerpo["cuotas"]) == 6
    assert [c["conservada"] for c in cuerpo["cuotas"]] == [True] + [False] * 5
    assert antes == list(
        mensual.cuotas.order_by("numero").values_list("fecha_vencimiento", "valor")
    )
    mensual.refresh_from_db()
    assert (mensual.dia_pago, mensual.numero_cuotas) == (None, None)


def test_hu059_advierte_la_primera_cuota_a_mas_de_15_dias():
    poliza = Poliza(
        fecha_inicio=date(2026, 6, 1),
        fecha_fin=date(2027, 6, 1),
        periodicidad=P.MENSUAL,
        dia_pago=25,
    )
    assert plan_pago.advertencias(poliza) == [plan_pago.ADVERTENCIA_PRIMERA]
    poliza.dia_pago = 10
    assert plan_pago.advertencias(poliza) == []


def test_hu059_acuerdo_de_pago_con_valores_distintos(mensual, cobrador, cliente_de):  # noqa: F811
    cuerpo = (
        cliente_de(cobrador)
        .put(
            f"/api/polizas/{mensual.pk}/plan-de-pago",
            {
                "forma_pago": "Acuerdo",
                "periodicidad": "Mensual",
                "numero_cuotas": 3,
                "dia_pago": 20,
                "valores_cuotas": ["600000", "300000", "300000"],
            },
        )
        .json()
    )
    assert [D(c["valor"]) for c in cuerpo["cuotas"]] == [D("600000"), D("300000"), D("300000")]
    assert cuerpo["plan_texto"] == "Acuerdo de pago · Mensual · 3 cuotas · día 20"


def test_hu059_poliza_cancelada_no_cambia_el_plan(mensual, cobrador, cliente_de):  # noqa: F811
    Poliza.objects.filter(pk=mensual.pk).update(estado=Poliza.Estado.CANCELADA)
    respuesta = cliente_de(cobrador).put(
        f"/api/polizas/{mensual.pk}/plan-de-pago", plan_financiado()
    )
    assert respuesta.status_code == 409


# --- emisión y edición (CA-1, CA-2) ---------------------------------------------------------


def test_hu059_la_emision_guarda_el_plan(admin, datos_emision):  # noqa: F811
    poliza = emision.crear_poliza(
        admin,
        datos_emision(
            periodicidad=P.MENSUAL, forma_pago=F.FINANCIADO, numero_cuotas=6, dia_pago=16
        ),
    )

    assert (poliza.forma_pago, poliza.numero_cuotas, poliza.dia_pago) == (F.FINANCIADO, 6, 16)
    vencimientos = list(
        poliza.cuotas.order_by("numero").values_list("fecha_vencimiento", flat=True)
    )
    assert vencimientos[:2] == [date(2026, 6, 16), date(2026, 7, 16)] and len(vencimientos) == 6


def test_hu059_la_emision_sin_plan_sigue_como_antes(admin, datos_emision):  # noqa: F811
    poliza = emision.crear_poliza(admin, datos_emision(periodicidad=P.MENSUAL))
    assert (poliza.forma_pago, poliza.numero_cuotas, poliza.dia_pago) == (F.FRACCIONADO, None, None)
    assert poliza.cuotas.count() == 12


def test_hu059_editar_poliza_cambia_el_dia_y_las_cuotas(mensual, usuario_admin):  # noqa: F811
    edicion.editar(
        usuario_admin,
        mensual.pk,
        {"forma_pago": "Financiado", "periodicidad": "Mensual", "numero_cuotas": 4, "dia_pago": 25},
    )

    mensual.refresh_from_db()
    assert (mensual.forma_pago, mensual.numero_cuotas, mensual.dia_pago) == (F.FINANCIADO, 4, 25)
    vencimientos = list(
        mensual.cuotas.order_by("numero").values_list("fecha_vencimiento", flat=True)
    )
    assert vencimientos == [
        date(2026, 6, 25),
        date(2026, 7, 25),
        date(2026, 8, 25),
        date(2026, 9, 25),
    ]
    assert edicion.valores(mensual)["dia_pago"] == 25


def test_hu059_editar_a_contado_deja_una_cuota(mensual, usuario_admin):  # noqa: F811
    edicion.editar(usuario_admin, mensual.pk, {"forma_pago": "Contado"})
    mensual.refresh_from_db()
    assert (mensual.periodicidad, mensual.forma_pago) == (P.UNICA, F.CONTADO)
    assert mensual.cuotas.count() == 1


def test_hu059_acuerdo_con_una_cuota_pagada_respeta_los_valores(mensual, cobrador, cliente_de):  # noqa: F811
    """La pantalla manda un valor por cada cuota de la vista previa, la pagada incluida."""
    cobros.registrar_pago(
        cobrador,
        mensual.pk,
        {"valor": D("100000"), "fecha": HOY, "recibido_por": "amer", "medio": "efectivo"},
    )
    cuerpo = (
        cliente_de(cobrador)
        .put(
            f"/api/polizas/{mensual.pk}/plan-de-pago",
            {
                "forma_pago": "Acuerdo",
                "periodicidad": "Mensual",
                "numero_cuotas": 3,
                "dia_pago": 20,
                "valores_cuotas": ["100000", "500000", "600000"],
            },
        )
        .json()
    )
    assert [D(c["valor"]) for c in cuerpo["cuotas"]] == [D("100000"), D("500000"), D("600000")]
    assert cuerpo["cuotas"][0]["estado"] == "Pagada"


def test_hu059_la_cuota_pagada_sigue_siendo_la_primera_aunque_venza_despues(
    mensual,  # noqa: F811
    cobrador,  # noqa: F811
    cliente_de,
):
    """CA-4: la pagada vence el 15-jul; con el día 13 la primera cuota libre del plan cae el 13-jul.

    Aun así la pagada es la cuota 1 y las nuevas la siguen; volver a sincronizar no cambia nada.
    """
    cobros.registrar_pago(
        cobrador,
        mensual.pk,
        {"valor": D("100000"), "fecha": HOY, "recibido_por": "amer", "medio": "efectivo"},
    )

    respuesta = cliente_de(cobrador).put(
        f"/api/polizas/{mensual.pk}/plan-de-pago", plan_financiado(numero_cuotas=4, dia_pago=13)
    )

    assert respuesta.status_code == 200
    filas = [(c["numero"], c["fecha_vencimiento"], c["estado"]) for c in respuesta.json()["cuotas"]]
    assert filas == [
        (1, "2026-07-15", "Pagada"),
        (2, "2026-07-13", "Pendiente"),
        (3, "2026-08-13", "Pendiente"),
        (4, "2026-09-13", "Pendiente"),
    ]
    mensual.refresh_from_db()
    assert not cuotas.sincronizar(mensual).hubo_cambios
