"""Generación de los archivos XLSX y CSV (HU-025 RN-1, design D5).

Recibe columnas (`columnas.Columna`) y filas (`dict`) ya recortadas por rol y devuelve bytes.
"""

import csv
import io
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter

from .columnas import Columna, Tipo

# Un texto que empiece así se ejecutaría como fórmula al abrir el archivo (CSV injection).
INICIOS_DE_FORMULA = ("=", "+", "-", "@", "\t", "\r")

FORMATO_NUMERO = {
    Tipo.DINERO: "#,##0",
    Tipo.PORCENTAJE: "0.00",
    Tipo.ENTERO: "0",
    Tipo.FECHA: "dd/mm/yyyy",
}

ANCHO_MINIMO, ANCHO_MAXIMO = 10, 60

BOM = "﻿"


def neutralizar(valor):
    """Un texto con inicio de fórmula se prefija con `'` para que se lea como texto."""
    if isinstance(valor, str) and valor.startswith(INICIOS_DE_FORMULA):
        return "'" + valor
    return valor


def _texto_csv(valor) -> str:
    if valor is None:
        return ""
    if isinstance(valor, date):
        return valor.isoformat()
    if isinstance(valor, Decimal):
        return format(valor, "f")
    return str(neutralizar(valor))


def a_csv(columnas: list[Columna], filas: list[dict]) -> bytes:
    """UTF-8 con BOM, separador coma, fin de línea CRLF, decimales con punto, fechas ISO."""
    salida = io.StringIO()
    escritor = csv.writer(salida, delimiter=",", lineterminator="\r\n")
    escritor.writerow([c.titulo for c in columnas])
    for fila in filas:
        escritor.writerow([_texto_csv(c.valor(fila)) for c in columnas])
    return (BOM + salida.getvalue()).encode("utf-8")


def _valor_xlsx(columna: Columna, valor):
    if valor is None:
        return None
    if columna.tipo in (Tipo.DINERO, Tipo.PORCENTAJE) and isinstance(valor, Decimal):
        if columna.tipo is Tipo.PORCENTAJE:
            return float(valor)
        # Dinero al peso, sólo al presentar (skill backend: dinero con Decimal).
        return int(valor.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    return valor


def a_xlsx(titulo: str, columnas: list[Columna], filas: list[dict]) -> bytes:
    """Una hoja con encabezado en negrita y fijo, números y fechas con formato."""
    libro = Workbook()
    hoja = libro.active
    hoja.title = titulo[:31]
    hoja.append([c.titulo for c in columnas])
    for celda in hoja[1]:
        celda.font = Font(bold=True)
    hoja.freeze_panes = "A2"

    anchos = [len(c.titulo) for c in columnas]
    for numero_fila, fila in enumerate(filas, start=2):
        for i, columna in enumerate(columnas):
            valor = _valor_xlsx(columna, columna.valor(fila))
            celda = hoja.cell(row=numero_fila, column=i + 1, value=valor)
            if isinstance(valor, str):
                # Siempre texto: openpyxl tomaría "=…" como fórmula.
                celda.data_type = "s"
            elif columna.tipo in FORMATO_NUMERO:
                celda.number_format = FORMATO_NUMERO[columna.tipo]
            anchos[i] = max(anchos[i], len(str(valor)) if valor is not None else 0)
    for i, ancho in enumerate(anchos, start=1):
        hoja.column_dimensions[get_column_letter(i)].width = min(
            max(ancho + 2, ANCHO_MINIMO), ANCHO_MAXIMO
        )

    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()
