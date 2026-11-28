"""Reporte detallado de una corrida en XLSX: resumen, cruce de totales, incidencias por fila y
columnas del origen que no tienen lugar en el modelo.

Contiene datos personales del origen (los valores de las celdas con incidencia): se escribe
**fuera del repositorio** (por omisión en `~/amer-importacion/`) y los patrones del
`.gitignore` de la raíz impiden versionarlo por error.
"""

from datetime import datetime
from pathlib import Path

import openpyxl
from openpyxl.styles import Font

from .contexto import Contexto

CARPETA_POR_OMISION = Path.home() / "amer-importacion"


def ruta_reporte(destino: str | None, aplicar: bool, ahora: datetime) -> Path:
    modo = "aplicada" if aplicar else "simulacion"
    nombre = f"reporte-importacion-{ahora:%Y%m%d-%H%M%S}-{modo}.xlsx"
    if not destino:
        return CARPETA_POR_OMISION / nombre
    ruta = Path(destino).expanduser()
    if ruta.suffix.lower() == ".xlsx":
        return ruta
    return ruta / nombre


def _hoja(libro, titulo: str, encabezados: list[str], filas) -> None:
    hoja = libro.create_sheet(titulo)
    hoja.append(encabezados)
    for celda in hoja[1]:
        celda.font = Font(bold=True)
    for fila in filas:
        hoja.append(list(fila))
    hoja.freeze_panes = "A2"


def escribir(ruta: Path, ctx: Contexto, verificacion: list[dict], resumen: dict) -> Path:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    libro = openpyxl.Workbook()
    libro.remove(libro.active)
    _hoja(
        libro,
        "Resumen",
        ["Entidad", "Creados", "Actualizados", "Sin cambios", "Omitidos", "Errores"],
        (
            [e, c.creados, c.actualizados, c.sin_cambios, c.omitidos, c.errores]
            for e, c in ctx.contadores.items()
        ),
    )
    hoja = libro["Resumen"]
    hoja.append([])
    for clave, valor in resumen.items():
        hoja.append([clave, str(valor)])
    _hoja(
        libro,
        "Cruce de totales",
        ["Grupo", "Concepto", "Producción total", "Hojas de origen", "Importado", "Diferencia"],
        (
            [f["grupo"], f["concepto"]]
            + [
                float(f[k])
                for k in ("produccion_total", "hojas_de_origen", "importado", "diferencia")
            ]
            for f in verificacion
        ),
    )
    _hoja(
        libro,
        "Incidencias",
        ["Nivel", "Entidad", "Archivo", "Hoja", "Fila", "Columna", "Valor", "Motivo"],
        (
            [i.nivel, i.entidad, i.archivo, i.hoja, i.fila, i.columna, i.valor, i.motivo]
            for i in ctx.incidencias
        ),
    )
    _hoja(
        libro,
        "Columnas sin lugar",
        ["Archivo", "Hoja", "Columna", "Filas con dato"],
        ([a, h, c, n] for (a, h, c), n in sorted(ctx.sin_lugar.items())),
    )
    libro.save(ruta)
    return ruta
