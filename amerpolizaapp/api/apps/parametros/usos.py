"""Punto de extensión: ¿cuántos registros operativos usan un elemento de catálogo? (D4, RN-3)

Hoy no existen pólizas, anexos, siniestros ni afiliaciones, así que ningún contador está
registrado y `contar_usos` devuelve 0. Cada HU que cree un registro que apunte a un catálogo
registra su contador al arrancar, p. ej. en `apps/polizas/apps.py`::

    def ready(self):
        from apps.parametros.models import Cobertura
        from apps.parametros.usos import registrar_contador_de_uso

        registrar_contador_de_uso(Cobertura, lambda cobertura: cobertura.polizas.count())

`services.eliminar` consulta `contar_usos`: con usos el borrado se rechaza (`409 en_uso`) y el
elemento debe inactivarse.
"""

from collections import defaultdict
from collections.abc import Callable

from django.db import models

Contador = Callable[[models.Model], int]

CONTADORES_DE_USO: dict[type[models.Model], list[Contador]] = defaultdict(list)


def registrar_contador_de_uso(modelo: type[models.Model], contador: Contador) -> None:
    """Agrega un contador de usos para los elementos de `modelo`. Idempotente."""
    if contador not in CONTADORES_DE_USO[modelo]:
        CONTADORES_DE_USO[modelo].append(contador)


def contar_usos(elemento: models.Model) -> int:
    """Registros operativos que usan `elemento`: la suma de los contadores de su modelo."""
    return sum(contador(elemento) for contador in CONTADORES_DE_USO.get(type(elemento), []))
