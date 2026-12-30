"""Textos de los avisos (HU-026, design D6).

Sólo llevan lo necesario para que el cliente identifique la póliza: su nombre, el número, el ramo,
la aseguradora y la fecha de fin. Nunca el documento, la prima, la comisión ni datos de otras
personas (docs/DATOS.md). Las plantillas no son editables desde la interfaz en esta versión.
"""

from dataclasses import dataclass
from datetime import date

from django.conf import settings

MESES = (
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
)  # fmt: skip


@dataclass(frozen=True)
class Mensaje:
    asunto: str
    cuerpo: str


def fecha_larga(dia: date) -> str:
    """`11 de septiembre de 2026`."""
    return f"{dia.day} de {MESES[dia.month - 1]} de {dia.year}"


def _cuando(dias: int, fin: date) -> str:
    if dias < 0:
        return f"venció el {fecha_larga(fin)}"
    if dias == 0:
        return f"vence hoy, {fecha_larga(fin)}"
    if dias == 1:
        return f"vence mañana, {fecha_larga(fin)}"
    return f"vence el {fecha_larga(fin)} (en {dias} días)"


def _asunto(numero: str, dias: int, fin: date) -> str:
    if dias < 0:
        return f"Tu póliza {numero} venció el {fecha_larga(fin)}"
    if dias == 0:
        return f"Tu póliza {numero} vence hoy"
    return f"Tu póliza {numero} vence el {fecha_larga(fin)}"


def aviso_vencimiento(poliza, dias: int, nombre_ramo: str) -> Mensaje:
    """Aviso de póliza por vencer (CA-1) o, en un envío manual, ya vencida."""
    cliente = poliza.cliente
    agencia = settings.AGENCIA_NOMBRE
    cuando = _cuando(dias, poliza.fecha_fin)
    asesor = f" {poliza.asesor.nombre}" if poliza.asesor_id else ""
    asunto = _asunto(poliza.numero, dias, poliza.fecha_fin)
    cuerpo = "\n".join(
        [
            f"Hola, {cliente.nombre}:",
            "",
            f"Te recordamos que tu póliza {poliza.numero} de {nombre_ramo} con "
            f"{poliza.aseguradora.nombre} {cuando}.",
            "",
            f"Comunícate con tu asesor{asesor} para revisar su renovación a tiempo.",
            "",
            agencia,
            "",
            "Recibes este mensaje porque autorizaste el tratamiento de tus datos y los avisos de "
            "vencimiento. Si no quieres recibirlos, responde a este correo o avísale a tu asesor.",
        ]
    )
    return Mensaje(asunto=asunto[:200], cuerpo=cuerpo)


def aviso_cobro(cuota, total_cuotas: int, dias: int, nombre_ramo: str) -> Mensaje:
    """HU-033: aviso de cuota por vencer. HU-060 CA-7: con el valor de la cuota, el recibo de la
    aseguradora y su link de pago (si los hay)."""
    from apps.cobros.recordatorios import pesos

    poliza = cuota.poliza
    cliente = poliza.cliente
    fecha = cuota.fecha_vencimiento
    cuando = "vence hoy" if dias == 0 else f"vence el {fecha_larga(fecha)}"
    asunto = f"Tu cuota {cuota.numero} de {total_cuotas} de la póliza {poliza.numero} {cuando}"
    link = (poliza.aseguradora.link_pago or "").strip()
    detalle = [f"Valor a pagar: {pesos(cuota.saldo)}"]
    if cuota.numero_recibo_aseguradora:
        detalle.append(f"N.º de recibo: {cuota.numero_recibo_aseguradora}")
    if link:
        detalle.append(f"Puedes pagar en este link: {link}")
    cuerpo = "\n".join(
        [
            f"Hola, {cliente.nombre}:",
            "",
            f"Te recordamos que la cuota {cuota.numero} de {total_cuotas} de tu póliza "
            f"{poliza.numero} de {nombre_ramo} con {poliza.aseguradora.nombre} {cuando}.",
            "",
            *detalle,
            "",
            "Si ya la pagaste, ignora este mensaje. Si tienes dudas, comunícate con tu asesor.",
            "",
            settings.AGENCIA_NOMBRE,
            "",
            "Recibes este mensaje porque autorizaste el tratamiento de tus datos y los avisos de "
            "cobros por vencer. Si no quieres recibirlos, responde a este correo o avísale a tu "
            "asesor.",
        ]
    )
    return Mensaje(asunto=asunto[:200], cuerpo=cuerpo)


def reporte_al_asesor(notificacion) -> Mensaje:
    """CA-4: el aviso no se pudo entregar; el asesor debe contactar al cliente por otro medio."""
    poliza = notificacion.poliza
    referencia = f"la póliza {poliza.numero}" if poliza else "el cliente"
    asunto = f"Aviso no entregado: {referencia} de {notificacion.cliente.nombre}"
    cuerpo = "\n".join(
        [
            f"No se pudo entregar el aviso «{notificacion.get_tipo_display()}» de {referencia} "
            f"a {notificacion.cliente.nombre} ({notificacion.destinatario or 'sin correo'}).",
            f"Intentos: {notificacion.intentos}. Motivo: {notificacion.ultimo_error}.",
            "",
            "Contacta al cliente por otro medio y revisa su correo en la ficha.",
        ]
    )
    return Mensaje(asunto=asunto[:200], cuerpo=cuerpo)
