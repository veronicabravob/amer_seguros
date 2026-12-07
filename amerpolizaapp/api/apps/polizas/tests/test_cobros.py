"""HU-029: bitácora de cobro (apps.polizas.cobros, design D1–D7)."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError

from apps.core.excepciones import AccesoNegado
from apps.core.models import Bitacora
from apps.polizas import cobros
from apps.polizas.models import GestionCobro, PagoCobro, Poliza
from apps.usuarios.models import Usuario

from .conftest import HOY

pytestmark = pytest.mark.usefixtures("hoy_fijo")

D = Decimal
R = GestionCobro.Resultado


@pytest.fixture
def cobrador(crear_usuario):
    return crear_usuario(
        correo="julian.castro@amerseguros.com", nombre="Julián Castro", rol=Usuario.Rol.COBROS
    )


@pytest.fixture
def poliza(crear_poliza):
    return crear_poliza()  # total a pagar $ 1.190.000


def gestion(resultado=R.VOLVER_A_LLAMAR, **extra):
    return {
        "canal": "whatsapp",
        "resultado": resultado,
        "observacion": "Habló con el tomador",
        **extra,
    }


# --- CA-1 / RN-1 / RN-2: gestiones ---------------------------------------------------------


def test_hu029_ca1_registra_la_gestion_y_la_ordena_de_la_mas_reciente(poliza, cobrador):
    primera = cobros.registrar_gestion(cobrador, poliza.pk, gestion(R.NO_CONTESTA))
    segunda = cobros.registrar_gestion(
        cobrador, poliza.pk, gestion(proximo_contacto=HOY + timedelta(days=3))
    )

    datos = cobros.bitacora(cobrador, poliza.pk)
    assert [g.pk for g in datos["gestiones"]] == [segunda.pk, primera.pk]
    assert segunda.get_canal_display() == "WhatsApp"
    assert segunda.creado_por == cobrador
    assert datos["proximo_contacto"] == HOY + timedelta(days=3)


def test_hu029_ca1_deja_el_evento_en_la_actividad(poliza, cobrador):
    g = cobros.registrar_gestion(cobrador, poliza.pk, gestion())

    evento = Bitacora.objects.filter(entidad="polizas.Poliza", entidad_id=str(poliza.pk)).first()
    assert evento.resumen == "Gestión de cobro por WhatsApp: Volver a llamar"
    assert evento.datos == {"tipo": "cobro", "gestion_id": g.pk, "resultado": "volver_a_llamar"}


@pytest.mark.parametrize("canal", ["llamada", "whatsapp", "correo", "visita"])
def test_hu029_rn1_canales_validos(poliza, cobrador, canal):
    assert cobros.registrar_gestion(cobrador, poliza.pk, gestion(canal=canal)).canal == canal


def test_hu029_rn1_canal_o_resultado_desconocidos(poliza, cobrador):
    with pytest.raises(ValidationError) as error:
        cobros.registrar_gestion(cobrador, poliza.pk, gestion(canal="fax", resultado="otro"))
    assert {"canal", "resultado"} <= set(error.value.message_dict)


def test_hu029_observacion_obligatoria(poliza, cobrador):
    with pytest.raises(ValidationError) as error:
        cobros.registrar_gestion(cobrador, poliza.pk, gestion(observacion="  "))
    assert error.value.message_dict["observacion"] == [cobros.MENSAJE_OBSERVACION]


def test_hu029_proximo_contacto_no_puede_ser_pasado(poliza, cobrador):
    with pytest.raises(ValidationError) as error:
        cobros.registrar_gestion(
            cobrador, poliza.pk, gestion(proximo_contacto=HOY - timedelta(days=1))
        )
    assert error.value.message_dict["proximo_contacto"] == [cobros.MENSAJE_PROXIMO_PASADO]


def test_hu029_rn2_la_gestion_no_se_edita_ni_se_borra(poliza, cobrador):
    g = cobros.registrar_gestion(cobrador, poliza.pk, gestion())

    g.observacion = "Otra cosa"
    with pytest.raises(ValidationError):
        g.save()
    with pytest.raises(ValidationError):
        g.delete()
    g.refresh_from_db()
    assert g.observacion == "Habló con el tomador"


# --- CA-2 / D3: estado de cobro --------------------------------------------------------------


def test_hu029_ca2_pago_comprometido_con_su_fecha(poliza, cobrador):
    fecha = HOY + timedelta(days=5)
    cobros.registrar_gestion(
        cobrador, poliza.pk, gestion(R.PAGO_COMPROMETIDO, fecha_compromiso=fecha)
    )

    estado = cobros.estado_de_cobro(poliza)
    assert estado.estado == cobros.ESTADO_COMPROMETIDO
    assert estado.fecha_compromiso == fecha
    # D5: sin próximo contacto, se vuelve a llamar el día comprometido.
    assert estado.proximo_contacto == fecha


@pytest.mark.parametrize(
    ("extra", "mensaje"),
    [
        ({}, cobros.MENSAJE_FECHA_COMPROMISO),
        ({"fecha_compromiso": HOY - timedelta(days=1)}, cobros.MENSAJE_COMPROMISO_PASADO),
    ],
)
def test_hu029_ca2_compromiso_exige_fecha_valida(poliza, cobrador, extra, mensaje):
    with pytest.raises(ValidationError) as error:
        cobros.registrar_gestion(cobrador, poliza.pk, gestion(R.PAGO_COMPROMETIDO, **extra))
    assert error.value.message_dict["fecha_compromiso"] == [mensaje]


def test_hu029_d3_la_fecha_comprometida_se_ignora_en_otros_resultados(poliza, cobrador):
    g = cobros.registrar_gestion(
        cobrador, poliza.pk, gestion(R.NO_CONTESTA, fecha_compromiso=HOY + timedelta(days=2))
    )
    assert g.fecha_compromiso is None


def test_hu029_d3_estados(poliza, cobrador, monkeypatch):
    assert cobros.estado_de_cobro(poliza).estado == cobros.ESTADO_PENDIENTE

    cobros.registrar_gestion(
        cobrador, poliza.pk, gestion(R.PAGO_COMPROMETIDO, fecha_compromiso=HOY + timedelta(days=2))
    )
    despues = HOY + timedelta(days=3)
    assert cobros.estado_de_cobro(poliza, despues).estado == cobros.ESTADO_MORA

    cobros.registrar_gestion(cobrador, poliza.pk, gestion(R.VOLVER_A_LLAMAR))
    assert cobros.estado_de_cobro(poliza, despues).estado == cobros.ESTADO_PENDIENTE

    cobros.registrar_pago(cobrador, poliza.pk, {"valor": D("1190000"), "fecha": HOY})
    estado = cobros.estado_de_cobro(poliza)
    assert (estado.estado, estado.saldo) == (cobros.ESTADO_PAGADA, D("0"))


# --- CA-3 / RN-3 / D4: pagos -----------------------------------------------------------------


def test_hu029_ca3_el_pago_disminuye_el_saldo_y_queda_en_la_actividad(poliza, cobrador):
    pago = cobros.registrar_pago(
        cobrador, poliza.pk, {"valor": D("190000"), "fecha": HOY, "referencia": " Transf  123 "}
    )

    estado = cobros.estado_de_cobro(poliza)
    assert (estado.pagado, estado.saldo) == (D("190000"), D("1000000"))
    assert pago.referencia == "Transf 123"
    evento = Bitacora.objects.filter(entidad_id=str(poliza.pk)).first()
    assert evento.resumen == "Registró un pago de $ 190.000 · saldo $ 1.000.000"
    assert evento.datos["tipo"] == "pago"
    assert evento.datos["cambios"] == {"saldo": {"antes": "1190000.00", "despues": "1000000.00"}}


def test_hu029_rn3_el_pago_no_excede_el_saldo(poliza, cobrador):
    cobros.registrar_pago(cobrador, poliza.pk, {"valor": D("1000000"), "fecha": HOY})

    with pytest.raises(ValidationError) as error:
        cobros.registrar_pago(cobrador, poliza.pk, {"valor": D("190000.01"), "fecha": HOY})
    assert error.value.message_dict["valor"] == [
        "El pago no puede exceder el saldo pendiente ($ 190.000)"
    ]
    # Justo el saldo sí.
    cobros.registrar_pago(cobrador, poliza.pk, {"valor": D("190000"), "fecha": HOY})
    with pytest.raises(ValidationError) as error:
        cobros.registrar_pago(cobrador, poliza.pk, {"valor": D("1"), "fecha": HOY})
    assert error.value.message_dict["valor"] == [cobros.MENSAJE_SIN_SALDO]


@pytest.mark.parametrize(
    ("datos", "campo"),
    [
        ({"valor": D("0")}, "valor"),
        ({"valor": D("-5")}, "valor"),
        ({"valor": None}, "valor"),
        ({"valor": D("10"), "fecha": HOY + timedelta(days=1)}, "fecha"),
    ],
)
def test_hu029_pago_no_valido(poliza, cobrador, datos, campo):
    with pytest.raises(ValidationError) as error:
        cobros.registrar_pago(cobrador, poliza.pk, datos)
    assert campo in error.value.message_dict
    assert not PagoCobro.objects.exists()


def test_hu029_d4_sin_fecha_el_pago_es_de_hoy(poliza, cobrador):
    assert cobros.registrar_pago(cobrador, poliza.pk, {"valor": D("10")}).fecha == HOY


def test_hu029_d4_el_saldo_sigue_al_total_y_nunca_es_negativo(poliza, cobrador):
    cobros.registrar_pago(cobrador, poliza.pk, {"valor": D("1190000"), "fecha": HOY})
    Poliza.objects.filter(pk=poliza.pk).update(total_pagar=D("1000000"))
    poliza.refresh_from_db()
    assert cobros.estado_de_cobro(poliza).saldo == D("0")


def test_hu029_rn2_el_pago_no_se_edita(poliza, cobrador):
    pago = cobros.registrar_pago(cobrador, poliza.pk, {"valor": D("10"), "fecha": HOY})
    pago.valor = D("20")
    with pytest.raises(ValidationError):
        pago.save()


# --- CA-4 / D6: permisos ----------------------------------------------------------------------


def test_hu029_ca4_el_asesor_lee_pero_no_registra(poliza, usuario_asesor):
    datos = cobros.bitacora(usuario_asesor, poliza.pk)
    assert datos["puede_registrar"] is False
    with pytest.raises(AccesoNegado):
        cobros.registrar_gestion(usuario_asesor, poliza.pk, gestion())
    with pytest.raises(AccesoNegado):
        cobros.registrar_pago(usuario_asesor, poliza.pk, {"valor": D("10")})
    assert not GestionCobro.objects.exists()


# --- CA-5 / D5: cobros pendientes -------------------------------------------------------------


def test_hu029_ca5_pendiente_cuando_llega_el_proximo_contacto(poliza, crear_poliza, cobrador):
    otra = crear_poliza()
    sin_gestion = crear_poliza()
    cobros.registrar_gestion(cobrador, poliza.pk, gestion(proximo_contacto=HOY))
    cobros.registrar_gestion(cobrador, otra.pk, gestion(proximo_contacto=HOY + timedelta(days=2)))

    pendientes = cobros.con_cobro_pendiente(Poliza.objects.all(), HOY)
    assert list(pendientes) == [poliza]
    assert cobros.estado_de_cobro(poliza).pendiente
    assert not cobros.estado_de_cobro(otra).pendiente
    # Cuando llega su fecha, la otra también.
    en_dos_dias = cobros.con_cobro_pendiente(Poliza.objects.all(), HOY + timedelta(days=2))
    assert set(en_dos_dias) == {poliza, otra}
    assert sin_gestion not in en_dos_dias


def test_hu029_ca5_deja_de_estar_pendiente_al_saldar_o_con_otra_gestion(
    poliza, crear_poliza, cobrador
):
    cobros.registrar_gestion(cobrador, poliza.pk, gestion(proximo_contacto=HOY))
    cobros.registrar_pago(cobrador, poliza.pk, {"valor": D("1190000"), "fecha": HOY})
    assert not cobros.con_cobro_pendiente(Poliza.objects.all(), HOY).exists()

    otra = crear_poliza()
    cobros.registrar_gestion(cobrador, otra.pk, gestion(proximo_contacto=HOY))
    cobros.registrar_gestion(cobrador, otra.pk, gestion(proximo_contacto=HOY + timedelta(days=7)))
    assert not cobros.con_cobro_pendiente(Poliza.objects.all(), HOY).exists()


def test_hu029_ca5_pago_parcial_sigue_pendiente(poliza, cobrador):
    cobros.registrar_gestion(cobrador, poliza.pk, gestion(proximo_contacto=HOY))
    cobros.registrar_pago(cobrador, poliza.pk, {"valor": D("100000"), "fecha": HOY})
    assert list(cobros.con_cobro_pendiente(Poliza.objects.all())) == [poliza]


# --- API (D7) ---------------------------------------------------------------------------------


def test_hu029_endpoints(poliza, cobrador, cliente_de):
    cliente = cliente_de(cobrador)
    base = f"/api/polizas/{poliza.pk}"

    r = cliente.post(
        f"{base}/cobros",
        gestion(R.PAGO_COMPROMETIDO, fecha_compromiso=(HOY + timedelta(days=4)).isoformat()),
    )
    assert r.status_code == 201, r.content
    assert r.json()["resultado_texto"] == "Pago comprometido"
    assert r.json()["canal_texto"] == "WhatsApp"
    r = cliente.post(f"{base}/pagos", {"valor": "190000", "fecha": HOY.isoformat()})
    assert r.status_code == 201, r.content

    datos = cliente.get(f"{base}/cobros").json()
    assert datos["estado"] == "Pago comprometido"
    assert datos["fecha_compromiso"] == (HOY + timedelta(days=4)).isoformat()
    assert (datos["total_pagar"], datos["pagado"], datos["saldo"]) == (
        "1190000.00",
        "190000.00",
        "1000000.00",
    )
    assert datos["puede_registrar"] is True
    assert datos["gestiones"][0]["registrado_por"] == "Julián Castro"
    assert datos["pagos"][0]["valor"] == "190000.00"

    r = cliente.post(f"{base}/pagos", {"valor": "2000000", "fecha": HOY.isoformat()})
    assert r.status_code == 422 and r.json()["campo"] == "valor"


def test_hu029_endpoints_permisos(poliza, cliente_asesor, cliente_de, crear_usuario):
    base = f"/api/polizas/{poliza.pk}"
    # HU-049: el Técnico consulta y registra gestiones; un perfil desconocido no ve la bitácora.
    tecnico = cliente_de(crear_usuario(correo="tecnico@amerseguros.com", rol=Usuario.Rol.TECNICO))
    heredado = cliente_de(crear_usuario(correo="heredado@amerseguros.com", rol="Recepción"))

    assert cliente_asesor.get(f"{base}/cobros").status_code == 200
    assert cliente_asesor.post(f"{base}/cobros", gestion()).status_code == 403
    assert cliente_asesor.post(f"{base}/pagos", {"valor": "10"}).status_code == 403
    assert tecnico.get(f"{base}/cobros").status_code == 200
    assert tecnico.post(f"{base}/cobros", gestion()).status_code == 201
    assert heredado.get(f"{base}/cobros").status_code == 403
