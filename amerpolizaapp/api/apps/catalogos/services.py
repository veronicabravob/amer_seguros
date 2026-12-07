"""Lógica de negocio de los catálogos: aseguradoras (HU-004) y ramos (HU-005).

Los endpoints sólo validan la forma de la entrada y llaman a estas funciones. Toda consulta
parte de `_aseguradoras_de(usuario)`: es el punto donde se filtrará por agencia cuando exista
(design.md D7).
"""

from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Count, Prefetch, Q, QuerySet, Value
from django.db.models.functions import Replace

from apps.core.busqueda import normalizar
from apps.core.excepciones import ReglaDeNegocio
from apps.core.models import Bitacora
from apps.core.services import guardar, registrar_evento
from apps.usuarios.permisos import puede

from .models import Aseguradora, ComisionRamo, Ramo, RamoPrincipal
from .nit import normalizar_nit, solo_digitos

MENSAJE_NIT_DUPLICADO = "Ya existe una aseguradora con este NIT"
MENSAJE_OBLIGATORIO = "Este campo es obligatorio"


# --- puntos de extensión ------------------------------------------------------------------


def contar_polizas_vigentes(aseguradora: Aseguradora) -> int:
    """Pólizas en vigor que referencian a la aseguradora (CA-6, HU-012 design D6)."""
    from apps.polizas.models import Poliza

    return Poliza.objects.filter(aseguradora=aseguradora).en_vigor().count()


def _anotar_ramos(consulta: QuerySet) -> QuerySet:
    """Conteo de ramos asociados que muestra el listado (HU-005 design.md D9)."""
    return consulta.annotate(ramos=Count("comisiones_ramo__ramo", distinct=True))


# --- consultas ------------------------------------------------------------------------------


def _aseguradoras_de(usuario) -> QuerySet:
    """Aseguradoras visibles para el usuario. Hoy, todas: hay una sola agencia (D7)."""
    return _anotar_ramos(Aseguradora.objects.all())


def listar_aseguradoras(usuario, q: str | None = None, activa: bool | None = None) -> QuerySet:
    """Listado con búsqueda por nombre o NIT (CA-5) y filtro por estado (RN-3)."""
    consulta = _aseguradoras_de(usuario)
    if activa is not None:
        consulta = consulta.filter(activa=activa)
    texto = (q or "").strip()
    if texto:
        filtro = Q(nombre__icontains=texto) | Q(nit__icontains=texto)
        digitos = solo_digitos(texto)
        if digitos:
            # `860026` encuentra `860.026.182-5`: se compara contra el NIT sin puntos ni guion.
            consulta = consulta.annotate(
                nit_digitos=Replace(Replace("nit", Value("."), Value("")), Value("-"), Value(""))
            )
            filtro |= Q(nit_digitos__contains=digitos)
        consulta = consulta.filter(filtro)
    return consulta


def obtener_aseguradora(usuario, aseguradora_id: int) -> Aseguradora:
    """La aseguradora o `Aseguradora.DoesNotExist` (el API responde 404)."""
    return _aseguradoras_de(usuario).get(pk=aseguradora_id)


# --- escritura ------------------------------------------------------------------------------


def _nit_valido_y_unico(nit: str, excluir_id: int | None = None) -> str:
    if not (nit or "").strip():
        raise ValidationError({"nit": [MENSAJE_OBLIGATORIO]})
    try:
        normalizado = normalizar_nit(nit)
    except ValidationError as error:
        raise ValidationError({"nit": error.messages}) from error
    repetidas = Aseguradora.objects.filter(nit=normalizado)
    if excluir_id is not None:
        repetidas = repetidas.exclude(pk=excluir_id)
    if repetidas.exists():
        raise ReglaDeNegocio("nit_duplicado", MENSAJE_NIT_DUPLICADO, campo="nit")
    return normalizado


def _aplicar(aseguradora: Aseguradora, datos: dict) -> None:
    if datos.get("gira_neto") is None:  # HU-035 D9: si no viene, no cambia.
        datos.pop("gira_neto", None)
    for campo, valor in datos.items():
        setattr(aseguradora, campo, valor.strip() if isinstance(valor, str) else valor)


def crear_aseguradora(usuario, datos: dict) -> Aseguradora:
    """Alta (CA-1): queda activa. NIT normalizado y único (RN-1, CA-2)."""
    datos = dict(datos)
    datos["nit"] = _nit_valido_y_unico(datos.get("nit", ""))
    aseguradora = Aseguradora(activa=True)
    _aplicar(aseguradora, datos)
    guardar(aseguradora, usuario)
    registrar_evento(
        usuario,
        Bitacora.Accion.CREAR,
        aseguradora,
        resumen=f"Creó la aseguradora {aseguradora.nombre}",
    )
    return obtener_aseguradora(usuario, aseguradora.pk)


def actualizar_aseguradora(usuario, aseguradora_id: int, datos: dict) -> Aseguradora:
    """Edición con las mismas reglas del alta. No cambia `activa`."""
    aseguradora = obtener_aseguradora(usuario, aseguradora_id)
    datos = dict(datos)
    datos.pop("activa", None)
    datos["nit"] = _nit_valido_y_unico(datos.get("nit", ""), excluir_id=aseguradora.pk)
    _aplicar(aseguradora, datos)
    guardar(aseguradora, usuario)
    registrar_evento(
        usuario,
        Bitacora.Accion.EDITAR,
        aseguradora,
        resumen=f"Editó la aseguradora {aseguradora.nombre}",
    )
    return obtener_aseguradora(usuario, aseguradora.pk)


def cambiar_estado(usuario, aseguradora_id: int, activa: bool) -> Aseguradora:
    """Activa o inactiva. No inactiva si hay pólizas vigentes (CA-6)."""
    aseguradora = obtener_aseguradora(usuario, aseguradora_id)
    if not activa:
        vigentes = contar_polizas_vigentes(aseguradora)
        if vigentes > 0:
            if vigentes == 1:
                plural = "póliza vigente la referencia"
            else:
                plural = "pólizas vigentes la referencian"
            raise ReglaDeNegocio(
                "aseguradora_con_polizas_vigentes",
                f"No se puede inactivar la aseguradora: {vigentes} {plural}",
                campo="activa",
            )
    if aseguradora.activa != activa:
        aseguradora.activa = activa
        guardar(aseguradora, usuario)
        registrar_evento(
            usuario,
            Bitacora.Accion.CAMBIAR_ESTADO,
            aseguradora,
            resumen=f"{'Activó' if activa else 'Inactivó'} la aseguradora {aseguradora.nombre}",
            datos={"activa": activa},
        )
    return obtener_aseguradora(usuario, aseguradora.pk)


# === Ramos (HU-005) =========================================================================

MENSAJE_RAMO_DUPLICADO = "Ya existe un ramo con este ramo principal y subramo"
MENSAJE_ASEGURADORA_REPETIDA = "Una aseguradora no puede aparecer dos veces en el mismo ramo"


def contar_polizas_del_ramo(ramo: Ramo) -> int:
    """Pólizas asociadas al ramo, en cualquier estado (RN-3 de HU-005, HU-012 design D6)."""
    from apps.polizas.models import Poliza

    return Poliza.objects.filter(ramo=ramo).count()


def _ramos_de(usuario) -> QuerySet:
    """Ramos visibles para el usuario (una sola agencia, ver HU-004 D7), con sus comisiones."""
    comisiones = ComisionRamo.objects.select_related("aseguradora")
    return Ramo.objects.select_related("ramo_principal").prefetch_related(
        Prefetch("comisiones", queryset=comisiones)
    )


def listar_ramos(usuario, q: str | None = None, activo: bool | None = None) -> QuerySet:
    """Listado con búsqueda por subramo, ramo principal o aseguradora asociada (CA-5)."""
    consulta = _ramos_de(usuario)
    if activo is not None:
        consulta = consulta.filter(activo=activo)
    texto = (q or "").strip()
    if texto:
        coincide = Ramo.objects.filter(
            Q(subramo__icontains=texto)
            | Q(ramo_principal__nombre__icontains=texto)
            | Q(ramo_principal__nombre_normalizado__contains=normalizar(texto))
            | Q(comisiones__aseguradora__nombre__icontains=texto)
        ).values("pk")
        # Por subconsulta y no con `distinct()`: un ramo con dos aseguradoras que coinciden
        # sale una sola vez y el `prefetch` no se repite.
        consulta = consulta.filter(pk__in=coincide)
    return consulta


def obtener_ramo(usuario, ramo_id: int) -> Ramo:
    """El ramo o `Ramo.DoesNotExist` (el API responde 404)."""
    return _ramos_de(usuario).get(pk=ramo_id)


def comision_aplicable(ramo: Ramo, aseguradora: Aseguradora) -> Decimal | None:
    """% de comisión que paga `aseguradora` por `ramo`, o `None` si no está asociada.

    Es la función que consume el cálculo de la póliza (HU-015, design.md D5).
    """
    return (
        ComisionRamo.objects.filter(ramo=ramo, aseguradora=aseguradora)
        .values_list("pct", flat=True)
        .first()
    )


def _ramo_principal(datos: dict, actual: RamoPrincipal | None = None) -> RamoPrincipal:
    """El ramo principal elegido, por `ramo_principal_id` o por su nombre (`ramo_principal`).

    D13: tiene que existir y estar activo; el que el ramo ya tenía se conserva aunque después se
    haya inactivado (igual que las aseguradoras de sus comisiones). Errores → 422 en el campo
    `ramo_principal`, el que pinta el formulario.
    """
    linea_id = datos.pop("ramo_principal_id", None)
    nombre = (datos.pop("ramo_principal", None) or "").strip()
    if linea_id is not None:
        linea = RamoPrincipal.objects.filter(pk=linea_id).first()
    elif nombre:
        linea = RamoPrincipal.objects.filter(nombre_normalizado=normalizar(nombre)).first()
    else:
        raise ValidationError({"ramo_principal": [MENSAJE_OBLIGATORIO]})
    if linea is None:
        raise ValidationError({"ramo_principal": ["El ramo principal seleccionado no existe"]})
    if not linea.activo and (actual is None or actual.pk != linea.pk):
        raise ValidationError(
            {"ramo_principal": [f"El ramo principal {linea.nombre} está inactivo"]}
        )
    return linea


def _ramo_unico(ramo: Ramo) -> None:
    repetidos = Ramo.objects.filter(
        ramo_principal_id=ramo.ramo_principal_id, subramo__iexact=ramo.subramo
    )
    if ramo.pk is not None:
        repetidos = repetidos.exclude(pk=ramo.pk)
    if ramo.subramo and repetidos.exists():
        raise ReglaDeNegocio("ramo_duplicado", MENSAJE_RAMO_DUPLICADO, campo="subramo")


def _error_de_comisiones(mensaje: str) -> ValidationError:
    return ValidationError({"comisiones": [mensaje]})


def _reemplazar_comisiones(ramo: Ramo, comisiones: list[dict], previas: set[int]) -> None:
    """Reemplaza las comisiones del ramo por `comisiones`, en ese orden (design.md D3).

    `previas` son las aseguradoras que el ramo ya tenía: ésas se pueden conservar aunque
    después se hayan inactivado; una aseguradora nueva tiene que estar activa.
    """
    ids = [c["aseguradora_id"] for c in comisiones]
    if len(ids) != len(set(ids)):
        raise ReglaDeNegocio(
            "aseguradora_repetida", MENSAJE_ASEGURADORA_REPETIDA, campo="comisiones"
        )
    aseguradoras = Aseguradora.objects.in_bulk(ids)
    for aseguradora_id in ids:
        aseguradora = aseguradoras.get(aseguradora_id)
        if aseguradora is None:
            raise _error_de_comisiones("La aseguradora seleccionada no existe")
        if not aseguradora.activa and aseguradora_id not in previas:
            raise _error_de_comisiones(f"La aseguradora {aseguradora.nombre} está inactiva")

    ramo.comisiones.all().delete()
    for orden, datos in enumerate(comisiones):
        comision = ComisionRamo(
            ramo=ramo,
            aseguradora=aseguradoras[datos["aseguradora_id"]],
            pct=datos["pct"],
            gastos_defecto=datos.get("gastos_defecto", Decimal("0.00")),
            orden=orden,
        )
        try:
            comision.full_clean()
        except ValidationError as error:
            mensajes = [m for lista in error.message_dict.values() for m in lista]
            raise _error_de_comisiones(mensajes[0]) from error
        comision.save()


def _comisiones_de(usuario, comisiones: list[dict], guardadas: dict[int, ComisionRamo]) -> list:
    """HU-049 D5: sólo quien tiene `comisiones.ver` fija el porcentaje y los gastos.

    Para los demás se ignoran los recibidos: una aseguradora que el ramo ya tenía conserva los
    suyos y una nueva queda en 0. Con `comisiones.ver` el porcentaje es obligatorio.
    """
    if puede(usuario, "comisiones.ver"):
        if any(c.get("pct") is None for c in comisiones):
            raise _error_de_comisiones("El porcentaje de comisión es obligatorio")
        return comisiones
    cero = Decimal("0.00")
    resultado = []
    for comision in comisiones:
        previa = guardadas.get(comision["aseguradora_id"])
        resultado.append(
            {
                "aseguradora_id": comision["aseguradora_id"],
                "pct": previa.pct if previa else cero,
                "gastos_defecto": previa.gastos_defecto if previa else cero,
            }
        )
    return resultado


@transaction.atomic
def crear_ramo(usuario, datos: dict) -> Ramo:
    """Alta (CA-1) con sus comisiones (CA-2); combinación única (CA-3)."""
    datos = dict(datos)
    comisiones = _comisiones_de(usuario, datos.pop("comisiones", []), guardadas={})
    ramo = Ramo(activo=True, ramo_principal=_ramo_principal(datos))
    _aplicar(ramo, datos)
    _ramo_unico(ramo)
    guardar(ramo, usuario)
    _reemplazar_comisiones(ramo, comisiones, previas=set())
    registrar_evento(
        usuario,
        Bitacora.Accion.CREAR,
        ramo,
        resumen=f"Creó el ramo {ramo}",
        datos={"comisiones": comisiones},
    )
    return obtener_ramo(usuario, ramo.pk)


@transaction.atomic
def actualizar_ramo(usuario, ramo_id: int, datos: dict) -> Ramo:
    """Edición: mismas reglas del alta; la lista de comisiones reemplaza a la anterior."""
    ramo = obtener_ramo(usuario, ramo_id)
    guardadas = {c.aseguradora_id: c for c in ramo.comisiones.all()}
    previas = set(guardadas)
    datos = dict(datos)
    comisiones = _comisiones_de(usuario, datos.pop("comisiones", []), guardadas)
    datos.pop("activo", None)
    ramo.ramo_principal = _ramo_principal(datos, actual=ramo.ramo_principal)
    _aplicar(ramo, datos)
    _ramo_unico(ramo)
    guardar(ramo, usuario)
    _reemplazar_comisiones(ramo, comisiones, previas=previas)
    registrar_evento(
        usuario,
        Bitacora.Accion.EDITAR,
        ramo,
        resumen=f"Editó el ramo {ramo}",
        datos={"comisiones": comisiones},
    )
    return obtener_ramo(usuario, ramo.pk)


def cambiar_estado_ramo(usuario, ramo_id: int, activo: bool) -> Ramo:
    """Activar o inactivar: siempre permitido (es la salida de RN-3)."""
    ramo = obtener_ramo(usuario, ramo_id)
    if ramo.activo != activo:
        ramo.activo = activo
        guardar(ramo, usuario)
        registrar_evento(
            usuario,
            Bitacora.Accion.CAMBIAR_ESTADO,
            ramo,
            resumen=f"{'Activó' if activo else 'Inactivó'} el ramo {ramo}",
            datos={"activo": activo},
        )
    return obtener_ramo(usuario, ramo.pk)


@transaction.atomic
def eliminar_ramo(usuario, ramo_id: int) -> None:
    """Borra un ramo sin pólizas; con pólizas sólo se puede inactivar (RN-3)."""
    ramo = obtener_ramo(usuario, ramo_id)
    polizas = contar_polizas_del_ramo(ramo)
    if polizas > 0:
        cuantas = "1 póliza asociada" if polizas == 1 else f"{polizas} pólizas asociadas"
        raise ReglaDeNegocio(
            "ramo_con_polizas",
            f"No se puede eliminar el ramo: tiene {cuantas}. Inactívalo en su lugar.",
        )
    registrar_evento(usuario, Bitacora.Accion.ELIMINAR, ramo, resumen=f"Eliminó el ramo {ramo}")
    ramo.delete()
