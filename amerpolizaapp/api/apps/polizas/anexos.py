"""Anexos de la póliza (HU-027, design D1–D8).

- `disponibilidad(poliza)`: ¿admite anexos? y, si no, por qué (CA-4, D4).
- `listar(usuario, poliza_id)`: los anexos de la póliza, del más reciente al más antiguo.
- `registrar(usuario, poliza_id, datos)`: valida motivo (CA-2), fecha (CA-5) y estado (CA-4),
  asigna el consecutivo (RN-2) y, si cambian prima o valor asegurado, liquida de nuevo con
  `liquidacion.liquidar` y los porcentajes congelados en la póliza (RN-3, D6).
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Max

from apps.core.excepciones import ReglaDeNegocio
from apps.core.models import Bitacora
from apps.core.services import guardar, registrar_evento
from apps.parametros.models import MotivoPoliza

from . import cuotas, liquidacion, services
from .models import Anexo, Poliza

MENSAJE_CANCELADA = "La póliza está cancelada: no admite anexos"
MENSAJE_RENOVADA = "La póliza ya fue renovada: registra el anexo en su renovación"
MENSAJE_VENCIDA = "La póliza está vencida: no admite anexos"
MENSAJE_FECHA = "La fecha del anexo debe estar dentro de la vigencia ({inicio} a {fin})"
MENSAJE_MOTIVO = "Elige un motivo activo marcado como «Creación de anexo»"
MENSAJE_DESCRIPCION = "Describe el cambio que hace el anexo"
MENSAJE_PRIMA = "La prima neta debe ser mayor que cero"
MENSAJE_VALOR = "El valor asegurado no puede ser negativo"

# Valores de la liquidación que se muestran como "antes / después" en la actividad (CA-3).
CAMPOS_VISIBLES = ("prima_neta", "valor_iva", "prima_total", "total_pagar", "valor_asegurado")


@dataclass(frozen=True)
class Disponibilidad:
    disponible: bool
    motivo: str = ""


def disponibilidad(poliza: Poliza, hoy: date | None = None) -> Disponibilidad:
    """D4: sólo pólizas Vigentes que no han vencido (Por vencer incluida)."""
    hoy = hoy or services.hoy()
    if poliza.estado == Poliza.Estado.CANCELADA:
        return Disponibilidad(False, MENSAJE_CANCELADA)
    if poliza.estado == Poliza.Estado.RENOVADA:
        return Disponibilidad(False, MENSAJE_RENOVADA)
    if poliza.fecha_fin < hoy:
        return Disponibilidad(False, MENSAJE_VENCIDA)
    return Disponibilidad(True)


def listar(usuario, poliza_id: int):
    poliza = services.obtener_poliza(usuario, poliza_id)
    return list(poliza.anexos.select_related("motivo", "creado_por").order_by("-numero"))


# --- liquidación (D6) -----------------------------------------------------------------------


def liquidacion_actual(poliza: Poliza) -> dict:
    """La liquidación guardada en la póliza, tal como la deja `Liquidacion.campos_poliza()`."""
    return {campo: getattr(poliza, campo) for campo in _campos_liquidacion()}


def _campos_liquidacion() -> tuple[str, ...]:
    return tuple(
        campo
        for campo in liquidacion.Liquidacion.__dataclass_fields__
        if campo not in ("iva_prima", "iva_gastos")
    )


def reliquidar(poliza: Poliza, prima_neta: Decimal, valor_asegurado: Decimal):
    """Liquida otra vez la póliza con sus porcentajes congelados (D6). No guarda."""
    return liquidacion.liquidar(
        liquidacion.Entrada(
            prima=prima_neta,
            modo="neta",
            pct_iva=poliza.pct_iva,
            aplica_iva=poliza.ramo.aplica_iva,
            gastos_expedicion=poliza.gastos_expedicion,
            calcular_iva_gastos=poliza.ramo.calcular_iva_gastos,
            pct_comision=poliza.pct_comision,
            pct_retencion=poliza.pct_retencion,
            pct_retencion_iva=poliza.pct_retencion_iva,
            pct_retencion_ica=poliza.pct_retencion_ica,
            valor_asegurado=valor_asegurado,
            pct_iva_comision=poliza.aseguradora.pct_iva,
            agencia_responsable_iva=settings.AGENCIA_RESPONSABLE_IVA,
        )
    )


# --- validación -----------------------------------------------------------------------------


def _validar(poliza: Poliza, datos: dict) -> MotivoPoliza:
    errores = {}
    motivo = MotivoPoliza.objects.filter(pk=datos.get("motivo_id"), anexo=True, activo=True).first()
    if motivo is None:
        errores["motivo_id"] = MENSAJE_MOTIVO
    fecha = datos.get("fecha")
    if fecha is None or not poliza.fecha_inicio <= fecha <= poliza.fecha_fin:
        errores["fecha"] = MENSAJE_FECHA.format(
            inicio=poliza.fecha_inicio.strftime("%d/%m/%Y"),
            fin=poliza.fecha_fin.strftime("%d/%m/%Y"),
        )
    if not (datos.get("descripcion") or "").strip():
        errores["descripcion"] = MENSAJE_DESCRIPCION
    prima = datos.get("prima_neta")
    if prima is not None and prima <= 0:
        errores["prima_neta"] = MENSAJE_PRIMA
    valor = datos.get("valor_asegurado")
    if valor is not None and valor < 0:
        errores["valor_asegurado"] = MENSAJE_VALOR
    if errores:
        raise ValidationError(errores)
    return motivo


# --- registro -------------------------------------------------------------------------------


@transaction.atomic
def registrar(usuario, poliza_id: int, datos: dict, request=None) -> Anexo:
    """`POST /api/polizas/{id}/anexos` (CA-1): 403 sin edición, 409 no vigente, 422 inválido."""
    poliza = services.obtener_poliza(usuario, poliza_id)
    services.exigir_edicion(usuario, poliza, request)
    # La póliza bloqueada mientras se asigna el consecutivo (D3).
    poliza = (
        Poliza.objects.select_for_update().select_related("ramo", "aseguradora").get(pk=poliza.pk)
    )
    estado = disponibilidad(poliza)
    if not estado.disponible:
        raise ReglaDeNegocio("poliza_no_vigente", estado.motivo)
    motivo = _validar(poliza, datos)

    prima = datos.get("prima_neta")
    valor = datos.get("valor_asegurado")
    prima = None if prima is None or prima == poliza.prima_neta else prima
    valor = None if valor is None or valor == poliza.valor_asegurado else valor
    anterior = liquidacion_actual(poliza)
    nueva = {}
    if prima is not None or valor is not None:
        calculo = reliquidar(
            poliza,
            prima if prima is not None else poliza.prima_neta,
            valor if valor is not None else poliza.valor_asegurado,
        )
        nueva = calculo.campos_poliza()

    numero = (poliza.anexos.aggregate(m=Max("numero"))["m"] or 0) + 1
    anexo = guardar(
        Anexo(
            poliza=poliza,
            numero=numero,
            motivo=motivo,
            fecha=datos["fecha"],
            descripcion=" ".join(datos["descripcion"].split()),
            prima_neta=prima,
            valor_asegurado=valor,
            liquidacion_anterior=anterior if nueva else {},
            liquidacion_nueva=nueva,
        ),
        usuario,
    )
    cambios = {}
    if nueva:
        for campo, valor_nuevo in nueva.items():
            setattr(poliza, campo, valor_nuevo)
        guardar(poliza, usuario)
        # HU-033 D5: el nuevo total se reparte en las cuotas sin abonos; lo pagado no se toca.
        cuotas.sincronizar(poliza, usuario)
        cambios = {
            campo: {"antes": anterior[campo], "despues": nueva[campo]}
            for campo in CAMPOS_VISIBLES
            if anterior[campo] != nueva[campo]
        }
    registrar_evento(
        usuario,
        Bitacora.Accion.EDITAR,
        poliza,
        resumen=f"Registró el anexo N.º {numero} ({motivo.nombre})",
        datos={"tipo": "anexo", "anexo_id": anexo.pk, "numero": numero, "cambios": cambios},
    )
    return anexo
