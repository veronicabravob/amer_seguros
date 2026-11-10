"""Búsqueda de texto sin distinguir mayúsculas ni acentos, igual en SQLite y PostgreSQL.

En lugar de depender de `unaccent` (sólo PostgreSQL) o de filtrar en Python (no pagina), cada
modelo buscable guarda, junto al texto original, una **columna normalizada** que rellena en
`save()` con `normalizar()`. Buscar es entonces un `__contains` sobre esa columna con el texto
también normalizado::

    class Sede(ModeloAuditable):
        nombre = models.CharField(max_length=80)
        nombre_normalizado = models.CharField(max_length=80, unique=True, editable=False)

        def save(self, *args, **kwargs):
            self.nombre_normalizado = normalizar(self.nombre)
            super().save(*args, **kwargs)

    buscar(Sede.objects.all(), "bogota", "nombre_normalizado", "ciudad_normalizada")

La misma columna sirve para la unicidad "ignorando mayúsculas, acentos y espacios sobrantes".
"""

import unicodedata

from django.db.models import Q, QuerySet


def normalizar(texto: str | None) -> str:
    """Minúsculas, sin acentos (NFKD sin marcas combinantes) y con los espacios colapsados.

    `normalizar("  Bogotá   D.C. ") == "bogota d.c."`; `normalizar(None) == ""`.
    La "ñ" pasa a "n": es lo esperable al buscar sin acentos.
    """
    if not texto:
        return ""
    descompuesto = unicodedata.normalize("NFKD", texto)
    sin_marcas = "".join(c for c in descompuesto if not unicodedata.combining(c))
    return " ".join(sin_marcas.casefold().split())


def buscar(queryset: QuerySet, texto: str | None, *campos: str) -> QuerySet:
    """Filtra `queryset` por `normalizar(texto)` contenido en cualquiera de `campos`.

    `campos` son columnas que ya guardan texto normalizado (p. ej. `nombre_normalizado`).
    Con `texto` vacío o sólo espacios devuelve el queryset sin filtrar.
    """
    if not campos:
        raise ValueError("buscar necesita al menos un campo normalizado.")
    termino = normalizar(texto)
    if not termino:
        return queryset
    condicion = Q()
    for campo in campos:
        condicion |= Q(**{f"{campo}__contains": termino})
    return queryset.filter(condicion)
