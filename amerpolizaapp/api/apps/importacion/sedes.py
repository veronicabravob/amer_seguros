"""Sedes (HU-007): no se crean, se reconocen.

El sistema anterior sólo nombra la sede («Principal»): sin dirección, correo ni teléfono no hay
con qué crear una sede válida. «Principal» (o un nombre vacío) es la sede principal de la
aplicación; otro nombre se busca por nombre sin mayúsculas ni acentos. Una sede desconocida se
reporta y la póliza queda en la sede principal.
"""

from apps.core.busqueda import normalizar
from apps.sedes.models import Sede

from . import valores as v
from .contexto import ERROR, Aviso, Contexto
from .lector import Fila

ENTIDAD = "sedes"
NOMBRES_PRINCIPAL = {"", "principal", "sede principal"}


def preparar(ctx: Contexto, nombres: set[str]) -> None:
    """Resuelve las sedes que nombran los archivos. Sin sede principal no hay importación."""
    ctx.sede_principal = Sede.objects.filter(es_principal=True).first()
    if ctx.sede_principal is None:
        ctx.anotar(
            ENTIDAD,
            None,
            Aviso("SEDE", "Principal", "No hay sede principal en la aplicación", ERROR),
        )
        ctx.contadores[ENTIDAD].errores += 1
        return
    existentes = {s.nombre_normalizado: s for s in Sede.objects.all()}
    for nombre in sorted(nombres):
        clave = normalizar(nombre)
        if clave in NOMBRES_PRINCIPAL:
            ctx.sedes[clave] = ctx.sede_principal
        elif clave in existentes:
            ctx.sedes[clave] = existentes[clave]
        else:
            ctx.anotar(
                ENTIDAD,
                None,
                Aviso("SEDE", nombre, "Sede desconocida: se usa la sede principal", ERROR),
            )
            ctx.sedes[clave] = ctx.sede_principal
            ctx.contadores[ENTIDAD].errores += 1
            continue
        ctx.contadores[ENTIDAD].sin_cambios += 1


def sede_de(ctx: Contexto, fila: Fila, columna: str = "sede") -> Sede | None:
    return ctx.sedes.get(normalizar(v.texto(fila.get(columna))), ctx.sede_principal)
