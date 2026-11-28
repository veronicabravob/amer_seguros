"""Vendedores (HU-017) desde la columna VENDEDOR de pólizas y anexos.

El origen sólo trae el nombre. Llave natural: el nombre normalizado. Como el modelo exige un
documento único, el vendedor nuevo recibe uno provisional `IMP-<8 hex>` derivado del nombre
(estable entre corridas) que hay que reemplazar por el real desde la pantalla de vendedores.

Una celda con dos nombres («AMER CONSULTORIA DE SEGUROS, FULANO») es una venta compartida de la
agencia con un asesor: la póliza queda con el asesor (el nombre que no es la agencia).
"""

import hashlib
import re

from apps.comisiones.models import Vendedor
from apps.core.busqueda import normalizar

from . import valores as v
from .contexto import Aviso, Contexto, asignar, persistir

ENTIDAD = "vendedores"
# Señales de que el nombre es una persona jurídica (la agencia u otra empresa).
JURIDICA = re.compile(r"\b(seguros|consultoria|agencia|ltda|s\.?a\.?s?|sas|limitada)\b")


def es_juridica(nombre: str) -> bool:
    return bool(JURIDICA.search(normalizar(nombre)))


def documento_provisional(nombre: str) -> str:
    huella = hashlib.sha1(normalizar(nombre).encode(), usedforsecurity=False).hexdigest()
    return f"IMP-{huella[:8].upper()}"


def elegir_vendedor(celda) -> tuple[str, str | None]:
    """(nombre del vendedor, aviso) para el texto de la celda VENDEDOR.

    Con varios nombres separados por coma se queda con el primero que no es persona jurídica
    (el asesor); si todos lo son, con el primero.
    """
    nombres = [n.strip() for n in v.texto(celda).split(",") if n.strip()]
    if not nombres:
        return "", None
    if len(nombres) == 1:
        return nombres[0], None
    personas = [n for n in nombres if not es_juridica(n)]
    elegido = personas[0] if personas else nombres[0]
    return elegido, f"Varios vendedores: la póliza queda con «{elegido}»"


def importar(ctx: Contexto, nombres: list[str]) -> None:
    existentes = {x.nombre_normalizado: x for x in Vendedor.objects.all()}
    for nombre in sorted(set(nombres), key=normalizar):
        clave = normalizar(nombre)
        if clave in ctx.vendedores:
            continue
        vendedor = existentes.get(clave)
        if vendedor is None:
            juridica = es_juridica(nombre)
            vendedor = Vendedor(
                documento=documento_provisional(nombre),
                tipo_persona=(
                    Vendedor.TipoPersona.JURIDICA if juridica else Vendedor.TipoPersona.NATURAL
                ),
                tipo_documento=Vendedor.TipoDocumento.NIT
                if juridica
                else Vendedor.TipoDocumento.CC,
                sede=ctx.sede_principal,
            )
            cambios = asignar(vendedor, {"nombre": nombre[:120]})
            if not persistir(ctx, ENTIDAD, None, vendedor, cambios):
                continue
            ctx.anotar(
                ENTIDAD,
                None,
                Aviso(
                    "VENDEDOR",
                    f"{nombre} → {vendedor.documento}",
                    "Vendedor nuevo con documento provisional: completa su documento real y su "
                    "esquema de comisión",
                ),
            )
        else:
            ctx.contadores[ENTIDAD].sin_cambios += 1
        ctx.vendedores[clave] = vendedor
