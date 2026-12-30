"""HU-060: cuotas por vencer (próximos 10 días) y recordatorio de pago por WhatsApp."""

from datetime import timedelta
from decimal import Decimal
from urllib.parse import unquote

import pytest
from django.core import mail
from django.test import override_settings

from apps.cobros import recordatorios, services
from apps.cobros.models import PlantillaCobro, RecordatorioCobro
from apps.core.models import Bitacora
from apps.notificaciones import services as avisos
from apps.polizas import cuotas
from apps.polizas.models import Cuota, GestionCobro, Poliza, RiesgoPoliza
from apps.tablero import services as tablero
from apps.usuarios.models import Usuario

from .conftest import HOY

pytestmark = pytest.mark.usefixtures("hoy_fijo")

D = Decimal
P = Poliza.Periodicidad
Clave = PlantillaCobro.Clave
LINK = "https://pagos.aseguradora-uno.example/pse"


@pytest.fixture
def cobrador(crear_usuario):
    return crear_usuario(
        correo="julian.castro@amerseguros.com", nombre="Julián Castro", rol=Usuario.Rol.COBROS
    )


@pytest.fixture
def aseguradora(crear_aseguradora):
    return crear_aseguradora(nombre="Aseguradora Uno", link_pago=LINK)


@pytest.fixture
def cliente(crear_cliente_poliza):
    return crear_cliente_poliza(nombre="Transportes Ficticios SAS", autoriza_datos=True)


def mensual(crear_poliza, cliente, aseguradora, inicio=-25, **extra):
    """Póliza Mensual de 1.200.000 (12 cuotas de 100.000) que empezó hace 25 días: la cuota 1
    vence en 5 días (inicio + 30) y la 2 en 35."""
    poliza = crear_poliza(
        inicio=inicio, fin=inicio + 365, cliente=cliente, aseguradora=aseguradora, **extra
    )
    poliza.periodicidad = P.MENSUAL
    poliza.total_pagar = D("1200000")
    poliza.save()
    cuotas.sincronizar(poliza)
    return poliza


@pytest.fixture
def poliza(crear_poliza, cliente, aseguradora):
    return mensual(crear_poliza, cliente, aseguradora, numero="AUT-1001", riesgo="ABC123")


def primera(poliza) -> Cuota:
    return poliza.cuotas.order_by("numero").first()


# --- Parte A: próximos 10 días (CA-1, CA-2) -------------------------------------------------


def test_hu060_ca1_proximos_10_dias_sin_las_vencidas_ni_las_lejanas(
    crear_poliza, cliente, aseguradora, cobrador
):
    mensual(crear_poliza, cliente, aseguradora, inicio=-25, numero="CER-1")
    vencida = mensual(crear_poliza, cliente, aseguradora, inicio=-40, numero="VEN-1")
    lejos = mensual(crear_poliza, cliente, aseguradora, inicio=-10, numero="LEJ-1")

    resultado = services.listar(cobrador, services.Filtros(proximos=10))
    numeros = [(f["poliza_numero"], f["numero"]) for f in resultado["resultados"]]
    assert numeros == [("CER-1", 1)]
    fila = resultado["resultados"][0]
    assert fila["fecha_vencimiento"] == HOY + timedelta(days=5)
    assert fila["link_pago"] is True
    assert fila["ultimo_recordatorio"] is None
    # La vencida (hace 10 días) y la lejana (en 20) no están.
    assert vencida.cuotas.filter(fecha_vencimiento__lt=HOY).exists()
    assert primera(lejos).fecha_vencimiento == HOY + timedelta(days=20)


def test_hu060_ca1_el_endpoint_acepta_proximos(poliza, cobrador, cliente_de):
    api = cliente_de(cobrador)
    respuesta = api.get("/api/cobros/por-cobrar?proximos=10")
    assert respuesta.status_code == 200
    assert [f["etiqueta"] for f in respuesta.json()["resultados"]] == ["1/12"]
    assert api.get("/api/cobros/por-cobrar?proximos=0").status_code == 422
    assert api.get("/api/cobros/por-cobrar?proximos=61").status_code == 422


def test_hu060_ca2_para_hoy_cuenta_las_cuotas_por_vencer(poliza, cobrador):
    para_hoy = tablero.resumen(cobrador)["para_hoy"]
    assert para_hoy["cuotas_por_vencer"] == {"cuotas": 1, "saldo": D("100000"), "dias": 10}


def test_hu060_ca3_pagada_sale_del_listado(poliza, cobrador):
    from apps.polizas import cobros

    cobros.registrar_pago(
        cobrador,
        poliza.pk,
        {"valor": D("100000"), "fecha": HOY, "cuota_id": primera(poliza).pk},
    )
    assert services.listar(cobrador, services.Filtros(proximos=10))["total"] == 0


# --- Parte B: el mensaje (CA-4, CA-5, CA-9) -------------------------------------------------


def test_hu060_ca4_recordatorio_con_valor_fecha_link_recibo_y_placa(poliza, cobrador):
    cuota = primera(poliza)
    recordatorios.cambiar_recibo(cobrador, cuota.pk, "  REC 2026-001 ")
    mensaje = recordatorios.de_cuota(cobrador, cuota.pk)

    assert mensaje.plantilla == Clave.RECORDATORIO
    texto = mensaje.texto
    assert texto.startswith("Hola, Transportes Ficticios SAS. Te saluda Julián Castro de AMER")
    assert "póliza AUT-1001" in texto and "cuota 1 de 12" in texto
    assert "Vehículo: ABC123" in texto
    assert "Valor a pagar: $ 100.000" in texto
    assert "N.º de recibo: REC 2026-001" in texto
    assert f"Puedes pagar en este link: {LINK}" in texto
    assert mensaje.avisos == []
    assert mensaje.bloqueo is None
    assert mensaje.telefono == "573100000000"
    assert unquote(mensaje.enlace_whatsapp.split("?text=")[1]) == texto


def test_hu060_ca9_sin_link_ni_recibo_ni_placa_se_quitan_esas_lineas(
    crear_poliza, cliente, crear_aseguradora, cobrador
):
    sin_link = crear_aseguradora(nombre="Aseguradora Dos")
    poliza = mensual(crear_poliza, cliente, sin_link, numero="RC-1", riesgo="")
    mensaje = recordatorios.de_cuota(cobrador, primera(poliza).pk)
    assert "link" not in mensaje.texto.lower()
    assert "recibo" not in mensaje.texto.lower()
    assert "Vehículo:" not in mensaje.texto
    assert mensaje.avisos == [recordatorios.MENSAJE_SIN_LINK]


def test_hu060_ca5_vencida_usa_riesgo_de_cancelacion_a_los_40_dias(
    crear_poliza, cliente, aseguradora, cobrador
):
    poliza = mensual(crear_poliza, cliente, aseguradora, inicio=-40)
    cuota = primera(poliza)  # venció hace 10 días
    mensaje = recordatorios.de_cuota(cobrador, cuota.pk)
    assert mensaje.plantilla == Clave.RIESGO_CANCELACION
    limite = cuota.fecha_vencimiento + timedelta(days=40)
    assert limite == HOY + timedelta(days=30)
    assert f"antes del {limite.day} de julio de 2026" in mensaje.texto
    # Se puede pedir la otra plantilla.
    otra = recordatorios.de_cuota(cobrador, cuota.pk, Clave.RECORDATORIO)
    assert otra.plantilla == Clave.RECORDATORIO


def test_hu060_ca5_plantilla_editable_y_restaurable(poliza, cobrador):
    recordatorios.guardar_plantilla(
        cobrador, Clave.RECORDATORIO, "Hola {cliente}: paga {valor} aquí {link}\r\n"
    )
    mensaje = recordatorios.de_cuota(cobrador, primera(poliza).pk)
    assert mensaje.texto == f"Hola Transportes Ficticios SAS: paga $ 100.000 aquí {LINK}"
    lista = {p["clave"]: p for p in recordatorios.listar_plantillas()}
    assert lista["recordatorio"]["por_omision"] is False
    assert lista["riesgo_cancelacion"]["por_omision"] is True

    restaurada = recordatorios.restaurar_plantilla(cobrador, Clave.RECORDATORIO)
    assert restaurada["por_omision"] is True
    assert restaurada["texto"] == recordatorios.POR_OMISION[Clave.RECORDATORIO]


@pytest.mark.parametrize(
    "texto, mensaje",
    [
        ("   ", "Escribe el texto de la plantilla"),
        ("Hola {nombre}", "No existe el campo {nombre}"),
        ("Hola {fecha_cancelacion}", "El campo {fecha_cancelacion} no se usa en esta plantilla"),
        ("x" * 2001, "El texto puede tener hasta 2000 caracteres"),
    ],
)
def test_hu060_ca5_plantilla_valida_los_campos(cobrador, texto, mensaje):
    from django.core.exceptions import ValidationError

    with pytest.raises(ValidationError) as error:
        recordatorios.guardar_plantilla(cobrador, Clave.RECORDATORIO, texto)
    assert error.value.message_dict["texto"][0].startswith(mensaje)


def test_hu060_ca5_endpoints_de_plantillas(cobrador, usuario_asesor, cliente_de):
    api = cliente_de(cobrador)
    lista = api.get("/api/cobros/plantillas").json()
    assert [p["clave"] for p in lista] == ["recordatorio", "riesgo_cancelacion", "varias_polizas"]
    assert "fecha_cancelacion" in lista[1]["campos"]
    url = "/api/cobros/plantillas/recordatorio"
    assert (
        api.put(url, {"texto": "Paga {valor}"}, content_type="application/json").json()["texto"]
        == "Paga {valor}"
    )
    error = api.put(url, {"texto": "Paga {x}"}, content_type="application/json")
    assert error.status_code == 422
    asesor = cliente_de(usuario_asesor)
    assert asesor.get("/api/cobros/plantillas").status_code == 200
    assert asesor.put(url, {"texto": "x"}, content_type="application/json").status_code == 403
    assert api.delete(url).json()["por_omision"] is True
    otra = api.put("/api/cobros/plantillas/otra", {"texto": "x"}, content_type="application/json")
    assert otra.status_code == 404


# --- CA-8: varias pólizas o vehículos --------------------------------------------------------


def test_hu060_ca8_un_mensaje_con_las_polizas_y_los_vehiculos_del_cliente(
    crear_poliza, cliente, aseguradora, crear_aseguradora, cobrador
):
    colectiva = mensual(crear_poliza, cliente, aseguradora, numero="COL-1", riesgo="")
    for placa in ("ABC123", "XYZ789"):
        RiesgoPoliza.objects.create(
            poliza=colectiva,
            placa=placa,
            nombre_asegurado="Conductor",
            numero_identificacion="1000",
            prima_neta=D("600000"),
            fecha_ingreso=HOY,
        )
    sin_link = crear_aseguradora(nombre="Aseguradora Dos")
    otra = mensual(crear_poliza, cliente, sin_link, inicio=-22, numero="RC-2", riesgo="")
    mensual(crear_poliza, cliente, aseguradora, inicio=-10, numero="LEJ-2")  # en 20 días

    mensaje = recordatorios.de_cliente(cobrador, cliente.pk)
    assert mensaje.plantilla == Clave.VARIAS_POLIZAS
    lineas = [linea for linea in mensaje.texto.split("\n") if linea.startswith("• ")]
    assert len(lineas) == 2
    inicio = "• Póliza COL-1 de Autos/Vehículos · Livianos (ABC123, XYZ789) con "
    assert lineas[0].startswith(inicio)
    assert lineas[0].endswith(f"Link: {LINK}")
    assert lineas[1].startswith("• Póliza RC-2 ")
    assert "Total a pagar: $ 200.000" in mensaje.texto
    assert mensaje.avisos == [f"{recordatorios.MENSAJE_SIN_LINK}: Aseguradora Dos"]
    assert set(mensaje.cuotas) == {primera(colectiva).pk, primera(otra).pk}


def test_hu060_ca8_sin_cuotas_por_vencer_es_409(crear_poliza, cliente, aseguradora, cobrador):
    from apps.core.excepciones import ReglaDeNegocio

    mensual(crear_poliza, cliente, aseguradora, inicio=-10)
    with pytest.raises(ReglaDeNegocio) as error:
        recordatorios.de_cliente(cobrador, cliente.pk)
    assert error.value.codigo == "sin_cuotas"


# --- CA-6 y reglas: el envío ----------------------------------------------------------------


def test_hu060_ca6_registra_el_envio_y_la_gestion_en_la_bitacora(poliza, cobrador, cliente_de):
    api = cliente_de(cobrador)
    cuota = primera(poliza)
    cuerpo = {"cuotas": [cuota.pk], "plantilla": "recordatorio"}
    respuesta = api.post("/api/cobros/recordatorios", cuerpo, content_type="application/json")
    assert respuesta.status_code == 201
    assert respuesta.json() == {"registrados": 1, "plantilla": "recordatorio"}

    gestion = GestionCobro.objects.get(poliza=poliza)
    assert gestion.canal == "whatsapp" and gestion.resultado == "recordatorio_enviado"
    assert gestion.observacion == "Recordatorio de pago por WhatsApp · cuota 1 · $ 100.000"
    evento = Bitacora.objects.filter(entidad_id=poliza.pk).order_by("-id").first()
    assert evento.resumen == "Recordatorio enviado por WhatsApp: recordatorio de pago"
    fila = services.listar(cobrador, services.Filtros(proximos=10))["resultados"][0]
    assert fila["ultimo_recordatorio"] is not None
    assert recordatorios.de_cuota(cobrador, cuota.pk).enviado_en is not None

    # RN-2: otra vez pide confirmación.
    repetido = api.post("/api/cobros/recordatorios", cuerpo, content_type="application/json")
    assert repetido.status_code == 409 and repetido.json()["codigo"] == "ya_enviado"
    cuerpo["confirmar"] = True
    assert (
        api.post("/api/cobros/recordatorios", cuerpo, content_type="application/json").status_code
        == 201
    )
    assert RecordatorioCobro.objects.filter(cuota=cuota).count() == 2
    # Otra plantilla de la misma cuota no es un repetido.
    otra = {"cuotas": [cuota.pk], "plantilla": "riesgo_cancelacion"}
    assert (
        api.post("/api/cobros/recordatorios", otra, content_type="application/json").status_code
        == 201
    )


def test_hu060_rn1_sin_autorizacion_no_se_envia(poliza, cliente, cobrador, cliente_de):
    cliente.notif_cobros_por_vencer = False
    cliente.save()
    cuota = primera(poliza)
    assert recordatorios.de_cuota(cobrador, cuota.pk).bloqueo == (
        recordatorios.MENSAJE_SIN_AUTORIZACION
    )
    respuesta = cliente_de(cobrador).post(
        "/api/cobros/recordatorios",
        {"cuotas": [cuota.pk], "plantilla": "recordatorio"},
        content_type="application/json",
    )
    assert respuesta.status_code == 409 and respuesta.json()["codigo"] == "sin_autorizacion"
    assert not RecordatorioCobro.objects.exists()


def test_hu060_el_asesor_ve_el_mensaje_pero_no_registra_el_envio(
    poliza, usuario_asesor, cliente_de
):
    poliza.asesor = usuario_asesor
    poliza.save()
    api = cliente_de(usuario_asesor)
    cuota = primera(poliza)
    assert api.get(f"/api/cobros/cuotas/{cuota.pk}/recordatorio").status_code == 200
    respuesta = api.post(
        "/api/cobros/recordatorios",
        {"cuotas": [cuota.pk], "plantilla": "recordatorio"},
        content_type="application/json",
    )
    assert respuesta.status_code == 403
    recibo = api.patch(
        f"/api/cobros/cuotas/{cuota.pk}/recibo",
        {"numero_recibo_aseguradora": "1"},
        content_type="application/json",
    )
    assert recibo.status_code == 403


def test_hu060_cuota_pagada_o_ajena_es_404(poliza, cobrador, crear_usuario, cliente_de):
    from apps.polizas import cobros

    cuota = primera(poliza)
    cobros.registrar_pago(cobrador, poliza.pk, {"valor": D("100000"), "cuota_id": cuota.pk})
    api = cliente_de(cobrador)
    assert api.get(f"/api/cobros/cuotas/{cuota.pk}/recordatorio").status_code == 404
    assert api.get("/api/cobros/cuotas/999999/recordatorio").status_code == 404


def test_hu060_telefonos_para_whatsapp():
    assert recordatorios.telefono_whatsapp("310 555 1234") == "573105551234"
    assert recordatorios.telefono_whatsapp("+57 (310) 555-1234") == "573105551234"
    assert recordatorios.telefono_whatsapp("601 555 1234") == "6015551234"
    assert recordatorios.telefono_whatsapp("555 12") == ""
    assert recordatorios.telefono_whatsapp("") == ""


def test_hu060_sin_telefono_lo_avisa(poliza, cliente, cobrador):
    cliente.telefono = ""
    cliente.save()
    mensaje = recordatorios.de_cuota(cobrador, primera(poliza).pk)
    assert recordatorios.MENSAJE_SIN_TELEFONO in mensaje.avisos
    assert mensaje.enlace_whatsapp.startswith("https://wa.me/?text=")


# --- CA-4b: recibo por cuota ----------------------------------------------------------------


def test_hu060_ca4b_recibo_por_cuota_en_la_cartera_y_la_bitacora(poliza, cobrador, cliente_de):
    cuota = primera(poliza)
    api = cliente_de(cobrador)
    respuesta = api.patch(
        f"/api/cobros/cuotas/{cuota.pk}/recibo",
        {"numero_recibo_aseguradora": "R-77"},
        content_type="application/json",
    )
    assert respuesta.status_code == 200
    assert respuesta.json() == {"id": cuota.pk, "numero_recibo_aseguradora": "R-77"}
    cartera = api.get(f"/api/polizas/{poliza.pk}/cobros").json()
    assert cartera["cuotas"][0]["numero_recibo_aseguradora"] == "R-77"
    assert cartera["cuotas"][1]["numero_recibo_aseguradora"] == ""
    evento = Bitacora.objects.filter(entidad_id=poliza.pk).order_by("-id").first()
    assert evento.resumen == "Recibo de la aseguradora de la cuota 1: R-77"
    largo = api.patch(
        f"/api/cobros/cuotas/{cuota.pk}/recibo",
        {"numero_recibo_aseguradora": "x" * 41},
        content_type="application/json",
    )
    assert largo.status_code == 422


# --- CA-7: correo automático por línea ------------------------------------------------------


@override_settings(NOTIFICACIONES_VENTANAS_COBRO_DIAS=(8,))
def test_hu060_ca7_correo_solo_en_las_lineas_marcadas_y_con_valor_y_link(
    crear_poliza, cliente, aseguradora
):
    cliente.correo = "pagos@transportes-ficticios.example"
    cliente.save()
    poliza = mensual(crear_poliza, cliente, aseguradora, numero="AUT-9")
    linea = poliza.ramo.ramo_principal
    linea.aviso_cobro_por_correo = False
    linea.save()
    assert avisos.hechos_de_cobro(HOY) == []

    linea.aviso_cobro_por_correo = True
    linea.save()
    avisos.procesar(HOY)
    assert len(mail.outbox) == 1
    cuerpo = mail.outbox[0].body
    assert "Valor a pagar: $ 100.000" in cuerpo
    assert f"Puedes pagar en este link: {LINK}" in cuerpo


def test_hu060_ca7_la_migracion_enciende_cumplimiento_y_rc(db):
    from apps.catalogos.models import RamoPrincipal

    encendidas = set(
        RamoPrincipal.objects.filter(aviso_cobro_por_correo=True).values_list("nombre", flat=True)
    )
    assert encendidas == {"Cumplimiento", "Responsabilidad Civil"}
