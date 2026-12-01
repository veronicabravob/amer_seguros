"""Filtros de selección múltiple, iguales en todos los listados del API (HU-047).

Convención única de parámetros (design D1 del cambio `hu-047-filtros-multiples`):

- **Incluir varios**: la clave repetida, ``?ramo=1&ramo=2`` (forma canónica, la que arma el
  frontend). También se acepta separada por comas, ``?ramo=1,2``, salvo en los filtros de texto
  libre (p. ej. la ciudad), donde la coma puede ser parte del valor.
- **Excluir**: la misma clave con el sufijo ``_excluir``: ``?ramo_excluir=3`` deja todos los
  ramos menos el 3 («Todos menos…»). Si llegan las dos, se aplican las dos.
- **Un solo valor** (``?ramo=5``) sigue funcionando igual que antes: es una lista de uno.
- Validación: ids enteros positivos, valores repetidos se ignoran y como máximo
  ``MAX_VALORES`` por parámetro (422 si se pasa), para no armar consultas enormes.

En los esquemas de entrada (``Query[...]`` de Ninja) se declaran con ``Ids``, ``Valores(...)``
o ``Textos``; en los servicios, ``aplicar`` los convierte en ``__in`` / ``exclude``, que usan
los índices de las llaves foráneas. Los servicios aceptan también un entero o un texto suelto
(``como_lista``) para no romper a quien ya los llamaba con un único valor.
"""

from collections.abc import Callable, Iterable
from typing import Annotated, Any

from django.db.models import Q, QuerySet
from pydantic import AfterValidator, BeforeValidator, Field, PositiveInt

from apps.core.limites import LIMITE_BUSQUEDA

MAX_VALORES = 100
SUFIJO_EXCLUIR = "_excluir"


def _partir(valor: Any, *, comas: bool = True) -> list:
    """Lo que llega de la URL como lista plana: ``"1,2"`` → ``["1", "2"]``; ``None`` → ``[]``."""
    if valor is None or valor == "":
        return []
    if not isinstance(valor, list | tuple | set):
        valor = [valor]
    partes: list = []
    for v in valor:
        if isinstance(v, str):
            trozos = v.split(",") if comas else [v]
            partes.extend(t.strip() for t in trozos if t.strip())
        elif v is not None:
            partes.append(v)
    return partes


def _sin_repetir(valores: list) -> list:
    unicos = list(dict.fromkeys(valores))
    if len(unicos) > MAX_VALORES:
        raise ValueError(f"Se admiten como máximo {MAX_VALORES} valores por filtro")
    return unicos


#: Lista de ids (``?aseguradora=1&aseguradora=2`` o ``?aseguradora=1,2``).
Ids = Annotated[list[PositiveInt], BeforeValidator(_partir), AfterValidator(_sin_repetir)]

#: Lista de textos libres sin partir por comas (``?ciudad=Bogotá, D.C.&ciudad=Tunja``). Cada
#: valor, como la búsqueda, hasta ``LIMITE_BUSQUEDA`` caracteres (HU-048).
Textos = Annotated[
    list[Annotated[str, Field(max_length=LIMITE_BUSQUEDA)]],
    BeforeValidator(lambda v: _partir(v, comas=False)),
    AfterValidator(_sin_repetir),
]


def Valores(tipo: Any) -> Any:  # se usa como un tipo: `estado: Valores(Estado)`
    """Valores de un conjunto fijo (``Literal`` o ``TextChoices``), repetidos o con comas."""
    return Annotated[list[tipo], BeforeValidator(_partir), AfterValidator(_sin_repetir)]


def como_lista(valor: Any) -> list:
    """Lo que reciba un servicio (``None``, un valor o una lista) como lista sin repetidos."""
    if valor is None or valor == "":
        return []
    if isinstance(valor, list | tuple | set):
        return list(dict.fromkeys(v for v in valor if v is not None and v != ""))
    return [valor]


def aplicar(
    queryset: QuerySet,
    campo: str,
    incluir: Any = None,
    excluir: Any = None,
    transformar: Callable[[Any], Any] | None = None,
) -> QuerySet:
    """``campo__in=incluir`` y, si hay, ``exclude(campo__in=excluir)``.

    Sin valores no toca el queryset. ``transformar`` adapta cada valor (p. ej. normalizar la
    ciudad). En un campo que admite nulos, excluir conserva los nulos («Todos menos X» incluye
    a los que no tienen X).
    """
    incluidos = como_lista(incluir)
    excluidos = como_lista(excluir)
    if transformar is not None:
        incluidos = [transformar(v) for v in incluidos]
        excluidos = [transformar(v) for v in excluidos]
    if incluidos:
        queryset = queryset.filter(**{f"{campo}__in": incluidos})
    if excluidos:
        queryset = queryset.exclude(**{f"{campo}__in": excluidos})
    return queryset


def alguna(valores: Iterable | Any, condicion: Callable[[Any], Q]) -> Q | None:
    """Unión (OR) de la condición de cada valor; ``None`` sin valores.

    Para los chips de estado: «Vigentes» + «Por vencer» es ``vigente OR por_vencer``.
    """
    resultado: Q | None = None
    for valor in como_lista(valores):
        resultado = condicion(valor) if resultado is None else resultado | condicion(valor)
    return resultado


def filtrar_por_condiciones(
    queryset: QuerySet, valores: Any, condicion: Callable[[Any], Q]
) -> QuerySet:
    """Deja las filas que cumplen la condición de alguno de ``valores`` (todas si no hay)."""
    union = alguna(como_lista(valores), condicion)
    return queryset if union is None else queryset.filter(union)


def total_de(conteos: dict, valores: Any, filtradas: QuerySet, clave_todos: str) -> int:
    """Total del listado sin contar dos veces.

    Con un solo estado (o ninguno) ya está en ``conteos``; con varios, los chips pueden
    solaparse (una póliza «Nueva» también es «Vigente»), así que se cuenta el filtro.
    """
    elegidos = como_lista(valores)
    if not elegidos:
        return conteos[clave_todos]
    if len(elegidos) == 1:
        return conteos[elegidos[0]]
    return filtradas.order_by().count()
