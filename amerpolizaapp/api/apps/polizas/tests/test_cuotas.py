"""HU-033: plan de cuotas de la póliza (apps.polizas.cuotas, design D1–D5 y D8)."""

import random
from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.db.models import Sum
from django.db.models.deletion import RestrictedError

from apps.importacion.models import RegistroImportado
from apps.polizas import cobros, cuotas, services
from apps.polizas.models import AplicacionPago, Cuota, PagoCobro, Poliza
from apps.usuarios.models import Usuario

from .conftest import HOY

pytestmark = pytest.mark.usefixtures("hoy_fijo")

D = Decimal
P = Poliza.Periodicidad


@pytest.fixture
def cobrador(crear_usuario):
    return crear_usuario(
        correo="julian.castro@amerseguros.com", nombre="Julián Castro", rol=Usuario.Rol.COBROS
    )


def con_plan(poliza: Poliza, periodicidad=P.MENSUAL, total=None) -> Poliza:
    """Fija periodicidad (y total) y genera el plan, como lo hace el alta."""
    poliza.periodicidad = periodicidad
    if total is not None:
        poliza.total_pagar = D(total)
    poliza.save()
    cuotas.sincronizar(poliza)
    return poliza


def plan_de(poliza: Poliza) -> list[tuple]:
    return list(
        poliza.cuotas.order_by("numero").values_list(
            "numero", "fecha_vencimiento", "valor", "valor_pagado"
        )
    )


# --- D2: número de cuotas y vencimientos ----------------------------------------------------

INICIO = date(2026, 1, 15)


@pytest.mark.parametrize(
    ("periodicidad", "fin", "esperado"),
    [
        (P.UNICA, date(2027, 1, 15), 1),
        (P.UNICA, date(2029, 1, 15), 1),  # Única ignora la vigencia
        (P.ANUAL, date(2027, 1, 15), 1),
        (P.ANUAL, date(2026, 12, 15), 1),  # 11 meses
        (P.ANUAL, date(2027, 2, 15), 1),  # 13 meses
        (P.ANUAL, date(2027, 7, 15), 2),  # 18 meses: mitad hacia arriba
        (P.ANUAL, date(2028, 1, 15), 2),
        (P.SEMESTRAL, date(2027, 1, 15), 2),
        (P.TRIMESTRAL, date(2027, 1, 15), 4),
        (P.TRIMESTRAL, date(2026, 12, 15), 4),  # 11 / 3 = 3,67 → 4
        (P.BIMESTRAL, date(2027, 1, 15), 6),
        (P.MENSUAL, date(2027, 1, 15), 12),
        (P.MENSUAL, date(2026, 12, 15), 11),
        (P.MENSUAL, date(2026, 1, 20), 1),  # vigencia de días: al menos una
    ],
)
def test_hu033_d2_numero_de_cuotas(periodicidad, fin, esperado):
    assert cuotas.numero_de_cuotas(periodicidad, INICIO, fin) == esperado


def test_hu033_d2_cada_cuota_vence_30_dias_despues_del_inicio_de_su_periodo():
    fechas = cuotas.fechas_de_vencimiento(P.TRIMESTRAL, date(2026, 1, 31), date(2027, 1, 31))

    # 31-ene + 3 meses = 30-abr (último día del mes); luego + 30 días.
    assert fechas == [
        date(2026, 3, 2),
        date(2026, 5, 30),
        date(2026, 8, 30),
        date(2026, 11, 30),
    ]


# --- D3: reparto exacto ---------------------------------------------------------------------


@pytest.mark.parametrize(
    ("total", "n", "esperado"),
    [
        ("1000001", 4, ["250000", "250000", "250000", "250001"]),
        ("1190000", 12, ["99167"] * 11 + ["99163"]),
        ("1190000.50", 2, ["595000", "595000.50"]),
        ("100", 1, ["100"]),
        ("5", 12, ["5"]),  # no alcanza un peso por cuota: una sola
        ("20", 12, ["1"] * 11 + ["9"]),  # la base redondeada (2) dejaría la última negativa
        ("0", 3, []),
        ("-5", 2, []),
        ("100", 0, []),
    ],
)
def test_hu033_d3_repartir(total, n, esperado):
    assert cuotas.repartir(D(total), n) == [D(v) for v in esperado]


def test_hu033_d3_la_suma_es_siempre_el_total_y_ninguna_cuota_es_cero_o_negativa():
    azar = random.Random(33)
    for _ in range(2000):
        total = D(azar.randint(1, 10**11)) / D(100)
        n = azar.randint(1, 60)
        valores = cuotas.repartir(total, n)
        assert sum(valores) == total.quantize(D("0.01"))
        assert all(v > 0 for v in valores)
        assert len(set(valores[:-1])) <= 1


def test_hu033_d3_plan_con_valor_maximo():
    total = D("999999999999.99")
    plan = cuotas.plan(total, P.MENSUAL, INICIO, date(2027, 1, 15))
    assert len(plan) == 12 and sum(v for _f, v in plan) == total


# --- D4: estado de la cuota -----------------------------------------------------------------


@pytest.mark.parametrize(
    ("valor", "pagado", "vence", "estado", "mora"),
    [
        ("100", "100", -5, cuotas.ESTADO_PAGADA, 0),
        ("100", "120", -5, cuotas.ESTADO_PAGADA, 0),
        ("100", "0", -10, cuotas.ESTADO_VENCIDA, 10),
        ("100", "40", -1, cuotas.ESTADO_VENCIDA, 1),
        ("100", "40", 0, cuotas.ESTADO_PARCIAL, 0),  # vence hoy: todavía no
        ("100", "0", 0, cuotas.ESTADO_PENDIENTE, 0),
        ("100", "0", 20, cuotas.ESTADO_PENDIENTE, 0),
    ],
)
def test_hu033_d4_estado_y_dias_de_mora(valor, pagado, vence, estado, mora):
    fecha = HOY + timedelta(days=vence)
    assert cuotas.estado_de_cuota(D(valor), D(pagado), fecha, HOY) == estado
    assert cuotas.dias_de_mora(fecha, HOY, D(valor) - D(pagado)) == mora


def test_hu033_d4_la_condicion_sql_es_la_misma_regla(crear_poliza):
    poliza = con_plan(crear_poliza(inicio=-100, fin=265), P.MENSUAL)
    primera, segunda = poliza.cuotas.order_by("numero")[:2]
    Cuota.objects.filter(pk=segunda.pk).update(valor_pagado=D("10"))
    for cuota in poliza.cuotas.all():
        estado = cuotas.estado_de_cuota(
            cuota.valor, cuota.valor_pagado, cuota.fecha_vencimiento, HOY
        )
        for clave, nombre in [*cuotas.ESTADOS_POR_COBRAR.items(), ("pagada", "Pagada")]:
            cumple = Cuota.objects.filter(cuotas.condicion_estado(clave, HOY), pk=cuota.pk)
            assert cumple.exists() == (estado == nombre), (cuota.numero, clave)
    with pytest.raises(ValueError):
        cuotas.condicion_estado("rara", HOY)
    assert primera.numero == 1


# --- D1: periodicidad -----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("texto", "esperada"),
    [
        ("Anual", P.ANUAL),
        ("MENSUAL ", P.MENSUAL),
        ("Trimestral", P.TRIMESTRAL),
        ("semestral", P.SEMESTRAL),
        ("Bimestral", P.BIMESTRAL),
        ("Pago único", P.UNICA),
        ("Contado", P.UNICA),
        ("Única", P.UNICA),
        ("Quincenal", None),
        ("", None),
        (None, None),
    ],
)
def test_hu033_d1_periodicidad_de_texto(texto, esperada):
    assert cuotas.periodicidad_de_texto(texto) == esperada


def test_hu033_d1_periodicidad_inicial_por_origen_o_por_forma_de_pago(crear_poliza):
    contado = crear_poliza()
    financiada = crear_poliza(forma_pago=Poliza.FormaPago.FINANCIADO)
    importada = crear_poliza(forma_pago=Poliza.FormaPago.FINANCIADO)
    rara = crear_poliza()
    for identificador, poliza, texto in (("1", importada, "Trimestral"), ("2", rara, "Quincenal")):
        RegistroImportado.objects.create(
            fuente="polizas",
            identificador=identificador,
            entidad="polizas.Poliza",
            objeto_id=poliza.pk,
            archivo="polizas.xlsx",
            hoja="Polizas",
            fila=2,
            datos={"PERIODICIDAD DEL PAGO": texto, "ESTADO CARTERA": "Sin pagos Asignados"},
        )

    assert cuotas.periodicidad_inicial(contado) == (P.UNICA, cuotas.ORIGEN_FORMA_PAGO)
    assert cuotas.periodicidad_inicial(financiada) == (P.MENSUAL, cuotas.ORIGEN_FORMA_PAGO)
    assert cuotas.periodicidad_inicial(importada) == (P.TRIMESTRAL, cuotas.ORIGEN_IMPORTADO)
    assert cuotas.periodicidad_inicial(rara) == (P.UNICA, cuotas.ORIGEN_FORMA_PAGO)


def test_hu033_d1_forma_de_pago_segun_las_cuotas():
    fin = date(2027, 1, 15)
    F = Poliza.FormaPago
    assert cuotas.forma_para(P.UNICA, INICIO, fin) == F.CONTADO
    assert cuotas.forma_para(P.ANUAL, INICIO, fin, F.FRACCIONADO) == F.CONTADO
    assert cuotas.forma_para(P.MENSUAL, INICIO, fin, F.CONTADO) == F.FRACCIONADO
    assert cuotas.forma_para(P.UNICA, INICIO, fin, F.FINANCIADO) == F.FINANCIADO


# --- generación al dar de alta (D5) ---------------------------------------------------------


def test_hu033_el_alta_genera_el_plan_y_la_suma_es_el_total(crear_poliza, usuario_admin):
    base = crear_poliza()
    poliza = Poliza(
        numero="NUEVA-1",
        aseguradora=base.aseguradora,
        ramo=base.ramo,
        cliente=base.cliente,
        fecha_inicio=HOY,
        fecha_fin=HOY + timedelta(days=365),
        prima_neta=D("1000000"),
        total_pagar=D("1190000"),
        periodicidad=P.MENSUAL,
    )

    services.registrar_alta(usuario_admin, poliza)

    plan = plan_de(poliza)
    assert [n for n, *_ in plan] == list(range(1, 13))
    assert plan[0][1] == HOY + timedelta(days=30)
    assert sum(v for *_, v, _p in plan) == D("1190000")
    assert poliza.cuotas.first().creado_por == usuario_admin


def test_hu033_sin_periodicidad_el_alta_la_toma_de_la_forma_de_pago(crear_poliza):
    poliza = crear_poliza(forma_pago=Poliza.FormaPago.FRACCIONADO, inicio=0, fin=365)

    cambio = cuotas.sincronizar(poliza)

    poliza.refresh_from_db()
    assert poliza.periodicidad == P.MENSUAL
    assert cambio.periodicidad_fijada == cuotas.ORIGEN_FORMA_PAGO
    assert poliza.cuotas.count() == 12


def test_hu033_poliza_sin_valor_no_tiene_cuotas(crear_poliza):
    poliza = con_plan(crear_poliza(), P.MENSUAL, total="0")
    assert not poliza.cuotas.exists()


def test_hu033_d5_sincronizar_dos_veces_no_escribe(crear_poliza):
    poliza = con_plan(crear_poliza(inicio=0, fin=365), P.TRIMESTRAL)
    antes = list(poliza.cuotas.values_list("id", "numero", "actualizado_en"))

    cambio = cuotas.sincronizar(poliza)

    assert not cambio.hubo_cambios
    assert list(poliza.cuotas.values_list("id", "numero", "actualizado_en")) == antes


# --- D5: regeneración sin tocar lo pagado ---------------------------------------------------


def test_hu033_d5_sube_el_total_y_la_cuota_pagada_no_cambia(crear_poliza, cobrador):
    poliza = con_plan(crear_poliza(inicio=0, fin=365), P.MENSUAL, total="1200000")
    cobros.registrar_pago(cobrador, poliza.pk, {"valor": D("100000"), "fecha": HOY})
    primera = poliza.cuotas.get(numero=1)

    poliza.total_pagar = D("2400000")
    poliza.save()
    cambio = cuotas.sincronizar(poliza)

    plan = plan_de(poliza)
    assert plan[0] == (1, primera.fecha_vencimiento, D("100000"), D("100000"))
    assert len(plan) == 12 and cambio.borradas == 11 and cambio.creadas == 11
    assert sum(v for *_, v, _p in plan) == D("2400000")
    assert poliza.cuotas.get(numero=1).pk == primera.pk
    assert AplicacionPago.objects.get().cuota_id == primera.pk


def test_hu033_d5_baja_el_total_rebaja_parciales_y_deja_saldo_a_favor(crear_poliza, cobrador):
    poliza = con_plan(crear_poliza(inicio=0, fin=365), P.MENSUAL, total="1200000")
    cobros.registrar_pago(cobrador, poliza.pk, {"valor": D("150000"), "fecha": HOY})

    poliza.total_pagar = D("170000")
    poliza.save()
    cuotas.sincronizar(poliza)
    # La parcial (100.000 con 50.000 pagados) baja a 70.000: total = 100.000 + 70.000.
    assert [(v, p) for *_, v, p in plan_de(poliza)] == [
        (D("100000"), D("100000")),
        (D("70000"), D("50000")),
    ]

    poliza.total_pagar = D("120000")
    poliza.save()
    cambio = cuotas.sincronizar(poliza)
    # Nunca por debajo de lo pagado: sobran 30.000 a favor del cliente.
    assert [(v, p) for *_, v, p in plan_de(poliza)] == [
        (D("100000"), D("100000")),
        (D("50000"), D("50000")),
    ]
    assert cambio.saldo_a_favor == D("30000")


def test_hu033_d5_cambio_de_periodicidad_con_cuotas_pagadas(crear_poliza, cobrador):
    poliza = con_plan(crear_poliza(inicio=0, fin=365), P.MENSUAL, total="1200000")
    cobros.registrar_pago(cobrador, poliza.pk, {"valor": D("200000"), "fecha": HOY})

    con_plan(poliza, P.TRIMESTRAL)

    plan = plan_de(poliza)
    # Las dos mensuales pagadas se quedan; el resto va a las fechas trimestrales libres.
    trimestrales = cuotas.fechas_de_vencimiento(P.TRIMESTRAL, HOY, HOY + timedelta(days=365))
    assert [f for _n, f, *_ in plan[2:]] == trimestrales[1:]
    assert [n for n, *_ in plan] == [1, 2, 3, 4, 5]
    assert sum(v for *_, v, _p in plan) == D("1200000")
    assert sum(p for *_, p in plan) == D("200000")


def test_hu033_d5_sin_fechas_libres_va_en_una_cuota_con_el_ultimo_vencimiento(
    crear_poliza, cobrador
):
    poliza = con_plan(crear_poliza(inicio=0, fin=365), P.UNICA, total="1000000")
    cobros.registrar_pago(cobrador, poliza.pk, {"valor": D("1000000"), "fecha": HOY})

    poliza.total_pagar = D("1300000")
    poliza.save()
    cuotas.sincronizar(poliza)

    plan = plan_de(poliza)
    assert [(n, v, p) for n, _f, v, p in plan] == [
        (1, D("1000000"), D("1000000")),
        (2, D("300000"), D("0")),
    ]
    assert plan[1][1] == plan[0][1]


def test_hu033_d5_cuota_con_abonos_no_se_borra_pero_cae_con_su_poliza(crear_poliza, cobrador):
    poliza = con_plan(crear_poliza(), P.UNICA)
    cobros.registrar_pago(cobrador, poliza.pk, {"valor": D("10"), "fecha": HOY})

    with pytest.raises(RestrictedError):
        poliza.cuotas.get().delete()

    Poliza.objects.filter(pk=poliza.pk).delete()
    assert not Cuota.objects.exists() and not PagoCobro.objects.exists()


# --- D6: aplicación de pagos ----------------------------------------------------------------


def test_hu033_d6_valor_pagado_es_la_suma_de_sus_aplicaciones(crear_poliza, cobrador):
    poliza = con_plan(crear_poliza(inicio=0, fin=365), P.MENSUAL, total="1200000")
    for valor in ("30000", "150000", "70000", "5000.50"):
        cobros.registrar_pago(cobrador, poliza.pk, {"valor": D(valor), "fecha": HOY})

    for cuota in poliza.cuotas.all():
        aplicado = cuota.aplicaciones.aggregate(t=Sum("valor"))["t"] or D("0")
        assert cuota.valor_pagado == aplicado
    assert sum(c.valor_pagado for c in poliza.cuotas.all()) == D("255000.50")


def test_hu033_d6_lo_que_no_cabe_queda_sin_aplicar(crear_poliza, usuario_admin):
    poliza = con_plan(crear_poliza(), P.UNICA, total="100")
    pago = PagoCobro.objects.create(poliza=poliza, valor=D("150"), fecha=HOY)

    aplicaciones = cuotas.aplicar(pago, D("150"))
    cuotas.aplicar(pago, D("50"))  # no queda saldo: nada que aplicar

    assert [a.valor for a in aplicaciones] == [D("100")]
    assert list(cuotas.polizas_con_pagos_sin_aplicar()) == [{"poliza_id": poliza.pk}]


def test_hu033_d6_reaplicar_a_la_misma_cuota_acumula(crear_poliza):
    poliza = con_plan(crear_poliza(), P.UNICA, total="100")
    pago = PagoCobro.objects.create(poliza=poliza, valor=D("60"), fecha=HOY)

    cuotas.aplicar(pago, D("20"))
    cuotas.aplicar(pago, D("40"))

    assert AplicacionPago.objects.get().valor == D("60")
    assert poliza.cuotas.get().valor_pagado == D("60")


# --- D8: materialización perezosa -----------------------------------------------------------


def test_hu033_d8_asegurar_materializa_y_aplica_los_pagos_anteriores(crear_poliza):
    poliza = crear_poliza(forma_pago=Poliza.FormaPago.FINANCIADO, inicio=0, fin=365)
    anterior = PagoCobro.objects.create(
        poliza=poliza, valor=D("200000"), fecha=HOY, recibido_por=PagoCobro.RecibidoPor.SIN_DATO
    )

    resultado = cuotas.asegurar(poliza)

    assert resultado.cambio.creadas == 12 and resultado.pagos_aplicados == 1
    # 1.190.000 / 12 = 99.167 por cuota: 99.167 + 99.167 + 1.666.
    assert sorted(a.valor for a in anterior.aplicaciones.all()) == [
        D("1666"),
        D("99167"),
        D("99167"),
    ]
    otra_vez = cuotas.asegurar(poliza)
    assert not otra_vez.cambio.hubo_cambios and otra_vez.pagos_aplicados == 0
