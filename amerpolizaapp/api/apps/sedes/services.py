"""Lógica de negocio de las sedes (HU-007).

- RN-1: exactamente una sede principal cuando hay al menos una (design D2).
- RN-2: nombre único sin mayúsculas, acentos ni espacios sobrantes.
- RN-3: el conteo de usuarios se calcula (design D3).
"""

from django.db import transaction
from django.db.models import Count, IntegerField, OuterRef, QuerySet, Subquery, Value
from django.db.models.functions import Coalesce

from apps.core.busqueda import buscar, normalizar
from apps.core.excepciones import ReglaDeNegocio
from apps.core.models import Bitacora
from apps.core.services import guardar, registrar_evento
from apps.usuarios.models import Usuario

from .models import Sede

CAMPOS_EDITABLES = ("nombre", "correo", "telefono", "direccion", "ciudad")


# --- conteo de usuarios (D3) ---------------------------------------------------------------
#
# Desde HU-019 `Usuario.sede` es llave foránea: el conteo y el borrado protegido usan la
# relación, y renombrar una sede ya no toca a los usuarios.


def contar_usuarios(sede: Sede) -> int:
    """Usuarios asignados a la sede, activos o no (calculado, nunca almacenado)."""
    return Usuario.objects.filter(sede=sede).count()


def _anotar_usuarios(queryset: QuerySet) -> QuerySet:
    # Subconsulta y no `Count` con JOIN: así el conteo no se multiplica si el queryset ya
    # trae otras uniones.
    conteo = (
        Usuario.objects.filter(sede=OuterRef("pk"))
        .order_by()
        .values("sede")
        .annotate(total=Count("pk"))
        .values("total")
    )
    return queryset.annotate(
        usuarios=Coalesce(Subquery(conteo, output_field=IntegerField()), Value(0))
    )


def contar_polizas(sede: Sede) -> int:
    """Pólizas registradas en la sede, en cualquier estado (HU-012 design D6)."""
    from apps.polizas.models import Poliza

    return Poliza.objects.filter(sede=sede).count()


# --- consultas ------------------------------------------------------------------------------


def listar_sedes(q: str | None = None) -> QuerySet:
    """Sedes con su conteo de usuarios, la principal primero, filtradas por nombre o ciudad."""
    sedes = buscar(Sede.objects.all(), q, "nombre_normalizado", "ciudad_normalizada")
    return _anotar_usuarios(sedes).order_by("-es_principal", "nombre")


def obtener_sede(sede_id: int) -> Sede:
    """La sede con su conteo anotado; `Sede.DoesNotExist` se traduce a 404."""
    return _anotar_usuarios(Sede.objects.filter(pk=sede_id)).get()


# --- escrituras -----------------------------------------------------------------------------


def _verificar_nombre_libre(nombre: str, excluir_id: int | None = None) -> None:
    repetidas = Sede.objects.filter(nombre_normalizado=normalizar(nombre))
    if excluir_id is not None:
        repetidas = repetidas.exclude(pk=excluir_id)
    if repetidas.exists():
        raise ReglaDeNegocio("nombre_duplicado", "Ya existe una sede con ese nombre", "nombre")


def _quitar_principal(excepto_id: int | None = None) -> None:
    anteriores = Sede.objects.filter(es_principal=True)
    if excepto_id is not None:
        anteriores = anteriores.exclude(pk=excepto_id)
    anteriores.update(es_principal=False)


@transaction.atomic
def crear_sede(usuario, datos: dict) -> Sede:
    """Alta de sede. La primera sede queda principal; marcar principal traslada la marca."""
    _verificar_nombre_libre(datos.get("nombre", ""))
    sede = Sede(**{campo: datos.get(campo, "") for campo in CAMPOS_EDITABLES})
    sede.es_principal = bool(datos.get("es_principal")) or not Sede.objects.exists()
    if sede.es_principal:
        _quitar_principal()
    guardar(sede, usuario)
    registrar_evento(usuario, Bitacora.Accion.CREAR, sede, resumen=f"Creó la sede {sede.nombre}")
    return obtener_sede(sede.pk)


@transaction.atomic
def editar_sede(usuario, sede_id: int, datos: dict) -> Sede:
    """Edita la sede. No se puede desmarcar la principal: hay que marcar otra (RN-1)."""
    sede = Sede.objects.select_for_update().get(pk=sede_id)
    _verificar_nombre_libre(datos.get("nombre", ""), excluir_id=sede.pk)
    quiere_principal = bool(datos.get("es_principal"))
    if sede.es_principal and not quiere_principal:
        raise ReglaDeNegocio(
            "sede_principal_requerida",
            "Marca otra sede como principal antes de desmarcar ésta",
            "es_principal",
        )

    antes = {campo: getattr(sede, campo) for campo in CAMPOS_EDITABLES}
    for campo in CAMPOS_EDITABLES:
        setattr(sede, campo, datos.get(campo, ""))
    sede.es_principal = quiere_principal
    if quiere_principal:
        _quitar_principal(excepto_id=sede.pk)
    guardar(sede, usuario)

    registrar_evento(
        usuario,
        Bitacora.Accion.EDITAR,
        sede,
        resumen=f"Editó la sede {sede.nombre}",
        datos={"antes": antes, "despues": {c: getattr(sede, c) for c in CAMPOS_EDITABLES}},
    )
    return obtener_sede(sede.pk)


@transaction.atomic
def marcar_principal(usuario, sede_id: int) -> Sede:
    """Marca la sede como principal y desmarca la anterior. Idempotente."""
    sede = Sede.objects.select_for_update().get(pk=sede_id)
    if not sede.es_principal:
        _quitar_principal(excepto_id=sede.pk)
        sede.es_principal = True
        guardar(sede, usuario, validar=False)
        registrar_evento(
            usuario,
            Bitacora.Accion.CAMBIAR_ESTADO,
            sede,
            resumen=f"Marcó la sede {sede.nombre} como principal",
        )
    return obtener_sede(sede.pk)


@transaction.atomic
def eliminar_sede(usuario, sede_id: int) -> None:
    """Borra la sede si no tiene usuarios ni pólizas y no deja al sistema sin principal.

    CA-4 y RN-1 de HU-007; las pólizas, desde HU-012 (design D6).
    """
    sede = Sede.objects.select_for_update().get(pk=sede_id)
    usuarios = contar_usuarios(sede)
    if usuarios:
        plural = "usuario asignado" if usuarios == 1 else "usuarios asignados"
        raise ReglaDeNegocio(
            "sede_con_usuarios",
            f"La sede tiene {usuarios} {plural}: reasígnalos antes de eliminarla",
        )
    polizas = contar_polizas(sede)
    if polizas:
        plural = "póliza registrada" if polizas == 1 else "pólizas registradas"
        raise ReglaDeNegocio(
            "sede_con_polizas",
            f"La sede tiene {polizas} {plural}: no se puede eliminar",
        )
    if sede.es_principal and Sede.objects.exclude(pk=sede.pk).exists():
        raise ReglaDeNegocio(
            "sede_principal",
            "Marca otra sede como principal antes de eliminar ésta",
        )
    registrar_evento(
        usuario,
        Bitacora.Accion.ELIMINAR,
        sede,
        resumen=f"Eliminó la sede {sede.nombre}",
    )
    sede.delete()
