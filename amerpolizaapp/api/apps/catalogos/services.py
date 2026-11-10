"""Lógica de negocio de los catálogos (HU-004).

Los endpoints sólo validan la forma de la entrada y llaman a estas funciones. Toda consulta
parte de `_aseguradoras_de(usuario)`: es el punto donde se filtrará por agencia cuando exista
(design.md D7).
"""

from django.core.exceptions import ValidationError
from django.db.models import IntegerField, Q, QuerySet, Value
from django.db.models.functions import Replace

from apps.core.excepciones import ReglaDeNegocio
from apps.core.models import Bitacora
from apps.core.services import guardar, registrar_evento

from .models import Aseguradora
from .nit import normalizar_nit, solo_digitos

MENSAJE_NIT_DUPLICADO = "Ya existe una aseguradora con este NIT"
MENSAJE_OBLIGATORIO = "Este campo es obligatorio"


# --- puntos de extensión ------------------------------------------------------------------


def contar_polizas_vigentes(aseguradora: Aseguradora) -> int:
    """Pólizas vigentes que referencian a la aseguradora (CA-6).

    Punto de extensión (design.md D6): las pólizas llegan con HU-014, que reemplazará este
    cuerpo por la consulta real. Hasta entonces no hay pólizas y devuelve 0.
    """
    return 0


def _anotar_ramos(consulta: QuerySet) -> QuerySet:
    """Conteo de ramos asociados que muestra el listado (0 hasta que exista HU-005)."""
    return consulta.annotate(ramos=Value(0, output_field=IntegerField()))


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
