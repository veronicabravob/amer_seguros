"""Avisos automáticos y manuales al cliente (HU-026, design D1–D7).

Proceso diario (`procesar`), que corre `manage.py enviar_avisos` o
`POST /api/notificaciones/procesar`:

1. Reintenta los avisos fallidos que aún tienen intentos (CA-4).
2. Arma los hechos notificables del día: pólizas que entran en una ventana de aviso (CA-1) y
   cuotas con saldo que entran en la ventana de cobro (HU-033, `hechos_de_cobro`; apagado
   mientras `NOTIFICACIONES_VENTANAS_COBRO_DIAS` esté vacío).
3. Por cada hecho: si ya tiene registro, no hace nada (CA-3); si el cliente no puede recibirlo
   (`apps.clientes.services.puede_notificar`: autorización de datos **y** preferencia, CA-2 y
   CA-5), lo omite; si no, registra el aviso y lo envía.

El correo sale por el backend de correo de Django (`EMAIL_BACKEND`): consola en desarrollo,
memoria en pruebas, SMTP configurable en producción (`config/settings/prod.py`). Nunca se envía
correo real desde desarrollo ni desde las pruebas.

Es idempotente: correrlo varias veces el mismo día no duplica avisos, porque la `clave` del hecho
es única en la base (design D3).

Estabilidad (HU-046):

- El correo nunca sale dentro de una transacción: registrar el aviso es atómico; enviarlo, no.
  En la acción masiva `enviar_aviso` el motor del lote envía después de confirmar el registro.
- `conexion_compartida()` reutiliza una sola conexión del backend de correo para todo un proceso
  o lote y da el servicio por caído tras `FALLOS_PARA_CORTAR` fallos seguidos, en vez de esperar
  el tiempo límite de cada envío.
- `procesar(limite=…)` intenta como mucho `limite` envíos; lo demás queda pendiente para el
  comando programado. Es lo que hace `POST /api/notificaciones/procesar`.
"""

import logging
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import date, timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.mail import EmailMessage, get_connection
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.clientes.services import puede_notificar
from apps.core.excepciones import ReglaDeNegocio
from apps.core.models import Bitacora
from apps.core.services import registrar_evento
from apps.polizas import cuotas as cartera
from apps.polizas import services as polizas
from apps.polizas.models import Cuota, Poliza

from . import plantillas
from .models import Notificacion

logger = logging.getLogger(__name__)

PREFERENCIA = {
    Notificacion.Tipo.POLIZA_POR_VENCER: "notif_poliza_por_vencer",
    Notificacion.Tipo.COBRO_POR_VENCER: "notif_cobros_por_vencer",
}

MOTIVO_SIN_AUTORIZACION = "El cliente no autorizó el tratamiento de datos"
MOTIVO_SIN_PREFERENCIA = "El cliente desactivó los avisos de póliza por vencer"
MOTIVO_SIN_CORREO = "El cliente no tiene correo registrado"
MOTIVO_CORREO_INVALIDO = "El correo del cliente no es válido"


# --- configuración (design D4) --------------------------------------------------------------


def ventanas() -> tuple[int, ...]:
    """Días antes del fin en que se avisa, de menor a mayor (por defecto 7 y 30)."""
    return tuple(
        sorted({int(d) for d in getattr(settings, "NOTIFICACIONES_VENTANAS_DIAS", (30, 7))})
    )


def max_intentos() -> int:
    """Primer envío + reintentos (CA-4: hasta tres reintentos → 4 intentos)."""
    return 1 + int(getattr(settings, "NOTIFICACIONES_MAX_REINTENTOS", 3))


def ventanas_cobro() -> tuple[int, ...]:
    """HU-033: días antes del vencimiento de una cuota en que se avisa (vacío = sin avisos)."""
    return tuple(
        sorted({int(d) for d in getattr(settings, "NOTIFICACIONES_VENTANAS_COBRO_DIAS", ())})
    )


def ventana_aplicable(dias: int, disponibles: tuple[int, ...] | None = None) -> int | None:
    """La ventana más pequeña que contiene `dias` (0 ≤ dias ≤ ventana); `None` si ninguna.

    Si el proceso no corrió el día en que la póliza entró a la de 30 días y hoy faltan 5, sólo se
    envía el de 7: el de 30 ya no tiene sentido.
    """
    if dias < 0:
        return None
    disponibles = ventanas() if disponibles is None else disponibles
    return next((v for v in disponibles if dias <= v), None)


# --- hechos notificables (design D3) ----------------------------------------------------------


@dataclass(frozen=True)
class Hecho:
    tipo: str
    clave: str
    cliente: object
    poliza: Poliza | None
    ventana: int | None
    dias: int
    cuota: Cuota | None = None  # HU-033: el hecho de un cobro por vencer


def clave_vencimiento(poliza: Poliza, ventana: int) -> str:
    """Póliza + vigencia (fecha fin) + ventana: una renovación o prórroga es un hecho nuevo."""
    tipo = Notificacion.Tipo.POLIZA_POR_VENCER
    return f"{tipo}:{poliza.pk}:{poliza.fecha_fin.isoformat()}:{ventana}"


def hechos_de_vencimiento(dia: date, cliente_id: int | None = None) -> list[Hecho]:
    """CA-1: pólizas en vigor (`estado = Vigente`) cuyo fin cae dentro de alguna ventana."""
    if not ventanas():
        return []
    limite = dia + timedelta(days=max(ventanas()))
    consulta = (
        Poliza.objects.en_vigor(dia)
        .filter(fecha_fin__lte=limite)
        .select_related("cliente", "aseguradora", "ramo__ramo_principal", "asesor")
        .order_by("fecha_fin", "id")
    )
    if cliente_id is not None:
        consulta = consulta.filter(cliente_id=cliente_id)
    hechos = []
    for poliza in consulta:
        dias = (poliza.fecha_fin - dia).days
        ventana = ventana_aplicable(dias)
        if ventana is None:
            continue
        hechos.append(
            Hecho(
                Notificacion.Tipo.POLIZA_POR_VENCER,
                clave_vencimiento(poliza, ventana),
                poliza.cliente,
                poliza,
                ventana,
                dias,
            )
        )
    return hechos


def clave_cobro(cuota: Cuota, ventana: int) -> str:
    """Cuota + vencimiento + ventana: si la cuota se regenera con otra fecha es un hecho nuevo."""
    tipo = Notificacion.Tipo.COBRO_POR_VENCER
    return f"{tipo}:{cuota.pk}:{cuota.fecha_vencimiento.isoformat()}:{ventana}"


def hechos_de_cobro(dia: date, cliente_id: int | None = None) -> list[Hecho]:
    """HU-033: cuotas con saldo de pólizas no canceladas que entran en una ventana de cobro.

    Sin ventanas configuradas (`NOTIFICACIONES_VENTANAS_COBRO_DIAS`, vacío por omisión) no hay
    hechos. La preferencia `notif_cobros_por_vencer` se respeta en `procesar` (CA-5).
    """
    disponibles = ventanas_cobro()
    if not disponibles:
        return []
    consulta = (
        Cuota.objects.filter(
            cartera.CON_SALDO,
            fecha_vencimiento__gte=dia,
            fecha_vencimiento__lte=dia + timedelta(days=max(disponibles)),
        )
        .exclude(poliza__estado=Poliza.Estado.CANCELADA)
        .select_related("poliza__cliente", "poliza__aseguradora", "poliza__ramo__ramo_principal")
        .order_by("fecha_vencimiento", "id")
    )
    if cliente_id is not None:
        consulta = consulta.filter(poliza__cliente_id=cliente_id)
    hechos = []
    for cuota in consulta:
        dias = (cuota.fecha_vencimiento - dia).days
        ventana = ventana_aplicable(dias, disponibles)
        if ventana is None:
            continue
        hechos.append(
            Hecho(
                Notificacion.Tipo.COBRO_POR_VENCER,
                clave_cobro(cuota, ventana),
                cuota.poliza.cliente,
                cuota.poliza,
                ventana,
                dias,
                cuota,
            )
        )
    return hechos


# --- envío ------------------------------------------------------------------------------------

# Fallos seguidos con la conexión compartida tras los cuales se da el servicio por caído.
FALLOS_PARA_CORTAR = 3


class _ConexionCompartida:
    """Una conexión del backend de correo para varios envíos (HU-046)."""

    def __init__(self):
        self.conexion = get_connection(fail_silently=False)
        self.fallos_seguidos = 0

    @property
    def caida(self) -> bool:
        return self.fallos_seguidos >= FALLOS_PARA_CORTAR

    def enviar(self, mensaje: EmailMessage) -> None:
        if self.caida:
            raise ConnectionError("el servicio de correo no responde")
        try:
            # SMTP: abre una sola vez y la deja abierta (sin `open()` el backend abre y cierra
            # en cada envío). Los demás backends lo ignoran.
            self.conexion.open()
            mensaje.connection = self.conexion
            mensaje.send()
        except Exception:
            self.fallos_seguidos += 1
            self.cerrar()  # el siguiente envío se reconecta
            raise
        self.fallos_seguidos = 0

    def cerrar(self) -> None:
        try:
            self.conexion.close()
        except Exception:  # cerrar una conexión rota no debe tapar el error original
            logger.debug("No se pudo cerrar la conexión de correo", exc_info=True)


_compartida: ContextVar[_ConexionCompartida | None] = ContextVar("conexion_de_correo", default=None)


@contextmanager
def conexion_compartida() -> Iterator[_ConexionCompartida]:
    """Mientras dure el bloque, los envíos de este hilo usan una sola conexión (HU-046)."""
    actual = _compartida.get()
    if actual is not None:  # anidado: se reutiliza la de afuera
        yield actual
        return
    compartida = _ConexionCompartida()
    token = _compartida.set(compartida)
    try:
        yield compartida
    finally:
        _compartida.reset(token)
        compartida.cerrar()


def correo_caido() -> bool:
    """¿La conexión compartida en curso ya dio el servicio por caído?"""
    actual = _compartida.get()
    return actual is not None and actual.caida


def _enviar(asunto: str, cuerpo: str, destinatario: str) -> None:
    mensaje = EmailMessage(asunto, cuerpo, _remitente(), [destinatario])
    compartida = _compartida.get()
    if compartida is None:
        mensaje.send()
    else:
        compartida.enviar(mensaje)


def _remitente() -> str:
    return settings.DEFAULT_FROM_EMAIL


def _validar_destinatario(correo: str) -> str | None:
    """Motivo por el que no se puede enviar a `correo`, o `None` si es válido."""
    if not correo:
        return MOTIVO_SIN_CORREO
    try:
        validate_email(correo)
    except ValidationError:
        return MOTIVO_CORREO_INVALIDO
    return None


def _evento(notificacion: Notificacion, usuario, resumen: str) -> None:
    """RN-3: deja el envío en la actividad de la póliza y en la del cliente (CA-1)."""
    datos = {
        "notificacion_id": notificacion.pk,
        "tipo": notificacion.tipo,
        "canal": notificacion.canal,
        "destinatario": notificacion.destinatario,
        "estado": notificacion.estado,
        "origen": notificacion.origen,
    }
    if notificacion.lote:
        datos["lote"] = notificacion.lote
    entidades = [notificacion.poliza, notificacion.cliente]
    for entidad in (e for e in entidades if e is not None):
        registrar_evento(usuario, Bitacora.Accion.NOTIFICAR, entidad, resumen=resumen, datos=datos)


def _etiqueta(notificacion: Notificacion) -> str:
    texto = notificacion.get_tipo_display().lower()
    if notificacion.ventana:
        texto += f", {notificacion.ventana} días"
    return f"Aviso de {texto}"


def _reportar_al_asesor(notificacion: Notificacion) -> None:
    """CA-4: avisa al asesor de la póliza por correo y en la actividad."""
    poliza = notificacion.poliza
    asesor = poliza.asesor if poliza is not None and poliza.asesor_id else None
    if asesor is not None and asesor.correo:
        mensaje = plantillas.reporte_al_asesor(notificacion)
        try:
            _enviar(mensaje.asunto, mensaje.cuerpo, asesor.correo)
        except Exception:  # el reporte no debe tumbar el proceso
            logger.exception("No se pudo avisar al asesor de la notificación %s", notificacion.pk)
    notificacion.reportada_en = timezone.now()
    notificacion.save(update_fields=["reportada_en", "actualizado_en"])


def intentar_envio(notificacion: Notificacion, usuario=None, *, reintentable: bool = True) -> bool:
    """Un intento de envío; actualiza el estado y la actividad. Devuelve si se envió.

    Con `reintentable=False` (envío manual) un fallo deja el aviso agotado, sin reintentos ni
    reporte al asesor: quien lo pidió ya ve el motivo y decide si lo vuelve a enviar.
    """
    motivo = _validar_destinatario(notificacion.destinatario)
    notificacion.intentos += 1
    if motivo is None:
        try:
            _enviar(notificacion.asunto, notificacion.cuerpo, notificacion.destinatario)
        except Exception as error:  # servicio de correo caído o rechazo del servidor
            motivo = f"Falló el envío: {error}"[:255]
            logger.warning("Falló el aviso %s: %s", notificacion.pk, error)
        else:
            notificacion.estado = Notificacion.Estado.ENVIADA
            notificacion.enviada_en = timezone.now()
            notificacion.ultimo_error = ""
            notificacion.save()
            _evento(
                notificacion,
                usuario,
                f"{_etiqueta(notificacion)} enviado a {notificacion.destinatario}",
            )
            return True

    # Fallo. Sin correo o con correo inválido no tiene sentido reintentar (design D5).
    permanente = motivo in (MOTIVO_SIN_CORREO, MOTIVO_CORREO_INVALIDO)
    notificacion.ultimo_error = motivo
    agotada = permanente or notificacion.intentos >= max_intentos()
    if not reintentable:
        notificacion.estado = Notificacion.Estado.AGOTADA
        notificacion.save()
        _evento(notificacion, usuario, f"{_etiqueta(notificacion)} no entregado ({motivo})")
        return False
    notificacion.estado = Notificacion.Estado.AGOTADA if agotada else Notificacion.Estado.FALLIDA
    notificacion.save()
    if agotada:
        _reportar_al_asesor(notificacion)
        _evento(
            notificacion,
            usuario,
            f"{_etiqueta(notificacion)} no entregado ({motivo}); se avisó al asesor",
        )
    return False


def _mensaje(hecho: Hecho) -> plantillas.Mensaje:
    ramo = polizas.nombre_ramo(hecho.poliza.ramo)
    if hecho.cuota is not None:
        total = Cuota.objects.filter(poliza_id=hecho.poliza.pk).count()
        return plantillas.aviso_cobro(hecho.cuota, total, hecho.dias, ramo)
    return plantillas.aviso_vencimiento(hecho.poliza, hecho.dias, ramo)


def _registrar(hecho: Hecho, origen: str, usuario=None, lote: str = "") -> Notificacion:
    mensaje = _mensaje(hecho)
    return Notificacion.objects.create(
        tipo=hecho.tipo,
        origen=origen,
        cliente=hecho.cliente,
        poliza=hecho.poliza,
        destinatario=hecho.cliente.correo,
        asunto=mensaje.asunto,
        cuerpo=mensaje.cuerpo,
        clave=hecho.clave or None,
        ventana=hecho.ventana,
        lote=lote,
        creado_por=usuario,
        actualizado_por=usuario,
    )


# --- proceso diario ---------------------------------------------------------------------------


@dataclass
class Resumen:
    fecha: date
    enviadas: int = 0
    fallidas: int = 0
    ya_registradas: int = 0
    sin_autorizacion: int = 0
    sin_preferencia: int = 0
    reintentadas: int = 0
    # HU-046: avisos que esta corrida no alcanzó a intentar (tope por petición o correo caído);
    # los toma la siguiente corrida del comando programado.
    pendientes: int = 0
    detalle: list[str] = field(default_factory=list)
    intentos: int = 0  # envíos intentados en esta corrida (para el tope)


def _sin_cupo(resumen: Resumen, limite: int | None) -> bool:
    """¿Esta corrida ya no debe intentar más envíos? (tope alcanzado o correo caído)."""
    return (limite is not None and resumen.intentos >= limite) or correo_caido()


def _reintentar(resumen: Resumen, cliente_id: int | None, limite: int | None = None) -> None:
    """CA-4: los fallidos con intentos disponibles vuelven a intentarse."""
    pendientes = Notificacion.objects.filter(estado=Notificacion.Estado.FALLIDA)
    if cliente_id is not None:
        pendientes = pendientes.filter(cliente_id=cliente_id)
    for notificacion in pendientes.select_related("cliente", "poliza__asesor").order_by("id"):
        if _sin_cupo(resumen, limite):
            resumen.pendientes += 1
            continue
        # Se "toma" con una actualización condicional: si otro proceso ya la tomó, se salta.
        tomada = Notificacion.objects.filter(
            pk=notificacion.pk, estado=Notificacion.Estado.FALLIDA
        ).update(estado=Notificacion.Estado.PENDIENTE)
        if not tomada:
            continue
        resumen.reintentadas += 1
        resumen.intentos += 1
        if intentar_envio(notificacion):
            resumen.enviadas += 1
        else:
            resumen.fallidas += 1


def procesar(
    dia: date | None = None,
    *,
    cliente_id: int | None = None,
    simular: bool = False,
    limite: int | None = None,
) -> Resumen:
    """El proceso diario (RN-2). `simular` sólo cuenta qué se enviaría, sin registrar nada.

    HU-046: todos los envíos comparten una conexión de correo. Con `limite` intenta como mucho
    ese número de envíos; los hechos y reintentos que no alcanza (o todos los que siguen si el
    correo se cae) quedan en `pendientes`, sin registrar, para la siguiente corrida.
    """
    with conexion_compartida():
        return _procesar(dia, cliente_id, simular, limite)


def _procesar(dia: date | None, cliente_id: int | None, simular: bool, limite) -> Resumen:
    dia = dia or polizas.hoy()
    resumen = Resumen(fecha=dia)
    if not simular:
        _reintentar(resumen, cliente_id, limite)
    hechos = hechos_de_vencimiento(dia, cliente_id) + hechos_de_cobro(dia, cliente_id)
    for hecho in hechos:
        if not simular and _sin_cupo(resumen, limite):
            resumen.pendientes += 1
            continue
        if Notificacion.objects.filter(clave=hecho.clave).exists():
            resumen.ya_registradas += 1
            continue
        if not hecho.cliente.autoriza_datos:
            resumen.sin_autorizacion += 1
            continue
        if not puede_notificar(hecho.cliente, PREFERENCIA[hecho.tipo]):
            resumen.sin_preferencia += 1
            continue
        if simular:
            que = "cobro" if hecho.cuota is not None else "aviso"
            resumen.detalle.append(f"{hecho.poliza.numero}: {que} de {hecho.ventana} días")
            resumen.enviadas += 1
            continue
        try:
            with transaction.atomic():
                notificacion = _registrar(hecho, Notificacion.Origen.AUTOMATICA)
        except IntegrityError:
            # Otro proceso registró el mismo hecho entre la consulta y la escritura (CA-3).
            resumen.ya_registradas += 1
            continue
        resumen.intentos += 1
        if intentar_envio(notificacion):
            resumen.enviadas += 1
        else:
            resumen.fallidas += 1
        resumen.detalle.append(f"{hecho.poliza.numero}: {notificacion.get_estado_display()}")
    return resumen


# --- envío manual (acción masiva de HU-024) ---------------------------------------------------


def motivo_para_no_notificar(
    cliente, tipo: str = Notificacion.Tipo.POLIZA_POR_VENCER
) -> str | None:
    """Por qué el cliente no puede recibir el aviso, o `None` (RN-1 y CA-5)."""
    if not cliente.autoriza_datos:
        return MOTIVO_SIN_AUTORIZACION
    if not puede_notificar(cliente, PREFERENCIA[tipo]):
        return MOTIVO_SIN_PREFERENCIA
    return _validar_destinatario(cliente.correo)


def preparar_aviso_manual(usuario, poliza: Poliza, lote: str = "") -> Callable[[], Notificacion]:
    """Valida y registra el aviso manual; devuelve la función que lo envía (HU-046).

    Es el `ejecutar` de la acción masiva `enviar_aviso`: el motor del lote lo llama dentro de la
    transacción del registro y llama a la función devuelta **después** de confirmarla, con la
    conexión de correo del lote. Así ningún envío mantiene abierta una transacción.
    """
    if poliza.estado != Poliza.Estado.VIGENTE:
        raise ReglaDeNegocio(
            "poliza_no_vigente", f"La póliza está {poliza.estado.lower()}: no se envía aviso"
        )
    motivo = motivo_para_no_notificar(poliza.cliente)
    if motivo is not None:
        raise ReglaDeNegocio("no_notificable", motivo)
    dias = (poliza.fecha_fin - polizas.hoy()).days
    hecho = Hecho(Notificacion.Tipo.POLIZA_POR_VENCER, "", poliza.cliente, poliza, None, dias)
    notificacion = _registrar(hecho, Notificacion.Origen.MANUAL, usuario, lote)

    def enviar() -> Notificacion:
        if not intentar_envio(notificacion, usuario, reintentable=False):
            raise ReglaDeNegocio("envio_fallido", notificacion.ultimo_error)
        return notificacion

    return enviar


def enviar_aviso_manual(usuario, poliza: Poliza, lote: str = "") -> Notificacion:
    """`enviar_aviso` de la barra de pólizas: el aviso de vencimiento, a pedido del asesor.

    Respeta la autorización de datos y la preferencia del cliente igual que el proceso diario. No
    usa la clave del hecho (el asesor decide reenviar), pero queda registrado con el lote. Un
    fallo lanza `ReglaDeNegocio` con el motivo (el lote lo informa) y el aviso queda registrado
    como no entregado (agotado), sin reintentos automáticos.
    """
    return preparar_aviso_manual(usuario, poliza, lote)()


# --- historial --------------------------------------------------------------------------------


def historial(cliente_id: int | None = None, poliza_id: int | None = None):
    """Avisos registrados, del más reciente al más antiguo (`GET /api/notificaciones`)."""
    consulta = Notificacion.objects.select_related("poliza", "cliente")
    if cliente_id is not None:
        consulta = consulta.filter(cliente_id=cliente_id)
    if poliza_id is not None:
        consulta = consulta.filter(poliza_id=poliza_id)
    return consulta.order_by("-creado_en", "-id")
