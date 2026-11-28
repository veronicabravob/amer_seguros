"""Ramos principales para las pruebas (HU-005 D13).

Las ocho líneas del prototipo las siembra la migración 0005, así que existen en la base de
pruebas; `linea()` las devuelve por nombre y crea cualquier otra (o las del prototipo, si una
prueba transaccional vació la base) con la marca de beneficiario oneroso de la semilla.
"""

from apps.catalogos.models import RamoPrincipal
from apps.catalogos.seed import LINEAS, Linea
from apps.core.busqueda import normalizar

ONEROSO = {normalizar(nombre): oneroso for nombre, oneroso in LINEAS}

__all__ = ["Linea", "linea"]


def linea(nombre: str | RamoPrincipal = Linea.AUTOS, **extra) -> RamoPrincipal:
    """El ramo principal con ese nombre (sin mayúsculas ni acentos); lo crea si falta."""
    if isinstance(nombre, RamoPrincipal):
        return nombre
    existente = RamoPrincipal.objects.filter(nombre_normalizado=normalizar(nombre)).first()
    if existente is not None:
        return existente
    extra.setdefault("admite_beneficiario_oneroso", ONEROSO.get(normalizar(nombre), False))
    return RamoPrincipal.objects.create(nombre=nombre, **extra)
