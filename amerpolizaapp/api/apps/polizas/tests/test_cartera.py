"""HU-033: cartera de la póliza — pagos aplicados a cuotas, estado de cobro, periodicidad,
emisión y renovación con periodicidad, anexos, bandeja y endpoints (design D1, D5–D8)."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError

from apps.catalogos.models import ComisionRamo
from apps.core.excepciones import AccesoNegado, ReglaDeNegocio
from apps.core.models import Bitacora
from apps.parametros.models import MotivoPoliza
from apps.polizas import anexos, cobros, cuotas, emision, renovacion
from apps.polizas.models import GestionCobro, PagoCobro, Poliza
from apps.tablero import services as tablero
from apps.usuarios.models import Usuario

from .conftest import HOY

pytestmark = pytest.mark.usefixtures("hoy_fijo")

D = Decimal
P = Poliza.Periodicidad
R = PagoCobro.RecibidoPor


@pytest.fixture
def cobrador(crear_usuario):
    return crear_usuario(
        correo="julian.castro@amerseguros.com", nombre="Julián Castro", rol=Usuario.Rol.COBROS
    )


@pytest.fixture
def mensual(crear_poliza, usuario_asesor):
    """Póliza Mensual de 12 meses que empieza hoy: 12 cuotas de 100.000 (total 1.200.000)."""
    poliza = crear_poliza(inicio=0, fin=365, asesor=usuario_asesor)
    poliza.periodicidad = P.MENSUAL
    poliza.total_pagar = D("1200000")
    poliza.save()
    cuotas.sincronizar(poliza)
    return poliza


def estados(poliza):
    return [f["estado"] for f in cuotas.filas(poliza, HOY)]


# --- D6: pagos aplicados a cuotas -----------------------------------------------------------


def test_hu033_pago_cubre_una_cuota_y_abona_la_siguiente(mensual, cobrador):
    pago = cobros.registrar_pago(
        cobrador,
        mensual.pk,
        {"valor": D("150000"), "fecha": HOY, "recibido_por": "amer", "medio": "transferencia"},
    )

    assert (pago.recibido_por, pago.medio) == (R.AMER, PagoCobro.Medio.TRANSFERENCIA)
    assert [(a.cuota.numero, a.valor) for a in pago.aplicaciones.order_by("cuota__numero")] == [
        (1, D("100000")),
        (2, D("50000")),
    ]
    assert estados(mensual)[:3] == ["Pagada", "Parcial", "Pendiente"]
    evento = Bitacora.objects.filter(entidad_id=str(mensual.pk)).first()
    assert evento.resumen == "Registró un pago de $ 150.000 · saldo $ 1.050.000"
    assert evento.datos["recibido_por"] == "amer"
    assert evento.datos["medio"] == "transferencia"
    assert [c["valor"] for c in evento.datos["cuotas"]] == ["100000.00", "50000.00"]


def test_hu033_pago_directo_a_la_aseguradora_a_una_cuota_elegida(mensual, cobrador):
    tercera = mensual.cuotas.get(numero=3)
    pago = cobros.registrar_pago(
        cobrador,
        mensual.pk,
        {
            "valor": D("130000"),
            "recibido_por": "aseguradora",
            "medio": "link_aseguradora",
            "cuota_id": tercera.pk,
        },
    )

    assert pago.get_recibido_por_display() == "Aseguradora directo"
    # Primero la cuota elegida y el resto a la más antigua.
    assert [(a.cuota.numero, a.valor) for a in pago.aplicaciones.order_by("cuota__numero")] == [
        (1, D("30000")),
        (3, D("100000")),
    ]


@pytest.mark.parametrize(
    ("extra", "campo", "mensaje"),
    [
        ({"recibido_por": "sin_dato"}, "recibido_por", cobros.MENSAJE_RECIBIDO),
        ({"recibido_por": "otro"}, "recibido_por", cobros.MENSAJE_RECIBIDO),
        ({"medio": "cheque"}, "medio", cobros.MENSAJE_MEDIO),
        ({"cuota_id": 999999}, "cuota_id", cobros.MENSAJE_CUOTA),
    ],
)
def test_hu033_pago_con_datos_no_validos(mensual, cobrador, extra, campo, mensaje):
    with pytest.raises(ValidationError) as error:
        cobros.registrar_pago(cobrador, mensual.pk, {"valor": D("10"), **extra})
    assert error.value.message_dict[campo] == [mensaje]
    assert not PagoCobro.objects.exists()


def test_hu033_no_se_abona_a_una_cuota_pagada_ni_de_otra_poliza(mensual, crear_poliza, cobrador):
    cobros.registrar_pago(cobrador, mensual.pk, {"valor": D("100000")})
    otra = crear_poliza()
    cuotas.sincronizar(otra)
    for cuota in (mensual.cuotas.get(numero=1), otra.cuotas.get()):
        with pytest.raises(ValidationError) as error:
            cobros.registrar_pago(cobrador, mensual.pk, {"valor": D("10"), "cuota_id": cuota.pk})
        assert "cuota_id" in error.value.message_dict


def test_hu033_por_omision_amer_y_otro_medio(mensual, cobrador):
    pago = cobros.registrar_pago(cobrador, mensual.pk, {"valor": D("10")})
    assert (pago.recibido_por, pago.medio) == ("amer", "otro")


def test_hu033_rn3_el_tope_es_el_saldo_de_las_cuotas(mensual, cobrador):
    cobros.registrar_pago(cobrador, mensual.pk, {"valor": D("1199999")})
    with pytest.raises(ValidationError) as error:
        cobros.registrar_pago(cobrador, mensual.pk, {"valor": D("2")})
    assert error.value.message_dict["valor"] == [
        "El pago no puede exceder el saldo pendiente ($ 1)"
    ]


# --- D7: estado de cobro --------------------------------------------------------------------


def test_hu033_cuota_vencida_deja_la_poliza_en_mora(crear_poliza, cobrador):
    poliza = crear_poliza(inicio=-45, fin=320)  # Única: vence a los 30 días, hace 15
    cuotas.sincronizar(poliza)

    estado = cobros.estado_de_cobro(poliza)
    assert (estado.estado, estado.cuotas_vencidas, estado.saldo_vencido) == (
        cobros.ESTADO_MORA,
        1,
        D("1190000"),
    )
    # Un compromiso vigente manda sobre la mora.
    cobros.registrar_gestion(
        cobrador,
        poliza.pk,
        {
            "canal": "llamada",
            "resultado": GestionCobro.Resultado.PAGO_COMPROMETIDO,
            "observacion": "Paga el viernes",
            "fecha_compromiso": HOY + timedelta(days=3),
        },
    )
    assert cobros.estado_de_cobro(poliza).estado == cobros.ESTADO_COMPROMETIDO


def test_hu033_una_poliza_cancelada_no_queda_en_mora(crear_poliza):
    poliza = crear_poliza(inicio=-45, fin=320, estado=Poliza.Estado.CANCELADA)
    cuotas.sincronizar(poliza)
    estado = cobros.estado_de_cobro(poliza)
    assert (estado.estado, estado.cuotas_vencidas) == (cobros.ESTADO_PENDIENTE, 0)


def test_hu033_la_bitacora_materializa_las_cuotas_y_trae_la_cartera(crear_poliza, cobrador):
    poliza = crear_poliza(forma_pago=Poliza.FormaPago.FINANCIADO, inicio=0, fin=365)

    datos = cobros.bitacora(cobrador, poliza.pk)

    assert datos["periodicidad"] == "Mensual" and datos["periodicidad_valor"] == P.MENSUAL
    assert [c["etiqueta"] for c in datos["cuotas"]][:2] == ["1/12", "2/12"]
    assert datos["cuotas"][0]["fecha_vencimiento"] == HOY + timedelta(days=30)
    assert datos["puede_cambiar_periodicidad"] is True  # HU-049: Cobros edita pólizas


# --- D5: cambio de periodicidad -------------------------------------------------------------


def test_hu033_cambiar_periodicidad_regenera_y_deja_el_evento(mensual, usuario_tecnico):
    cobros.cambiar_periodicidad(usuario_tecnico, mensual.pk, P.TRIMESTRAL)

    mensual.refresh_from_db()
    assert mensual.periodicidad == P.TRIMESTRAL
    assert mensual.forma_pago == Poliza.FormaPago.FRACCIONADO
    assert mensual.cuotas.count() == 4
    evento = Bitacora.objects.filter(entidad_id=str(mensual.pk)).first()
    assert evento.resumen == "Cambió la periodicidad de Mensual a Trimestral"
    # La misma periodicidad no hace nada.
    cobros.cambiar_periodicidad(usuario_tecnico, mensual.pk, P.TRIMESTRAL)
    assert Bitacora.objects.filter(datos__tipo="periodicidad").count() == 1


def test_hu033_cambiar_periodicidad_exige_editar_la_poliza(mensual, usuario_asesor, crear_usuario):
    """HU-049: el asesor comercial no edita pólizas, ni siquiera la suya."""
    otro = crear_usuario(correo="otro@amerseguros.com", rol=Usuario.Rol.ASESOR)
    for usuario in (usuario_asesor, otro):
        with pytest.raises(AccesoNegado):
            cobros.cambiar_periodicidad(usuario, mensual.pk, P.ANUAL)


def test_hu033_cambiar_periodicidad_valida(mensual, usuario_tecnico):
    with pytest.raises(ValidationError) as error:
        cobros.cambiar_periodicidad(usuario_tecnico, mensual.pk, "Quincenal")
    assert error.value.message_dict["periodicidad"] == [cobros.MENSAJE_PERIODICIDAD]
    Poliza.objects.filter(pk=mensual.pk).update(estado=Poliza.Estado.CANCELADA)
    with pytest.raises(ReglaDeNegocio) as regla:
        cobros.cambiar_periodicidad(usuario_tecnico, mensual.pk, P.ANUAL)
    assert regla.value.codigo == "poliza_cancelada"


# --- D1: emisión, renovación y anexos -------------------------------------------------------


@pytest.fixture
def admin(crear_usuario, crear_sede, crear_vendedor):
    usuario = crear_usuario(correo="admin.cartera@amerseguros.com", sede=crear_sede("Duitama"))
    crear_vendedor(usuario=usuario)
    return usuario


@pytest.fixture
def datos_emision(crear_ramo, crear_aseguradora, crear_cliente_poliza):
    ramo = crear_ramo()
    aseguradora = crear_aseguradora()
    ComisionRamo.objects.create(ramo=ramo, aseguradora=aseguradora, pct=D("10"))
    cliente = crear_cliente_poliza()

    def _datos(**extra):
        datos = {
            "numero": "MEN-0001",
            "cliente_id": cliente.pk,
            "aseguradora_id": aseguradora.pk,
            "ramo_id": ramo.pk,
            "fecha_inicio": HOY,
            "fecha_fin": HOY + timedelta(days=365),
            "riesgo": "Placa XYZ-123",
            "prima_neta": D("1000000"),
            **extra,
        }
        # HU-051: obligatoria; por omisión, hoy o el inicio si es anterior.
        datos.setdefault("fecha_expedicion", min(HOY, datos.get("fecha_inicio") or HOY))
        return datos

    return _datos


def test_hu033_emision_mensual_genera_12_cuotas(admin, datos_emision):
    poliza = emision.crear_poliza(admin, datos_emision(periodicidad=P.MENSUAL))

    assert (poliza.periodicidad, poliza.forma_pago) == (P.MENSUAL, Poliza.FormaPago.FRACCIONADO)
    assert poliza.cuotas.count() == 12
    assert sum(c.valor for c in poliza.cuotas.all()) == poliza.total_pagar


def test_hu033_emision_sin_periodicidad_es_unica_y_contado(admin, datos_emision):
    poliza = emision.crear_poliza(admin, datos_emision())
    assert (poliza.periodicidad, poliza.forma_pago) == (P.UNICA, Poliza.FormaPago.CONTADO)
    assert poliza.cuotas.count() == 1


def test_hu033_la_renovacion_hereda_la_periodicidad(admin, datos_emision):
    origen = emision.crear_poliza(
        admin,
        datos_emision(
            periodicidad=P.TRIMESTRAL,
            fecha_inicio=HOY - timedelta(days=360),
            fecha_fin=HOY + timedelta(days=5),
        ),
    )
    propuesta = renovacion.propuesta(admin, origen.pk)
    assert propuesta["datos"]["periodicidad"] == P.TRIMESTRAL
    datos = {**datos_emision(), **propuesta["datos"], "numero": "MEN-0002"}
    datos.pop("periodicidad")

    nueva = renovacion.renovar(admin, origen.pk, datos)

    assert nueva.periodicidad == P.TRIMESTRAL and nueva.cuotas.count() == 4


def test_hu033_d5_anexo_que_sube_el_total_reparte_sin_tocar_lo_pagado(
    admin, datos_emision, cobrador
):
    poliza = emision.crear_poliza(admin, datos_emision(periodicidad=P.MENSUAL))
    cobros.registrar_pago(cobrador, poliza.pk, {"valor": poliza.cuotas.get(numero=1).valor})
    primera = poliza.cuotas.get(numero=1)
    motivo = MotivoPoliza.objects.create(nombre="Aumento de valor", anexo=True)

    anexos.registrar(
        admin,
        poliza.pk,
        {
            "motivo_id": motivo.pk,
            "fecha": HOY,
            "fecha_expedicion": HOY,
            "descripcion": "Sube",
            "prima_neta": D("2000000"),
        },
    )

    poliza.refresh_from_db()
    actual = poliza.cuotas.get(numero=1)
    assert (actual.pk, actual.valor, actual.valor_pagado) == (
        primera.pk,
        primera.valor,
        primera.valor,
    )
    assert sum(c.valor for c in poliza.cuotas.all()) == poliza.total_pagar
    assert poliza.cuotas.count() == 12


# --- D7: bandeja ----------------------------------------------------------------------------


def test_hu033_con_cobro_pendiente_incluye_las_cuotas_vencidas(crear_poliza):
    vencida = crear_poliza(inicio=-60, fin=305)
    al_dia = crear_poliza(inicio=-10, fin=355)
    cancelada = crear_poliza(inicio=-60, fin=305, estado=Poliza.Estado.CANCELADA)
    for poliza in (vencida, al_dia, cancelada):
        cuotas.sincronizar(poliza)

    pendientes = list(cobros.con_cobro_pendiente(Poliza.objects.all(), HOY))
    assert pendientes == [vencida]
    fila = pendientes[0]
    assert fila.cuotas_vencidas == 1 and fila.fecha_cobro == HOY - timedelta(days=30)
    assert cobros.saldo_de_fila(fila) == D("1190000")
    assert not cobros.con_cobro_pendiente(Poliza.objects.all(), HOY, incluir_vencidas=False)


def test_hu033_saldo_de_fila_sin_cuotas_o_ya_pagadas(crear_poliza, cobrador):
    sin_cuotas = crear_poliza()
    assert cobros.saldo_de_fila(sin_cuotas) == D("1190000")
    pagada = crear_poliza()
    cobros.registrar_pago(cobrador, pagada.pk, {"valor": D("1190000")})
    assert cobros.saldo_de_fila(pagada) == D("0")


def test_hu033_para_hoy_de_cobros_con_cuotas_vencidas_y_no_el_del_asesor(
    crear_poliza, cobrador, usuario_asesor
):
    """HU-038 D7: las cuotas vencidas se cuentan en «Para hoy» de Cobros, no en el del asesor."""
    poliza = crear_poliza(inicio=-100, fin=265, asesor=usuario_asesor)
    poliza.periodicidad = P.MENSUAL
    poliza.save()
    cuotas.sincronizar(poliza)
    vencidas = poliza.cuotas.filter(fecha_vencimiento__lt=HOY)

    para_hoy = tablero.resumen(cobrador)["para_hoy"]
    assert para_hoy["cuotas_vencidas"] == {
        "cuotas": 3,
        "saldo": sum(c.valor for c in vencidas),
    }
    assert tablero.resumen(usuario_asesor)["para_hoy"]["cuotas_vencidas"] is None


# --- endpoints --------------------------------------------------------------------------------


def test_hu033_endpoints_de_cartera(mensual, cobrador, usuario_asesor, cliente_de):
    base = f"/api/polizas/{mensual.pk}"
    cobros_api = cliente_de(cobrador)

    cartera = cobros_api.get(f"{base}/cobros").json()
    assert len(cartera["cuotas"]) == 12 and cartera["cuotas"][0]["estado"] == "Pendiente"
    tercera = cartera["cuotas"][2]["id"]
    respuesta = cobros_api.post(
        f"{base}/pagos",
        {"valor": "50000", "recibido_por": "aseguradora", "medio": "efectivo", "cuota_id": tercera},
    )
    assert respuesta.status_code == 201
    pago = respuesta.json()
    assert pago["recibido_por_texto"] == "Aseguradora directo"
    assert pago["medio_texto"] == "Efectivo"
    assert pago["aplicaciones"] == [{"cuota_id": tercera, "numero": 3, "valor": "50000.00"}]
    error = cobros_api.post(f"{base}/pagos", {"valor": "10", "recibido_por": "nadie"})
    # HU-048: el esquema ya sólo admite las opciones del modelo (422 del esquema, con el detalle).
    assert error.status_code == 422
    assert error.json()["detalle"][0]["loc"][-1] == "recibido_por"

    # Cambiar la periodicidad (HU-049): el asesor dueño ya no edita pólizas; Cobros sí.
    asesor = cliente_de(usuario_asesor)
    assert asesor.put(f"{base}/periodicidad", {"periodicidad": "Anual"}).status_code == 403
    respuesta = cobros_api.put(f"{base}/periodicidad", {"periodicidad": "Trimestral"})
    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert cuerpo["periodicidad_valor"] == "Trimestral" and cuerpo["puede_cambiar_periodicidad"]
    # La cuota 3 (con abono) se conserva y su fecha no coincide con la rejilla trimestral:
    # quedan ella y las 4 trimestrales, y la suma sigue siendo el total.
    assert len(cuerpo["cuotas"]) == 5
    assert sum(D(c["valor"]) for c in cuerpo["cuotas"]) == D("1200000")
    assert cobros_api.put(f"{base}/periodicidad", {"periodicidad": "x"}).status_code == 422
