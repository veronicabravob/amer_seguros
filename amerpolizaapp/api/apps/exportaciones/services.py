"""Exportación de los listados (HU-025, design D2–D7).

`exportar(usuario, modulo, formato, ids=None, filtros=None)` arma el archivo con los registros
que el usuario puede consultar:

- con `ids`: sólo esos (CA-2), en el orden del listado;
- sin `ids`: los del filtro, todas las páginas (CA-1), con el mismo filtro del listado.

Punto de extensión RN-2 (design D6): por encima de `EXPORTAR_LIMITE_SINCRONO` registros hoy se
rechaza la exportación; si el producto define cómo entregar los archivos grandes, aquí es donde se
encolaría la generación en lugar de rechazarla.
"""

from dataclasses import dataclass

from django.conf import settings
from django.db.models import QuerySet

from apps.clientes import services as clientes
from apps.core.excepciones import ReglaDeNegocio
from apps.core.models import Bitacora
from apps.core.services import registrar_evento
from apps.polizas import services as polizas

from . import archivos
from .columnas import columnas, ve_comisiones

MODULOS = ("polizas", "clientes")
FORMATOS = {
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "csv": "text/csv; charset=utf-8",
}
TITULOS = {"polizas": "Pólizas", "clientes": "Clientes"}
NOMBRES = {"polizas": ("póliza", "pólizas"), "clientes": ("cliente", "clientes")}

MENSAJE_VACIA = "No hay registros para exportar"


def limite_sincrono() -> int:
    return getattr(settings, "EXPORTAR_LIMITE_SINCRONO", 5000)


@dataclass
class Archivo:
    nombre: str
    contenido: bytes
    tipo: str
    registros: int


def nombre_archivo(modulo: str, formato: str) -> str:
    """CA-3: `<modulo>-<AAAA-MM-DD>.<formato>` con la fecha de hoy en Colombia."""
    return f"{modulo}-{polizas.hoy().isoformat()}.{formato}"


def _filtrar_por_ids(queryset: QuerySet, ids) -> QuerySet:
    return queryset.filter(pk__in=list(dict.fromkeys(ids)))


def _consulta_polizas(usuario, ids, filtros: dict) -> QuerySet:
    if ids:
        base = _filtrar_por_ids(polizas.polizas_visibles(usuario), ids)
    else:
        base = polizas.polizas_filtradas(usuario, polizas.Filtros(**filtros))
    return base.order_by("-fecha_expedicion", "-id")


def _filas_polizas(usuario, consulta: QuerySet) -> list[dict]:
    dia = polizas.hoy()
    con_comision = ve_comisiones(usuario)
    filas = []
    for poliza in consulta.select_related(
        "cliente", "aseguradora", "ramo__ramo_principal", "asesor"
    ):
        # Las columnas exportadas no incluyen los documentos pendientes (HU-032): no se calculan.
        fila = polizas.fila(poliza, dia, pendientes=[])
        if con_comision:
            fila["pct_comision"] = poliza.pct_comision
            fila["valor_comision"] = poliza.valor_comision
        filas.append(fila)
    return filas


def _consulta_clientes(usuario, ids, filtros: dict) -> QuerySet:
    if ids:
        base = _filtrar_por_ids(clientes.clientes_visibles(usuario), ids)
    else:
        base = clientes.clientes_filtrados(clientes.Filtros(**filtros))
    return base.order_by("-creado_en", "-id")


def _filas_clientes(usuario, consulta: QuerySet) -> list[dict]:
    campos = [c.clave for c in columnas("clientes", usuario) if c.clave != "polizas"]
    return [
        {**{campo: getattr(c, campo) for campo in campos}, "polizas": c.polizas}
        for c in clientes.anotar_conteo_polizas(consulta)
    ]


CONSULTAS = {"polizas": _consulta_polizas, "clientes": _consulta_clientes}
FILAS = {"polizas": _filas_polizas, "clientes": _filas_clientes}


def _plural(n: int, modulo: str) -> str:
    singular, plural = NOMBRES[modulo]
    return f"{n} {singular if n == 1 else plural}"


def exportar(usuario, modulo: str, formato: str = "xlsx", ids=None, filtros=None) -> Archivo:
    """Genera el archivo y lo audita (RN-3). Vacío → 409 `exportacion_vacia` (CA-5)."""
    if modulo not in MODULOS:
        raise ValueError(f"Módulo de exportación desconocido: {modulo!r}")
    if formato not in FORMATOS:
        raise ValueError(f"Formato de exportación desconocido: {formato!r}")
    # Sin los vacíos (HU-047: tampoco las listas vacías), para el archivo y la bitácora.
    filtros = {k: v for k, v in (filtros or {}).items() if v not in (None, "", [])}

    consulta = CONSULTAS[modulo](usuario, ids, filtros)
    total = consulta.count()
    if total == 0:
        raise ReglaDeNegocio("exportacion_vacia", MENSAJE_VACIA)
    limite = limite_sincrono()
    if total > limite:
        raise ReglaDeNegocio(
            "exportacion_grande",
            f"La exportación tiene {total} registros y el máximo es {limite}: acota los filtros",
        )

    cols = columnas(modulo, usuario)
    filas = FILAS[modulo](usuario, consulta)
    if formato == "xlsx":
        contenido = archivos.a_xlsx(TITULOS[modulo], cols, filas)
    else:
        contenido = archivos.a_csv(cols, filas)
    archivo = Archivo(nombre_archivo(modulo, formato), contenido, FORMATOS[formato], len(filas))

    registrar_evento(
        usuario,
        Bitacora.Accion.EXPORTAR,
        "exportacion",
        modulo,
        resumen=f"Exportó {_plural(archivo.registros, modulo)} a {formato.upper()}",
        datos={
            "modulo": modulo,
            "formato": formato,
            "filtros": {} if ids else filtros,
            "ids": list(dict.fromkeys(ids)) if ids else None,
            "registros": archivo.registros,
            "columnas": [c.titulo for c in cols],
            "archivo": archivo.nombre,
        },
    )
    return archivo
