"""Anexos de la póliza (HU-027 design D1–D8; HU-054 design D1–D6).

- `disponibilidad(poliza)`: ¿admite anexos? y, si no, por qué (CA-4, D4).
- `listar(usuario, poliza_id)`: los anexos de la póliza, del más reciente al más antiguo.
- `registrar(usuario, poliza_id, datos)`: valida motivo (CA-2), fechas (CA-5; HU-054 CA-3) y
  estado (CA-4), asigna el consecutivo (RN-2), liquida la prima **adicional** del anexo (o la
  devolución, con signo) con los porcentajes congelados de la póliza y la suma a la liquidación de
  la póliza (HU-054 D1, D2). El valor asegurado sigue siendo un reemplazo.
- `valores_iniciales(poliza)` / `totales_de_anexos`: la prima inicial = póliza − Σ anexos (D1).
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import DecimalField, Max, Sum, Value
from django.db.models.functions import Coalesce

from apps.core.excepciones import ReglaDeNegocio
from apps.core.limites import MENSAJE_ANIO, fecha_razonable
from apps.core.models import Bitacora
from apps.core.services import guardar, registrar_evento
from apps.parametros.models import MotivoPoliza

from . import cuotas, liquidacion, services
from .models import MONTOS_ANEXO, Anexo, Poliza

MENSAJE_CANCELADA = "La póliza está cancelada: no admite anexos"
MENSAJE_RENOVADA = "La póliza ya fue renovada: registra el anexo en su renovación"
MENSAJE_VENCIDA = "La póliza está vencida: no admite anexos"
MENSAJE_FECHA = "La fecha de inicio del anexo debe estar dentro de la vigencia ({inicio} a {fin})"
MENSAJE_EXPEDICION = "Indica la fecha de expedición del anexo"
MENSAJE_EXPEDICION_POSTERIOR = "La fecha de expedición no puede ser posterior a la de inicio"
MENSAJE_EXPEDICION_ANTERIOR = (
    "La fecha de expedición no puede ser anterior a la expedición de la póliza ({fecha})"
)
MENSAJE_MOTIVO = "Elige un motivo activo marcado como «Creación de anexo»"
MENSAJE_DESCRIPCION = "Describe el cambio que hace el anexo"
MENSAJE_PRIMA = "La prima neta del anexo debe ser mayor que cero"
MENSAJE_PRIMA_DEVOLUCION = "Escribe la prima neta que se devuelve"
MENSAJE_DEVOLUCION_EXCEDE = (
    "La devolución debe ser menor que la prima neta actual de la póliza ({prima})"
)
MENSAJE_TIPO = "Elige si el anexo es un cobro adicional o una devolución"
MENSAJE_VALOR = "El valor asegurado no puede ser negativo"

COBRO = Anexo.TipoMovimiento.COBRO
DEVOLUCION = Anexo.TipoMovimiento.DEVOLUCION
CERO = Decimal("0")
DINERO = DecimalField(max_digits=18, decimal_places=2)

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


# --- prima inicial y anexos (HU-054 D1) -----------------------------------------------------


def suma_de(campo: str, **filtro):
    """`Σ campo` de anexos como agregado (0 sin anexos)."""
    return Coalesce(Sum(campo, **filtro), Value(CERO), output_field=DINERO)


def totales_de_anexos(poliza: Poliza) -> dict:
    """Σ de cada monto de los anexos de la póliza (con signo)."""
    datos = poliza.anexos.aggregate(**{c: suma_de(c) for c in MONTOS_ANEXO})
    return {c: Decimal(datos[c] or 0).quantize(Decimal("0.01")) for c in MONTOS_ANEXO}


def valores_iniciales(poliza: Poliza, totales: dict | None = None) -> dict:
    """La liquidación de la emisión: cada monto de la póliza menos el de sus anexos."""
    totales = totales_de_anexos(poliza) if totales is None else totales
    return {c: getattr(poliza, c) - totales[c] for c in MONTOS_ANEXO}


def resumen_valores(poliza: Poliza) -> dict | None:
    """`anexos_valores` del detalle (CA-7): inicial y anexos; `None` sin anexos con prima."""
    con_prima = poliza.anexos.exclude(prima_neta__isnull=True).exclude(prima_neta=0)
    cantidad = con_prima.count()
    if not cantidad:
        return None
    totales = totales_de_anexos(poliza)
    inicial = valores_iniciales(poliza, totales)
    return {
        "cantidad": cantidad,
        "prima_neta_inicial": inicial["prima_neta"],
        "prima_neta_anexos": totales["prima_neta"],
        "prima_total_inicial": inicial["prima_total"],
        "prima_total_anexos": totales["prima_total"],
    }


# --- liquidación (HU-027 D6, HU-054 D2) -----------------------------------------------------


def liquidacion_actual(poliza: Poliza) -> dict:
    """La liquidación guardada en la póliza, tal como la deja `Liquidacion.campos_poliza()`."""
    return {campo: getattr(poliza, campo) for campo in _campos_liquidacion()}


def _campos_liquidacion() -> tuple[str, ...]:
    return tuple(
        campo
        for campo in liquidacion.Liquidacion.__dataclass_fields__
        if campo not in ("iva_prima", "iva_gastos")
    )


def liquidar_anexo(poliza: Poliza, prima_neta: Decimal, tipo: str = COBRO) -> dict:
    """Los montos del anexo (`MONTOS_ANEXO`) con signo: la prima del anexo liquidada con los
    porcentajes congelados de la póliza, sin gastos de expedición (RN-4). No guarda."""
    calculo = liquidacion.liquidar(
        liquidacion.Entrada(
            prima=abs(prima_neta),
            modo="neta",
            pct_iva=poliza.pct_iva,
            aplica_iva=poliza.ramo.aplica_iva,
            gastos_expedicion=CERO,
            calcular_iva_gastos=False,
            pct_comision=poliza.pct_comision,
            pct_retencion=poliza.pct_retencion,
            pct_retencion_iva=poliza.pct_retencion_iva,
            pct_retencion_ica=poliza.pct_retencion_ica,
            pct_iva_comision=poliza.aseguradora.pct_iva,
            agencia_responsable_iva=settings.AGENCIA_RESPONSABLE_IVA,
        )
    ).como_dict()
    signo = -1 if tipo == DEVOLUCION else 1
    return {campo: signo * calculo[campo] for campo in MONTOS_ANEXO}


# --- validación -----------------------------------------------------------------------------


def _fecha(valor) -> str:
    return valor.strftime("%d/%m/%Y")


def _validar_fechas(poliza: Poliza, inicio, expedicion, errores: dict) -> None:
    if inicio is not None and not fecha_razonable(inicio):
        errores["fecha_inicio"] = MENSAJE_ANIO
    elif inicio is None or not poliza.fecha_inicio <= inicio <= poliza.fecha_fin:
        errores["fecha_inicio"] = MENSAJE_FECHA.format(
            inicio=_fecha(poliza.fecha_inicio), fin=_fecha(poliza.fecha_fin)
        )
    if expedicion is None:
        errores["fecha_expedicion"] = MENSAJE_EXPEDICION
    elif not fecha_razonable(expedicion):
        errores["fecha_expedicion"] = MENSAJE_ANIO
    elif inicio is not None and expedicion > inicio:
        errores["fecha_expedicion"] = MENSAJE_EXPEDICION_POSTERIOR
    elif poliza.fecha_expedicion and expedicion < poliza.fecha_expedicion:
        errores["fecha_expedicion"] = MENSAJE_EXPEDICION_ANTERIOR.format(
            fecha=_fecha(poliza.fecha_expedicion)
        )


def _validar(poliza: Poliza, datos: dict) -> MotivoPoliza:
    errores = {}
    motivo = MotivoPoliza.objects.filter(pk=datos.get("motivo_id"), anexo=True, activo=True).first()
    if motivo is None:
        errores["motivo_id"] = MENSAJE_MOTIVO
    _validar_fechas(poliza, datos.get("fecha_inicio"), datos.get("fecha_expedicion"), errores)
    if not (datos.get("descripcion") or "").strip():
        errores["descripcion"] = MENSAJE_DESCRIPCION
    tipo = datos.get("tipo_movimiento")
    prima = datos.get("prima_neta")
    if tipo not in (COBRO, DEVOLUCION):
        errores["tipo_movimiento"] = MENSAJE_TIPO
    elif prima is None and tipo == DEVOLUCION:
        errores["prima_neta"] = MENSAJE_PRIMA_DEVOLUCION
    elif prima is not None and prima <= 0:
        errores["prima_neta"] = MENSAJE_PRIMA
    elif prima is not None and tipo == DEVOLUCION and prima >= poliza.prima_neta:
        errores["prima_neta"] = MENSAJE_DEVOLUCION_EXCEDE.format(
            prima=f"$ {poliza.prima_neta:,.0f}".replace(",", ".")
        )
    valor = datos.get("valor_asegurado")
    if valor is not None and valor < 0:
        errores["valor_asegurado"] = MENSAJE_VALOR
    if errores:
        raise ValidationError(errores)
    return motivo


def _normalizar(datos: dict) -> dict:
    """`fecha` es el nombre anterior de `fecha_inicio` (HU-054 D3); el tipo, cobro por omisión."""
    datos = dict(datos)
    if datos.get("fecha_inicio") is None:
        datos["fecha_inicio"] = datos.get("fecha")
    datos["tipo_movimiento"] = datos.get("tipo_movimiento") or COBRO
    return datos


# --- registro -------------------------------------------------------------------------------


@transaction.atomic
def registrar(usuario, poliza_id: int, datos: dict, request=None) -> Anexo:
    """`POST /api/polizas/{id}/anexos` (CA-1): 403 sin edición, 409 no vigente, 422 inválido."""
    poliza = services.obtener_poliza(usuario, poliza_id)
    services.exigir_edicion(usuario, poliza, request)
    # La póliza bloqueada mientras se asigna el consecutivo (D3) y se suman los valores.
    poliza = (
        Poliza.objects.select_for_update().select_related("ramo", "aseguradora").get(pk=poliza.pk)
    )
    estado = disponibilidad(poliza)
    if not estado.disponible:
        raise ReglaDeNegocio("poliza_no_vigente", estado.motivo)
    datos = _normalizar(datos)
    motivo = _validar(poliza, datos)

    prima = datos.get("prima_neta")
    valor = datos.get("valor_asegurado")
    valor = None if valor is None or valor == poliza.valor_asegurado else valor
    montos = dict.fromkeys(MONTOS_ANEXO, CERO)
    if prima is not None:
        montos = liquidar_anexo(poliza, prima, datos["tipo_movimiento"])
    # Sin prima, el anexo no tiene movimiento: `prima_neta` en `None` (D2).
    del_anexo = {**montos, "prima_neta": montos["prima_neta"] if prima is not None else None}

    anterior = liquidacion_actual(poliza)
    nueva = {}
    if prima is not None or valor is not None:
        for campo in MONTOS_ANEXO:
            # Nunca negativo: una póliza con datos incompletos (p. ej. sin comisión neta
            # guardada) no queda con montos negativos por una devolución.
            setattr(poliza, campo, max(CERO, getattr(poliza, campo) + montos[campo]))
        if valor is not None:
            poliza.valor_asegurado = valor
        nueva = liquidacion_actual(poliza)

    numero = (poliza.anexos.aggregate(m=Max("numero"))["m"] or 0) + 1
    anexo = guardar(
        Anexo(
            poliza=poliza,
            numero=numero,
            motivo=motivo,
            fecha_inicio=datos["fecha_inicio"],
            fecha_expedicion=datos["fecha_expedicion"],
            descripcion=" ".join(datos["descripcion"].split()),
            **del_anexo,
            valor_asegurado=valor,
            liquidacion_anterior=anterior if nueva else {},
            liquidacion_nueva=nueva,
        ),
        usuario,
    )
    cambios = {}
    if nueva:
        guardar(poliza, usuario)
        # HU-033 D5 / HU-054 D4: el nuevo total se reparte en las cuotas sin abonos; lo pagado no
        # se toca y, si ya está todo pagado, el anexo queda en una cuota nueva.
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
        datos={
            "tipo": "anexo",
            "anexo_id": anexo.pk,
            "numero": numero,
            "tipo_movimiento": anexo.tipo_movimiento,
            "prima_neta": anexo.prima_neta,
            "cambios": cambios,
        },
    )
    anexo.refresh_from_db()
    return anexo
