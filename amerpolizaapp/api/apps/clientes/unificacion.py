"""Unificar clientes duplicados y sugerir los que parecen repetidos (HU-040).

`unificar(conservar_id, absorber_ids, usuario, documento=None, aplicar=False)`:

1. Valida que se puedan unir sin perder datos (`Rechazo` si no): mismo tipo de cliente, mismo
   nombre (limpio, sin mayúsculas ni acentos) y documentos compatibles — iguales, uno vacío, uno
   que no es una cédula plausible (p. ej. el teléfono) o con un error de digitación. Dos
   documentos válidos distintos (o dos NIT distintos) no se unen nunca.
2. Mueve al que se conserva **todas** las relaciones de los absorbidos: cada llave foránea a
   `Cliente` (`Cliente._meta.related_objects`: pólizas como tomador y como asegurado, archivos,
   notificaciones y cualquiera que se agregue después) y la procedencia de la importación
   (`RegistroImportado.objeto_id`), para que una nueva importación caiga en el que se conserva.
3. Completa los campos vacíos del que se conserva con los de los absorbidos, sin sobrescribir.
   Lo distinto que no cabe (otro teléfono, otro correo, el documento descartado…) queda en las
   observaciones: nada se pierde.
4. Deja constancia en la bitácora (editar en el que se conserva y eliminar en cada absorbido) y
   **borra** los absorbidos. Como todas sus relaciones ya se movieron, nada protegido lo impide;
   si aun así falla, la transacción entera se revierte (no hay estado «unificado» a medias).
5. Con `documento`, fija el documento confirmado del que se conserva.

Sin `aplicar` todo corre y se revierte (simulación). Correrlo de nuevo con absorbidos que ya no
existen sólo avisa: es seguro repetirlo.

`apps.clientes.sugerencias.sugerir()` lista los que parecen repetidos (sólo lectura).
"""

from collections import defaultdict
from dataclasses import dataclass, field

from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.forms.models import model_to_dict

from apps.core.models import Bitacora
from apps.core.services import guardar, registrar_evento

from .documentos import normalizar_documento
from .duplicados import (
    documento_plausible,
    limpiar_nombre,
    nombre_clave,
    solo_digitos,
    un_error_de_digitacion,
)
from .models import Cliente, documento_para_buscar, recortar_observaciones

ENTIDAD = "clientes.Cliente"
# Campos que no se completan desde un absorbido: identidad, auditoría y derivados.
NO_COMPLETAR = {
    "id",
    "tipo",
    "tipo_documento",
    "documento",
    "nombres",
    "apellidos",
    "razon_social",
    "estado",
    "es_borrador",
    "pais",
    "creado_en",
    "creado_por",
    "actualizado_en",
    "actualizado_por",
}
# Datos distintos que se copian a las observaciones del que se conserva.
A_OBSERVACIONES = (
    ("telefono", "Teléfono"),
    ("correo", "Correo"),
    ("direccion", "Dirección"),
    ("ciudad", "Ciudad"),
    ("fecha_nacimiento", "Fecha de nacimiento"),
    ("representante_nombre", "Representante legal"),
    ("representante_documento", "Documento del representante legal"),
)
ORDEN_ESTADO = {
    Cliente.Estado.CLIENTE: 0,
    Cliente.Estado.INACTIVO: 1,
    Cliente.Estado.PROSPECTO: 2,
}


class Rechazo(Exception):
    """No se puede unificar: el mensaje dice por qué."""


@dataclass
class Resultado:
    conservado: Cliente
    absorbidos: list[dict] = field(default_factory=list)  # foto de cada absorbido
    ausentes: list[int] = field(default_factory=list)  # ya no existen (¿ya se unificaron?)
    movidos: dict = field(default_factory=lambda: defaultdict(int))  # relación → filas
    completados: dict = field(default_factory=dict)  # campo → valor
    observaciones: list[str] = field(default_factory=list)
    documento: tuple[str, str] | None = None  # (antes, después)
    aplicado: bool = False


# --- reglas -----------------------------------------------------------------------------------


def _telefonos(*clientes: Cliente) -> list[str]:
    return [c.telefono for c in clientes if c.telefono]


def documentos_compatibles(a: Cliente, b: Cliente, documento_a: str | None = None) -> str | None:
    """`None` si los documentos de `a` (o `documento_a`) y `b` pueden ser de la misma persona;
    si no, el motivo."""
    doc_a = a.documento if documento_a is None else documento_a
    if not doc_a or not b.documento:
        return None
    if a.tipo_documento == Cliente.TipoDocumento.NIT or b.tipo_documento == "NIT":
        base_a = solo_digitos(doc_a)[:9]
        if base_a == solo_digitos(b.documento)[:9]:
            return None
        return f"NIT distintos ({doc_a} y {b.documento}): son entidades distintas"
    if documento_para_buscar(doc_a) == documento_para_buscar(b.documento):
        return None
    telefonos = _telefonos(a, b)
    if not documento_plausible(doc_a, telefonos) or not documento_plausible(b.documento, telefonos):
        return None
    if un_error_de_digitacion(doc_a, b.documento):
        return None
    return f"documentos válidos distintos ({doc_a} y {b.documento}): parecen personas distintas"


def _nombre(cliente: Cliente) -> str:
    return nombre_clave(cliente.nombres, cliente.apellidos, cliente.razon_social)


def motivo_de_rechazo(conservar: Cliente, absorbido: Cliente, documento: str | None) -> str | None:
    if absorbido.tipo != conservar.tipo and absorbido.documento:
        # Un absorbido sin documento pudo quedar con el tipo equivocado (p. ej. una empresa
        # registrada como persona con el NIT en el nombre); con documento, son distintos.
        return f"#{absorbido.pk} es {absorbido.tipo} y #{conservar.pk} es {conservar.tipo}"
    if _nombre(absorbido) != _nombre(conservar):
        return (
            f"#{absorbido.pk} se llama «{absorbido.nombre}» y #{conservar.pk} «{conservar.nombre}»:"
            " corrige el nombre antes de unificar"
        )
    motivo = documentos_compatibles(conservar, absorbido, documento)
    if motivo:
        return f"#{absorbido.pk}: {motivo}"
    return None


# --- unificar ---------------------------------------------------------------------------------


def _relaciones():
    """Cada llave foránea (o uno a uno) que apunta a `Cliente`."""
    for relacion in Cliente._meta.related_objects:
        if relacion.many_to_many:  # pragma: no cover - hoy no hay ninguna
            raise Rechazo(f"Relación muchos a muchos sin soporte: {relacion.name}")
        yield relacion.related_model, relacion.field.name


def _mover_relaciones(resultado: Resultado, conservar: Cliente, absorbido: Cliente) -> None:
    from apps.importacion.models import RegistroImportado
    from apps.polizas.models import Poliza

    for modelo, campo in _relaciones():
        filas = modelo._base_manager.filter(**{campo: absorbido})
        n = filas.update(**{campo: conservar})
        if n:
            resultado.movidos[f"{modelo._meta.verbose_name_plural} ({campo})"] += n
    # Una póliza cuyo asegurado era el otro registro queda con tomador y asegurado iguales.
    Poliza._base_manager.filter(cliente=conservar, asegurado=conservar).update(
        asegurado=None, relacion_asegurado=Poliza.Relacion.MISMA_PERSONA
    )
    n = RegistroImportado.objects.filter(entidad=ENTIDAD, objeto_id=absorbido.pk).update(
        objeto_id=conservar.pk
    )
    if n:
        resultado.movidos["procedencia de la importación"] += n


def _completar(resultado: Resultado, conservar: Cliente, absorbido: Cliente) -> None:
    for f in Cliente._meta.concrete_fields:
        if f.name in NO_COMPLETAR or not f.editable or isinstance(f, models.BooleanField):
            continue
        if not conservar.es_persona and f.name in Cliente.CAMPOS_PERSONA:
            continue
        if conservar.es_persona and f.name in Cliente.CAMPOS_REPRESENTANTE:
            continue  # HU-043 D3: una persona no tiene representante legal
        actual, otro = getattr(conservar, f.attname), getattr(absorbido, f.attname)
        if actual in ("", None) and otro not in ("", None):
            setattr(conservar, f.attname, otro)
            resultado.completados[f.name] = otro
    if absorbido.autoriza_datos and not conservar.autoriza_datos:
        conservar.autoriza_datos = True
        conservar.autoriza_datos_en = absorbido.autoriza_datos_en
        conservar.autoriza_datos_por_id = absorbido.autoriza_datos_por_id
        resultado.completados["autoriza_datos"] = True
    if ORDEN_ESTADO.get(absorbido.estado, 9) < ORDEN_ESTADO.get(conservar.estado, 9):
        conservar.estado = absorbido.estado
        resultado.completados["estado"] = absorbido.estado


def _anotar_lo_distinto(
    resultado: Resultado, conservar: Cliente, absorbido: Cliente, documento: str | None
) -> None:
    partes = []
    definitivo = documento or conservar.documento
    if absorbido.documento and documento_para_buscar(absorbido.documento) != documento_para_buscar(
        definitivo
    ):
        partes.append(f"Documento: {absorbido.tipo_documento} {absorbido.documento}")
    if absorbido.nombre != conservar.nombre:
        partes.append(f"Nombre: {absorbido.nombre}")
    for campo, etiqueta in A_OBSERVACIONES:
        otro = getattr(absorbido, campo)
        if otro not in ("", None) and otro != getattr(conservar, campo):
            partes.append(f"{etiqueta}: {otro}")
    if absorbido.observaciones and absorbido.observaciones not in conservar.observaciones:
        partes.append(f"Observaciones: {absorbido.observaciones}")
    linea = f"Unificado con el cliente #{absorbido.pk}" + (
        " — " + " · ".join(partes) if partes else ""
    )
    resultado.observaciones.append(linea)


def unificar(
    conservar_id: int,
    absorber_ids: list[int],
    usuario,
    *,
    documento: str | None = None,
    tipo_documento: str | None = None,
    aplicar: bool = False,
) -> Resultado:
    """Une `absorber_ids` en `conservar_id` (ver el docstring del módulo)."""
    if conservar_id in absorber_ids:
        raise Rechazo("El cliente que se conserva no puede estar entre los absorbidos")
    with transaction.atomic():
        conservar = Cliente.objects.select_for_update().filter(pk=conservar_id).first()
        if conservar is None:
            raise Rechazo(f"No existe el cliente #{conservar_id}")
        resultado = Resultado(conservado=conservar)
        absorbidos = []
        for pk in dict.fromkeys(absorber_ids):
            absorbido = Cliente.objects.select_for_update().filter(pk=pk).first()
            if absorbido is None:
                resultado.ausentes.append(pk)
            else:
                absorbidos.append(absorbido)

        nuevo_documento = None
        tipo = tipo_documento or conservar.tipo_documento
        if documento:
            try:
                nuevo_documento = normalizar_documento(tipo, documento)
            except ValidationError as error:
                raise Rechazo(f"Documento no válido: {'; '.join(error.messages)}") from error
        motivos = [
            m
            for a in absorbidos
            if (m := motivo_de_rechazo(conservar, a, nuevo_documento)) is not None
        ]
        if motivos:
            raise Rechazo("No se unifica: " + "; ".join(motivos))

        for absorbido in absorbidos:
            resultado.absorbidos.append(
                {"id": absorbido.pk, **model_to_dict(absorbido, exclude=["archivos"])}
            )
            _mover_relaciones(resultado, conservar, absorbido)
            _completar(resultado, conservar, absorbido)
            _anotar_lo_distinto(resultado, conservar, absorbido, nuevo_documento)
        if resultado.observaciones:
            # HU-048: sin pasar de 2000 (si no, toda edición posterior del cliente da 422); el
            # texto completo de cada absorbido queda en la bitácora (`antes`).
            conservar.observaciones = recortar_observaciones(
                "\n".join(p for p in (conservar.observaciones, *resultado.observaciones) if p)
            )
        nombre_limpio = {
            c: limpiar_nombre(getattr(conservar, c))
            for c in ("nombres", "apellidos", "razon_social")
        }
        for campo, valor in nombre_limpio.items():
            setattr(conservar, campo, valor)

        for absorbido in absorbidos:
            registrar_evento(
                usuario,
                Bitacora.Accion.ELIMINAR,
                absorbido,
                resumen=f"Unificó el cliente {absorbido.nombre} en el cliente #{conservar.pk}",
                datos={"unificado_en": conservar.pk, "antes": model_to_dict(absorbido)},
            )
            absorbido.delete()

        if nuevo_documento is not None:
            otro = (
                Cliente.objects.filter(
                    tipo_documento=tipo,
                    documento_normalizado=documento_para_buscar(nuevo_documento),
                )
                .exclude(pk=conservar.pk)
                .first()
            )
            if otro is not None:
                raise Rechazo(f"El documento {nuevo_documento} ya es del cliente #{otro.pk}")
            resultado.documento = (conservar.documento, nuevo_documento)
            conservar.documento = nuevo_documento
            conservar.tipo_documento = tipo
        guardar(conservar, usuario, validar=False)
        if absorbidos or resultado.documento:
            registrar_evento(
                usuario,
                Bitacora.Accion.EDITAR,
                conservar,
                resumen=(
                    f"Unificó en este cliente {len(absorbidos)} registro(s) duplicado(s): "
                    + ", ".join(f"#{a['id']}" for a in resultado.absorbidos)
                )
                if absorbidos
                else f"Fijó el documento {nuevo_documento}",
                datos={
                    "absorbidos": [a["id"] for a in resultado.absorbidos],
                    "movidos": dict(resultado.movidos),
                    "completados": resultado.completados,
                    "documento": resultado.documento,
                },
            )
        resultado.aplicado = aplicar
        if not aplicar:
            transaction.set_rollback(True)
    return resultado
