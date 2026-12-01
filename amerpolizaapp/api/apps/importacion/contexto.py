"""Estado compartido de una corrida de la importación: conteos, incidencias y mapas de llaves.

- `Aviso`: lo que devuelve un mapeo puro (columna, valor, motivo, nivel).
- `Incidencia`: el aviso ubicado en su archivo, hoja y fila; es una línea del reporte.
- `Contador`: creados, actualizados, sin cambios, omitidos y con error por entidad.
- `Contexto`: lo anterior más los registros ya resueltos (aseguradoras por nombre, ramos, sedes,
  vendedores, clientes por documento, pólizas por número) que usan los pasos siguientes.
"""

import hashlib
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime

from django.core.exceptions import ValidationError
from django.db import DataError, IntegrityError, models, transaction
from django.utils import timezone

from apps.core.services import guardar

from .lector import Fila
from .models import RegistroImportado

ERROR = "error"
MENSAJE_FUERA_DE_RANGO = "Algún dato es demasiado largo o está fuera de rango: no se importa"
ADVERTENCIA = "advertencia"
INFO = "info"

ENTIDADES = (
    "aseguradoras",
    "ramos principales",
    "ramos",
    "sedes",
    "vendedores",
    "clientes",
    "polizas",
    "anexos",
)


@dataclass(frozen=True)
class Aviso:
    columna: str
    valor: object
    motivo: str
    nivel: str = ADVERTENCIA


@dataclass(frozen=True)
class Incidencia:
    entidad: str
    archivo: str
    hoja: str
    fila: int | None
    columna: str
    valor: str
    motivo: str
    nivel: str


@dataclass
class Mapeo:
    """Resultado de un mapeo puro: los valores para el modelo y los avisos de la fila."""

    valores: dict
    avisos: list[Aviso] = field(default_factory=list)
    valido: bool = True


@dataclass
class Contador:
    creados: int = 0
    actualizados: int = 0
    sin_cambios: int = 0
    omitidos: int = 0
    errores: int = 0

    def como_dict(self) -> dict:
        return dict(self.__dict__)


@dataclass
class Contexto:
    usuario: object
    aplicar: bool = False
    incidencias: list[Incidencia] = field(default_factory=list)
    contadores: dict[str, Contador] = field(
        default_factory=lambda: {e: Contador() for e in ENTIDADES}
    )
    # Columnas del origen con datos que no tienen lugar en el modelo: (archivo, hoja, columna).
    sin_lugar: Counter = field(default_factory=Counter)
    resumen_extra: dict = field(default_factory=dict)

    aseguradoras: dict = field(default_factory=dict)  # nombre normalizado → Aseguradora
    ramos: dict = field(default_factory=dict)  # (principal, subramo) normalizados → Ramo
    sede_principal: object = None
    sedes: dict = field(default_factory=dict)  # nombre normalizado → Sede
    vendedores: dict = field(default_factory=dict)  # nombre normalizado → Vendedor
    clientes: object = None  # IndiceClientes
    polizas: dict = field(default_factory=dict)  # (aseguradora_id, número origen) → [Poliza]

    # --- incidencias ----------------------------------------------------------------------

    def anotar(self, entidad: str, fila: Fila | None, aviso: Aviso) -> None:
        valor = "" if aviso.valor is None else str(aviso.valor)
        self.incidencias.append(
            Incidencia(
                entidad=entidad,
                archivo=fila.archivo if fila else "",
                hoja=fila.hoja if fila else "",
                fila=fila.numero if fila else None,
                columna=aviso.columna,
                valor=valor[:300],
                motivo=aviso.motivo,
                nivel=aviso.nivel,
            )
        )

    def anotar_todos(self, entidad: str, fila: Fila | None, avisos) -> None:
        for aviso in avisos:
            self.anotar(entidad, fila, aviso)

    def error(self, entidad: str, fila: Fila | None, columna: str, valor, motivo: str) -> None:
        self.anotar(entidad, fila, Aviso(columna, valor, motivo, ERROR))
        self.contadores[entidad].errores += 1

    def contar_sin_lugar(self, fila: Fila, columnas: dict) -> None:
        for columna in columnas:
            self.sin_lugar[(fila.archivo, fila.hoja, columna)] += 1


# --- escritura idempotente --------------------------------------------------------------------


def asignar(obj: models.Model, valores: dict, *, conservar: tuple = ()) -> list[str]:
    """Copia `valores` en `obj` y devuelve los campos que cambiaron.

    Las llaves foráneas se comparan por id. En los campos de `conservar`, un valor vacío del
    origen no borra lo que ya tiene el registro.
    """
    cambios = []
    for campo, valor in valores.items():
        if isinstance(valor, models.Model) or (valor is None and _es_llave_foranea(obj, campo)):
            actual = getattr(obj, f"{campo}_id")
            nuevo = valor.pk if valor is not None else None
            if actual != nuevo:
                setattr(obj, campo, valor)
                cambios.append(campo)
            continue
        actual = getattr(obj, campo)
        if campo in conservar and valor in ("", None) and actual not in ("", None):
            continue
        if actual != valor:
            setattr(obj, campo, valor)
            cambios.append(campo)
    return cambios


def _es_llave_foranea(obj, campo: str) -> bool:
    try:
        return obj._meta.get_field(campo).is_relation
    except Exception:
        return False


def persistir(
    ctx: Contexto,
    entidad: str,
    fila: Fila | None,
    obj: models.Model,
    cambios: list[str],
    *,
    excluir_validacion: tuple = (),
) -> bool:
    """Valida los campos y guarda si es nuevo o cambió. Cuenta el resultado.

    Valida con `clean_fields` (longitudes, opciones, rangos) y no con `full_clean`: las reglas
    de `clean()` del alta en pantalla (p. ej. expedición no posterior al inicio) no aplican a la
    historia que ya existe; quien llama las reporta como advertencias. Un error deja la fila sin
    importar (`False`) y no aborta la corrida.
    """
    nuevo = obj._state.adding
    contador = ctx.contadores[entidad]
    if not nuevo and not cambios:
        contador.sin_cambios += 1
        return True
    excluir = [f.name for f in obj._meta.get_fields() if getattr(f, "is_relation", False)] + list(
        excluir_validacion
    )
    try:
        obj.clean_fields(exclude=excluir)
        with transaction.atomic():
            guardar(obj, ctx.usuario, validar=False)
    except ValidationError as error:
        for campo, mensajes in error.message_dict.items():
            ctx.anotar(
                entidad,
                fila,
                Aviso(campo, getattr(obj, campo, ""), "; ".join(mensajes), ERROR),
            )
        contador.errores += 1
        if not nuevo:
            obj.refresh_from_db()
        return False
    except IntegrityError as error:
        ctx.anotar(entidad, fila, Aviso("", "", f"No se pudo guardar: {error}", ERROR))
        contador.errores += 1
        return False
    except DataError:
        # HU-048: un dato que no cabe en su columna (PostgreSQL) no aborta la corrida.
        ctx.anotar(entidad, fila, Aviso("", "", MENSAJE_FUERA_DE_RANGO, ERROR))
        contador.errores += 1
        if not nuevo:
            obj.refresh_from_db()
        return False
    if nuevo:
        contador.creados += 1
    else:
        contador.actualizados += 1
    return True


def fijar_creado_en(obj: models.Model, momento: datetime | None) -> None:
    """Conserva la fecha de creación del sistema anterior (hora de Colombia)."""
    if momento is None:
        return
    if timezone.is_naive(momento):
        momento = timezone.make_aware(momento)
    if obj.creado_en != momento:
        type(obj).objects.filter(pk=obj.pk).update(creado_en=momento)
        obj.creado_en = momento


def _largo(campo: str) -> int:
    return RegistroImportado._meta.get_field(campo).max_length


def clave_de_origen(identificador) -> str:
    """El identificador tal cual o, si no cabe en la columna (120), su comienzo más una huella.

    HU-048: el `IDENTIFICADOR` sale de una celda cruda del Excel. Recortarlo sin más podría
    juntar dos filas distintas con el mismo comienzo; con la huella (SHA-1 del texto completo)
    sigue siendo único y estable entre corridas. Lo usan todas las lecturas y escrituras.
    """
    texto = str(identificador or "")
    largo = _largo("identificador")
    if len(texto) <= largo:
        return texto
    huella = hashlib.sha1(texto.encode("utf-8")).hexdigest()[:16]  # noqa: S324 - no es seguridad
    return f"{texto[: largo - len(huella) - 1]}~{huella}"


def registrar_origen(
    fuente: str, identificador: str, fila: Fila, obj: models.Model, datos: dict
) -> None:
    """Deja (o actualiza, sólo si cambió) la procedencia de la fila (`RegistroImportado`)."""
    identificador = clave_de_origen(identificador)
    valores = {
        "entidad": obj._meta.label,
        "objeto_id": obj.pk,
        "archivo": (fila.archivo or "")[: _largo("archivo")],
        "hoja": (fila.hoja or "")[: _largo("hoja")],
        "fila": fila.numero,
        "datos": _serializable(datos),
    }
    registro = RegistroImportado.objects.filter(fuente=fuente, identificador=identificador).first()
    if registro is None:
        RegistroImportado.objects.create(fuente=fuente, identificador=identificador, **valores)
        return
    if any(getattr(registro, k) != v for k, v in valores.items()):
        for k, v in valores.items():
            setattr(registro, k, v)
        registro.save()


def _serializable(datos: dict) -> dict:
    """JSON estable: fechas y decimales como texto (así una segunda corrida compara igual)."""
    resultado = {}
    for clave, valor in datos.items():
        if isinstance(valor, dict):
            resultado[clave] = _serializable(valor)
        elif isinstance(valor, datetime):
            resultado[clave] = valor.strftime("%Y-%m-%d %H:%M:%S").removesuffix(" 00:00:00")
        elif hasattr(valor, "isoformat"):
            resultado[clave] = valor.isoformat()
        elif isinstance(valor, int | str | bool) or valor is None:
            resultado[clave] = valor
        else:
            resultado[clave] = str(valor)
    return resultado


def objeto_de_origen(fuente: str, identificador: str, modelo):
    """El registro al que fue a parar una fila en una corrida anterior, si sigue existiendo."""
    registro = RegistroImportado.objects.filter(
        fuente=fuente, identificador=clave_de_origen(identificador)
    ).first()
    if registro is None:
        return None
    return modelo.objects.filter(pk=registro.objeto_id).first()
