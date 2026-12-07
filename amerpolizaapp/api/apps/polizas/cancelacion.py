"""Cancelación y reactivación de pólizas (HU-045, design D1–D8).

- `disponibilidad(poliza)`: ¿se puede cancelar? y, si no, por qué (sólo pólizas en vigor).
- `devolucion(poliza, fecha)`: la devolución de prima a prorrata y el ajuste de comisión (D7).
- `cancelar(usuario, poliza_id, datos)`: valida fecha, motivo, observación y valores, registra la
  cancelación en el historial (`CancelacionPoliza`), deja la póliza Cancelada y escribe el cambio
  de estado en la bitácora (historial HU-030).
- `reactivar(usuario, poliza_id, datos)`: vuelve a Vigente una póliza cancelada (D8); la
  cancelación queda en el historial y su devolución se da por anulada.
- `datos_de(poliza, ve_comision)`: lo que muestra el detalle de una póliza cancelada.

Los efectos (cuotas que no se cobran, sin renovación ni anexos) los aplican `cuotas`,
`renovacion`, `anexos` y los listados de cobro a toda póliza Cancelada; al reactivarla, vuelven.
"""

from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.core.excepciones import ReglaDeNegocio
from apps.core.models import Bitacora
from apps.core.permisos import verificar_permiso
from apps.core.services import registrar_evento
from apps.parametros.models import MotivoPoliza
from apps.usuarios.permisos import puede

from . import services
from .models import CancelacionPoliza, Poliza

MAX_OBSERVACION = 1000
CENTAVO = Decimal("0.01")

MENSAJE_CANCELADA = "La póliza ya está cancelada"
MENSAJE_RENOVADA = "La póliza ya fue renovada: no se puede cancelar"
MENSAJE_VENCIDA = "La póliza está vencida: no se puede cancelar"
MENSAJE_NO_CANCELADA = "Sólo se reactivan pólizas canceladas"
MENSAJE_FECHA_FUTURA = "La fecha de cancelación no puede ser futura"
MENSAJE_FECHA_ANTES = (
    "La fecha de cancelación no puede ser anterior al inicio de la vigencia ({inicio})"
)
MENSAJE_FECHA_NO_INICIADA = "La póliza aún no inicia: la fecha de cancelación debe ser hoy"
MENSAJE_MOTIVO = "Elige un motivo activo marcado como «Cancelación»"
MENSAJE_OBSERVACION = "Escribe la observación del motivo de la cancelación"
MENSAJE_OBSERVACION_LARGA = f"La observación admite hasta {MAX_OBSERVACION} caracteres"
MENSAJE_DEVOLUCION = "La devolución debe estar entre $ 0 y el total de la póliza"
MENSAJE_AJUSTE = "El ajuste de comisión debe estar entre $ 0 y la comisión de la póliza"
MENSAJE_REACTIVACION_FUTURA = "La fecha de reactivación no puede ser futura"
MENSAJE_REACTIVACION_ANTES = (
    "La fecha de reactivación no puede ser anterior a la cancelación ({fecha})"
)
MENSAJE_OBSERVACION_REACTIVACION = "Escribe por qué se reactiva la póliza"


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


def disponibilidad_reactivar(poliza: Poliza) -> Disponibilidad:
    """D8: sólo las canceladas (aunque su vigencia ya haya terminado)."""
    if poliza.estado != Poliza.Estado.CANCELADA:
        return Disponibilidad(False, MENSAJE_NO_CANCELADA)
    return Disponibilidad(True)


def vigente_de(poliza: Poliza) -> CancelacionPoliza | None:
    """La cancelación sin reactivar de la póliza (a lo sumo una)."""
    return (
        poliza.cancelaciones.filter(reactivada_en__isnull=True)
        .select_related("motivo", "creado_por")
        .order_by("-creado_en", "-id")
        .first()
    )


# --- devolución a prorrata (D7) ---------------------------------------------------------------


def _pesos(valor: Decimal) -> Decimal:
    return valor.quantize(CENTAVO, rounding=ROUND_HALF_UP)


def _no_causada(inicio: date, fin: date, fecha: date) -> tuple[int, int]:
    """(días del periodo, días no causados a `fecha`) de un periodo `[inicio, fin]`."""
    total = max(1, (fin - inicio).days)
    causados = min(total, max(0, (fecha - inicio).days))
    return total, total - causados


def devolucion(poliza: Poliza, fecha: date) -> dict:
    """La prima no causada entre `fecha` y el fin de la vigencia, con su IVA, y el ajuste de la
    comisión de la agencia sobre la misma fracción. Los gastos de expedición no se devuelven.

    HU-054 D6: la prima inicial se prorratea sobre la vigencia de la póliza y la de cada anexo
    con prima sobre su propio periodo (de su inicio al fin de la vigencia); nunca da negativo.
    """
    from .anexos import totales_de_anexos, valores_iniciales

    total, no_causados = _no_causada(poliza.fecha_inicio, poliza.fecha_fin, fecha)
    inicial = valores_iniciales(poliza, totales_de_anexos(poliza))
    partes = [(inicial, Decimal(no_causados) / Decimal(total))]
    for anexo in poliza.anexos.exclude(prima_neta__isnull=True).exclude(prima_neta=0):
        dias, pendientes = _no_causada(anexo.fecha_inicio, poliza.fecha_fin, fecha)
        montos = {c: getattr(anexo, c) for c in ("prima_neta", "prima_total", "valor_comision")}
        partes.append((montos, Decimal(pendientes) / Decimal(dias)))

    def no_causado(valor) -> Decimal:
        return max(Decimal(0), sum((valor(m) * f for m, f in partes), Decimal(0)))

    prima_neta = _pesos(no_causado(lambda m: m["prima_neta"]))
    iva = _pesos(no_causado(lambda m: m["prima_total"] - m["prima_neta"]))
    return {
        "dias_vigencia": total,
        "dias_causados": total - no_causados,
        "dias_no_causados": no_causados,
        "prima_neta_no_causada": prima_neta,
        "iva_no_causado": iva,
        "total_devolver": prima_neta + iva,
        "ajuste_comision": _pesos(no_causado(lambda m: m["valor_comision"])),
    }


def propuesta(usuario, poliza_id: int, fecha: date | None, request=None) -> dict:
    """`GET /api/polizas/{id}/cancelacion/propuesta?fecha=`: la devolución sugerida para el
    diálogo. El ajuste de comisión sólo con `comisiones.ver` (HU-020 RN-2)."""
    verificar_permiso(usuario, "polizas.cancelar", request=request)
    poliza = services.obtener_poliza(usuario, poliza_id)
    hoy = services.hoy()
    fecha = fecha or hoy
    _validar_fecha(poliza, fecha, hoy)
    calculo = devolucion(poliza, fecha)
    if not puede(usuario, "comisiones.ver"):
        calculo["ajuste_comision"] = None
    return calculo


# --- validación -------------------------------------------------------------------------------


def _validar_fecha(poliza: Poliza, fecha: date, hoy: date) -> None:
    if fecha > hoy:
        mensaje = MENSAJE_FECHA_FUTURA
    elif poliza.fecha_inicio > hoy and fecha != hoy:
        mensaje = MENSAJE_FECHA_NO_INICIADA
    elif fecha < min(poliza.fecha_inicio, hoy):
        mensaje = MENSAJE_FECHA_ANTES.format(inicio=poliza.fecha_inicio.strftime("%d/%m/%Y"))
    else:
        return
    raise ValidationError({"fecha": mensaje})


def _observacion(texto: str | None) -> str:
    return " ".join((texto or "").split())


def _validar(usuario, poliza: Poliza, datos: dict, hoy: date) -> tuple:
    errores = {}
    fecha = datos.get("fecha") or hoy
    try:
        _validar_fecha(poliza, fecha, hoy)
    except ValidationError as error:
        errores.update({k: v[0] for k, v in error.message_dict.items()})
    motivo = MotivoPoliza.objects.filter(
        pk=datos.get("motivo_id"), cancelacion=True, activo=True
    ).first()
    if motivo is None:
        errores["motivo_id"] = MENSAJE_MOTIVO
    observacion = _observacion(datos.get("observacion"))
    if not observacion:
        errores["observacion"] = MENSAJE_OBSERVACION
    elif len(observacion) > MAX_OBSERVACION:
        errores["observacion"] = MENSAJE_OBSERVACION_LARGA
    calculo = devolucion(poliza, fecha) if "fecha" not in errores else None
    valor = datos.get("valor_devolucion")
    if valor is not None and not Decimal("0") <= valor <= poliza.total_pagar:
        errores["valor_devolucion"] = MENSAJE_DEVOLUCION
    # El ajuste de comisión sólo lo fija quien ve las comisiones; a los demás, el sugerido.
    ajuste = datos.get("ajuste_comision") if puede(usuario, "comisiones.ver") else None
    if ajuste is not None and not Decimal("0") <= ajuste <= poliza.valor_comision:
        errores["ajuste_comision"] = MENSAJE_AJUSTE
    if errores:
        raise ValidationError(errores)
    return fecha, motivo, observacion, calculo, valor, ajuste


# --- cancelar (D2, D7) ------------------------------------------------------------------------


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
    fecha, motivo, observacion, calculo, valor, ajuste = _validar(usuario, poliza, datos, hoy)
    registro = CancelacionPoliza(
        poliza=poliza,
        fecha=fecha,
        motivo=motivo,
        observacion=observacion,
        dias_vigencia=calculo["dias_vigencia"],
        dias_no_causados=calculo["dias_no_causados"],
        devolucion_sugerida=calculo["total_devolver"],
        valor_devolucion=calculo["total_devolver"] if valor is None else valor,
        ajuste_comision_sugerido=calculo["ajuste_comision"],
        ajuste_comision=calculo["ajuste_comision"] if ajuste is None else ajuste,
        creado_por=usuario,
        actualizado_por=usuario,
    )
    registro.save()
    anterior = poliza.estado
    _cambiar_estado(poliza, Poliza.Estado.CANCELADA, usuario)
    registrar_evento(
        usuario,
        Bitacora.Accion.CAMBIAR_ESTADO,
        poliza,
        resumen=f"Canceló la póliza: {motivo.nombre}",
        datos={
            "estado": Poliza.Estado.CANCELADA,
            "cambios": {
                "estado": {"antes": anterior, "despues": Poliza.Estado.CANCELADA},
                "devolucion": {"antes": None, "despues": registro.valor_devolucion},
            },
            "cancelacion_id": registro.pk,
            "motivo_id": motivo.pk,
            "motivo": motivo.nombre,
            "fecha": fecha.isoformat(),
            "observacion": observacion,
            "devolucion_sugerida": registro.devolucion_sugerida,
            "valor_devolucion": registro.valor_devolucion,
            "ajuste_comision": registro.ajuste_comision,
        },
    )
    return poliza


def _cambiar_estado(poliza: Poliza, estado: str, usuario) -> None:
    poliza.estado = estado
    poliza.actualizado_por = usuario
    # Sólo estos campos: una póliza importada con datos que hoy no pasarían `full_clean` (p. ej.
    # prima en cero) también se puede cancelar o reactivar.
    poliza.save(update_fields=["estado", "actualizado_por", "actualizado_en"])


# --- reactivar (D8) ---------------------------------------------------------------------------


@transaction.atomic
def reactivar(usuario, poliza_id: int, datos: dict, request=None) -> Poliza:
    """Vuelve a Vigente una póliza cancelada (`POST /api/polizas/{id}/reactivar`).

    La cancelación vigente se completa con la reactivación y queda en el historial (su devolución
    se da por anulada). Las cuotas pendientes vuelven a cobrarse porque dependen del estado. Si la
    vigencia ya terminó se reactiva igual: el estado por fechas la muestra Vencida.
    """
    verificar_permiso(usuario, "polizas.cancelar", request=request)
    visible = services.obtener_poliza(usuario, poliza_id)
    poliza = Poliza.objects.select_for_update().get(pk=visible.pk)
    estado = disponibilidad_reactivar(poliza)
    if not estado.disponible:
        raise ReglaDeNegocio("no_reactivable", estado.motivo)
    hoy = services.hoy()
    registro = vigente_de(poliza)
    errores = {}
    fecha = datos.get("fecha") or hoy
    if fecha > hoy:
        errores["fecha"] = MENSAJE_REACTIVACION_FUTURA
    elif registro is not None and fecha < registro.fecha:
        errores["fecha"] = MENSAJE_REACTIVACION_ANTES.format(
            fecha=registro.fecha.strftime("%d/%m/%Y")
        )
    observacion = _observacion(datos.get("observacion"))
    if not observacion:
        errores["observacion"] = MENSAJE_OBSERVACION_REACTIVACION
    elif len(observacion) > MAX_OBSERVACION:
        errores["observacion"] = MENSAJE_OBSERVACION_LARGA
    if errores:
        raise ValidationError(errores)
    if registro is not None:
        registro.fecha_reactivacion = fecha
        registro.observacion_reactivacion = observacion
        registro.reactivada_por = usuario
        registro.reactivada_en = timezone.now()
        registro.actualizado_por = usuario
        registro.save()
    _cambiar_estado(poliza, Poliza.Estado.VIGENTE, usuario)
    registrar_evento(
        usuario,
        Bitacora.Accion.CAMBIAR_ESTADO,
        poliza,
        resumen=f"Reactivó la póliza: {observacion}"[:255],
        datos={
            "estado": Poliza.Estado.VIGENTE,
            "cambios": {"estado": {"antes": Poliza.Estado.CANCELADA, "despues": "Vigente"}},
            "cancelacion_id": registro.pk if registro is not None else None,
            "fecha": fecha.isoformat(),
            "observacion": observacion,
            "devolucion_anulada": registro.valor_devolucion if registro is not None else None,
        },
    )
    return poliza


# --- detalle ----------------------------------------------------------------------------------


def datos_de(poliza: Poliza, ve_comision: bool = False) -> dict | None:
    """El bloque `cancelacion` del detalle: `None` si no está cancelada. Una cancelada que llegó
    de la importación no tiene registro (`importada = True`)."""
    if poliza.estado != Poliza.Estado.CANCELADA:
        return None
    registro = vigente_de(poliza)
    if registro is None:
        return {
            "fecha": None,
            "motivo": None,
            "observacion": "",
            "usuario": None,
            "registrada_en": None,
            "importada": True,
            "dias_vigencia": None,
            "dias_no_causados": None,
            "devolucion_sugerida": None,
            "valor_devolucion": None,
            "ajuste_comision": None,
        }
    return {
        "fecha": registro.fecha,
        "motivo": registro.motivo.nombre,
        "observacion": registro.observacion,
        "usuario": registro.creado_por.nombre if registro.creado_por_id else None,
        "registrada_en": registro.creado_en,
        "importada": False,
        "dias_vigencia": registro.dias_vigencia,
        "dias_no_causados": registro.dias_no_causados,
        "devolucion_sugerida": registro.devolucion_sugerida,
        "valor_devolucion": registro.valor_devolucion,
        "ajuste_comision": registro.ajuste_comision if ve_comision else None,
    }
