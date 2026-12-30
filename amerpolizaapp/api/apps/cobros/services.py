"""Listado Por cobrar del módulo Cobros (HU-033 design D10).

Parte de `polizas.services.polizas_visibles` (el único lugar que decide qué pólizas ve cada perfil)
y deja las cuotas con saldo de las pólizas no canceladas (D4). El estado de la cuota se deriva
contra `hoy()` con `apps.polizas.cuotas.condicion_estado`, la misma regla de la cartera.
"""

import math
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from django.db.models import Count, F, Max, OuterRef, QuerySet, Subquery, Sum

from apps.catalogos.models import Aseguradora
from apps.comisiones.models import Vendedor
from apps.core.busqueda import normalizar
from apps.core.filtros import aplicar, filtrar_por_condiciones, total_de
from apps.polizas import cuotas
from apps.polizas import services as polizas
from apps.polizas.models import Cuota, Poliza

from . import recordatorios

TAM_PAGINA = 25
TAM_MAXIMO = 100
ESTADOS = tuple(cuotas.ESTADOS_POR_COBRAR)  # vencida, parcial, pendiente
CERO = Decimal("0")
SALDO = F("valor") - F("valor_pagado")


@dataclass
class Filtros:
    """HU-047: estado, aseguradora y vendedor admiten un valor o una lista; `_excluir` excluye."""

    q: str | None = None
    estado: list[str] | str | None = None
    aseguradora: list[int] | int | None = None
    aseguradora_excluir: list[int] | int | None = None
    vendedor: list[int] | int | None = None
    vendedor_excluir: list[int] | int | None = None
    desde: date | None = None
    hasta: date | None = None
    # HU-060 CA-1: las que vencen de hoy a hoy + `proximos` días (sin las vencidas).
    proximos: int | None = None


def cuotas_por_cobrar(usuario) -> QuerySet:
    """Cuotas con saldo de las pólizas visibles que no están canceladas."""
    visibles = polizas.polizas_visibles(usuario).exclude(estado=Poliza.Estado.CANCELADA)
    return Cuota.objects.filter(cuotas.CON_SALDO, poliza__in=visibles)


def _filtrar_sin_estado(usuario, filtros: Filtros) -> QuerySet:
    consulta = cuotas_por_cobrar(usuario)
    if filtros.q and normalizar(filtros.q):
        coinciden = polizas.buscar_texto(polizas.polizas_visibles(usuario), filtros.q)
        consulta = consulta.filter(poliza__in=coinciden)
    consulta = aplicar(
        consulta, "poliza__aseguradora_id", filtros.aseguradora, filtros.aseguradora_excluir
    )
    consulta = aplicar(consulta, "poliza__vendedor_id", filtros.vendedor, filtros.vendedor_excluir)
    if filtros.proximos is not None:
        dia = polizas.hoy()
        hasta = dia + timedelta(days=filtros.proximos)
        consulta = consulta.filter(fecha_vencimiento__gte=dia, fecha_vencimiento__lte=hasta)
    if filtros.desde:
        consulta = consulta.filter(fecha_vencimiento__gte=filtros.desde)
    if filtros.hasta:
        consulta = consulta.filter(fecha_vencimiento__lte=filtros.hasta)
    return consulta


def conteos(consulta: QuerySet, dia: date) -> dict:
    """Cuotas por estado (chips) en una sola consulta agregada."""
    agregados = {"todas": Count("pk")}
    for estado in ESTADOS:
        agregados[estado] = Count("pk", filter=cuotas.condicion_estado(estado, dia))
    return consulta.order_by().aggregate(**agregados)


def totales(consulta: QuerySet, dia: date) -> dict:
    """Saldo y saldo vencido del filtro."""
    agregado = consulta.order_by().aggregate(
        saldo=Sum(SALDO), vencido=Sum(SALDO, filter=cuotas.condicion_estado("vencida", dia))
    )
    return {"saldo": agregado["saldo"] or CERO, "vencido": agregado["vencido"] or CERO}


def _por_nombre(opcion: dict) -> str:
    return normalizar(opcion["nombre"])


def _opciones(consulta: QuerySet) -> tuple[list, list]:
    """Aseguradoras y vendedores con cuotas por cobrar, ordenados por nombre."""
    base = consulta.order_by()
    ids_aseguradora = base.values_list("poliza__aseguradora_id", flat=True).distinct()
    ids_vendedor = base.values_list("poliza__vendedor_id", flat=True).distinct()
    aseguradoras = [
        {"id": a.pk, "nombre": a.nombre} for a in Aseguradora.objects.filter(pk__in=ids_aseguradora)
    ]
    vendedores = [
        {"id": v.pk, "nombre": v.nombre} for v in Vendedor.objects.filter(pk__in=ids_vendedor)
    ]
    return sorted(aseguradoras, key=_por_nombre), sorted(vendedores, key=_por_nombre)


def _fila(cuota: Cuota, dia: date) -> dict:
    poliza = cuota.poliza
    total = cuota.total_cuotas or 1
    return {
        "id": cuota.pk,
        "numero": cuota.numero,
        "total_cuotas": total,
        "etiqueta": f"{cuota.numero}/{total}",
        "poliza_id": poliza.pk,
        "poliza_numero": poliza.numero,
        "ramo": polizas.nombre_ramo(poliza.ramo),
        "cliente_id": poliza.cliente_id,
        "cliente": poliza.cliente.nombre,
        "documento": poliza.cliente.documento,
        "aseguradora_id": poliza.aseguradora_id,
        "aseguradora": poliza.aseguradora.nombre,
        "vendedor": poliza.vendedor.nombre if poliza.vendedor_id else None,
        "fecha_vencimiento": cuota.fecha_vencimiento,
        "valor": cuota.valor,
        "pagado": cuota.valor_pagado,
        "saldo": cuota.saldo,
        "estado": cuotas.estado_de_cuota(
            cuota.valor, cuota.valor_pagado, cuota.fecha_vencimiento, dia
        ),
        "dias_mora": cuotas.dias_de_mora(cuota.fecha_vencimiento, dia, cuota.saldo),
        # HU-060
        "numero_recibo_aseguradora": cuota.numero_recibo_aseguradora,
        "placas": recordatorios.placas(poliza),
        "link_pago": bool((poliza.aseguradora.link_pago or "").strip()),
        "ultimo_recordatorio": cuota.ultimo_recordatorio,
    }


def listar(usuario, filtros: Filtros, pagina: int = 1, tam: int = TAM_PAGINA) -> dict:
    """`GET /api/cobros/por-cobrar`: paginado en el servidor, de la que vence primero."""
    dia = polizas.hoy()
    tam = max(1, min(tam, TAM_MAXIMO))
    sin_estado = _filtrar_sin_estado(usuario, filtros)
    cuenta = conteos(sin_estado, dia)
    filtradas = filtrar_por_condiciones(
        sin_estado, filtros.estado, lambda e: cuotas.condicion_estado(e, dia)
    )
    total = total_de(cuenta, filtros.estado, filtradas, "todas")
    paginas = max(1, math.ceil(total / tam))
    pagina = max(1, min(pagina, paginas))
    inicio = (pagina - 1) * tam
    de_la_poliza = Cuota.objects.filter(poliza=OuterRef("poliza")).order_by().values("poliza")
    pagina_de_cuotas = (
        filtradas.select_related(
            "poliza__cliente",
            "poliza__aseguradora",
            "poliza__ramo__ramo_principal",
            "poliza__vendedor",
        )
        .prefetch_related("poliza__riesgos")
        .annotate(
            total_cuotas=Subquery(de_la_poliza.annotate(n=Count("pk")).values("n")),
            ultimo_recordatorio=Max("recordatorios__creado_en"),
        )
        .order_by("fecha_vencimiento", "poliza_id", "numero")[inicio : inicio + tam]
    )
    aseguradoras, vendedores = _opciones(cuotas_por_cobrar(usuario))
    return {
        "resultados": [_fila(c, dia) for c in pagina_de_cuotas],
        "total": total,
        "pagina": pagina,
        "tam": tam,
        "paginas": paginas,
        "conteos": cuenta,
        "totales": totales(filtradas, dia),
        "aseguradoras": aseguradoras,
        "vendedores": vendedores,
    }
