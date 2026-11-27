"""Lógica de negocio de los clientes (HU-008..011).

Puntos de extensión para pólizas (design D3 de hu-008)
-----------------------------------------------------
Las pólizas llegan con E4/E5. Mientras tanto, todo lo que dependa de ellas pasa por las
funciones de la sección "pólizas del cliente", que hoy devuelven 0 o vacío. Cuando exista
`Poliza`, sólo cambia el cuerpo de esas funciones (pólizas donde el cliente es tomador **o**
asegurado); el resto del módulo, el API y la pantalla no se enteran.
"""

import math
from dataclasses import dataclass

from django.db.models import Count, IntegerField, Q, QuerySet, Value

from apps.core.busqueda import buscar, normalizar

from .models import Cliente, documento_para_buscar

TAM_PAGINA = 25
TAM_MAXIMO = 100


# --- pólizas del cliente (puntos de extensión) ---------------------------------------------


def contar_polizas(cliente: Cliente) -> int:
    """Pólizas asociadas al cliente (tomador o asegurado). Hoy 0: no existen pólizas."""
    return 0


def anotar_conteo_polizas(queryset: QuerySet) -> QuerySet:
    """Anota `polizas` en cada cliente en la misma consulta (RN-1 de HU-008, sin N+1).

    Hoy `Value(0)`; con E4/E5 pasa a una `Subquery` con `Count` sobre las pólizas.
    """
    return queryset.annotate(polizas=Value(0, output_field=IntegerField()))


# --- consultas ------------------------------------------------------------------------------


def _base() -> QuerySet:
    """Clientes de la agencia. Único punto donde se filtrará por agencia (design hu-008)."""
    return Cliente.objects.all()


def clientes_seleccionables() -> QuerySet:
    """Clientes que pueden elegirse al crear una póliza: todos menos los inactivos (RN-3)."""
    return _base().exclude(estado=Cliente.Estado.INACTIVO)


def _buscar_texto(queryset: QuerySet, q: str | None) -> QuerySet:
    """CA-3: nombre, correo o documento; en el documento se ignoran puntos y guion."""
    if not normalizar(q):
        return queryset
    por_texto = buscar(queryset, q, "nombre_normalizado", "correo", "documento_normalizado")
    digitos = documento_para_buscar(q)
    if digitos:
        por_texto = por_texto | queryset.filter(documento_normalizado__contains=digitos)
    return por_texto


@dataclass
class Filtros:
    q: str | None = None
    estado: str | None = None
    tipo: str | None = None
    ciudad: str | None = None
    seleccionables: bool = False


@dataclass
class Pagina:
    resultados: list
    total: int
    total_agencia: int
    pagina: int
    tam: int
    paginas: int
    conteos: dict
    ciudades: list


def _filtrar_sin_estado(filtros: Filtros) -> QuerySet:
    clientes = clientes_seleccionables() if filtros.seleccionables else _base()
    clientes = _buscar_texto(clientes, filtros.q)
    if filtros.tipo:
        clientes = clientes.filter(tipo=filtros.tipo)
    ciudad = normalizar(filtros.ciudad)
    if ciudad:
        clientes = clientes.filter(ciudad_normalizada=ciudad)
    return clientes


def contar_por_estado(queryset: QuerySet) -> dict:
    """Contadores de los chips en una sola consulta agregada."""
    agregados = {"todos": Count("pk")}
    for estado in Cliente.Estado.values:
        agregados[estado] = Count("pk", filter=Q(estado=estado))
    return queryset.order_by().aggregate(**agregados)


def ciudades_registradas() -> list[str]:
    """Ciudades distintas de los clientes (una por ciudad normalizada), para el selector."""
    vistas: dict[str, str] = {}
    for ciudad, normalizada in (
        _base()
        .exclude(ciudad_normalizada="")
        .order_by("ciudad")
        .values_list("ciudad", "ciudad_normalizada")
    ):
        vistas.setdefault(normalizada, ciudad)
    return sorted(vistas.values(), key=normalizar)


def listar_clientes(filtros: Filtros, pagina: int = 1, tam: int = TAM_PAGINA) -> Pagina:
    """Listado paginado del lado del servidor (HU-008, design D2)."""
    tam = max(1, min(tam, TAM_MAXIMO))
    sin_estado = _filtrar_sin_estado(filtros)
    conteos = contar_por_estado(sin_estado)
    filtrados = sin_estado.filter(estado=filtros.estado) if filtros.estado else sin_estado
    total = conteos[filtros.estado] if filtros.estado else conteos["todos"]
    paginas = max(1, math.ceil(total / tam))
    pagina = max(1, min(pagina, paginas))
    inicio = (pagina - 1) * tam
    resultados = list(
        anotar_conteo_polizas(filtrados).order_by("-creado_en", "-id")[inicio : inicio + tam]
    )
    return Pagina(
        resultados=resultados,
        total=total,
        total_agencia=_base().count(),
        pagina=pagina,
        tam=tam,
        paginas=paginas,
        conteos=conteos,
        ciudades=ciudades_registradas(),
    )
