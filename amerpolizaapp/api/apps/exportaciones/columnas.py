"""Columnas de cada exportación (HU-025 design D4).

Son las del listado en pantalla, en el mismo orden. Las de comisión sólo se agregan con
`comisiones.ver` (CA-4, HU-020 RN-2): se deciden aquí, en el backend, nunca en el frontend.
"""

from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from apps.usuarios.permisos import puede


class Tipo(StrEnum):
    TEXTO = "texto"
    DINERO = "dinero"
    FECHA = "fecha"
    ENTERO = "entero"
    PORCENTAJE = "porcentaje"


@dataclass(frozen=True)
class Columna:
    clave: str
    titulo: str
    tipo: Tipo
    valor: Callable[[dict], Any]


def _campo(clave: str) -> Callable[[dict], Any]:
    return lambda fila: fila.get(clave)


def _col(clave: str, titulo: str, tipo: Tipo = Tipo.TEXTO) -> Columna:
    return Columna(clave, titulo, tipo, _campo(clave))


POLIZAS = (
    _col("numero", "Nº de póliza"),
    _col("riesgo", "Riesgo"),
    _col("cliente", "Cliente"),
    _col("documento", "Documento"),
    _col("aseguradora", "Aseguradora"),
    _col("ramo", "Ramo"),
    _col("prima_total", "Prima anual (IVA incluido)", Tipo.DINERO),
    _col("fecha_inicio", "Inicio de vigencia", Tipo.FECHA),
    _col("fecha_fin", "Fin de vigencia", Tipo.FECHA),
    _col("estado_vigencia", "Estado"),
    _col("etiqueta_dias", "Días"),
)

# CA-4: sólo con `comisiones.ver`. Valores guardados con la póliza (HU-015 RN-3).
POLIZAS_COMISION = (
    _col("pct_comision", "% comisión", Tipo.PORCENTAJE),
    _col("valor_comision", "Comisión", Tipo.DINERO),
)

CLIENTES = (
    _col("nombre", "Cliente"),
    _col("tipo", "Tipo"),
    _col("tipo_documento", "Tipo de documento"),
    _col("documento", "Documento"),
    _col("telefono", "Teléfono"),
    _col("correo", "Correo"),
    _col("ciudad", "Ciudad"),
    _col("polizas", "Pólizas", Tipo.ENTERO),
    _col("estado", "Estado"),
)


def ve_comisiones(usuario) -> bool:
    return puede(usuario, "comisiones.ver")


def columnas(modulo: str, usuario) -> list[Columna]:
    """Columnas de `modulo` para el rol del usuario."""
    if modulo == "polizas":
        return [*POLIZAS, *(POLIZAS_COMISION if ve_comisiones(usuario) else ())]
    if modulo == "clientes":
        return list(CLIENTES)
    raise ValueError(f"Módulo de exportación desconocido: {modulo!r}")
