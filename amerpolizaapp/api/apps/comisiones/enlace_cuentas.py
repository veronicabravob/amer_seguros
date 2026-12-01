"""Enlazar a su vendedor las cuentas «Asesor comercial» que ya existían sin él (HU-041 D6).

La cuenta no tiene documento, así que la coincidencia se busca, en este orden, por **correo** y
por **nombre** (sin mayúsculas ni acentos) entre los vendedores activos sin cuenta. Sólo se enlaza
cuando la coincidencia es única en ambos sentidos (un vendedor para la cuenta y una cuenta para el
vendedor); lo demás queda pendiente con su motivo, para completarlo desde Configuración › Usuarios
(etiqueta «Sin vendedor», que pide el documento y crea o enlaza el vendedor).
"""

from collections import Counter
from dataclasses import dataclass

from django.db import transaction

from apps.core.busqueda import normalizar
from apps.usuarios.models import Usuario

from .models import Vendedor
from .vendedores import enlazar_vendedor

POR_CORREO = "correo"
POR_NOMBRE = "nombre"
SIN_COINCIDENCIA = "Ningún vendedor activo sin cuenta tiene su correo ni su nombre"
VARIAS = "Varios vendedores coinciden"
COMPARTIDO = "El vendedor coincide también con otra cuenta"


@dataclass
class Propuesta:
    cuenta: Usuario
    vendedor: Vendedor | None = None
    criterio: str = ""
    motivo: str = ""


def _candidatos(cuenta: Usuario, libres: list[Vendedor]) -> tuple[list[Vendedor], str]:
    correo = (cuenta.correo or "").strip().lower()
    por_correo = [v for v in libres if correo and v.correo == correo]
    if por_correo:
        return por_correo, POR_CORREO
    nombre = normalizar(cuenta.nombre)
    return [v for v in libres if nombre and v.nombre_normalizado == nombre], POR_NOMBRE


def proponer() -> list[Propuesta]:
    """Una propuesta por cada Asesor comercial sin vendedor: con vendedor, o pendiente y por qué."""
    cuentas = list(
        Usuario.objects.filter(rol=Usuario.Rol.ASESOR, vendedor__isnull=True).order_by("nombre")
    )
    libres = list(Vendedor.objects.filter(activo=True, usuario__isnull=True))
    propuestas = []
    for cuenta in cuentas:
        candidatos, criterio = _candidatos(cuenta, libres)
        if len(candidatos) == 1:
            propuestas.append(Propuesta(cuenta, candidatos[0], criterio))
        else:
            propuestas.append(Propuesta(cuenta, motivo=VARIAS if candidatos else SIN_COINCIDENCIA))
    usos = Counter(p.vendedor.pk for p in propuestas if p.vendedor)
    for p in propuestas:
        if p.vendedor is not None and usos[p.vendedor.pk] > 1:
            p.vendedor, p.criterio, p.motivo = None, "", COMPARTIDO
    return propuestas


@transaction.atomic
def aplicar(actor, propuestas: list[Propuesta]) -> int:
    """Enlaza las propuestas con vendedor. Devuelve cuántas cuentas quedaron enlazadas."""
    enlazadas = 0
    for p in propuestas:
        if p.vendedor is None:
            continue
        vendedor = Vendedor.objects.select_for_update().get(pk=p.vendedor.pk)
        if vendedor.usuario_id is not None:
            continue
        enlazar_vendedor(actor, vendedor, p.cuenta)
        enlazadas += 1
    return enlazadas
