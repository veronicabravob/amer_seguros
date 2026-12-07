"""Límites de entrada comunes (HU-048).

SQLite (pruebas) no aplica `max_length` ni `max_digits`; PostgreSQL (producción) sí, y un dato
que no cabe en la columna lanza `DataError`. Aquí viven los topes que comparten el API, la
importación y los modelos, para que un dato fuera de rango se rechace con un mensaje claro
(422) antes de llegar a la base:

- `validar_anio_razonable` y `validar_no_futura`: validadores de modelo para fechas.
- `recortar` y `ajustar_normalizados`: texto que no puede pasar del ancho de su columna.
- `Busqueda`: el parámetro `q` de los listados (máximo `LIMITE_BUSQUEDA` caracteres).
- Topes de listas y montos (`MAXIMO_*`).

Los mismos números los usa el frontend en `app/src/data/limites.ts` (una prueba los compara).
"""

from datetime import date
from decimal import Decimal
from typing import Annotated

from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from pydantic import Field

# --- fechas -------------------------------------------------------------------------------

ANIO_MINIMO = 1900
ANIO_MAXIMO = 2100
MENSAJE_ANIO = f"La fecha debe estar entre los años {ANIO_MINIMO} y {ANIO_MAXIMO}"
MENSAJE_FUTURA = "La fecha no puede ser posterior a hoy"


def fecha_razonable(valor: date | None) -> bool:
    """¿El año está entre `ANIO_MINIMO` y `ANIO_MAXIMO`? (None cuenta como razonable)."""
    return valor is None or ANIO_MINIMO <= valor.year <= ANIO_MAXIMO


def validar_anio_razonable(valor: date | None) -> None:
    """Validador de modelo: una fecha de 0001 o de 9999 es un error de digitación."""
    if not fecha_razonable(valor):
        raise ValidationError(MENSAJE_ANIO, code="anio_fuera_de_rango")


def validar_no_futura(valor: date | None) -> None:
    """Validador de modelo: la fecha no puede ser posterior a hoy (p. ej. un nacimiento)."""
    if valor is not None and valor > timezone.localdate():
        raise ValidationError(MENSAJE_FUTURA, code="fecha_futura")


# --- texto --------------------------------------------------------------------------------

LIMITE_BUSQUEDA = 100
# El parámetro `q` de los listados: nadie busca con más de 100 caracteres.
Busqueda = Annotated[str | None, Field(max_length=LIMITE_BUSQUEDA)]


def recortar(texto: str | None, largo: int, *, marca: str = "") -> str:
    """`texto` sin pasar de `largo` caracteres; si se recorta, termina en `marca`."""
    texto = texto or ""
    if len(texto) <= largo:
        return texto
    return texto[: largo - len(marca)] + marca


def es_columna_normalizada(campo) -> bool:
    """Columnas de búsqueda derivadas (`*_normalizado`, `ciudad_normalizada`…)."""
    return isinstance(campo, models.CharField) and "normalizad" in campo.name


def ajustar_normalizados(instancia: models.Model) -> None:
    """Recorta cada columna normalizada al ancho de su columna.

    `normalizar()` puede alargar el texto (`ß` → `ss`, `…` → `...`, `ﬁ` → `fi`): un nombre de
    120 caracteres puede dar 121 normalizados, y PostgreSQL rechazaría el `INSERT`. Lo llaman
    los `_normalizar_campos()` de los modelos al final.
    """
    for campo in instancia._meta.concrete_fields:
        if not es_columna_normalizada(campo) or not campo.max_length:
            continue
        valor = getattr(instancia, campo.attname)
        if isinstance(valor, str) and len(valor) > campo.max_length:
            setattr(instancia, campo.attname, valor[: campo.max_length].rstrip())


# --- montos y listas ----------------------------------------------------------------------

# `DecimalField(max_digits=14, decimal_places=2)`: hasta 999.999.999.999,99.
MAXIMO_DINERO = Decimal("999999999999.99")
# Tipos de entrada de los esquemas (antes en `apps.polizas.schemas`, que los reexporta).
Dinero = Annotated[Decimal, Field(max_digits=14, decimal_places=2)]
Porcentaje = Annotated[Decimal, Field(ge=0, le=100, max_digits=5, decimal_places=2)]
# Sólo el tamaño de la columna: el rango 0–100 lo valida el modelo, con el 422 por campo que
# muestran los formularios de aseguradoras y ramos.
DigitosPorcentaje = Annotated[Decimal, Field(max_digits=5, decimal_places=2)]
# Cuotas de una póliza: 120 (diez años mensuales) sobra para cualquier plan real.
MAXIMO_CUOTAS_POLIZA = 120
# Cuotas elegidas a mano en un giro o en un pago de comisiones.
MAXIMO_CUOTAS_POR_OPERACION = 2000
# Aseguradoras con comisión en un ramo.
MAXIMO_COMISIONES_POR_RAMO = 100
# Lo que guarda el borrador del asistente de pólizas (JSON serializado). HU-050: con los riesgos
# de una colectiva (hasta `MAXIMO_RIESGOS_EMISION`, unos 200 bytes cada uno) se sube de 64 a 256 KB.
MAXIMO_BYTES_BORRADOR = 256 * 1024
# HU-050: riesgos que se capturan en el asistente de una colectiva (después se agregan uno a uno).
MAXIMO_RIESGOS_EMISION = 500
