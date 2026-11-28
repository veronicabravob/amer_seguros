"""HU-026 — avisos automáticos y manuales al cliente.

El correo sale por el backend en memoria de Django (`mail.outbox`): nunca hay envío real.
"""

from datetime import timedelta
from io import StringIO

import pytest
from django.core import mail
from django.core.mail import EmailMessage
from django.core.management import CommandError, call_command
from django.db import IntegrityError

from apps.clientes.models import Cliente
from apps.core.excepciones import ReglaDeNegocio
from apps.core.models import Bitacora
from apps.notificaciones import plantillas, services
from apps.notificaciones.models import Notificacion
from apps.polizas.models import Poliza
from apps.polizas.tests.conftest import HOY
from apps.usuarios.models import Usuario

pytestmark = pytest.mark.django_db

CORREO = "cliente.prueba@ejemplo.test"


@pytest.fixture
def cliente_notificable(crear_cliente_poliza):
    """Cliente que autorizó datos, con correo y los avisos por defecto (póliza y cobros)."""

    def _crear(**extra):
        valores = {"autoriza_datos": True, "correo": CORREO, **extra}
        return crear_cliente_poliza(**valores)

    return _crear


@pytest.fixture
def poliza_por_vencer(hoy_fijo, crear_poliza, cliente_notificable, usuario_asesor):
    def _crear(fin=20, cliente=None, **extra):
        return crear_poliza(
            fin=fin, cliente=cliente or cliente_notificable(), asesor=usuario_asesor, **extra
        )

    return _crear


@pytest.fixture
def correo_caido(monkeypatch):
    """El servicio de correo rechaza los envíos al cliente (los del asesor sí salen)."""
    original = EmailMessage.send

    def send(self, fail_silently=False):
        if CORREO in self.to:
            raise ConnectionError("SMTP no disponible")
        return original(self, fail_silently)

    monkeypatch.setattr(EmailMessage, "send", send)
    return monkeypatch


# --- ventanas (design D4) ---------------------------------------------------------------------


@pytest.mark.parametrize(
    ("dias", "ventana"), [(-1, None), (0, 7), (7, 7), (8, 30), (30, 30), (31, None)]
)
def test_ventana_aplicable_por_defecto_30_y_7(dias, ventana):
    assert services.ventana_aplicable(dias) == ventana


def test_las_ventanas_son_configurables(settings):
    settings.NOTIFICACIONES_VENTANAS_DIAS = [30]
    assert services.ventanas() == (30,)
    assert services.ventana_aplicable(3) == 30
    settings.NOTIFICACIONES_VENTANAS_DIAS = []
    assert services.hechos_de_vencimiento(HOY) == []


def test_max_intentos_es_uno_mas_los_reintentos(settings):
    assert services.max_intentos() == 4
    settings.NOTIFICACIONES_MAX_REINTENTOS = 0
    assert services.max_intentos() == 1


# --- CA-1 aviso de vencimiento ----------------------------------------------------------------


def test_hu026_ca1_poliza_en_la_ventana_de_30_dias_recibe_el_aviso(poliza_por_vencer):
    poliza = poliza_por_vencer(fin=20)

    resumen = services.procesar(HOY)

    assert resumen.enviadas == 1
    assert len(mail.outbox) == 1
    enviado = mail.outbox[0]
    assert enviado.to == [CORREO]
    assert poliza.numero in enviado.subject
    assert "vence el 5 de julio de 2026" in enviado.body
    notificacion = Notificacion.objects.get()
    assert notificacion.estado == Notificacion.Estado.ENVIADA
    assert (notificacion.canal, notificacion.origen, notificacion.ventana) == (
        "correo",
        "automatica",
        30,
    )
    assert notificacion.destinatario == CORREO
    assert notificacion.enviada_en is not None
    assert notificacion.intentos == 1


def test_hu026_ca1_el_envio_queda_en_la_actividad_de_la_poliza_y_del_cliente(poliza_por_vencer):
    poliza = poliza_por_vencer(fin=20)

    services.procesar(HOY)

    eventos = Bitacora.objects.filter(accion=Bitacora.Accion.NOTIFICAR)
    assert {(e.entidad, e.entidad_id) for e in eventos} == {
        ("polizas.Poliza", str(poliza.pk)),
        ("clientes.Cliente", str(poliza.cliente_id)),
    }
    evento = eventos.first()
    assert evento.resumen == f"Aviso de póliza por vencer, 30 días enviado a {CORREO}"
    assert evento.usuario is None
    assert evento.datos["canal"] == "correo"
    assert evento.datos["estado"] == "enviada"


@pytest.mark.parametrize("fin", [31, 200, -1])
def test_hu026_ca1_fuera_de_las_ventanas_no_hay_aviso(poliza_por_vencer, fin):
    poliza_por_vencer(fin=fin)
    assert services.procesar(HOY).enviadas == 0
    assert mail.outbox == []


@pytest.mark.parametrize("estado", [Poliza.Estado.CANCELADA, Poliza.Estado.RENOVADA])
def test_hu026_ca1_polizas_canceladas_o_renovadas_no_se_avisan(poliza_por_vencer, estado):
    poliza_por_vencer(fin=10, estado=estado)
    assert services.procesar(HOY).enviadas == 0


def test_hu026_ca1_el_dia_del_vencimiento_entra_en_la_ventana_de_7(poliza_por_vencer):
    poliza_por_vencer(fin=0)
    services.procesar(HOY)
    assert Notificacion.objects.get().ventana == 7
    assert "vence hoy" in mail.outbox[0].body


# --- CA-2 autorización de datos ---------------------------------------------------------------


def test_hu026_ca2_sin_autorizacion_no_hay_ningun_aviso(poliza_por_vencer, cliente_notificable):
    cliente = cliente_notificable(autoriza_datos=False, notif_poliza_por_vencer=True)
    poliza_por_vencer(fin=10, cliente=cliente)

    resumen = services.procesar(HOY)

    assert resumen.sin_autorizacion == 1
    assert resumen.enviadas == 0
    assert mail.outbox == []
    assert not Notificacion.objects.exists()


def test_hu026_ca2_si_luego_autoriza_recibe_el_aviso_dentro_de_la_ventana(
    poliza_por_vencer, cliente_notificable
):
    cliente = cliente_notificable(autoriza_datos=False)
    poliza_por_vencer(fin=10, cliente=cliente)
    services.procesar(HOY)
    Cliente.objects.filter(pk=cliente.pk).update(autoriza_datos=True)

    assert services.procesar(HOY).enviadas == 1


# --- CA-3 sin duplicados ----------------------------------------------------------------------


def test_hu026_ca3_correr_el_proceso_dos_veces_no_duplica(poliza_por_vencer):
    poliza_por_vencer(fin=20)

    services.procesar(HOY)
    segundo = services.procesar(HOY)

    assert segundo.enviadas == 0
    assert segundo.ya_registradas == 1
    assert Notificacion.objects.count() == 1
    assert len(mail.outbox) == 1


def test_hu026_ca3_al_entrar_a_la_ventana_de_7_dias_hay_un_aviso_nuevo(poliza_por_vencer):
    poliza = poliza_por_vencer(fin=20)
    services.procesar(HOY)
    services.procesar(HOY + timedelta(days=14))  # faltan 6 días
    services.procesar(HOY + timedelta(days=15))

    assert list(Notificacion.objects.order_by("id").values_list("ventana", flat=True)) == [30, 7]
    assert Notificacion.objects.filter(poliza=poliza).count() == 2


def test_hu026_ca3_si_no_corrio_a_tiempo_solo_envia_la_ventana_mas_cercana(poliza_por_vencer):
    poliza_por_vencer(fin=5)
    services.procesar(HOY)
    assert list(Notificacion.objects.values_list("ventana", flat=True)) == [7]


def test_hu026_ca3_una_nueva_vigencia_es_un_hecho_nuevo(poliza_por_vencer):
    poliza = poliza_por_vencer(fin=20)
    services.procesar(HOY)
    Poliza.objects.filter(pk=poliza.pk).update(fecha_fin=HOY + timedelta(days=25))

    assert services.procesar(HOY).enviadas == 1
    assert Notificacion.objects.count() == 2


def test_hu026_ca3_la_clave_combina_poliza_vigencia_y_ventana(poliza_por_vencer):
    poliza = poliza_por_vencer(fin=20)
    assert services.clave_vencimiento(poliza, 30) == (
        f"poliza_por_vencer:{poliza.pk}:{poliza.fecha_fin.isoformat()}:30"
    )


def test_hu026_ca3_carrera_entre_dos_procesos(poliza_por_vencer, monkeypatch):
    poliza_por_vencer(fin=20)

    def ya_existe(*args, **kwargs):
        raise IntegrityError("UNIQUE constraint failed: notificaciones_notificacion.clave")

    monkeypatch.setattr(services, "_registrar", ya_existe)
    resumen = services.procesar(HOY)
    assert (resumen.ya_registradas, resumen.enviadas) == (1, 0)


# --- CA-4 fallo de envío ----------------------------------------------------------------------


def test_hu026_ca4_un_fallo_se_registra_y_se_reintenta_hasta_tres_veces(
    poliza_por_vencer, correo_caido
):
    poliza = poliza_por_vencer(fin=20)

    primero = services.procesar(HOY)
    notificacion = Notificacion.objects.get()
    assert primero.fallidas == 1
    assert notificacion.estado == Notificacion.Estado.FALLIDA
    assert notificacion.intentos == 1
    assert "SMTP no disponible" in notificacion.ultimo_error

    for intento in (2, 3):
        resumen = services.procesar(HOY)
        assert resumen.reintentadas == 1
        notificacion.refresh_from_db()
        assert (notificacion.intentos, notificacion.estado) == (intento, "fallida")
    assert mail.outbox == []  # nada salió todavía, ni el reporte

    services.procesar(HOY)  # tercer reintento: se agota y se reporta al asesor
    notificacion.refresh_from_db()
    assert (notificacion.intentos, notificacion.estado) == (4, Notificacion.Estado.AGOTADA)
    assert notificacion.reportada_en is not None
    assert [m.to for m in mail.outbox] == [[poliza.asesor.correo]]
    assert poliza.numero in mail.outbox[0].subject
    assert Bitacora.objects.filter(
        accion=Bitacora.Accion.NOTIFICAR,
        entidad_id=str(poliza.pk),
        resumen__contains="no entregado",
    ).exists()

    assert services.procesar(HOY).reintentadas == 0  # agotada: no se intenta más
    assert Notificacion.objects.count() == 1


def test_hu026_ca4_si_el_servicio_vuelve_el_reintento_lo_envia(poliza_por_vencer, correo_caido):
    poliza_por_vencer(fin=20)
    services.procesar(HOY)
    correo_caido.undo()

    resumen = services.procesar(HOY)

    assert (resumen.reintentadas, resumen.enviadas) == (1, 1)
    notificacion = Notificacion.objects.get()
    assert notificacion.estado == Notificacion.Estado.ENVIADA
    assert notificacion.intentos == 2
    assert notificacion.ultimo_error == ""


def test_hu026_ca4_un_reintento_tomado_por_otro_proceso_se_salta(
    poliza_por_vencer, correo_caido, monkeypatch
):
    poliza_por_vencer(fin=20)
    services.procesar(HOY)
    Notificacion.objects.update(estado=Notificacion.Estado.PENDIENTE)  # otro proceso la tomó
    assert services.procesar(HOY).reintentadas == 0


@pytest.mark.parametrize(
    ("correo", "motivo"),
    [("no-es-un-correo", services.MOTIVO_CORREO_INVALIDO), ("", services.MOTIVO_SIN_CORREO)],
)
def test_hu026_ca4_correo_invalido_o_vacio_falla_sin_reintentos_y_se_reporta(
    poliza_por_vencer, cliente_notificable, correo, motivo
):
    cliente = cliente_notificable()
    Cliente.objects.filter(pk=cliente.pk).update(correo=correo)
    cliente.refresh_from_db()
    poliza = poliza_por_vencer(fin=10, cliente=cliente)

    resumen = services.procesar(HOY)

    notificacion = Notificacion.objects.get()
    assert resumen.fallidas == 1
    assert (notificacion.estado, notificacion.intentos) == (Notificacion.Estado.AGOTADA, 1)
    assert notificacion.ultimo_error == motivo
    assert [m.to for m in mail.outbox] == [[poliza.asesor.correo]]


def test_sin_asesor_con_correo_el_reporte_queda_solo_en_la_actividad(
    hoy_fijo, crear_poliza, cliente_notificable
):
    cliente = cliente_notificable()
    Cliente.objects.filter(pk=cliente.pk).update(correo="")
    cliente.refresh_from_db()
    crear_poliza(fin=10, cliente=cliente)  # sin asesor

    services.procesar(HOY)

    assert mail.outbox == []
    assert Notificacion.objects.get().reportada_en is not None


def test_si_el_reporte_al_asesor_falla_el_proceso_sigue(
    poliza_por_vencer, cliente_notificable, monkeypatch
):
    cliente = cliente_notificable()
    Cliente.objects.filter(pk=cliente.pk).update(correo="")
    cliente.refresh_from_db()
    poliza_por_vencer(fin=10, cliente=cliente)
    otra = poliza_por_vencer(fin=12)

    def falla(self, fail_silently=False):
        raise ConnectionError("caído")

    monkeypatch.setattr(EmailMessage, "send", falla)
    resumen = services.procesar(HOY)

    assert resumen.fallidas == 2
    assert Notificacion.objects.get(poliza=otra).estado == Notificacion.Estado.FALLIDA


# --- CA-5 preferencias por tipo ---------------------------------------------------------------


def test_hu026_ca5_sin_cobros_por_vencer_sigue_recibiendo_los_de_poliza(
    poliza_por_vencer, cliente_notificable
):
    cliente = cliente_notificable(notif_cobros_por_vencer=False)
    poliza_por_vencer(fin=20, cliente=cliente)

    assert services.procesar(HOY).enviadas == 1
    assert services.PREFERENCIA[Notificacion.Tipo.COBRO_POR_VENCER] == "notif_cobros_por_vencer"


def test_hu026_ca5_sin_poliza_por_vencer_no_recibe_ese_aviso(
    poliza_por_vencer, cliente_notificable
):
    cliente = cliente_notificable(notif_poliza_por_vencer=False)
    poliza_por_vencer(fin=20, cliente=cliente)

    resumen = services.procesar(HOY)

    assert (resumen.sin_preferencia, resumen.enviadas) == (1, 0)
    assert mail.outbox == []


def test_hu026_cobros_es_un_punto_de_extension_sin_hechos_hoy():
    assert services.hechos_de_cobro(HOY) == []


# --- opciones del proceso ---------------------------------------------------------------------


def test_simular_no_envia_ni_registra(poliza_por_vencer, correo_caido):
    poliza = poliza_por_vencer(fin=20)
    resumen = services.procesar(HOY, simular=True)
    assert resumen.enviadas == 1
    assert resumen.detalle == [f"{poliza.numero}: aviso de 30 días"]
    assert not Notificacion.objects.exists()


def test_procesar_solo_un_cliente(poliza_por_vencer):
    una = poliza_por_vencer(fin=20)
    poliza_por_vencer(fin=20)
    assert services.procesar(HOY, cliente_id=una.cliente_id).enviadas == 1
    assert list(Notificacion.objects.values_list("poliza_id", flat=True)) == [una.pk]


def test_procesar_sin_fecha_usa_hoy(poliza_por_vencer):
    poliza_por_vencer(fin=20)
    assert services.procesar().fecha == HOY


# --- envío manual (HU-024) --------------------------------------------------------------------


def test_envio_manual_registra_y_envia_aunque_ya_haya_aviso_automatico(
    poliza_por_vencer, usuario_asesor
):
    poliza = poliza_por_vencer(fin=20)
    services.procesar(HOY)

    notificacion = services.enviar_aviso_manual(usuario_asesor, poliza, "lote123")

    assert notificacion.origen == Notificacion.Origen.MANUAL
    assert notificacion.clave is None
    assert notificacion.lote == "lote123"
    assert notificacion.creado_por == usuario_asesor
    assert len(mail.outbox) == 2
    evento = Bitacora.objects.filter(accion="notificar", usuario=usuario_asesor).first()
    assert evento.datos["lote"] == "lote123"


@pytest.mark.parametrize(
    ("extra", "motivo"),
    [
        ({"autoriza_datos": False}, services.MOTIVO_SIN_AUTORIZACION),
        ({"notif_poliza_por_vencer": False}, services.MOTIVO_SIN_PREFERENCIA),
        ({"correo": ""}, services.MOTIVO_SIN_CORREO),
    ],
)
def test_envio_manual_respeta_autorizacion_preferencia_y_correo(
    poliza_por_vencer, cliente_notificable, usuario_asesor, extra, motivo
):
    poliza = poliza_por_vencer(cliente=cliente_notificable(**extra))
    with pytest.raises(ReglaDeNegocio) as error:
        services.enviar_aviso_manual(usuario_asesor, poliza)
    assert error.value.mensaje == motivo
    assert mail.outbox == []


def test_envio_manual_de_una_poliza_cancelada(poliza_por_vencer, usuario_asesor):
    poliza = poliza_por_vencer(estado=Poliza.Estado.CANCELADA)
    with pytest.raises(ReglaDeNegocio) as error:
        services.enviar_aviso_manual(usuario_asesor, poliza)
    assert error.value.mensaje == "La póliza está cancelada: no se envía aviso"


def test_envio_manual_con_el_correo_caido_informa_el_motivo(
    poliza_por_vencer, usuario_asesor, correo_caido
):
    poliza = poliza_por_vencer()
    with pytest.raises(ReglaDeNegocio) as error:
        services.enviar_aviso_manual(usuario_asesor, poliza)
    assert "SMTP no disponible" in error.value.mensaje


def test_hu024_ca5_lote_enviar_aviso_con_resultado_parcial(
    cliente_asesor, poliza_por_vencer, cliente_notificable
):
    buena = poliza_por_vencer(fin=20)
    sin_permiso = poliza_por_vencer(fin=20, cliente=cliente_notificable(autoriza_datos=False))

    r = cliente_asesor.post(
        "/api/polizas/acciones-masivas",
        {"accion": "enviar_aviso", "ids": [buena.pk, sin_permiso.pk]},
    )

    assert r.status_code == 200, r.content
    cuerpo = r.json()
    assert cuerpo["etiqueta"] == "Enviar aviso de vencimiento"
    assert cuerpo["resultados"] == [
        {"id": buena.pk, "ok": True, "motivo": None},
        {"id": sin_permiso.pk, "ok": False, "motivo": services.MOTIVO_SIN_AUTORIZACION},
    ]
    assert Notificacion.objects.get().lote == cuerpo["lote"]
    assert len(mail.outbox) == 1


@pytest.mark.parametrize("rol", [Usuario.Rol.COBROS, Usuario.Rol.RECEPCION])
def test_hu024_rn2_cobros_y_recepcion_no_envian_avisos(
    crear_usuario, cliente_de, poliza_por_vencer, rol
):
    usuario = crear_usuario(correo=f"{rol}@amerseguros.com".replace(" ", ""), rol=rol)
    r = cliente_de(usuario).post(
        "/api/polizas/acciones-masivas", {"accion": "enviar_aviso", "ids": [poliza_por_vencer().pk]}
    )
    assert r.status_code == 403
    assert mail.outbox == []


# --- endpoints --------------------------------------------------------------------------------


def test_historial_por_cliente_y_por_poliza(cliente_asesor, poliza_por_vencer):
    poliza = poliza_por_vencer(fin=20)
    poliza_por_vencer(fin=20)
    services.procesar(HOY)

    r = cliente_asesor.get(f"/api/notificaciones?cliente={poliza.cliente_id}")

    assert r.status_code == 200
    [fila] = r.json()
    assert fila["poliza_numero"] == poliza.numero
    assert fila["tipo_etiqueta"] == "Póliza por vencer"
    assert fila["estado_etiqueta"] == "Enviada"
    assert fila["destinatario"] == CORREO
    assert len(cliente_asesor.get(f"/api/notificaciones?poliza={poliza.pk}").json()) == 1
    assert len(cliente_asesor.get("/api/notificaciones").json()) == 2


def test_procesar_por_api_solo_la_administradora(cliente_admin, cliente_asesor, poliza_por_vencer):
    poliza_por_vencer(fin=20)

    assert cliente_asesor.post("/api/notificaciones/procesar", {}).status_code == 403
    r = cliente_admin.post("/api/notificaciones/procesar", {"fecha": HOY.isoformat()})

    assert r.status_code == 200
    assert r.json()["enviadas"] == 1
    assert r.json()["fecha"] == HOY.isoformat()


def test_endpoints_sin_sesion(cliente_api):
    assert cliente_api.get("/api/notificaciones").status_code == 401
    assert cliente_api.post("/api/notificaciones/procesar", {}).status_code == 401


# --- comando ----------------------------------------------------------------------------------


def test_comando_enviar_avisos(poliza_por_vencer):
    poliza_por_vencer(fin=20)
    salida = StringIO()

    call_command("enviar_avisos", fecha=HOY.isoformat(), stdout=salida)
    call_command("enviar_avisos", fecha=HOY.isoformat(), stdout=salida)

    texto = salida.getvalue()
    assert "Avisos del 2026-06-15: 1 enviados" in texto
    assert "1 ya registrados" in texto
    assert Notificacion.objects.count() == 1


def test_comando_simular_y_cliente(poliza_por_vencer):
    poliza = poliza_por_vencer(fin=20)
    salida = StringIO()
    call_command("enviar_avisos", "--simular", f"--cliente={poliza.cliente_id}", stdout=salida)
    assert "[simulación]" in salida.getvalue()
    assert not Notificacion.objects.exists()


def test_comando_fecha_invalida():
    with pytest.raises(CommandError):
        call_command("enviar_avisos", fecha="27/11/2026")


# --- plantillas (design D6) -------------------------------------------------------------------


def test_el_aviso_no_lleva_documento_ni_prima(poliza_por_vencer):
    poliza = poliza_por_vencer(fin=20)
    mensaje = plantillas.aviso_vencimiento(poliza, 20, "Autos")
    assert poliza.cliente.documento not in mensaje.cuerpo
    assert "1190000" not in mensaje.cuerpo and "1.190.000" not in mensaje.cuerpo
    assert poliza.aseguradora.nombre in mensaje.cuerpo
    assert "Carlos Rincón" in mensaje.cuerpo


@pytest.mark.parametrize(
    ("dias", "texto", "asunto"),
    [
        (1, "vence mañana", "vence el"),
        (0, "vence hoy", "vence hoy"),
        (-3, "venció el", "venció el"),
    ],
)
def test_textos_segun_los_dias(poliza_por_vencer, dias, texto, asunto):
    poliza = poliza_por_vencer(fin=dias)
    mensaje = plantillas.aviso_vencimiento(poliza, dias, "Autos")
    assert texto in mensaje.cuerpo
    assert asunto in mensaje.asunto


def test_fecha_larga():
    assert plantillas.fecha_larga(HOY) == "15 de junio de 2026"
