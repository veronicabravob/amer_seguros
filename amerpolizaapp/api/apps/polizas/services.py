"""Lógica de negocio de las pólizas (HU-012).

Toda consulta parte de `polizas_visibles(usuario)` (design D4): es el único lugar donde se decide
qué pólizas ve cada perfil y cada sede. El estado de vigencia se calcula con
`apps.polizas.vigencia` contra `hoy()`; para filtrar y contar en la base se traduce a rangos de
`fecha_fin` (`_condicion_estado`).
"""

import math
from dataclasses import dataclass
from datetime import date, timedelta

from django.db import transaction
from django.db.models import Count, Q, QuerySet
from django.utils import timezone

from apps.clientes.services import marcar_cliente_por_poliza_vigente
from apps.core.busqueda import buscar, normalizar
from apps.core.models import Bitacora
from apps.core.services import guardar, registrar_evento
from apps.usuarios.models import Usuario

from . import vigencia
from .models import Poliza

TAM_PAGINA = 25  # RN-4
TAM_MAXIMO = 100

# Claves del chip de estado (`?estado=`) y de `conteos`.
ESTADOS_FILTRO = ("vigente", "por_vencer", "vencida", "nueva")


def hoy() -> date:
    """La fecha del sistema en la hora de Colombia (`TIME_ZONE`, design D2)."""
    return timezone.localdate()


# --- alcance (D4) ---------------------------------------------------------------------------


def ve_todas_las_sedes(usuario) -> bool:
    """El Administrador ve todas las sedes (decisión del producto); una cuenta sin sede, también."""
    return usuario.rol == Usuario.Rol.ADMINISTRADOR or usuario.sede_id is None


def polizas_visibles(usuario) -> QuerySet:
    """Pólizas que el usuario puede consultar: todas o las de su sede."""
    polizas = Poliza.objects.all()
    if not ve_todas_las_sedes(usuario):
        polizas = polizas.filter(sede_id=usuario.sede_id)
    return polizas


def _con_relaciones(queryset: QuerySet) -> QuerySet:
    return queryset.select_related("cliente", "asegurado", "aseguradora", "ramo", "asesor", "sede")


# --- presentación ---------------------------------------------------------------------------


def nombre_ramo(ramo) -> str:
    """ "Ramo principal · Subramo", o sólo el principal si el subramo lo repite (D5)."""
    if normalizar(ramo.subramo) == normalizar(ramo.ramo_principal):
        return ramo.ramo_principal
    return f"{ramo.ramo_principal} · {ramo.subramo}"


def fila(poliza: Poliza, dia: date) -> dict:
    """Una póliza del listado (`PolizaFilaOut`) con su vigencia calculada."""
    calculo = vigencia.calcular(poliza, dia)
    return {
        "id": poliza.pk,
        "numero": poliza.numero,
        "tipo": poliza.tipo,
        "riesgo": poliza.riesgo,
        "cliente_id": poliza.cliente_id,
        "cliente": poliza.cliente.nombre,
        "documento": poliza.cliente.documento,
        "aseguradora_id": poliza.aseguradora_id,
        "aseguradora": poliza.aseguradora.nombre,
        "ramo_id": poliza.ramo_id,
        "ramo": nombre_ramo(poliza.ramo),
        "prima_total": poliza.prima_total,
        "fecha_inicio": poliza.fecha_inicio,
        "fecha_fin": poliza.fecha_fin,
        "estado": poliza.estado,
        "estado_vigencia": calculo.estado,
        "dias_restantes": calculo.dias_restantes,
        "avance": calculo.avance,
        "etiqueta_dias": calculo.etiqueta,
        "nueva": vigencia.es_nueva(poliza.fecha_expedicion, poliza.es_renovacion, dia),
        "renovacion": poliza.es_renovacion,
        "asesor": poliza.asesor.nombre if poliza.asesor_id else None,
    }


# --- filtros --------------------------------------------------------------------------------


def _condicion_estado(estado: str, dia: date) -> Q:
    """El chip como condición SQL (RN-1 y D3). Sólo las pólizas con `estado = Vigente`."""
    vigentes = Q(estado=Poliza.Estado.VIGENTE)
    limite = dia + timedelta(days=vigencia.DIAS_POR_VENCER)
    if estado == "vencida":
        return vigentes & Q(fecha_fin__lt=dia)
    if estado == "por_vencer":
        return vigentes & Q(fecha_fin__gte=dia, fecha_fin__lte=limite)
    if estado == "vigente":
        return vigentes & Q(fecha_fin__gt=limite)
    if estado == "nueva":
        desde = dia - timedelta(days=vigencia.DIAS_NUEVA)
        return Q(es_renovacion=False, fecha_expedicion__gte=desde, fecha_expedicion__lte=dia)
    raise ValueError(f"Estado de filtro desconocido: {estado!r}")


def buscar_texto(queryset: QuerySet, q: str | None) -> QuerySet:
    """Búsqueda por número de póliza o nombre del cliente (HU-003 la amplía)."""
    return buscar(queryset, q, "numero_normalizado", "cliente__nombre_normalizado")


@dataclass
class Filtros:
    q: str | None = None
    estado: str | None = None
    aseguradora: int | None = None
    ramo: int | None = None


def _filtrar_sin_estado(usuario, filtros: Filtros) -> QuerySet:
    polizas = buscar_texto(polizas_visibles(usuario), filtros.q)
    if filtros.aseguradora:
        polizas = polizas.filter(aseguradora_id=filtros.aseguradora)
    if filtros.ramo:
        polizas = polizas.filter(ramo_id=filtros.ramo)
    return polizas


def contar_por_estado(queryset: QuerySet, dia: date) -> dict:
    """Contadores de los chips en una sola consulta agregada."""
    agregados = {"todas": Count("pk")}
    for estado in ESTADOS_FILTRO:
        agregados[estado] = Count("pk", filter=_condicion_estado(estado, dia))
    return queryset.order_by().aggregate(**agregados)


def _opciones(queryset: QuerySet, campo: str, etiqueta) -> list[dict]:
    """Aseguradoras o ramos distintos de `queryset`, ordenados por su etiqueta."""
    modelo = Poliza._meta.get_field(campo).related_model
    ids = queryset.order_by().values_list(f"{campo}_id", flat=True).distinct()
    opciones = [{"id": o.pk, "nombre": etiqueta(o)} for o in modelo.objects.filter(pk__in=ids)]
    return sorted(opciones, key=lambda o: normalizar(o["nombre"]))


@dataclass
class Pagina:
    resultados: list
    total: int
    total_agencia: int
    pagina: int
    tam: int
    paginas: int
    conteos: dict
    aseguradoras: list
    ramos: list


def listar_polizas(usuario, filtros: Filtros, pagina: int = 1, tam: int = TAM_PAGINA) -> Pagina:
    """Listado paginado del lado del servidor (design D5)."""
    dia = hoy()
    tam = max(1, min(tam, TAM_MAXIMO))
    visibles = polizas_visibles(usuario)
    sin_estado = _filtrar_sin_estado(usuario, filtros)
    conteos = contar_por_estado(sin_estado, dia)
    if filtros.estado:
        filtradas = sin_estado.filter(_condicion_estado(filtros.estado, dia))
        total = conteos[filtros.estado]
    else:
        filtradas, total = sin_estado, conteos["todas"]
    paginas = max(1, math.ceil(total / tam))
    pagina = max(1, min(pagina, paginas))
    inicio = (pagina - 1) * tam
    polizas = _con_relaciones(filtradas).order_by("-fecha_expedicion", "-id")[inicio : inicio + tam]
    return Pagina(
        resultados=[fila(p, dia) for p in polizas],
        total=total,
        total_agencia=visibles.count(),
        pagina=pagina,
        tam=tam,
        paginas=paginas,
        conteos=conteos,
        aseguradoras=_opciones(visibles, "aseguradora", lambda a: a.nombre),
        ramos=_opciones(visibles, "ramo", nombre_ramo),
    )


def resumen(usuario, filtros: Filtros) -> dict:
    """Conteos por chip con los filtros salvo el estado (`GET /api/polizas/resumen`)."""
    return contar_por_estado(_filtrar_sin_estado(usuario, filtros), hoy())


# --- alta común (HU-014 la completa) --------------------------------------------------------


@transaction.atomic
def registrar_alta(usuario, poliza: Poliza) -> Poliza:
    """Guarda una póliza nueva, deja el evento y aplica HU-009 RN-2 (design D6).

    Si la póliza queda en vigor, su tomador pasa de Prospecto a Cliente
    (`marcar_cliente_por_poliza_vigente`). La emisión de HU-014 y la semilla pasan por aquí.
    """
    guardar(poliza, usuario)
    registrar_evento(
        usuario,
        Bitacora.Accion.CREAR,
        poliza,
        resumen=f"Registró la póliza {poliza.numero}",
        datos={"cliente_id": poliza.cliente_id, "aseguradora_id": poliza.aseguradora_id},
    )
    if Poliza.objects.en_vigor(hoy()).filter(pk=poliza.pk).exists():
        marcar_cliente_por_poliza_vigente(usuario, poliza.cliente)
    return poliza
