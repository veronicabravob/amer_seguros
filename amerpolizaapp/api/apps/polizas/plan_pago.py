"""HU-059 — Plan de pago de la póliza: forma de pago, periodicidad, número de cuotas, día de pago
y, en Acuerdo de pago, el valor de cada cuota.

- `normalizar(datos, inicio, fin, total)`: valida y deja el plan coherente (Contado → Única, sin
  cuotas ni día). Lo usan la emisión, la edición y la pestaña Cobros.
- `texto(poliza)`: «Financiado · Mensual · 10 cuotas · día 16».
- `vista_previa(...)` y `cambiar(...)`: `POST .../plan-de-pago/vista-previa` y
  `PUT .../plan-de-pago`.
"""

from datetime import date
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from django.db import transaction

from apps.core.excepciones import ReglaDeNegocio
from apps.core.models import Bitacora
from apps.core.services import guardar, registrar_evento
from apps.usuarios.permisos import puede

from . import cuotas, services
from .models import Cuota, Poliza

F_PAGO = Poliza.FormaPago
P = Poliza.Periodicidad
CERO = Decimal("0")
PESO = Decimal("1")

CAMPOS = ("forma_pago", "periodicidad", "numero_cuotas", "dia_pago", "valores_cuotas")

MENSAJE_FORMA = "Elige la forma de pago"
MENSAJE_PERIODICIDAD = "Elige una periodicidad válida"
MENSAJE_PERIODICIDAD_CUOTAS = "Elige cada cuánto se pagan las cuotas"
MENSAJE_NUMERO = f"El número de cuotas va de 1 a {cuotas.MAXIMO_CUOTAS}"
MENSAJE_DIA = "El día de pago va de 1 a 31"
MENSAJE_VALOR = "Cada cuota debe ser mayor que cero"
MENSAJE_CANCELADA = "La póliza está cancelada: su plan de cuotas no cambia"
ADVERTENCIA_PRIMERA = (
    f"La primera cuota queda a más de {cuotas.DIAS_PRIMERA_CUOTA} días de la emisión"
)


def _pesos(valor: Decimal) -> str:
    return "$ " + f"{Decimal(valor).quantize(PESO, ROUND_HALF_UP):,.0f}".replace(",", ".")


def _entero(valor) -> int | None:
    if valor in (None, ""):
        return None
    try:
        return int(valor)
    except (TypeError, ValueError):
        return -1


def normalizar(datos: dict, inicio: date, fin: date, total: Decimal) -> dict:
    """El plan validado: `forma_pago`, `periodicidad`, `numero_cuotas`, `dia_pago` y
    `valores_cuotas` (lista de textos decimales). Errores → `ValidationError` por campo."""
    errores: dict[str, str] = {}
    forma = datos.get("forma_pago") or ""
    periodicidad = datos.get("periodicidad") or ""
    numero = _entero(datos.get("numero_cuotas"))
    dia = _entero(datos.get("dia_pago"))
    valores = datos.get("valores_cuotas") or []
    if forma not in F_PAGO.values:
        errores["forma_pago"] = MENSAJE_FORMA
    if forma == F_PAGO.CONTADO:
        periodicidad, numero, dia, valores = P.UNICA, None, None, []
    elif periodicidad not in P.values:
        errores["periodicidad"] = MENSAJE_PERIODICIDAD
    elif periodicidad == P.UNICA:
        errores["periodicidad"] = MENSAJE_PERIODICIDAD_CUOTAS
    if numero is not None and not 1 <= numero <= cuotas.MAXIMO_CUOTAS:
        errores["numero_cuotas"] = MENSAJE_NUMERO
    if dia is not None and not 1 <= dia <= 31:
        errores["dia_pago"] = MENSAJE_DIA
    if forma != F_PAGO.ACUERDO:
        valores = []
    if valores and not errores:
        valores = _validar_valores(valores, periodicidad, inicio, fin, numero, total, errores)
    if errores:
        raise ValidationError(errores)
    return {
        "forma_pago": forma,
        "periodicidad": periodicidad,
        "numero_cuotas": numero,
        "dia_pago": dia,
        "valores_cuotas": valores,
    }


def _validar_valores(valores, periodicidad, inicio, fin, numero, total, errores) -> list[str]:
    """Acuerdo de pago: un valor (> 0) por cuota que sumen el total a pagar (al peso)."""
    try:
        decimales = [Decimal(str(v)) for v in valores]
    except (InvalidOperation, ValueError):
        errores["valores_cuotas"] = MENSAJE_VALOR
        return []
    n = cuotas.numero_de_cuotas(periodicidad, inicio, fin, numero)
    if len(decimales) != n:
        errores["valores_cuotas"] = f"Escribe el valor de las {n} cuotas"
        return []
    if any(v <= CERO for v in decimales):
        errores["valores_cuotas"] = MENSAJE_VALOR
        return []
    suma = sum(decimales, CERO)
    diferencia = Decimal(total) - suma
    if abs(diferencia) >= PESO:
        falta = "faltan" if diferencia > 0 else "sobran"
        errores["valores_cuotas"] = (
            f"Las cuotas suman {_pesos(suma)}; {falta} {_pesos(abs(diferencia))}"
        )
        return []
    return [str(v.quantize(Decimal("0.01"))) for v in decimales]


def asignar(poliza: Poliza, plan: dict) -> list[str]:
    """Pone el plan en la póliza (sin guardar). Devuelve los campos que cambiaron."""
    cambiados = []
    for campo in CAMPOS:
        if getattr(poliza, campo) != plan[campo]:
            setattr(poliza, campo, plan[campo])
            cambiados.append(campo)
    return cambiados


def texto(poliza: Poliza) -> str:
    """«Financiado · Mensual · 10 cuotas · día 16» (sólo lo que está definido)."""
    partes = [poliza.get_forma_pago_display()]
    if poliza.periodicidad and poliza.periodicidad != P.UNICA:
        partes.append(poliza.get_periodicidad_display())
        if poliza.numero_cuotas:
            plural = "cuota" if poliza.numero_cuotas == 1 else "cuotas"
            partes.append(f"{poliza.numero_cuotas} {plural}")
        if poliza.dia_pago:
            partes.append(f"día {poliza.dia_pago}")
    return " · ".join(partes)


def advertencias(poliza: Poliza) -> list[str]:
    """La primera cuota a más de 15 días de la emisión (AMER da hasta 15 días para pagarla)."""
    if not poliza.dia_pago or poliza.periodicidad == P.UNICA:
        return []
    primera = cuotas.fechas_de(poliza)[0]
    if (primera - poliza.fecha_inicio).days > cuotas.DIAS_PRIMERA_CUOTA:
        return [ADVERTENCIA_PRIMERA]
    return []


# --- pestaña Cobros -------------------------------------------------------------------------


def puede_cambiar(usuario, poliza: Poliza) -> bool:
    """CA-5: con `cobros.registrar` o si puede editar la póliza, y si no está cancelada."""
    return cuotas.se_cobra(poliza) and (
        puede(usuario, "cobros.registrar") or services.puede_editar(usuario, poliza)
    )


def _poliza_para_cambiar(usuario, poliza_id: int, request) -> Poliza:
    poliza = services.obtener_poliza(usuario, poliza_id)
    if not puede(usuario, "cobros.registrar"):
        services.exigir_edicion(usuario, poliza, request)
    poliza = Poliza.objects.select_for_update().get(pk=poliza.pk)
    if not cuotas.se_cobra(poliza):
        raise ReglaDeNegocio("poliza_cancelada", MENSAJE_CANCELADA)
    return poliza


class _Deshacer(Exception):
    """Revierte la transacción de la vista previa llevando el resultado."""


@transaction.atomic
def vista_previa(usuario, poliza_id: int, datos: dict, request=None) -> dict:
    """Las cuotas que resultarían con el plan nuevo, sin guardar nada (CA-3 y CA-4)."""
    poliza = _poliza_para_cambiar(usuario, poliza_id, request)
    cuotas.asegurar(poliza, usuario)
    plan = normalizar(datos, poliza.fecha_inicio, poliza.fecha_fin, poliza.total_pagar)
    try:
        with transaction.atomic():
            asignar(poliza, plan)
            Poliza.objects.filter(pk=poliza.pk).update(**plan)
            cuotas.sincronizar(poliza, usuario)
            filas = [
                {
                    "numero": c.numero,
                    "fecha_vencimiento": c.fecha_vencimiento,
                    "valor": c.valor,
                    "pagado": c.valor_pagado,
                    "conservada": c.valor_pagado > CERO,
                }
                for c in Cuota.objects.filter(poliza=poliza).order_by("numero")
            ]
            raise _Deshacer(filas, advertencias(poliza))
    except _Deshacer as deshacer:
        filas, avisos = deshacer.args
    pagado = sum((f["pagado"] for f in filas), CERO)
    pendiente = sum((f["valor"] - f["pagado"] for f in filas), CERO)
    aviso = (
        f"Ya hay {_pesos(pagado)} pagados; el plan nuevo reparte los {_pesos(pendiente)} pendientes"
        if pagado > CERO
        else None
    )
    return {
        "cuotas": filas,
        "pagado": pagado,
        "pendiente": pendiente,
        "aviso": aviso,
        "advertencias": avisos,
    }


@transaction.atomic
def cambiar(usuario, poliza_id: int, datos: dict, request=None) -> Poliza:
    """`PUT /api/polizas/{id}/plan-de-pago`: guarda el plan y regenera las cuotas sin abonos.
    Queda en la actividad de la póliza (antes → después)."""
    poliza = _poliza_para_cambiar(usuario, poliza_id, request)
    cuotas.asegurar(poliza, usuario)
    plan = normalizar(datos, poliza.fecha_inicio, poliza.fecha_fin, poliza.total_pagar)
    antes = {campo: getattr(poliza, campo) for campo in CAMPOS}
    texto_antes = texto(poliza)
    cambiados = asignar(poliza, plan)
    if not cambiados:
        return poliza
    guardar(poliza, usuario)
    cambio = cuotas.sincronizar(poliza, usuario)
    registrar_evento(
        usuario,
        Bitacora.Accion.EDITAR,
        poliza,
        resumen=f"Cambió el plan de pago de «{texto_antes}» a «{texto(poliza)}»",
        datos={
            "tipo": "plan_de_pago",
            "cambios": {c: {"antes": antes[c], "despues": plan[c]} for c in cambiados},
            "cuotas_creadas": cambio.creadas,
            "cuotas_borradas": cambio.borradas,
        },
    )
    return poliza
