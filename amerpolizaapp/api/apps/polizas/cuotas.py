"""Plan de cuotas y cartera de la póliza (HU-033, design D1–D9).

- Periodicidad (D1): `periodicidad_inicial` (la del origen importado o la de la forma de pago),
  `periodicidad_de_texto` (texto del origen → valor) y `forma_para`.
- Plan (D2, D3): `numero_de_cuotas`, `fechas_de_vencimiento`, `repartir` y `plan`. Funciones puras.
- Estado (D4): `estado_de_cuota`, `dias_de_mora` y `condicion_estado` (la misma regla en SQL).
- Escritura (D5, D6, D8): `sincronizar` (genera o regenera sin tocar lo pagado), `aplicar` (reparte
  un pago entre las cuotas), `revertir` (HU-034 D5: el reverso a las mismas cuotas) y `asegurar`
  (materializa las cuotas de una póliza anterior y aplica sus pagos). `valor_pagado` sólo lo
  escribe este módulo.
"""

import calendar
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal

from django.apps import apps
from django.db import transaction
from django.db.models import DecimalField, F, Q, Sum, Value
from django.db.models.functions import Coalesce

from apps.core.busqueda import normalizar

from .models import AplicacionPago, Cuota, PagoCobro, Poliza
from .vigencia import meses_de_vigencia, sumar_meses

P = Poliza.Periodicidad
F_PAGO = Poliza.FormaPago

CERO = Decimal("0")
PESO = Decimal("1")
CENTAVO = Decimal("0.01")

# D2: art. 1066 del Código de Comercio, la prima se paga dentro del mes siguiente.
DIAS_PLAZO_PAGO = 30
# HU-059: si el día de pago ya pasó en el mes de la emisión, la primera cuota vence a los 15 días.
DIAS_PRIMERA_CUOTA = 15
MAXIMO_CUOTAS = 12
# HU-059: formas de pago en cuotas (las que llevan número de cuotas y día de pago).
FORMAS_EN_CUOTAS = (F_PAGO.FINANCIADO, F_PAGO.ACUERDO, F_PAGO.FRACCIONADO)
MESES_POR_PERIODO = {
    P.ANUAL: 12,
    P.SEMESTRAL: 6,
    P.TRIMESTRAL: 3,
    P.BIMESTRAL: 2,
    P.MENSUAL: 1,
}
# D1: supuesto para pólizas sin periodicidad de origen; se corrige desde la cartera.
PERIODICIDAD_POR_FORMA = {
    F_PAGO.CONTADO: P.UNICA,
    F_PAGO.FINANCIADO: P.MENSUAL,
    F_PAGO.FRACCIONADO: P.MENSUAL,
}
# Texto normalizado del origen (`PERIODICIDAD DEL PAGO`) → periodicidad.
TEXTOS_PERIODICIDAD = {
    "unica": P.UNICA,
    "pago unico": P.UNICA,
    "contado": P.UNICA,
    "anual": P.ANUAL,
    "semestral": P.SEMESTRAL,
    "trimestral": P.TRIMESTRAL,
    "bimestral": P.BIMESTRAL,
    "mensual": P.MENSUAL,
}
COLUMNA_PERIODICIDAD = "periodicidad del pago"
COLUMNA_ESTADO_CARTERA = "estado cartera"

ORIGEN_IMPORTADO = "origen"
ORIGEN_FORMA_PAGO = "forma de pago"

ESTADO_PAGADA = "Pagada"
ESTADO_VENCIDA = "Vencida"
ESTADO_PARCIAL = "Parcial"
ESTADO_PENDIENTE = "Pendiente"
# Claves del filtro `estado` del listado Por cobrar (sólo cuotas con saldo).
ESTADOS_POR_COBRAR = {
    "vencida": ESTADO_VENCIDA,
    "parcial": ESTADO_PARCIAL,
    "pendiente": ESTADO_PENDIENTE,
}

# Desplazamiento temporal al renumerar (la pareja póliza-número es única).
_DESPLAZAMIENTO = 10_000


# --- periodicidad (D1) ----------------------------------------------------------------------


def periodicidad_de_texto(texto) -> str | None:
    """`"Anual"`, `"MENSUAL "`, `"Pago único"` → su valor; vacío o desconocido → `None`."""
    return TEXTOS_PERIODICIDAD.get(normalizar(str(texto or "")))


def datos_de_origen(poliza: Poliza) -> dict:
    """Las columnas sin lugar de la fila de origen de la póliza (`RegistroImportado.datos`),
    con el encabezado normalizado. Vacío si la póliza no se importó."""
    registro_importado = apps.get_model("importacion", "RegistroImportado")
    registro = (
        registro_importado.objects.filter(
            fuente="polizas", entidad=Poliza._meta.label, objeto_id=poliza.pk
        )
        .order_by("-id")
        .first()
    )
    if registro is None:
        return {}
    return {normalizar(clave): valor for clave, valor in (registro.datos or {}).items()}


def periodicidad_inicial(poliza: Poliza) -> tuple[str, str]:
    """(periodicidad, de dónde salió): la del origen importado si se reconoce; si no, la que
    corresponde a la forma de pago (Contado → Única; Financiado y Fraccionado → Mensual)."""
    if poliza.pk:
        texto = datos_de_origen(poliza).get(COLUMNA_PERIODICIDAD)
        desde_origen = periodicidad_de_texto(texto)
        if desde_origen:
            return desde_origen, ORIGEN_IMPORTADO
    return PERIODICIDAD_POR_FORMA.get(poliza.forma_pago, P.UNICA), ORIGEN_FORMA_PAGO


def forma_para(periodicidad: str, inicio: date, fin: date, actual: str | None = None) -> str:
    """D1: Única (una cuota) → Contado; varias cuotas → Fraccionado. Financiado y Acuerdo de pago
    (HU-059) se conservan."""
    if actual in (F_PAGO.FINANCIADO, F_PAGO.ACUERDO):
        return actual
    return F_PAGO.FRACCIONADO if numero_de_cuotas(periodicidad, inicio, fin) > 1 else F_PAGO.CONTADO


# --- plan (D2, D3) --------------------------------------------------------------------------


def numero_de_cuotas(periodicidad: str, inicio: date, fin: date, fijo: int | None = None) -> int:
    """Única → 1; el número acordado (HU-059) si lo hay; si no, meses de vigencia entre meses del
    periodo, redondeado (mínimo 1)."""
    meses = MESES_POR_PERIODO.get(periodicidad)
    if meses is None:
        return 1
    if fijo:
        return fijo
    cociente = Decimal(meses_de_vigencia(inicio, fin)) / Decimal(meses)
    return max(1, int(cociente.quantize(PESO, ROUND_HALF_UP)))


def en_el_mes(base: date, meses: int, dia: int) -> date:
    """El día `dia` del mes que está `meses` después del de `base`; el último si no existe."""
    primero = sumar_meses(base.replace(day=1), meses)
    ultimo = calendar.monthrange(primero.year, primero.month)[1]
    return primero.replace(day=min(dia, ultimo))


def fechas_de_vencimiento(
    periodicidad: str,
    inicio: date,
    fin: date,
    dia_pago: int | None = None,
    numero: int | None = None,
) -> list[date]:
    """Sin día de pago, la cuota k vence 30 días después del inicio de su periodo (D2).

    HU-059: con día de pago, la primera vence ese día del mes del inicio o, si ya pasó, 15 días
    después del inicio; las demás, ese día cada `meses` (sin quedar antes de la primera).
    """
    meses = MESES_POR_PERIODO.get(periodicidad, 0)
    n = numero_de_cuotas(periodicidad, inicio, fin, numero)
    if not dia_pago or not meses:
        plazo = timedelta(days=DIAS_PLAZO_PAGO)
        return [sumar_meses(inicio, k * meses) + plazo for k in range(n)]
    primera, base = en_el_mes(inicio, 0, dia_pago), inicio
    if primera < inicio:
        primera = inicio + timedelta(days=DIAS_PRIMERA_CUOTA)
        if en_el_mes(inicio, meses, dia_pago) <= primera:
            base = primera
    return [primera] + [en_el_mes(base, k * meses, dia_pago) for k in range(1, n)]


def fechas_de(poliza: Poliza) -> list[date]:
    """Las fechas del plan de la póliza (periodicidad, día de pago y número de cuotas)."""
    return fechas_de_vencimiento(
        poliza.periodicidad,
        poliza.fecha_inicio,
        poliza.fecha_fin,
        poliza.dia_pago,
        poliza.numero_cuotas,
    )


def repartir(total: Decimal, n: int) -> list[Decimal]:
    """D3: `n` valores al peso (mitad hacia arriba) que suman exactamente `total`.

    El residuo (y los centavos del total) van en la última. Si la base redondeada deja la última
    negativa se trunca; si el total no alcanza un peso por cuota, una sola cuota. Total ≤ 0 → [].
    """
    total = Decimal(total).quantize(CENTAVO)
    if total <= CERO or n < 1:
        return []
    if n == 1 or total < n:
        return [total]
    base = (total / n).quantize(PESO, ROUND_HALF_UP)
    if base * (n - 1) > total:
        base = (total / n).quantize(PESO, ROUND_DOWN)
    base = base.quantize(CENTAVO)
    return [base] * (n - 1) + [total - base * (n - 1)]


def plan(total: Decimal, periodicidad: str, inicio: date, fin: date) -> list[tuple[date, Decimal]]:
    """El plan ideal sin pagos: [(vencimiento, valor)] de la primera a la última cuota."""
    fechas = fechas_de_vencimiento(periodicidad, inicio, fin)
    valores = repartir(total, len(fechas))
    return list(zip(fechas, valores, strict=False))


def valores_acordados(poliza: Poliza, n: int) -> list[Decimal] | None:
    """HU-059: los valores propios de un Acuerdo de pago, si hay uno por cuota; si no, `None`."""
    valores = poliza.valores_cuotas or []
    if poliza.forma_pago != F_PAGO.ACUERDO or len(valores) != n:
        return None
    return [Decimal(str(v)).quantize(CENTAVO) for v in valores]


def ajustar_a(valores: list[Decimal], total: Decimal) -> list[Decimal]:
    """Los valores con la diferencia hasta `total` en el último; si no alcanza, iguales."""
    if not valores:
        return []
    ultimo = total - sum(valores[:-1], CERO)
    if ultimo <= CERO:
        return repartir(total, len(valores))
    return [*valores[:-1], ultimo]


# --- estado (D4) ----------------------------------------------------------------------------


def estado_de_cuota(valor: Decimal, pagado: Decimal, vencimiento: date, hoy: date) -> str:
    """Pagada (sin saldo) → Vencida (saldo y ya venció) → Parcial (con abonos) → Pendiente."""
    if valor - pagado < PESO:
        return ESTADO_PAGADA
    if vencimiento < hoy:
        return ESTADO_VENCIDA
    if pagado > CERO:
        return ESTADO_PARCIAL
    return ESTADO_PENDIENTE


def dias_de_mora(vencimiento: date, hoy: date, saldo: Decimal) -> int:
    """Días desde el vencimiento de una cuota con saldo; 0 si no está vencida."""
    if saldo < PESO or vencimiento >= hoy:
        return 0
    return (hoy - vencimiento).days


# HU-058: el peso es la unidad de cobro. Una cuota que debe menos de un peso (los centavos que
# deja pagar el valor redondeado que muestra la pantalla) está pagada: no se cobra ni pone en mora.
CON_SALDO = Q(valor__gte=F("valor_pagado") + Value(PESO, output_field=DecimalField()))


def condicion_estado(estado: str, dia: date) -> Q:
    """`estado_de_cuota` como condición SQL sobre `Cuota` (claves de `ESTADOS_POR_COBRAR`)."""
    if estado == "vencida":
        return CON_SALDO & Q(fecha_vencimiento__lt=dia)
    if estado == "parcial":
        return CON_SALDO & Q(fecha_vencimiento__gte=dia, valor_pagado__gt=0)
    if estado == "pendiente":
        return CON_SALDO & Q(fecha_vencimiento__gte=dia, valor_pagado=0)
    if estado == "pagada":
        return ~CON_SALDO
    raise ValueError(f"Estado de cuota desconocido: {estado!r}")


def se_cobra(poliza: Poliza) -> bool:
    """D4: las cuotas de una póliza Cancelada no se cobran."""
    return poliza.estado != Poliza.Estado.CANCELADA


def filas(poliza: Poliza, hoy: date) -> list[dict]:
    """Las cuotas de la póliza para la cartera (`CuotaOut`), de la primera a la última."""
    cuotas = list(poliza.cuotas.order_by("numero"))
    total = len(cuotas)
    return [
        {
            "id": c.pk,
            "numero": c.numero,
            "total_cuotas": total,
            "etiqueta": f"{c.numero}/{total}",
            "fecha_vencimiento": c.fecha_vencimiento,
            "valor": c.valor,
            "pagado": c.valor_pagado,
            "saldo": c.saldo,
            "estado": estado_de_cuota(c.valor, c.valor_pagado, c.fecha_vencimiento, hoy),
            "dias_mora": dias_de_mora(c.fecha_vencimiento, hoy, c.saldo),
            "numero_recibo_aseguradora": c.numero_recibo_aseguradora,  # HU-060 CA-4b
        }
        for c in cuotas
    ]


# --- regeneración (D5) ----------------------------------------------------------------------


@dataclass
class Cambio:
    """Lo que hizo `sincronizar`: cuotas creadas y borradas, rebajas y saldo a favor."""

    creadas: int = 0
    borradas: int = 0
    rebajadas: int = 0
    saldo_a_favor: Decimal = CERO
    periodicidad_fijada: str = ""

    @property
    def hubo_cambios(self) -> bool:
        return bool(self.creadas or self.borradas or self.rebajadas or self.periodicidad_fijada)


def _fijar_periodicidad(poliza: Poliza) -> str:
    """Pólizas anteriores a HU-033: toma la periodicidad inicial y la guarda. Devuelve el origen."""
    if poliza.periodicidad:
        return ""
    poliza.periodicidad, origen = periodicidad_inicial(poliza)
    Poliza.objects.filter(pk=poliza.pk).update(periodicidad=poliza.periodicidad)
    return origen


def _vence_anexo(poliza: Poliza) -> date | None:
    """HU-054 D4: 30 días después del inicio del último anexo con prima (o `None`)."""
    ultimo = (
        poliza.anexos.exclude(prima_neta__isnull=True)
        .exclude(prima_neta=0)
        .order_by("-fecha_inicio")
        .values_list("fecha_inicio", flat=True)
        .first()
    )
    return ultimo + timedelta(days=DIAS_PLAZO_PAGO) if ultimo else None


def _plan_acordado(poliza: Poliza) -> bool:
    """HU-059: el plan tiene día de pago o número de cuotas acordados."""
    return bool(poliza.dia_pago or poliza.numero_cuotas)


def _objetivo(poliza: Poliza, conservadas: list[Cuota], pendiente: Decimal) -> list[tuple]:
    """D5.2 y D5.4: el pendiente repartido en las fechas del plan que no ocupa una conservada.

    Si todas las fechas están ocupadas (póliza pagada), una cuota que vence 30 días después del
    inicio del último anexo con prima (HU-054 D4) o, sin anexos, en la última fecha del plan.
    """
    if pendiente <= CERO:
        return []
    ideales = fechas_de(poliza)
    ocupadas = {c.fecha_vencimiento for c in conservadas}
    if _plan_acordado(poliza):
        # HU-059 CA-4: en un plan acordado (día de pago o número de cuotas), las cuotas con
        # abonos son las primeras del plan aunque su fecha sea otra; el pendiente va en las
        # siguientes y el plan no pasa del número de cuotas.
        libres = list(range(len(conservadas), len(ideales)))
    else:
        # HU-033 D5: las fechas del plan que no ocupa una conservada.
        libres = [i for i, f in enumerate(ideales) if f not in ocupadas]
    fechas = [ideales[i] for i in libres]
    if not fechas:
        anexo = _vence_anexo(poliza) if poliza.pk else None
        fechas = [anexo] if anexo else [max([ideales[-1], *ocupadas])]
        return list(zip(fechas, repartir(pendiente, 1), strict=False))
    acordados = valores_acordados(poliza, len(ideales))
    if acordados is None:
        valores = repartir(pendiente, len(fechas))
    else:
        valores = ajustar_a([acordados[i] for i in libres], pendiente)
    return list(zip(fechas, valores, strict=False))


@transaction.atomic
def sincronizar(poliza: Poliza, usuario=None) -> Cambio:
    """Genera o regenera el plan de la póliza sin tocar lo pagado (D5).

    Conserva las cuotas con abonos; borra las demás y reparte `total_pagar − Σ conservadas` en
    las fechas libres del plan. Si el total bajó por debajo de lo planeado, rebaja las parciales
    hasta lo pagado y lo que sobre queda como saldo a favor. Si nada cambia, no escribe.
    """
    cambio = Cambio(periodicidad_fijada=_fijar_periodicidad(poliza))
    actuales = list(Cuota.objects.filter(poliza=poliza).order_by("fecha_vencimiento", "numero"))
    # HU-034 D5: una cuota con aplicaciones (aunque un reverso la haya dejado en cero) se conserva:
    # guarda la historia del pago y la FK de la aplicación es RESTRICT.
    con_aplicaciones = set(
        AplicacionPago.objects.filter(cuota__in=actuales).values_list("cuota_id", flat=True)
    )
    conservadas = [c for c in actuales if c.valor_pagado > CERO or c.pk in con_aplicaciones]
    libres = [c for c in actuales if c not in conservadas]
    pendiente = Decimal(poliza.total_pagar).quantize(CENTAVO) - sum(
        (c.valor for c in conservadas), CERO
    )
    rebajas: dict[int, Decimal] = {}
    for cuota in reversed(conservadas):
        if pendiente >= CERO:
            break
        holgura = cuota.valor - cuota.valor_pagado
        if holgura > CERO:
            rebaja = min(holgura, -pendiente)
            rebajas[cuota.pk] = cuota.valor - rebaja
            pendiente += rebaja
    if pendiente < CERO:
        cambio.saldo_a_favor, pendiente = -pendiente, CERO
    objetivo = _objetivo(poliza, conservadas, pendiente)

    actuales_libres = [(c.fecha_vencimiento, c.valor.quantize(CENTAVO)) for c in libres]
    # HU-059 CA-4: en un plan acordado las cuotas con abonos son las primeras aunque una cuota
    # nueva venza antes; si no, el orden es por (vencimiento, número) (HU-033).
    if _plan_acordado(poliza):
        clave, esperado = (lambda t: (t[1], t[0], t[2])), conservadas + libres
    else:
        clave, esperado = (lambda t: t[:3]), actuales
    orden = sorted(
        [(c.fecha_vencimiento, 0, c.numero, c) for c in conservadas]
        + [(f, 1, i, None) for i, (f, _v) in enumerate(objetivo)],
        key=clave,
    )
    # Con las libres iguales al objetivo no hay empates de fecha entre libres y conservadas: la
    # numeración correcta es la posición en `esperado`.
    numeracion_ok = [c.numero for c in esperado] == list(range(1, len(esperado) + 1))
    if not rebajas and actuales_libres == objetivo and numeracion_ok:
        return cambio

    for pk, valor in rebajas.items():
        Cuota.objects.filter(pk=pk).update(valor=valor)
    cambio.rebajadas = len(rebajas)
    if libres:
        Cuota.objects.filter(pk__in=[c.pk for c in libres]).delete()
        cambio.borradas = len(libres)
    if conservadas:
        Cuota.objects.filter(pk__in=[c.pk for c in conservadas]).update(
            numero=F("numero") + _DESPLAZAMIENTO
        )
    nuevas = []
    for posicion, (fecha, _grupo, indice, cuota) in enumerate(orden, start=1):
        if cuota is not None:
            Cuota.objects.filter(pk=cuota.pk).update(numero=posicion)
            continue
        nuevas.append(
            Cuota(
                poliza=poliza,
                numero=posicion,
                fecha_vencimiento=fecha,
                valor=objetivo[indice][1],
                creado_por=usuario,
                actualizado_por=usuario,
            )
        )
    Cuota.objects.bulk_create(nuevas)
    cambio.creadas = len(nuevas)
    return cambio


# --- pagos (D6) -----------------------------------------------------------------------------


def saldo(poliza: Poliza) -> Decimal:
    """Σ saldos de las cuotas de la póliza."""
    agregado = Cuota.objects.filter(poliza=poliza).aggregate(
        t=Sum(F("valor") - F("valor_pagado"), filter=CON_SALDO)
    )
    return agregado["t"] or CERO


def aplicar(pago: PagoCobro, monto: Decimal, cuota_objetivo: Cuota | None = None) -> list:
    """Reparte `monto` del pago entre las cuotas con saldo: primero `cuota_objetivo` (si se
    eligió) y luego de la más antigua a la más nueva. Lo que no quepa queda sin aplicar."""
    cuotas = list(
        Cuota.objects.filter(poliza_id=pago.poliza_id)
        .filter(CON_SALDO)
        .order_by("fecha_vencimiento", "numero")
    )
    if cuota_objetivo is not None:
        cuotas.sort(key=lambda c: c.pk != cuota_objetivo.pk)
    aplicaciones = []
    restante = Decimal(monto)
    for cuota in cuotas:
        if restante <= CERO:
            break
        abono = min(restante, cuota.saldo)
        aplicacion = AplicacionPago.objects.filter(pago=pago, cuota=cuota).first()
        if aplicacion is None:
            aplicacion = AplicacionPago.objects.create(pago=pago, cuota=cuota, valor=abono)
        else:
            aplicacion.valor += abono
            aplicacion.save(update_fields=["valor"])
        Cuota.objects.filter(pk=cuota.pk).update(valor_pagado=F("valor_pagado") + abono)
        aplicaciones.append(aplicacion)
        restante -= abono
    return aplicaciones


def revertir(reverso: PagoCobro, original: PagoCobro) -> list:
    """HU-034 D5: aplica el reverso a las mismas cuotas del pago original con el valor en
    negativo y baja `valor_pagado` en lo mismo. Así Σ aplicaciones de cada cuota sigue siendo su
    `valor_pagado` y toda suma sobre pagos o aplicaciones queda neta."""
    aplicaciones = []
    for aplicacion in original.aplicaciones.all():
        aplicaciones.append(
            AplicacionPago.objects.create(
                pago=reverso, cuota_id=aplicacion.cuota_id, valor=-aplicacion.valor
            )
        )
        Cuota.objects.filter(pk=aplicacion.cuota_id).update(
            valor_pagado=F("valor_pagado") - aplicacion.valor
        )
    return aplicaciones


def pagos_sin_aplicar(poliza: Poliza):
    """Pagos de la póliza con una parte aún no aplicada a cuotas, del más antiguo al más nuevo.
    Ni los reversos ni los pagos revertidos (HU-034 D5) se vuelven a aplicar."""
    dinero = DecimalField(max_digits=14, decimal_places=2)
    return (
        PagoCobro.objects.filter(poliza=poliza, reversa_de__isnull=True, reverso__isnull=True)
        .annotate(aplicado=Coalesce(Sum("aplicaciones__valor"), Value(CERO), output_field=dinero))
        # HU-058: los centavos que sobran de un pago al peso no quedan pendientes de aplicar.
        .filter(valor__gte=F("aplicado") + Value(PESO, output_field=dinero))
        .order_by("fecha", "creado_en", "id")
    )


def polizas_con_pagos_sin_aplicar():
    """Ids de las pólizas con algún pago aún no aplicado del todo (para `generar_cuotas`)."""
    dinero = DecimalField(max_digits=14, decimal_places=2)
    return (
        PagoCobro.objects.filter(reversa_de__isnull=True, reverso__isnull=True)
        .annotate(aplicado=Coalesce(Sum("aplicaciones__valor"), Value(CERO), output_field=dinero))
        # HU-058: los centavos que sobran de un pago al peso no quedan pendientes de aplicar.
        .filter(valor__gte=F("aplicado") + Value(PESO, output_field=dinero))
        .values("poliza_id")
    )


@dataclass
class Aseguramiento:
    cambio: Cambio
    pagos_aplicados: int = 0


@transaction.atomic
def asegurar(poliza: Poliza, usuario=None) -> Aseguramiento:
    """D8: materializa las cuotas de una póliza anterior a HU-033 y aplica sus pagos.

    Sólo escribe si faltan la periodicidad o las cuotas, o si hay pagos sin aplicar.
    """
    cambio = Cambio()
    if not poliza.periodicidad or not Cuota.objects.filter(poliza=poliza).exists():
        cambio = sincronizar(poliza, usuario)
    aplicados = 0
    for pago in pagos_sin_aplicar(poliza):
        if aplicar(pago, pago.valor - pago.aplicado):
            aplicados += 1
    return Aseguramiento(cambio, aplicados)
