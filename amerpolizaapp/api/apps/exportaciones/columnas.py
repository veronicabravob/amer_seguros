"""Columnas de cada exportación (HU-025 design D4, HU-042 design D4, D5 y D9).

Son las del listado en pantalla, en el mismo orden; las de pólizas agregan las cifras de HU-042
(ramo principal, expedición, prima neta, gastos, IVA, prima con IVA y total), que no se muestran
en el listado, el subramo separado del principal (HU-055) y el tipo de registro y el motivo de
las filas de anexos (HU-054); las de clientes agregan la fecha de alta (D9). Las de comisión sólo
se agregan con `comisiones.ver` (CA-4, HU-020 RN-2): se deciden aquí, en el backend, nunca en el
frontend.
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
    # HU-054 D5: «Póliza» (cifras iniciales) o «Anexo N» (cifras del anexo, con signo).
    _col("tipo_registro", "Tipo de registro"),
    _col("riesgo", "Riesgo"),
    _col("cliente", "Cliente"),
    _col("documento", "Documento"),
    _col("aseguradora", "Aseguradora"),
    # HU-055: principal y subramo en columnas separadas (tablas dinámicas).
    _col("ramo_principal", "Ramo principal"),
    _col("subramo", "Subramo"),
    _col("fecha_expedicion", "Fecha de expedición", Tipo.FECHA),
    # HU-042: cifras de la liquidación guardada (HU-015 RN-3). Prima neta + IVA = prima con IVA;
    # el IVA de los gastos queda dentro del total a pagar.
    _col("prima_neta", "Prima neta (antes de IVA)", Tipo.DINERO),
    _col("gastos_expedicion", "Gastos de expedición", Tipo.DINERO),
    _col("iva_prima", "IVA", Tipo.DINERO),
    _col("prima_total", "Prima con IVA", Tipo.DINERO),
    _col("total_pagar", "Total a pagar", Tipo.DINERO),
    _col("fecha_inicio", "Inicio de vigencia", Tipo.FECHA),
    _col("fecha_fin", "Fin de vigencia", Tipo.FECHA),
    # HU-064: no confundirlo con el estado de cobro ni con el de las cuotas.
    _col("estado_vigencia", "Estado de la póliza"),
    _col("etiqueta_dias", "Días"),
    _col("motivo_anexo", "Motivo del anexo"),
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
    # HU-042 D9: la fecha a la que aplica el rango de la exportación de clientes.
    _col("fecha_alta", "Fecha de alta", Tipo.FECHA),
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
