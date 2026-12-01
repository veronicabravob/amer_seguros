"""Exportación de los listados (HU-025, design D2–D7).

`exportar(usuario, modulo, formato, ids=None, filtros=None)` arma el archivo con los registros
que el usuario puede consultar:

- con `ids`: sólo esos (CA-2), en el orden del listado;
- sin `ids`: los del filtro, todas las páginas (CA-1), con el mismo filtro del listado. En
  pólizas y en clientes el filtro puede traer además un rango de fechas (`desde`, `hasta`,
  `fecha`: HU-042 D1 y D9) que el listado no conoce: se separa aquí y se aplica sobre la consulta.

Punto de extensión RN-2 (design D6): por encima de `EXPORTAR_LIMITE_SINCRONO` registros hoy se
rechaza la exportación; si el producto define cómo entregar los archivos grandes, aquí es donde se
encolaría la generación en lugar de rechazarla.
"""

from dataclasses import dataclass
from datetime import date

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db.models import QuerySet
from django.utils import timezone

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
MENSAJE_RANGO = "La fecha inicial no puede ser posterior a la final"

# HU-042 D1/D2/D9: a qué fecha aplica el rango. Pólizas: expedición (por omisión) o inicio de
# vigencia. Clientes: fecha de alta (`creado_en` en la hora de Colombia; la importación conserva
# la del sistema anterior).
CAMPOS_FECHA = {
    "expedicion": "fecha_expedicion",
    "inicio": "fecha_inicio",
    "alta": "creado_en__date",
}
FECHAS_POR_MODULO = {"polizas": ("expedicion", "inicio"), "clientes": ("alta",)}
FECHA_POR_OMISION = "expedicion"
# D6: cómo se nombra la fecha en el archivo.
NOMBRES_FECHA = {"expedicion": "expedidas", "inicio": "inicio", "alta": "alta"}
CLAVES_RANGO = ("desde", "hasta", "fecha")


def limite_sincrono() -> int:
    return getattr(settings, "EXPORTAR_LIMITE_SINCRONO", 5000)


@dataclass
class Archivo:
    nombre: str
    contenido: bytes
    tipo: str
    registros: int


def _a_fecha(campo: str, valor) -> date | None:
    if valor is None or isinstance(valor, date):
        return valor
    try:
        return date.fromisoformat(str(valor))
    except ValueError as error:
        raise ValidationError({campo: "Fecha no válida"}) from error


@dataclass(frozen=True)
class Rango:
    """HU-042: rango de fechas de la exportación (pólizas o clientes), ambos extremos incluidos."""

    desde: date | None = None
    hasta: date | None = None
    fecha: str = FECHA_POR_OMISION

    @classmethod
    def de_filtros(cls, filtros: dict, modulo: str = "polizas") -> "Rango":
        permitidas = FECHAS_POR_MODULO[modulo]
        fecha = filtros.get("fecha") or permitidas[0]
        if fecha not in permitidas:
            raise ValidationError({"fecha": "Fecha de rango desconocida"})
        desde = _a_fecha("desde", filtros.get("desde"))
        hasta = _a_fecha("hasta", filtros.get("hasta"))
        if desde and hasta and desde > hasta:
            raise ValidationError({"desde": MENSAJE_RANGO})  # D3: 422
        return cls(desde, hasta, fecha)

    @property
    def activo(self) -> bool:
        return self.desde is not None or self.hasta is not None

    def aplicar(self, consulta: QuerySet) -> QuerySet:
        campo = CAMPOS_FECHA[self.fecha]
        if self.desde:
            consulta = consulta.filter(**{f"{campo}__gte": self.desde})
        if self.hasta:
            consulta = consulta.filter(**{f"{campo}__lte": self.hasta})
        return consulta

    def como_filtros(self) -> dict:
        """El rango como queda en la auditoría (fechas ISO); vacío si no hay rango."""
        if not self.activo:
            return {}
        filtros = {"fecha": self.fecha}
        if self.desde:
            filtros["desde"] = self.desde.isoformat()
        if self.hasta:
            filtros["hasta"] = self.hasta.isoformat()
        return filtros

    def sufijo(self) -> str:
        """D6: `expedidas-2026-11-01-a-2026-11-30`, `inicio-desde-…` o `expedidas-hasta-…`."""
        nombre = NOMBRES_FECHA[self.fecha]
        if self.desde and self.hasta:
            return f"{nombre}-{self.desde.isoformat()}-a-{self.hasta.isoformat()}"
        if self.desde:
            return f"{nombre}-desde-{self.desde.isoformat()}"
        return f"{nombre}-hasta-{self.hasta.isoformat()}"


SIN_RANGO = Rango()


def nombre_archivo(modulo: str, formato: str, rango: Rango = SIN_RANGO) -> str:
    """CA-3: `<modulo>-<AAAA-MM-DD>.<formato>` con la fecha de hoy en Colombia.

    HU-042 D6: con un rango de fechas, el rango reemplaza a la fecha de hoy.
    """
    if rango.activo:
        return f"{modulo}-{rango.sufijo()}.{formato}"
    return f"{modulo}-{polizas.hoy().isoformat()}.{formato}"


def separar_rango(modulo: str, ids, filtros: dict) -> tuple[Rango, dict]:
    """Saca el rango de los filtros: sólo aplica sin selección (HU-042 D1)."""
    resto = {k: v for k, v in filtros.items() if k not in CLAVES_RANGO}
    if ids:
        return SIN_RANGO, resto
    return Rango.de_filtros(filtros, modulo), resto


def _filtrar_por_ids(queryset: QuerySet, ids) -> QuerySet:
    return queryset.filter(pk__in=list(dict.fromkeys(ids)))


def _consulta_polizas(usuario, ids, filtros: dict, rango: Rango = SIN_RANGO) -> QuerySet:
    if ids:
        base = _filtrar_por_ids(polizas.polizas_visibles(usuario), ids)
    else:
        base = rango.aplicar(polizas.polizas_filtradas(usuario, polizas.Filtros(**filtros)))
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
        fila.update(_cifras(poliza))
        if con_comision:
            fila["pct_comision"] = poliza.pct_comision
            fila["valor_comision"] = poliza.valor_comision
        filas.append(fila)
    return filas


def _cifras(poliza) -> dict:
    """HU-042 D4: ramo principal y cifras de la liquidación guardada (HU-015 RN-3)."""
    return {
        "ramo_principal": poliza.ramo.ramo_principal.nombre,
        "fecha_expedicion": poliza.fecha_expedicion,
        "prima_neta": poliza.prima_neta,
        "gastos_expedicion": poliza.gastos_expedicion,
        # IVA de la prima: prima neta + IVA = prima con IVA (el de los gastos va en el total).
        "iva_prima": poliza.prima_total - poliza.prima_neta,
        "total_pagar": poliza.total_pagar,
    }


def _consulta_clientes(usuario, ids, filtros: dict, rango: Rango = SIN_RANGO) -> QuerySet:
    if ids:
        base = _filtrar_por_ids(clientes.clientes_visibles(usuario), ids)
    else:
        base = rango.aplicar(clientes.clientes_filtrados(clientes.Filtros(**filtros)))
    return base.order_by("-creado_en", "-id")


def _filas_clientes(usuario, consulta: QuerySet) -> list[dict]:
    calculados = ("polizas", "fecha_alta")
    campos = [c.clave for c in columnas("clientes", usuario) if c.clave not in calculados]
    return [
        {
            **{campo: getattr(c, campo) for campo in campos},
            "polizas": c.polizas,
            # HU-042 D9: el día de alta en Colombia, el mismo con el que filtra el rango.
            "fecha_alta": timezone.localtime(c.creado_en).date(),
        }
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
    rango, filtros = separar_rango(modulo, ids, filtros)

    consulta = CONSULTAS[modulo](usuario, ids, filtros, rango)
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
    archivo = Archivo(
        nombre_archivo(modulo, formato, rango), contenido, FORMATOS[formato], len(filas)
    )

    registrar_evento(
        usuario,
        Bitacora.Accion.EXPORTAR,
        "exportacion",
        modulo,
        resumen=f"Exportó {_plural(archivo.registros, modulo)} a {formato.upper()}",
        datos={
            "modulo": modulo,
            "formato": formato,
            "filtros": {} if ids else {**filtros, **rango.como_filtros()},
            "ids": list(dict.fromkeys(ids)) if ids else None,
            "registros": archivo.registros,
            "columnas": [c.titulo for c in cols],
            "archivo": archivo.nombre,
        },
    )
    return archivo
