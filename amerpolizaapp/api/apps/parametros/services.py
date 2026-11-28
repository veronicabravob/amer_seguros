"""Servicio común de los cuatro catálogos simples (HU-006, design D5).

Cada función recibe la clase del modelo (`Cobertura`, `MotivoPoliza`, `EstadoSiniestro`,
`TipoAfiliacion` y, desde HU-005 D13, `catalogos.RamoPrincipal`): las reglas son las mismas y
sólo cambian los campos propios.
"""

from django.db import transaction
from django.db.models import QuerySet

from apps.core.busqueda import buscar, normalizar
from apps.core.excepciones import ReglaDeNegocio
from apps.core.models import Bitacora
from apps.core.services import guardar, registrar_evento

from .models import CatalogoSimple, MotivoPoliza
from .usos import contar_usos

Modelo = type[CatalogoSimple]


def _campos(modelo: Modelo) -> tuple[str, ...]:
    return ("nombre", *modelo.CAMPOS_PROPIOS)


def _foto(elemento: CatalogoSimple) -> dict:
    return {campo: getattr(elemento, campo) for campo in (*_campos(type(elemento)), "activo")}


def _etiqueta(elemento: CatalogoSimple) -> str:
    return f"{elemento._meta.verbose_name} {elemento.nombre}"


def listar(
    modelo: Modelo,
    q: str | None = None,
    activo: bool | None = None,
    accion: str | None = None,
) -> QuerySet:
    """Elementos por nombre; filtra por texto (sin mayúsculas ni acentos) y por estado.

    `accion` sólo aplica a `MotivoPoliza` (CA-4): `cancelacion`, `no_renovacion` o `anexo`.
    """
    elementos = buscar(modelo.anotar_listado(modelo.objects.all()), q, "nombre_normalizado")
    if activo is not None:
        elementos = elementos.filter(activo=activo)
    if accion is not None:
        if modelo is not MotivoPoliza or accion not in MotivoPoliza.Accion.values:
            raise ReglaDeNegocio("accion_invalida", "Acción desconocida", "accion")
        elementos = elementos.filter(**{accion: True})
    return elementos.order_by("nombre")


def _verificar_nombre_libre(modelo: Modelo, nombre: str, excluir_id: int | None = None) -> None:
    normalizado = normalizar(nombre)
    if not normalizado:
        return  # el nombre vacío lo rechaza la validación del modelo con su propio mensaje
    repetidos = modelo.objects.filter(nombre_normalizado=normalizado)
    if excluir_id is not None:
        repetidos = repetidos.exclude(pk=excluir_id)
    if repetidos.exists():
        raise ReglaDeNegocio(
            "nombre_duplicado",
            f"Ya existe {modelo.articulo} {modelo._meta.verbose_name} con ese nombre",
            "nombre",
        )


@transaction.atomic
def crear(modelo: Modelo, usuario, datos: dict) -> CatalogoSimple:
    """Alta de un elemento activo. Nombre repetido → 409; formato inválido → 422."""
    _verificar_nombre_libre(modelo, datos.get("nombre", ""))
    elemento = modelo(**{campo: datos[campo] for campo in _campos(modelo) if campo in datos})
    guardar(elemento, usuario)
    registrar_evento(
        usuario, Bitacora.Accion.CREAR, elemento, resumen=f"Creó {_etiqueta(elemento)}"
    )
    return elemento


@transaction.atomic
def editar(modelo: Modelo, usuario, elemento_id: int, datos: dict) -> CatalogoSimple:
    """Corrige el nombre y los campos propios (D3). No cambia el estado activo."""
    elemento = modelo.objects.select_for_update().get(pk=elemento_id)
    _verificar_nombre_libre(modelo, datos.get("nombre", ""), excluir_id=elemento.pk)
    antes = _foto(elemento)
    for campo in _campos(modelo):
        if campo in datos:
            setattr(elemento, campo, datos[campo])
    guardar(elemento, usuario)
    registrar_evento(
        usuario,
        Bitacora.Accion.EDITAR,
        elemento,
        resumen=f"Editó {_etiqueta(elemento)}",
        datos={"antes": antes, "despues": _foto(elemento)},
    )
    return elemento


@transaction.atomic
def cambiar_estado(modelo: Modelo, usuario, elemento_id: int, activo: bool) -> CatalogoSimple:
    """Activa o inactiva el elemento (RN-3). Idempotente."""
    elemento = modelo.objects.select_for_update().get(pk=elemento_id)
    if elemento.activo != activo:
        elemento.activo = activo
        guardar(elemento, usuario, validar=False)
        verbo = "Activó" if activo else "Inactivó"
        registrar_evento(
            usuario,
            Bitacora.Accion.CAMBIAR_ESTADO,
            elemento,
            resumen=f"{verbo} {_etiqueta(elemento)}",
        )
    return elemento


@transaction.atomic
def eliminar(modelo: Modelo, usuario, elemento_id: int) -> None:
    """Borra el elemento si ningún registro lo usa; si no, hay que inactivarlo (RN-3)."""
    elemento = modelo.objects.select_for_update().get(pk=elemento_id)
    usos = contar_usos(elemento)
    if usos:
        registros = "registro" if usos == 1 else "registros"
        raise ReglaDeNegocio(
            "en_uso",
            f"No se puede eliminar: está en uso en {usos} {registros}. Inactívalo en su lugar.",
        )
    registrar_evento(
        usuario, Bitacora.Accion.ELIMINAR, elemento, resumen=f"Eliminó {_etiqueta(elemento)}"
    )
    elemento.delete()
