"""Renovación de pólizas (HU-016, design D1–D6).

- `disponibilidad(poliza)`: ¿se puede renovar? y, si no, por qué (CA-4, RN-3).
- `propuesta(usuario, poliza)`: los datos heredados y la vigencia siguiente (CA-1, RN-1).
- `renovar(usuario, poliza_id, datos)`: emite la renovación por `emision.crear_poliza`, enlazada a
  su origen, y marca el origen como Renovada (CA-2, CA-3). La liquidación se recalcula con los
  porcentajes **vigentes** del ramo y la aseguradora (CA-5).
"""

import calendar
from dataclasses import dataclass
from datetime import date, timedelta

from django.core.files.uploadedfile import UploadedFile

from apps.core import adjuntos
from apps.core.excepciones import ReglaDeNegocio
from apps.core.models import Bitacora
from apps.core.services import registrar_evento

from . import emision, services
from .models import Poliza

DIAS_VENCIDA_RENOVABLE = 30  # RN-3

MENSAJE_NO_RENOVABLE = "La póliza está marcada como no renovable"
MENSAJE_MOTIVO = "La póliza tiene un motivo de no renovación: {motivo}"
MENSAJE_ESTADO = "Sólo se renuevan pólizas vigentes; esta está {estado}"
MENSAJE_YA_RENOVADA = "La póliza ya fue renovada por la {numero}"
MENSAJE_VENCIDA = f"Venció hace más de {DIAS_VENCIDA_RENOVABLE} días: requiere una emisión nueva"


@dataclass(frozen=True)
class Disponibilidad:
    disponible: bool
    motivo: str = ""


def disponibilidad(poliza: Poliza, hoy: date | None = None) -> Disponibilidad:
    """CA-4 y RN-3: renovable, sin motivo de no renovación, Vigente, sin renovar aún y no vencida
    hace más de 30 días."""
    hoy = hoy or services.hoy()
    if not poliza.renovable:
        return Disponibilidad(False, MENSAJE_NO_RENOVABLE)
    if poliza.motivo_no_renovacion_id:
        return Disponibilidad(False, MENSAJE_MOTIVO.format(motivo=poliza.motivo_no_renovacion))
    siguiente = poliza.renovaciones.order_by("id").first()
    if siguiente is not None:
        return Disponibilidad(False, MENSAJE_YA_RENOVADA.format(numero=siguiente.numero))
    if poliza.estado != Poliza.Estado.VIGENTE:
        return Disponibilidad(False, MENSAJE_ESTADO.format(estado=poliza.estado.lower()))
    if poliza.fecha_fin < hoy - timedelta(days=DIAS_VENCIDA_RENOVABLE):
        return Disponibilidad(False, MENSAJE_VENCIDA)
    return Disponibilidad(True)


# --- vigencia propuesta (RN-1) --------------------------------------------------------------


def sumar_meses(dia: date, meses: int) -> date:
    """`dia` + `meses`; si el día no existe en el mes de llegada, el último.

    29-feb-2024 + 12 meses → 28-feb-2025.
    """
    total = dia.month - 1 + meses
    anio, mes = dia.year + total // 12, total % 12 + 1
    return date(anio, mes, min(dia.day, calendar.monthrange(anio, mes)[1]))


def meses_de_vigencia(inicio: date, fin: date) -> int:
    """Meses calendario entre inicio y fin (al menos 1): 12 en una póliza anual."""
    meses = (fin.year - inicio.year) * 12 + fin.month - inicio.month
    return max(1, meses)


def vigencia_siguiente(poliza: Poliza) -> tuple[date, date]:
    """RN-1: desde el día siguiente al vencimiento, con la misma duración en meses."""
    inicio = poliza.fecha_fin + timedelta(days=1)
    return inicio, sumar_meses(inicio, meses_de_vigencia(poliza.fecha_inicio, poliza.fecha_fin))


# --- propuesta (CA-1) -----------------------------------------------------------------------


def _origen(usuario, poliza_id: int, request=None) -> Poliza:
    poliza = services.obtener_poliza(usuario, poliza_id)
    services.exigir_edicion(usuario, poliza, request)
    return poliza


def propuesta(usuario, poliza_id: int, request=None) -> dict:
    """`GET /api/polizas/{id}/renovacion`: disponibilidad y datos heredados."""
    poliza = _origen(usuario, poliza_id, request)
    estado = disponibilidad(poliza)
    inicio, fin = vigencia_siguiente(poliza)
    vendedor = poliza.vendedor if poliza.vendedor_id and poliza.vendedor.activo else None
    return {
        "poliza_id": poliza.pk,
        "numero": poliza.numero,
        "disponible": estado.disponible,
        "motivo": estado.motivo,
        "datos": {
            "tipo": poliza.tipo,
            "cliente_id": poliza.cliente_id,
            "cliente_nombre": poliza.cliente.nombre,
            "aseguradora_id": poliza.aseguradora_id,
            "ramo_id": poliza.ramo_id,
            "riesgo": poliza.riesgo,
            "tipo_colectivo": poliza.tipo_colectivo,
            "numero_asegurados": poliza.numero_asegurados,
            "criterio_agrupacion": poliza.criterio_agrupacion,
            "polizas_a_agrupar": poliza.polizas_a_agrupar,
            "fecha_inicio": inicio,
            "fecha_fin": fin,
            "renovable": poliza.renovable,
            "prima_neta": poliza.prima_neta,
            "valor_asegurado": poliza.valor_asegurado,
            # El vendedor sólo se hereda si sigue activo (HU-017 RN-2).
            "vendedor_id": vendedor.pk if vendedor else None,
        },
    }


# --- renovación (CA-2, CA-3, CA-5) ----------------------------------------------------------


@adjuntos.atomico()
def renovar(
    usuario,
    poliza_id: int,
    datos: dict,
    request=None,
    documentos: dict[str, UploadedFile | None] | None = None,
) -> Poliza:
    """Emite la renovación enlazada y cierra la póliza de origen como Renovada.

    HU-032 D5: exige los documentos de la línea; la tarjeta de propiedad y la cédula de la
    anterior se copian a la nueva. Si algo falla no quedan archivos en disco.
    """
    origen = Poliza.objects.select_for_update().get(pk=_origen(usuario, poliza_id, request).pk)
    estado = disponibilidad(origen)
    if not estado.disponible:
        raise ReglaDeNegocio("no_renovable", estado.motivo)
    nueva = emision.crear_poliza(usuario, datos, request, origen=origen, documentos=documentos)
    origen.estado = Poliza.Estado.RENOVADA
    origen.save(update_fields=["estado", "actualizado_en"])
    registrar_evento(
        usuario,
        Bitacora.Accion.CAMBIAR_ESTADO,
        origen,
        resumen=f"Renovada por la póliza {nueva.numero}",
        datos={"estado": Poliza.Estado.RENOVADA, "renovacion_id": nueva.pk},
    )
    return nueva
