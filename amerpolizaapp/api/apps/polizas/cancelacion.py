"""Cancelación de pólizas (HU-045, design D1–D5).

- `disponibilidad(poliza)`: ¿se puede cancelar? y, si no, por qué (sólo pólizas en vigor).
- `cancelar(usuario, poliza_id, datos)`: valida fecha, motivo y observación, deja la póliza
  Cancelada con quién y cuándo, y escribe el cambio de estado en la bitácora (historial HU-030).
- `datos_de(poliza)`: lo que muestra el detalle de una póliza cancelada.

Los efectos (cuotas que no se cobran, sin renovación ni anexos) ya los aplican `cuotas`,
`renovacion`, `anexos` y los listados de cobro a toda póliza Cancelada. No hay reversión (D4).
"""

from dataclasses import dataclass
from datetime import date

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.core.excepciones import ReglaDeNegocio
from apps.core.models import Bitacora
from apps.core.permisos import verificar_permiso
from apps.core.services import registrar_evento
from apps.parametros.models import MotivoPoliza

from . import services
from .models import Poliza

MAX_OBSERVACION = 1000

MENSAJE_CANCELADA = "La póliza ya está cancelada"
MENSAJE_RENOVADA = "La póliza ya fue renovada: no se puede cancelar"
MENSAJE_VENCIDA = "La póliza está vencida: no se puede cancelar"
MENSAJE_FECHA_FUTURA = "La fecha de cancelación no puede ser futura"
MENSAJE_FECHA_ANTES = (
    "La fecha de cancelación no puede ser anterior al inicio de la vigencia ({inicio})"
)
MENSAJE_FECHA_NO_INICIADA = "La póliza aún no inicia: la fecha de cancelación debe ser hoy"
MENSAJE_MOTIVO = "Elige un motivo activo marcado como «Cancelación»"
MENSAJE_OBSERVACION = "Escribe la observación del motivo de la cancelación"
MENSAJE_OBSERVACION_LARGA = f"La observación admite hasta {MAX_OBSERVACION} caracteres"


@dataclass(frozen=True)
class Disponibilidad:
    disponible: bool
    motivo: str = ""


def disponibilidad(poliza: Poliza, hoy: date | None = None) -> Disponibilidad:
    """D2: sólo pólizas con estado Vigente que no han vencido (Vigente o Por vencer)."""
    hoy = hoy or services.hoy()
    if poliza.estado == Poliza.Estado.CANCELADA:
        return Disponibilidad(False, MENSAJE_CANCELADA)
    if poliza.estado == Poliza.Estado.RENOVADA:
        return Disponibilidad(False, MENSAJE_RENOVADA)
    if poliza.fecha_fin < hoy:
        return Disponibilidad(False, MENSAJE_VENCIDA)
    return Disponibilidad(True)


def rango_de_fecha(poliza: Poliza, hoy: date) -> tuple[date, date]:
    """D2: de el inicio (o hoy, si aún no empieza) a hoy."""
    return min(poliza.fecha_inicio, hoy), hoy


def _validar(poliza: Poliza, datos: dict, hoy: date) -> tuple[date, MotivoPoliza, str]:
    errores = {}
    fecha = datos.get("fecha") or hoy
    if fecha > hoy:
        errores["fecha"] = MENSAJE_FECHA_FUTURA
    elif poliza.fecha_inicio > hoy and fecha != hoy:
        errores["fecha"] = MENSAJE_FECHA_NO_INICIADA
    elif fecha < rango_de_fecha(poliza, hoy)[0]:
        errores["fecha"] = MENSAJE_FECHA_ANTES.format(
            inicio=poliza.fecha_inicio.strftime("%d/%m/%Y")
        )
    motivo = MotivoPoliza.objects.filter(
        pk=datos.get("motivo_id"), cancelacion=True, activo=True
    ).first()
    if motivo is None:
        errores["motivo_id"] = MENSAJE_MOTIVO
    observacion = " ".join((datos.get("observacion") or "").split())
    if not observacion:
        errores["observacion"] = MENSAJE_OBSERVACION
    elif len(observacion) > MAX_OBSERVACION:
        errores["observacion"] = MENSAJE_OBSERVACION_LARGA
    if errores:
        raise ValidationError(errores)
    return fecha, motivo, observacion


@transaction.atomic
def cancelar(usuario, poliza_id: int, datos: dict, request=None) -> Poliza:
    """Cancela la póliza (`POST /api/polizas/{id}/cancelar`). `polizas.cancelar` lo exige el
    endpoint; aquí se vuelve a verificar para cualquier otro llamador (falla cerrada)."""
    verificar_permiso(usuario, "polizas.cancelar", request=request)
    visible = services.obtener_poliza(usuario, poliza_id)
    poliza = Poliza.objects.select_for_update().get(pk=visible.pk)
    hoy = services.hoy()
    estado = disponibilidad(poliza, hoy)
    if not estado.disponible:
        raise ReglaDeNegocio("no_cancelable", estado.motivo)
    fecha, motivo, observacion = _validar(poliza, datos, hoy)
    anterior = poliza.estado
    poliza.estado = Poliza.Estado.CANCELADA
    poliza.fecha_cancelacion = fecha
    poliza.motivo_cancelacion = motivo
    poliza.observacion_cancelacion = observacion
    poliza.cancelada_por = usuario
    poliza.cancelada_en = timezone.now()
    poliza.actualizado_por = usuario
    # Sólo estos campos: una póliza importada con datos que hoy no pasarían `full_clean` (p. ej.
    # prima en cero) también se puede cancelar.
    poliza.save(
        update_fields=[
            "estado",
            "fecha_cancelacion",
            "motivo_cancelacion",
            "observacion_cancelacion",
            "cancelada_por",
            "cancelada_en",
            "actualizado_por",
            "actualizado_en",
        ]
    )
    registrar_evento(
        usuario,
        Bitacora.Accion.CAMBIAR_ESTADO,
        poliza,
        resumen=f"Canceló la póliza: {motivo.nombre}",
        datos={
            "estado": Poliza.Estado.CANCELADA,
            "cambios": {"estado": {"antes": anterior, "despues": Poliza.Estado.CANCELADA}},
            "motivo_id": motivo.pk,
            "motivo": motivo.nombre,
            "fecha": fecha.isoformat(),
            "observacion": observacion,
        },
    )
    return poliza


def datos_de(poliza: Poliza) -> dict | None:
    """El bloque `cancelacion` del detalle: `None` si no está cancelada. Una cancelada que llegó
    de la importación no tiene fecha, motivo ni usuario (`importada = True`)."""
    if poliza.estado != Poliza.Estado.CANCELADA:
        return None
    return {
        "fecha": poliza.fecha_cancelacion,
        "motivo": poliza.motivo_cancelacion.nombre if poliza.motivo_cancelacion_id else None,
        "observacion": poliza.observacion_cancelacion,
        "usuario": poliza.cancelada_por.nombre if poliza.cancelada_por_id else None,
        "registrada_en": poliza.cancelada_en,
        "importada": poliza.cancelada_en is None,
    }
