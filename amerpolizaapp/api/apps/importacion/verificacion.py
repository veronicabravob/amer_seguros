"""Cruce de totales contra «producción total» (pólizas + anexos del sistema anterior).

`produccion_total.xlsx` no es fuente de la importación: sólo sirve para comprobar que lo que
quedó en la base suma lo mismo que el sistema anterior (cantidad, prima neta, total y comisión).
"""

from decimal import Decimal

from apps.core.busqueda import normalizar
from apps.polizas.models import Poliza

from . import valores as v
from .lector import Fila
from .models import RegistroImportado

CONCEPTOS = (
    ("Prima neta", ("prima neta",), "prima_neta"),
    ("Total", ("total",), "total_pagar"),
    ("Comisión", ("comision",), "valor_comision"),
)


def _sumar(filas: list[Fila]) -> dict:
    resultado = {"Cantidad": Decimal(len(filas))}
    for nombre, columnas, _ in CONCEPTOS:
        total = Decimal("0")
        for fila in filas:
            try:
                total += v.dinero(fila.get(*columnas)) or Decimal("0")
            except v.ValorInvalido:
                continue
        resultado[nombre] = total
    return resultado


def _importado() -> tuple[dict, dict]:
    ids = RegistroImportado.objects.filter(fuente="polizas").values_list("objeto_id", flat=True)
    polizas = Poliza.objects.filter(pk__in=list(ids))
    # Se suma en Python con `Decimal`: SQLite suma los decimales como coma flotante.
    de_polizas = {"Cantidad": Decimal("0"), **{n: Decimal("0") for n, _, _ in CONCEPTOS}}
    for poliza in polizas.values(*(campo for _, _, campo in CONCEPTOS)):
        de_polizas["Cantidad"] += 1
        for nombre, _, campo in CONCEPTOS:
            de_polizas[nombre] += poliza[campo] or Decimal("0")
    de_anexos = {"Cantidad": Decimal("0"), **{n: Decimal("0") for n, _, _ in CONCEPTOS}}
    for datos in RegistroImportado.objects.filter(fuente="anexos").values_list("datos", flat=True):
        propios = datos.get("valores_propios", {})
        de_anexos["Cantidad"] += 1
        for nombre, _, campo in CONCEPTOS:
            de_anexos[nombre] += Decimal(str(propios.get(campo) or "0"))
    return de_polizas, de_anexos


def verificar(produccion: list[Fila], polizas: list[Fila], anexos: list[Fila]) -> list[dict]:
    """Filas «concepto · producción total · hojas de origen · importado · diferencia»."""
    de_produccion = {
        "Pólizas": _sumar(
            [f for f in produccion if normalizar(v.texto(f.get("tipo"))) == "poliza"]
        ),
        "Anexos": _sumar([f for f in produccion if normalizar(v.texto(f.get("tipo"))) == "anexo"]),
    }
    de_origen = {"Pólizas": _sumar(polizas), "Anexos": _sumar(anexos)}
    importado_polizas, importado_anexos = _importado()
    importado = {"Pólizas": importado_polizas, "Anexos": importado_anexos}
    filas = []
    for grupo in ("Pólizas", "Anexos", "Pólizas + anexos"):
        for concepto in ("Cantidad", *(n for n, _, _ in CONCEPTOS)):
            if grupo == "Pólizas + anexos":
                p = sum(de_produccion[g][concepto] for g in ("Pólizas", "Anexos"))
                o = sum(de_origen[g][concepto] for g in ("Pólizas", "Anexos"))
                i = sum(importado[g][concepto] for g in ("Pólizas", "Anexos"))
            else:
                p, o, i = (
                    de_produccion[grupo][concepto],
                    de_origen[grupo][concepto],
                    importado[grupo][concepto],
                )
            filas.append(
                {
                    "grupo": grupo,
                    "concepto": concepto,
                    "produccion_total": p,
                    "hojas_de_origen": o,
                    "importado": i,
                    "diferencia": i - p,
                }
            )
    return filas
