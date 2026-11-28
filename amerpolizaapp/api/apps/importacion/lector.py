"""Lectura de los Excel exportados por el sistema anterior.

Los encabezados vienen en español con tildes y mayúsculas («NÚMERO PÓLIZA»): se comparan
normalizados (`apps.core.busqueda.normalizar`: minúsculas, sin acentos, espacios colapsados).
Cada fila no vacía es una `Fila` que recuerda su archivo, hoja y número de fila de Excel para el
reporte de incidencias.
"""

from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path

import openpyxl

from apps.core.busqueda import normalizar

from .valores import vacio

# Archivo de cada fuente: el nombre normalizado contiene la llave (`Aseguradoras 2026-….xlsx`).
ARCHIVOS = {
    "aseguradoras": ("aseguradoras",),
    "ramos": ("ramos",),
    "clientes": ("clientes",),
    "polizas": ("polizas",),
    "produccion": ("produccion",),
}
# Hojas por fuente (nombre normalizado). Con una sola hoja en el libro, se usa esa.
HOJAS = {
    "aseguradoras": ("aseguradoras",),
    "ramos": ("listado ramos", "ramos"),
    "clientes": ("clientes",),
    "polizas": ("polizas",),
    "anexos": ("anexos",),
    "produccion": ("produccion total",),
}
EXTENSIONES = (".xlsx", ".xlsm")


class ArchivoNoEncontrado(Exception):
    pass


@dataclass
class Fila:
    archivo: str
    hoja: str
    numero: int  # fila de Excel (la 1 es el encabezado)
    datos: dict  # encabezado normalizado → valor
    encabezados: dict = field(default_factory=dict)  # encabezado normalizado → original

    def get(self, *columnas: str):
        """El valor de la primera columna presente (los nombres van normalizados)."""
        for columna in columnas:
            if columna in self.datos:
                return self.datos[columna]
        return None

    def columna(self, *columnas: str) -> str:
        """El encabezado original de la primera columna presente (para el reporte)."""
        for columna in columnas:
            if columna in self.datos:
                return self.encabezados.get(columna, columna)
        return columnas[0] if columnas else ""

    def no_vacias(self, excluir: Iterable[str] = ()) -> dict:
        """Columnas con valor que no están en `excluir`, con su encabezado original."""
        excluir = set(excluir)
        return {
            self.encabezados.get(c, c): v
            for c, v in self.datos.items()
            if c not in excluir and not vacio(v)
        }


@dataclass
class Hoja:
    archivo: str
    nombre: str
    encabezados: list[str]
    filas: list[Fila]


def leer_libro(ruta: Path) -> list[Hoja]:
    libro = openpyxl.load_workbook(ruta, read_only=True, data_only=True)
    try:
        return [_leer_hoja(ruta.name, hoja) for hoja in libro.worksheets]
    finally:
        libro.close()


def _leer_hoja(archivo: str, hoja) -> Hoja:
    filas = hoja.iter_rows(values_only=True)
    try:
        primera = next(filas)
    except StopIteration:
        return Hoja(archivo, hoja.title, [], [])
    originales = ["" if c is None else " ".join(str(c).split()) for c in primera]
    normalizados = [normalizar(c) for c in originales]
    encabezados = {n: o for n, o in zip(normalizados, originales, strict=True) if n}
    resultado = []
    for numero, valores in enumerate(filas, start=2):
        if all(vacio(v) for v in valores):
            continue
        datos = {}
        for n, v in zip(normalizados, valores, strict=False):
            if n and n not in datos:  # un encabezado repetido conserva la primera columna
                datos[n] = v.strip() if isinstance(v, str) else v
        resultado.append(Fila(archivo, hoja.title, numero, datos, encabezados))
    return Hoja(archivo, hoja.title, [o for o in originales if o], resultado)


def buscar_archivos(carpeta: Path) -> dict[str, Path]:
    """El archivo de cada fuente presente en la carpeta. Dos candidatos para una fuente: error."""
    if not carpeta.is_dir():
        raise ArchivoNoEncontrado(f"La carpeta {carpeta} no existe")
    candidatos = [
        p
        for p in sorted(carpeta.iterdir())
        if p.is_file() and p.suffix.lower() in EXTENSIONES and not p.name.startswith("~$")
    ]
    encontrados: dict[str, Path] = {}
    for fuente, llaves in ARCHIVOS.items():
        coinciden = [p for p in candidatos if any(k in normalizar(p.stem) for k in llaves)]
        if fuente == "polizas":
            # «produccion_total» no es la fuente de pólizas aunque las contenga.
            coinciden = [p for p in coinciden if "produccion" not in normalizar(p.stem)]
        if len(coinciden) > 1:
            nombres = ", ".join(p.name for p in coinciden)
            raise ArchivoNoEncontrado(f"Hay más de un archivo de {fuente}: {nombres}")
        if coinciden:
            encontrados[fuente] = coinciden[0]
    return encontrados


def hoja_de(hojas: list[Hoja], fuente: str) -> Hoja | None:
    nombres = HOJAS[fuente]
    for hoja in hojas:
        if normalizar(hoja.nombre) in nombres:
            return hoja
    if len(hojas) == 1:
        return hojas[0]
    return None
