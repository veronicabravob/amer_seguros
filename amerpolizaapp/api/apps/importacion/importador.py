"""Orquestación de `manage.py importar_excel`.

Orden: aseguradoras → ramos principales y ramos (con su comisión por aseguradora) → sedes →
vendedores → clientes → pólizas → anexos. Todo corre en **una** transacción: sin `aplicar` es
una simulación y la transacción se revierte al final (los conteos y el reporte son los de una
corrida real).

No se envían avisos ni se escribe un evento de bitácora por fila: la importación deja un único
evento de resumen (acción masiva) por corrida.
"""

import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

from django.db import transaction
from django.utils import timezone

from apps.core.models import Bitacora
from apps.core.services import registrar_evento

from . import anexos, aseguradoras, clientes, limpieza, polizas, ramos, sedes, vendedores
from . import valores as v
from .contexto import INFO, Aviso, Contexto
from .lector import Hoja, buscar_archivos, hoja_de, leer_libro
from .verificacion import verificar

# Hoja que usa cada fuente; las demás hojas de esos libros se reportan (vacías o ignoradas).
USOS = {
    "aseguradoras": ("aseguradoras",),
    "ramos": ("ramos",),
    "clientes": ("clientes",),
    "polizas": ("polizas", "anexos"),
    "produccion": ("produccion",),
}


ENTIDAD_DE_FUENTE = {
    "aseguradoras": "aseguradoras",
    "ramos": "ramos",
    "clientes": "clientes",
    "polizas": "polizas",
    "produccion": "polizas",
}


class SinSedePrincipal(Exception):
    pass


@dataclass
class Resultado:
    ctx: Contexto
    archivos: dict
    verificacion: list[dict]
    limpieza: dict | None
    resumen: dict = field(default_factory=dict)


def _hojas(libros: dict[str, list[Hoja]], ctx: Contexto) -> dict[str, list]:
    """Las filas de cada hoja que se importa; reporta las hojas vacías o que no se usan."""
    filas: dict[str, list] = {}
    for fuente, usos in USOS.items():
        libro = libros.get(fuente)
        if libro is None:
            continue
        usadas = set()
        for uso in usos:
            hoja = hoja_de(libro, uso)
            if hoja is not None:
                filas[uso] = hoja.filas
                usadas.add(hoja.nombre)
        for hoja in libro:
            if hoja.nombre in usadas:
                continue
            motivo = "Hoja vacía (sólo encabezados)" if not hoja.filas else "Hoja no importada"
            ctx.anotar(
                ENTIDAD_DE_FUENTE[fuente],
                None,
                Aviso(f"{hoja.archivo} · {hoja.nombre}", len(hoja.filas), motivo, INFO),
            )
    return filas


def ejecutar(
    carpeta: Path,
    usuario,
    *,
    aplicar: bool = False,
    limpiar: bool = False,
    hoy: date | None = None,
) -> Resultado:
    hoy = hoy or timezone.localdate()
    archivos = buscar_archivos(carpeta)
    libros = {fuente: leer_libro(ruta) for fuente, ruta in archivos.items()}
    ctx = Contexto(usuario=usuario, aplicar=aplicar)
    filas = _hojas(libros, ctx)
    f_polizas, f_anexos = filas.get("polizas", []), filas.get("anexos", [])
    resultado_limpieza = None
    with transaction.atomic():
        if limpiar:
            resultado_limpieza = limpieza.limpiar()
        aseguradoras.importar(ctx, filas.get("aseguradoras", []))
        ramos.importar(ctx, filas.get("ramos", []))
        nombres_sede = {
            v.texto(f.get("sede")) for f in (*f_polizas, *f_anexos, *filas.get("clientes", []))
        }
        sedes.preparar(ctx, nombres_sede)
        if ctx.sede_principal is None:
            raise SinSedePrincipal(
                "No hay sede principal: crea las sedes (p. ej. con la semilla) antes de importar."
            )
        nombres_vendedor = [
            vendedores.elegir_vendedor(f.get("vendedor"))[0] for f in (*f_polizas, *f_anexos)
        ]
        vendedores.importar(ctx, [n for n in nombres_vendedor if n])
        clientes.importar(ctx, filas.get("clientes", []), f_polizas, hoy)
        polizas.importar(ctx, f_polizas, hoy)
        anexos.importar(ctx, f_anexos)
        verificacion = verificar(filas.get("produccion", []), f_polizas, f_anexos)
        resumen = _resumen(ctx, hoy, filas)
        registrar_evento(
            usuario,
            Bitacora.Accion.ACCION_MASIVA,
            "importacion.Importacion",
            datetime.now().strftime("%Y%m%d%H%M%S"),
            resumen="Importó los datos del sistema anterior desde Excel"
            + (" (con limpieza previa)" if limpiar else ""),
            datos={
                "contadores": {e: c.como_dict() for e, c in ctx.contadores.items()},
                "limpieza": resultado_limpieza or {},
                "archivos": [p.name for p in archivos.values()],
            },
        )
        if not aplicar:
            transaction.set_rollback(True)
    return Resultado(ctx, archivos, verificacion, resultado_limpieza, resumen)


def _resumen(ctx: Contexto, hoy: date, filas: dict) -> dict:
    """Conteos de interés más allá de creados/actualizados (van al reporte y a la consola)."""
    resumen: dict = {"Fecha de referencia (vigencias)": hoy.isoformat()}
    for entidad in ("ramos principales", "clientes", "polizas", "anexos"):
        for clave, valor in sorted(ctx.resumen_extra.get(entidad, {}).items()):
            resumen[f"{entidad}: {clave}"] = valor
    niveles = Counter(i.nivel for i in ctx.incidencias)
    for nivel in ("error", "advertencia", "info"):
        resumen[f"incidencias: {nivel}"] = niveles.get(nivel, 0)
    motivos = Counter((i.entidad, i.nivel, _categoria(i.motivo)) for i in ctx.incidencias)
    for (entidad, nivel, motivo), n in sorted(motivos.items()):
        resumen[f"[{nivel}] {entidad}: {motivo}"] = n
    resumen["filas leídas"] = ", ".join(f"{k}={len(f)}" for k, f in filas.items())
    return resumen


def _categoria(motivo: str) -> str:
    """El motivo sin la parte variable: lo que va entre «comillas», entre paréntesis o tras «:»."""
    sin_variables = re.sub(r"\([^)]*\)", "", re.sub(r"«[^»]*»", "«…»", motivo))
    return sin_variables.split(":")[0].strip()
