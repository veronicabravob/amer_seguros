"""Tablero renovado (HU-038): indicadores, producción, renovaciones, cartera por edades,
composición de la cartera vigente y «Para hoy», en una sola respuesta (design D1).

Todo parte de `cartera(usuario)`, que a su vez parte de `polizas.services.polizas_visibles`: el
tablero no decide por su cuenta qué pólizas ve cada perfil ni cada sede. Encima de eso sólo
recorta la cartera propia cuando la matriz de HU-020 da a `dashboard.ver` alcance `propias`
(el Asesor comercial ve las pólizas donde es el asesor asignado).

Los valores monetarios se leen de la liquidación congelada en cada póliza (HU-015 RN-3), de los
anexos (HU-054) y de las cuotas (HU-033): nunca se recalculan. La póliza guarda el total vigente
(inicial + anexos); la producción cuenta la prima **inicial** en el mes de la póliza y cada anexo en
el mes de su expedición (HU-054 D5). Las fechas se comparan contra `hoy()`, en la hora de
Colombia. Cada bloque es un número fijo de consultas agregadas (D9): nada recorre las pólizas.
"""

import calendar
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.db.models import (
    Count,
    DecimalField,
    Exists,
    F,
    OuterRef,
    Q,
    QuerySet,
    Sum,
    Value,
)
from django.db.models.functions import Coalesce, TruncMonth

from apps.catalogos.models import Aseguradora, Ramo
from apps.cobros import recordatorios
from apps.comisiones.models import Vendedor
from apps.core.busqueda import normalizar
from apps.core.filtros import aplicar
from apps.polizas import cobros, cuotas, vigencia
from apps.polizas import services as polizas_services
from apps.polizas.models import Anexo, Cuota, Poliza
from apps.usuarios.permisos import Alcance, alcance, puede

CERO = Decimal("0")
DINERO = DecimalField(max_digits=18, decimal_places=2)
SALDO = F("valor") - F("valor_pagado")

DIAS_RENOVACION = 30  # tarjeta "Renovaciones en 30 días" y vencidas sin renovar (D2)
VENTANAS_RENOVACION = ((0, 30), (31, 60), (61, 90))  # D4
DIAS_RESULTADO = 90  # D4: vencimientos recientes
TRAMOS_MORA = (  # D5: (clave, etiqueta, desde días de mora, hasta días de mora)
    ("al_dia", "Al día", None, 0),
    ("d1_30", "1–30 días", 1, 30),
    ("d31_60", "31–60 días", 31, 60),
    ("d60", "Más de 60 días", 61, None),
)
MESES_PRODUCCION = 12  # D3
MAX_GRUPOS = 5  # D6: cinco grupos y "Otros"
MAX_COMPROMISOS = 3  # D7
NOMBRES_MES = ("Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic")


def hoy() -> date:
    """La fecha del sistema (la misma de pólizas, para que las pruebas la congelen una vez)."""
    return polizas_services.hoy()


# --- alcance ------------------------------------------------------------------------------


def es_cartera_propia(usuario) -> bool:
    """HU-021 CA-4: ¿el perfil ve sólo su cartera? Lo decide la matriz (`dashboard.ver`)."""
    return alcance(getattr(usuario, "rol", None), "dashboard.ver") is Alcance.PROPIAS


def cartera(usuario) -> QuerySet:
    """Pólizas sobre las que se calcula el tablero del usuario.

    Parte siempre de `polizas_visibles` (sin filtros de sede propios) y, con alcance `propias`,
    deja sólo las pólizas donde el usuario es el asesor asignado (HU-020 design D2).
    """
    polizas = polizas_services.polizas_visibles(usuario)
    if es_cartera_propia(usuario):
        polizas = polizas.filter(asesor_id=usuario.pk)
    return polizas


# --- fechas -------------------------------------------------------------------------------


def cierre_mes_anterior(dia: date) -> date:
    """Último día del mes anterior a `dia`: el corte contra el que se comparan las vigentes."""
    return dia.replace(day=1) - timedelta(days=1)


def mismo_periodo_anterior(dia: date) -> tuple[date, date]:
    """D2: del día 1 al mismo día del mes anterior (o a su último día si es más corto)."""
    fin = cierre_mes_anterior(dia)
    return fin.replace(day=1), fin.replace(day=min(dia.day, fin.day))


def inicio_de_mes(dia: date, meses_atras: int = 0) -> date:
    """Primer día del mes que está `meses_atras` meses antes del de `dia`."""
    indice = dia.year * 12 + (dia.month - 1) - meses_atras
    return date(indice // 12, indice % 12 + 1, 1)


def fin_de_mes(dia: date) -> date:
    return dia.replace(day=calendar.monthrange(dia.year, dia.month)[1])


# --- utilidades ---------------------------------------------------------------------------


def _suma(campo, condicion: Q | None = None):
    return Coalesce(Sum(campo, filter=condicion), Value(CERO), output_field=DINERO)


def pesos(valor) -> Decimal:
    """Un agregado monetario con dos decimales (SQLite devuelve la suma sin escala)."""
    return Decimal(valor or 0).quantize(Decimal("0.01"))


def variacion(actual, anterior) -> float | None:
    """% de cambio frente al valor anterior, con un decimal; `None` sin base (HU-021 CA-3)."""
    anterior = Decimal(anterior or 0)
    if anterior == 0:
        return None
    cambio = (Decimal(actual) - anterior) * 100 / anterior
    return float(cambio.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def porcentaje(parte, total) -> float | None:
    """`parte` sobre `total` en %, con un decimal; `None` si el total es cero."""
    total = Decimal(total or 0)
    if total == 0:
        return None
    valor = Decimal(parte) * 100 / total
    return float(valor.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def _comparado(actual, anterior, **extra) -> dict:
    return {
        "valor": actual,
        "anterior": anterior,
        "variacion": variacion(actual, anterior),
        **extra,
    }


# --- condiciones --------------------------------------------------------------------------


def vigentes_hoy(dia: date) -> Q:
    """Pólizas vigentes hoy: `estado = Vigente` y fin hoy o después (la primera tarjeta)."""
    return Q(estado=Poliza.Estado.VIGENTE, fecha_fin__gte=dia)


def vigentes_al(corte: date) -> Q:
    """Pólizas que en `corte` figuraban vigentes, reconstruidas por fechas (HU-021 D2).

    - Ya estaban expedidas (`fecha_expedicion <= corte`) y su fin era `corte` o posterior.
    - No están Canceladas: la fecha de cancelación no se guarda y se excluyen siempre.
    - Una Renovada sigue contando mientras su renovación no se había expedido en `corte`.
    """
    renovada_antes = Exists(
        Poliza.objects.filter(poliza_origen=OuterRef("pk"), fecha_expedicion__lte=corte)
    )
    return (
        Q(fecha_expedicion__lte=corte, fecha_fin__gte=corte)
        & ~Q(estado=Poliza.Estado.CANCELADA)
        & ~(Q(estado=Poliza.Estado.RENOVADA) & Q(renovada_antes))
    )


def emitidas_entre(desde: date, hasta: date) -> Q:
    """Producción (D2): expedidas en el rango, nuevas y renovaciones, sin las canceladas."""
    return Q(fecha_expedicion__gte=desde, fecha_expedicion__lte=hasta) & ~Q(
        estado=Poliza.Estado.CANCELADA
    )


def renovables_entre(desde: date, hasta: date) -> Q:
    """Renovables vigentes cuyo fin cae en el rango (D2, D4)."""
    return Q(
        estado=Poliza.Estado.VIGENTE, renovable=True, fecha_fin__gte=desde, fecha_fin__lte=hasta
    )


def cuotas_de(polizas: QuerySet) -> QuerySet:
    """Cuotas con saldo de las pólizas no canceladas de `polizas` (HU-033 D4)."""
    return Cuota.objects.filter(
        cuotas.CON_SALDO,
        poliza__in=polizas.exclude(estado=Poliza.Estado.CANCELADA).order_by().values("pk"),
    )


def anexos_de(polizas: QuerySet) -> QuerySet:
    """HU-054 D5: anexos de las pólizas no canceladas de `polizas`."""
    return Anexo.objects.filter(
        poliza__in=polizas.exclude(estado=Poliza.Estado.CANCELADA).order_by().values("pk")
    )


def _de_poliza_entre(desde: date, hasta: date) -> Q:
    """Anexos cuya póliza se expidió en el rango (su prima ya está en la de la póliza)."""
    return Q(poliza__fecha_expedicion__gte=desde, poliza__fecha_expedicion__lte=hasta)


def _expedidos_entre(desde: date, hasta: date) -> Q:
    return Q(fecha_expedicion__gte=desde, fecha_expedicion__lte=hasta)


def _ajuste_anexos(polizas: QuerySet, periodos: dict[str, tuple[date, date]]) -> dict:
    """Por periodo y por monto (`prima_total`, `valor_comision`): lo que suman los anexos
    expedidos en el periodo menos lo que los anexos de las pólizas del periodo ya sumaban a la
    prima guardada de su póliza. Una consulta."""
    agregados = {}
    for clave, (desde, hasta) in periodos.items():
        for campo in ("prima_total", "valor_comision"):
            agregados[f"{clave}_{campo}_mes"] = _suma(campo, _expedidos_entre(desde, hasta))
            agregados[f"{clave}_{campo}_poliza"] = _suma(campo, _de_poliza_entre(desde, hasta))
    datos = anexos_de(polizas).order_by().aggregate(**agregados)
    return {
        f"{clave}_{campo}": pesos(datos[f"{clave}_{campo}_mes"])
        - pesos(datos[f"{clave}_{campo}_poliza"])
        for clave in periodos
        for campo in ("prima_total", "valor_comision")
    }


# --- indicadores (D2) ---------------------------------------------------------------------


def indicadores(usuario, polizas: QuerySet, dia: date) -> dict:
    """Las cinco tarjetas en dos consultas: una sobre pólizas y otra sobre cuotas."""
    corte = cierre_mes_anterior(dia)
    ant_desde, ant_hasta = mismo_periodo_anterior(dia)
    mes = emitidas_entre(dia.replace(day=1), dia)
    mes_ant = emitidas_entre(ant_desde, ant_hasta)
    proximas = renovables_entre(dia, dia + timedelta(days=DIAS_RENOVACION))
    vencidas = renovables_entre(dia - timedelta(days=DIAS_RENOVACION), dia - timedelta(days=1))
    datos = polizas.order_by().aggregate(
        vigentes=Count("pk", filter=vigentes_hoy(dia)),
        vigentes_ant=Count("pk", filter=vigentes_al(corte)),
        polizas_mes=Count("pk", filter=mes),
        primas=_suma("prima_total", mes),
        primas_ant=_suma("prima_total", mes_ant),
        comisiones=_suma("valor_comision", mes),
        comisiones_ant=_suma("valor_comision", mes_ant),
        renovaciones=Count("pk", filter=proximas),
        renovaciones_prima=_suma("prima_total", proximas),
        renovaciones_vencidas=Count("pk", filter=vencidas),
    )
    ajuste = _ajuste_anexos(
        polizas, {"mes": (dia.replace(day=1), dia), "ant": (ant_desde, ant_hasta)}
    )
    comisiones = None
    if puede(usuario, "comisiones.ver"):
        comisiones = _comparado(
            pesos(datos["comisiones"]) + ajuste["mes_valor_comision"],
            pesos(datos["comisiones_ant"]) + ajuste["ant_valor_comision"],
        )
    return {
        "polizas_vigentes": _comparado(datos["vigentes"], datos["vigentes_ant"]),
        "primas_mes": _comparado(
            pesos(datos["primas"]) + ajuste["mes_prima_total"],
            pesos(datos["primas_ant"]) + ajuste["ant_prima_total"],
            polizas=datos["polizas_mes"],
        ),
        "comisiones_mes": comisiones,
        "cartera": _cartera_total(usuario, polizas, dia),
        "renovaciones": {
            "polizas": datos["renovaciones"],
            "prima": pesos(datos["renovaciones_prima"]),
            "vencidas_sin_renovar": datos["renovaciones_vencidas"],
        },
    }


def _cartera_total(usuario, polizas: QuerySet, dia: date) -> dict | None:
    if not puede(usuario, "cobros.ver"):
        return None
    datos = (
        cuotas_de(polizas)
        .order_by()
        .aggregate(
            saldo=_suma(SALDO),
            vencido=_suma(SALDO, Q(fecha_vencimiento__lt=dia)),
            cuotas_vencidas=Count("pk", filter=Q(fecha_vencimiento__lt=dia)),
        )
    )
    return {
        "saldo": pesos(datos["saldo"]),
        "vencido": pesos(datos["vencido"]),
        "cuotas_vencidas": datos["cuotas_vencidas"],
    }


# --- producción (D3) ----------------------------------------------------------------------


def produccion(usuario, polizas: QuerySet, dia: date) -> dict:
    """Primas, comisiones y pólizas emitidas por mes en los últimos doce, en una consulta."""
    desde = inicio_de_mes(dia, MESES_PRODUCCION - 1)
    filas = (
        polizas.filter(emitidas_entre(desde, fin_de_mes(dia)))
        .annotate(mes=TruncMonth("fecha_expedicion"))
        .order_by()
        .values("mes")
        .annotate(
            polizas=Count("pk"),
            renovaciones=Count("pk", filter=Q(es_renovacion=True)),
            prima=_suma("prima_total"),
            comision=_suma("valor_comision"),
        )
    )
    por_mes = {_como_fecha(f["mes"]): f for f in filas}
    ajuste = _ajuste_anexos_por_mes(polizas, desde, fin_de_mes(dia))
    ve_comision = puede(usuario, "comisiones.ver")
    serie = []
    for atras in range(MESES_PRODUCCION - 1, -1, -1):
        inicio = inicio_de_mes(dia, atras)
        fila = por_mes.get(inicio, {})
        extra = ajuste.get(inicio, {})
        serie.append(
            {
                "mes": inicio.strftime("%Y-%m"),
                "etiqueta": NOMBRES_MES[inicio.month - 1],
                "polizas": fila.get("polizas", 0),
                "renovaciones": fila.get("renovaciones", 0),
                "prima": pesos(fila.get("prima")) + extra.get("prima", CERO),
                "comision": (
                    pesos(fila.get("comision")) + extra.get("comision", CERO)
                    if ve_comision
                    else None
                ),
                "actual": atras == 0,
            }
        )
    return {
        "serie": serie,
        "prima_total": pesos(sum((m["prima"] for m in serie), CERO)),
    }


def _ajuste_anexos_por_mes(polizas: QuerySet, desde: date, hasta: date) -> dict[date, dict]:
    """HU-054 D5: por mes, prima y comisión de los anexos expedidos en el mes menos las de los
    anexos de las pólizas expedidas en el mes. Dos consultas agrupadas."""
    ajuste: dict[date, dict] = {}
    anexos = anexos_de(polizas).order_by()
    for fecha, signo in (("fecha_expedicion", 1), ("poliza__fecha_expedicion", -1)):
        filas = (
            anexos.filter(**{f"{fecha}__gte": desde, f"{fecha}__lte": hasta})
            .annotate(mes=TruncMonth(fecha))
            .values("mes")
            .annotate(prima=_suma("prima_total"), comision=_suma("valor_comision"))
        )
        for f in filas:
            mes = ajuste.setdefault(_como_fecha(f["mes"]), {"prima": CERO, "comision": CERO})
            mes["prima"] += signo * pesos(f["prima"])
            mes["comision"] += signo * pesos(f["comision"])
    return ajuste


def _como_fecha(valor) -> date:
    """`TruncMonth` devuelve `date` o `datetime` según el motor."""
    return valor.date() if hasattr(valor, "date") and callable(valor.date) else valor


# --- renovaciones (D4) --------------------------------------------------------------------


def renovaciones(polizas: QuerySet, dia: date) -> dict:
    """Ventanas de 30/60/90 días y resultado de los vencimientos recientes, en una consulta."""
    agregados = {}
    for desde, hasta in VENTANAS_RENOVACION:
        condicion = renovables_entre(dia + timedelta(days=desde), dia + timedelta(days=hasta))
        agregados[f"n_{desde}"] = Count("pk", filter=condicion)
        agregados[f"p_{desde}"] = _suma("prima_total", condicion)
    recientes = Q(fecha_fin__gte=dia - timedelta(days=DIAS_RESULTADO), fecha_fin__lt=dia) & ~Q(
        estado=Poliza.Estado.CANCELADA
    )
    vigente = Q(estado=Poliza.Estado.VIGENTE)
    agregados.update(
        renovadas=Count("pk", filter=recientes & Q(estado=Poliza.Estado.RENOVADA)),
        sin_renovar=Count("pk", filter=recientes & vigente & Q(renovable=True)),
        no_renovables=Count("pk", filter=recientes & vigente & Q(renovable=False)),
    )
    datos = polizas.order_by().aggregate(**agregados)
    total = datos["renovadas"] + datos["sin_renovar"] + datos["no_renovables"]
    return {
        "ventanas": [
            {
                "desde": desde,
                "hasta": hasta,
                "polizas": datos[f"n_{desde}"],
                "prima": pesos(datos[f"p_{desde}"]),
            }
            for desde, hasta in VENTANAS_RENOVACION
        ],
        "resultado": {
            "dias": DIAS_RESULTADO,
            "renovadas": datos["renovadas"],
            "sin_renovar": datos["sin_renovar"],
            "no_renovables": datos["no_renovables"],
            "porcentaje_renovado": porcentaje(datos["renovadas"], total),
        },
    }


# --- cartera por edades (D5) --------------------------------------------------------------


def _condicion_tramo(dia: date, desde: int | None, hasta: int | None) -> Q:
    """Cuotas cuyo atraso (días desde el vencimiento) está en `[desde, hasta]`."""
    if desde is None:  # al día: aún no vence
        return Q(fecha_vencimiento__gte=dia)
    condicion = Q(fecha_vencimiento__lte=dia - timedelta(days=desde))
    if hasta is not None:
        condicion &= Q(fecha_vencimiento__gte=dia - timedelta(days=hasta))
    return condicion


def cartera_por_edades(usuario, polizas: QuerySet, dia: date) -> dict | None:
    """Saldo por tramo de mora, sólo con `cobros.ver`; una consulta."""
    if not puede(usuario, "cobros.ver"):
        return None
    agregados = {}
    for clave, _, desde, hasta in TRAMOS_MORA:
        condicion = _condicion_tramo(dia, desde, hasta)
        agregados[f"s_{clave}"] = _suma(SALDO, condicion)
        agregados[f"n_{clave}"] = Count("pk", filter=condicion)
    datos = cuotas_de(polizas).order_by().aggregate(**agregados)
    tramos = [
        {
            "clave": clave,
            "etiqueta": etiqueta,
            "saldo": pesos(datos[f"s_{clave}"]),
            "cuotas": datos[f"n_{clave}"],
        }
        for clave, etiqueta, _, _ in TRAMOS_MORA
    ]
    total = sum((t["saldo"] for t in tramos), CERO)
    for t in tramos:
        t["porcentaje"] = porcentaje(t["saldo"], total) or 0.0
    return {"saldo": total, "tramos": tramos}


# --- composición de la cartera vigente (D6) -----------------------------------------------

DIMENSIONES = {
    "aseguradoras": ("aseguradora__nombre", "Sin aseguradora"),
    "ramos": ("ramo__ramo_principal__nombre", "Sin ramo"),
    "vendedores": ("vendedor__nombre", "Sin vendedor"),
}


def _grupos(polizas: QuerySet, campo: str, sin_nombre: str, ve_comision: bool) -> list[dict]:
    filas = (
        polizas.order_by()
        .values(campo)
        .annotate(polizas=Count("pk"), prima=_suma("prima_total"), comision=_suma("valor_comision"))
    )
    grupos = [
        {
            "nombre": f[campo] or sin_nombre,
            "polizas": f["polizas"],
            "prima": pesos(f["prima"]),
            "comision": pesos(f["comision"]),
        }
        for f in filas
    ]
    grupos.sort(key=lambda g: (-g["prima"], normalizar(g["nombre"])))
    if len(grupos) > MAX_GRUPOS + 1:
        resto = grupos[MAX_GRUPOS:]
        grupos = grupos[:MAX_GRUPOS] + [
            {
                "nombre": "Otros",
                "otros": len(resto),
                "polizas": sum(g["polizas"] for g in resto),
                "prima": sum((g["prima"] for g in resto), CERO),
                "comision": sum((g["comision"] for g in resto), CERO),
            }
        ]
    total = sum((g["prima"] for g in grupos), CERO)
    for g in grupos:
        g.setdefault("otros", 0)
        g["porcentaje"] = porcentaje(g["prima"], total) or 0.0
        if not ve_comision:
            g["comision"] = None
    return grupos


def composicion(usuario, polizas: QuerySet, dia: date) -> dict:
    """Prima vigente por aseguradora, ramo principal y (sólo con alcance agencia) vendedor."""
    vigentes = polizas.filter(vigentes_hoy(dia))
    ve_comision = puede(usuario, "comisiones.ver")
    datos = {}
    for clave, (campo, sin_nombre) in DIMENSIONES.items():
        if clave == "vendedores" and es_cartera_propia(usuario):
            datos[clave] = None
            continue
        datos[clave] = _grupos(vigentes, campo, sin_nombre, ve_comision)
    return datos


# --- «Para hoy» (D7) ----------------------------------------------------------------------


def para_hoy(usuario, polizas: QuerySet, dia: date) -> dict:
    """Conteos con enlace al listado filtrado y hasta tres compromisos de cobro de hoy."""
    limite = dia + timedelta(days=vigencia.DIAS_POR_VENCER)
    vigente = Q(estado=Poliza.Estado.VIGENTE)
    conteos = polizas.order_by().aggregate(
        # HU-064: las no renovables no son vencidas por atender.
        vencidas=Count("pk", filter=vigente & Q(fecha_fin__lt=dia, renovable=True)),
        por_vencer=Count("pk", filter=vigente & Q(fecha_fin__gte=dia, fecha_fin__lte=limite)),
    )
    cuotas_vencidas = None
    if puede(usuario, "cobros.registrar"):
        datos = (
            cuotas_de(polizas)
            .filter(fecha_vencimiento__lt=dia)
            .order_by()
            .aggregate(n=Count("pk"), saldo=_suma(SALDO))
        )
        cuotas_vencidas = {"cuotas": datos["n"], "saldo": pesos(datos["saldo"])}
    cuotas_por_vencer = None
    if puede(usuario, "cobros.ver"):
        # HU-060 CA-2: cuotas con saldo que vencen de hoy a hoy + 10.
        dias = recordatorios.DIAS_PROXIMOS
        datos = (
            cuotas_de(polizas)
            .filter(fecha_vencimiento__gte=dia, fecha_vencimiento__lte=dia + timedelta(days=dias))
            .order_by()
            .aggregate(n=Count("pk"), saldo=_suma(SALDO))
        )
        cuotas_por_vencer = {"cuotas": datos["n"], "saldo": pesos(datos["saldo"]), "dias": dias}
    compromisos = None
    if puede(usuario, "cobros.ver"):
        pendientes = cobros.con_cobro_pendiente(
            polizas.filter(vigente), dia, incluir_vencidas=False
        )
        primeros = (
            pendientes.select_related("cliente")
            .annotate(tiene_cuotas=Exists(Cuota.objects.filter(poliza=OuterRef("pk"))))
            .order_by("fecha_cobro", "fecha_fin", "id")
        )
        compromisos = {
            "total": pendientes.count(),
            "elementos": [
                {
                    "poliza_id": p.pk,
                    "numero": p.numero,
                    "cliente": p.cliente.nombre,
                    "saldo": pesos(_saldo_compromiso(p)),
                    "fecha": p.fecha_cobro,
                }
                for p in primeros[:MAX_COMPROMISOS]
            ],
        }
    return {
        "vencidas": conteos["vencidas"],
        "por_vencer": conteos["por_vencer"],
        "cuotas_vencidas": cuotas_vencidas,
        "cuotas_por_vencer": cuotas_por_vencer,
        "compromisos": compromisos,
    }


def _saldo_compromiso(poliza: Poliza) -> Decimal:
    """`cobros.saldo_de_fila` sin la consulta por fila: la existencia de cuotas viene anotada."""
    if poliza.saldo_cuotas is not None:
        return poliza.saldo_cuotas
    if poliza.tiene_cuotas:
        return CERO
    return cobros.sin_centavos_pendientes(poliza.total_pagar - poliza.pagado_cobro)


# --- respuesta completa (D1) --------------------------------------------------------------


def resumen(usuario, filtros: "Filtros | None" = None) -> dict:
    """`GET /api/dashboard/resumen`: todos los bloques del tablero con la misma fecha de corte.

    HU-047: con `filtros` todos los bloques se calculan sobre la cartera filtrada.
    """
    dia = hoy()
    polizas = filtrar(usuario, cartera(usuario), filtros or Filtros())
    return {
        "fecha_corte": dia,
        "alcance": "propia" if es_cartera_propia(usuario) else "agencia",
        "indicadores": indicadores(usuario, polizas, dia),
        "produccion": produccion(usuario, polizas, dia),
        "renovaciones": renovaciones(polizas, dia),
        "cartera": cartera_por_edades(usuario, polizas, dia),
        "composicion": composicion(usuario, polizas, dia),
        "para_hoy": para_hoy(usuario, polizas, dia),
    }


# --- filtros del tablero (HU-047 D6) ------------------------------------------------------


@dataclass
class Filtros:
    """Aseguradoras, ramos y vendedores a incluir o excluir (listas de ids o un id)."""

    aseguradora: list[int] | int | None = None
    aseguradora_excluir: list[int] | int | None = None
    ramo: list[int] | int | None = None
    ramo_excluir: list[int] | int | None = None
    vendedor: list[int] | int | None = None
    vendedor_excluir: list[int] | int | None = None


def filtrar(usuario, polizas: QuerySet, filtros: Filtros) -> QuerySet:
    """La cartera con los filtros. Se aplica después del alcance del perfil, nunca lo amplía.

    El vendedor sólo filtra con alcance de agencia: en la cartera propia no se ofrece.
    """
    polizas = aplicar(polizas, "aseguradora_id", filtros.aseguradora, filtros.aseguradora_excluir)
    polizas = aplicar(polizas, "ramo_id", filtros.ramo, filtros.ramo_excluir)
    if not es_cartera_propia(usuario):
        polizas = aplicar(polizas, "vendedor_id", filtros.vendedor, filtros.vendedor_excluir)
    return polizas


def _opciones_de(modelo, ids, etiqueta) -> list[dict]:
    consulta = modelo.objects.filter(pk__in=ids)
    if modelo is Ramo:
        consulta = consulta.select_related("ramo_principal")
    opciones = [{"id": o.pk, "nombre": etiqueta(o)} for o in consulta]
    return sorted(opciones, key=lambda o: normalizar(o["nombre"]))


def opciones(usuario) -> dict:
    """`GET /api/dashboard/opciones`: lo que hay en la cartera visible del usuario, por nombre.

    Tres consultas; el frontend las guarda en caché (catálogos pequeños). Sin vendedores con
    cartera propia.
    """
    polizas = cartera(usuario).order_by()
    ids = lambda campo: polizas.values_list(campo, flat=True).distinct()  # noqa: E731
    return {
        "aseguradoras": _opciones_de(Aseguradora, ids("aseguradora_id"), lambda a: a.nombre),
        "ramos": _opciones_de(Ramo, ids("ramo_id"), polizas_services.nombre_ramo),
        "vendedores": []
        if es_cartera_propia(usuario)
        else _opciones_de(Vendedor, ids("vendedor_id"), lambda v: v.nombre),
    }
