"""Documentos obligatorios de la póliza según su ramo principal (HU-032, design D2–D6).

- `exigidos(ramo)`: los tipos que exige la línea del ramo, en el orden de la lista fija.
- `requeridos(ramo, cliente, origen)`: por cada tipo exigido, de dónde se cumple: de la ficha del
  tomador (cédula), de la póliza anterior en una renovación (tarjeta de propiedad y cédula) o
  cargándolo con la póliza (D4, D5).
- `verificar(...)`: 422 por cada documento que falta o que no es un archivo válido, antes de
  escribir nada.
- `adjuntar(...)`: guarda los cargados y copia los heredados de la póliza anterior, con su
  evento en la actividad. Debe correr dentro de `adjuntos.atomico()` (D3).
- `verificar_otros(otros)` y `adjuntar_otros(...)` (HU-052): documentos adicionales de tipo «Otro»
  con su nombre (cámara de comercio, pagaré, factura…), tantos como se necesiten.
- `pendientes(poliza)`, `pendientes_por_poliza(polizas)` y `condicion_pendientes()`: lo que le
  falta a una póliza ya registrada, calculado y nunca guardado (D6).
"""

from collections import defaultdict
from collections.abc import Iterable

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import UploadedFile
from django.db.models import Exists, OuterRef, Q

from apps.catalogos.models import (
    DOCUMENTOS_EXIGIBLES,
    RamoPrincipal,
    TipoDocumentoPoliza,
    ordenar_documentos,
)
from apps.clientes.models import ArchivoCliente
from apps.core import adjuntos
from apps.core.models import Bitacora
from apps.core.services import guardar, registrar_evento

from .models import LARGO_DESCRIPCION_ARCHIVO, ArchivoPoliza, Poliza

TIPOS = TipoDocumentoPoliza
CEDULA = TIPOS.CEDULA
# D5: lo que una renovación toma de la póliza anterior (el vehículo y el tomador no cambian).
# HU-044 (respuesta de AMER): el contrato también, porque una renovación de cumplimiento es sobre
# el mismo contrato; se copia aunque la línea no lo exija.
HEREDABLES = (TIPOS.TARJETA_PROPIEDAD, TIPOS.CEDULA, TIPOS.CONTRATO)
SIEMPRE_HEREDADOS = (TIPOS.CONTRATO,)

CARGAR = "cargar"
DEL_CLIENTE = "cliente"
DE_POLIZA_ANTERIOR = "poliza_anterior"

MENSAJE_FALTA = "Carga {documento}: es obligatorio en el ramo {linea}"
ARTICULOS = {
    TIPOS.POLIZA: "la póliza",
    TIPOS.TARJETA_PROPIEDAD: "la tarjeta de propiedad",
    TIPOS.CONTRATO: "el contrato",
}


def campo(tipo: str) -> str:
    """Nombre del campo del archivo en el multipart y en los errores: `documento_<tipo>`."""
    return f"documento_{tipo}"


def etiqueta(tipo: str) -> str:
    return TIPOS(tipo).label


def como_dict(tipo: str) -> dict:
    return {"tipo": tipo, "etiqueta": etiqueta(tipo)}


def exigidos(ramo) -> list[str]:
    return ordenar_documentos(ramo.ramo_principal.documentos_obligatorios)


def cedula_en_cliente(cliente) -> bool:
    """HU-031: ¿el tomador tiene una cédula vigente (no eliminada) en su ficha?"""
    return cliente.archivos.filter(
        eliminado=False, tipo_documento=ArchivoCliente.TipoDocumento.CEDULA
    ).exists()


def _vigentes(poliza, tipos: Iterable[str]):
    return poliza.archivos.filter(eliminado=False, tipo_documento__in=list(tipos))


def requeridos(ramo, cliente=None, origen: Poliza | None = None, tipo_poliza=None) -> list[dict]:
    """`[{tipo, etiqueta, origen}]` de los documentos que exige la línea del ramo (D4).

    HU-050 D4: en la Colectiva la tarjeta de propiedad se carga por riesgo, no con la póliza.
    """
    tipos = exigidos(ramo)
    if tipo_poliza == Poliza.Tipo.COLECTIVA:
        tipos = [t for t in tipos if t != TIPOS.TARJETA_PROPIEDAD]
    if not tipos:
        return []
    en_origen = set()
    if origen is not None:
        en_origen = set(_vigentes(origen, HEREDABLES).values_list("tipo_documento", flat=True))
    cedula_cliente = CEDULA in tipos and cliente is not None and cedula_en_cliente(cliente)
    resultado = []
    for tipo in tipos:
        if tipo == CEDULA and cedula_cliente:
            de_donde = DEL_CLIENTE
        elif tipo in HEREDABLES and tipo in en_origen:
            de_donde = DE_POLIZA_ANTERIOR
        else:
            de_donde = CARGAR
        resultado.append({**como_dict(tipo), "origen": de_donde})
    return resultado


def verificar(
    ramo, cliente, documentos: dict[str, UploadedFile], origen=None, tipo_poliza=None
) -> list[dict]:
    """422 si falta un documento por cargar o si un archivo no es válido (antes de escribir).

    Devuelve los requeridos (para `adjuntar`). `documentos` es `{tipo: archivo}`.
    """
    requisitos = requeridos(ramo, cliente, origen, tipo_poliza)
    errores = {}
    for requisito in requisitos:
        tipo = requisito["tipo"]
        if requisito["origen"] == CARGAR and documentos.get(tipo) is None:
            documento = ARTICULOS.get(tipo, f"la {etiqueta(tipo).lower()}")
            errores[campo(tipo)] = MENSAJE_FALTA.format(
                documento=documento, linea=ramo.ramo_principal.nombre
            )
    for tipo, archivo in documentos.items():
        if archivo is None or campo(tipo) in errores:
            continue
        try:
            adjuntos.validar(archivo)
        except ValidationError as error:
            errores[campo(tipo)] = error.message_dict["archivo"][0]
    if errores:
        raise ValidationError(errores)
    return requisitos


def _evento(usuario, poliza, registro, resumen: str) -> None:
    registrar_evento(
        usuario,
        Bitacora.Accion.CREAR,
        poliza,
        resumen=resumen,
        datos={
            "tipo": "archivo",
            "archivo_id": registro.pk,
            "nombre": registro.nombre,
            "tipo_documento": registro.tipo_documento,
        },
    )


def adjuntar(
    usuario,
    poliza: Poliza,
    documentos: dict[str, UploadedFile],
    requisitos: list[dict],
    origen: Poliza | None = None,
) -> list[ArchivoPoliza]:
    """Guarda los documentos cargados y copia los heredados de `origen` (D3, D5)."""
    guardados = []
    for tipo in DOCUMENTOS_EXIGIBLES:
        archivo = documentos.get(tipo)
        if archivo is None:
            continue
        registro = adjuntos.preparar(ArchivoPoliza(poliza=poliza, tipo_documento=tipo), archivo)
        guardar(registro, usuario)
        _evento(usuario, poliza, registro, f"Cargó el archivo {registro.nombre} ({etiqueta(tipo)})")
        guardados.append(registro)
    heredar = [
        r["tipo"]
        for r in requisitos
        if r["origen"] == DE_POLIZA_ANTERIOR and documentos.get(r["tipo"]) is None
    ]
    heredar += [t for t in SIEMPRE_HEREDADOS if t not in heredar and documentos.get(t) is None]
    if origen is not None and heredar:
        vistos = set()
        for original in _vigentes(origen, heredar).order_by("-creado_en", "-id"):
            if original.tipo_documento in vistos:
                continue  # el más reciente de cada tipo
            vistos.add(original.tipo_documento)
            registro = adjuntos.copiar(
                ArchivoPoliza(poliza=poliza, tipo_documento=original.tipo_documento), original
            )
            guardar(registro, usuario)
            _evento(
                usuario,
                poliza,
                registro,
                f"Tomó el archivo {registro.nombre} ({etiqueta(registro.tipo_documento)}) "
                f"de la póliza {origen.numero}",
            )
            guardados.append(registro)
    return guardados


# --- HU-052: otros documentos con nombre ---------------------------------------------------

MENSAJE_DESCRIPCION_OBLIGATORIA = "Escribe el nombre del documento (p. ej. «Cámara de comercio»)"
MENSAJE_DESCRIPCION_LARGA = (
    f"El nombre del documento admite hasta {LARGO_DESCRIPCION_ARCHIVO} caracteres"
)


def limpiar_descripcion(valor: str | None, tipo: str = "", campo: str = "descripcion") -> str:
    """HU-052: espacios normalizados, hasta 120 caracteres; obligatoria en el tipo «Otro»."""
    texto = " ".join("".join(c for c in (valor or "") if c.isprintable()).split())
    if len(texto) > LARGO_DESCRIPCION_ARCHIVO:
        raise ValidationError({campo: MENSAJE_DESCRIPCION_LARGA})
    if not texto and tipo == TIPOS.OTRO:
        raise ValidationError({campo: MENSAJE_DESCRIPCION_OBLIGATORIA})
    return texto


# Tope de documentos adicionales por emisión (cada uno hasta 70 MB).
MAXIMO_OTROS = 20
MENSAJE_MAXIMO_OTROS = f"Puedes cargar hasta {MAXIMO_OTROS} documentos adicionales a la vez"


def campo_otro(indice: int) -> str:
    """Campo de los errores del documento adicional `indice` (desde 0): `otro_documento_<i>`."""
    return f"otro_documento_{indice}"


def verificar_otros(otros: list[tuple[UploadedFile | None, str | None]]) -> list[tuple]:
    """422 en `otro_documento_<i>` si falta el archivo, el nombre o el archivo no es válido.

    Devuelve `[(archivo, nombre limpio)]` listo para `adjuntar_otros`.
    """
    if len(otros) > MAXIMO_OTROS:
        raise ValidationError({"otros_documentos": MENSAJE_MAXIMO_OTROS})
    errores, limpios = {}, []
    for indice, (archivo, nombre) in enumerate(otros):
        campo_i = campo_otro(indice)
        try:
            texto = limpiar_descripcion(nombre, TIPOS.OTRO, campo_i)
            adjuntos.validar(archivo)
        except ValidationError as error:
            mensajes = error.message_dict
            errores[campo_i] = (mensajes.get(campo_i) or mensajes.get("archivo"))[0]
            continue
        limpios.append((archivo, texto))
    if errores:
        raise ValidationError(errores)
    return limpios


def adjuntar_otros(usuario, poliza: Poliza, otros: list[tuple]) -> list[ArchivoPoliza]:
    """Guarda los documentos adicionales (tipo «Otro») con su nombre. Dentro de `atomico()`."""
    guardados = []
    for archivo, nombre in otros:
        registro = adjuntos.preparar(
            ArchivoPoliza(poliza=poliza, tipo_documento=TIPOS.OTRO, descripcion=nombre), archivo
        )
        guardar(registro, usuario)
        registrar_evento(
            usuario,
            Bitacora.Accion.CREAR,
            poliza,
            resumen=f"Cargó el archivo {nombre} ({registro.nombre})",
            datos={
                "tipo": "archivo",
                "archivo_id": registro.pk,
                "nombre": registro.nombre,
                "tipo_documento": TIPOS.OTRO,
                "descripcion": nombre,
            },
        )
        guardados.append(registro)
    return guardados


# --- pendientes (D6) -------------------------------------------------------------------------


def pendientes(poliza: Poliza) -> list[str]:
    """Tipos que exige la línea y que la póliza no tiene (la cédula también vale del tomador)."""
    tipos = exigidos(poliza.ramo)
    if not tipos:
        return []
    presentes = set(_vigentes(poliza, tipos).values_list("tipo_documento", flat=True))
    if CEDULA in tipos and CEDULA not in presentes and cedula_en_cliente(poliza.cliente):
        presentes.add(CEDULA)
    return [t for t in tipos if t not in presentes]


def pendientes_por_poliza(polizas: Iterable[Poliza]) -> dict[int, list[str]]:
    """`pendientes` de varias pólizas (una página del listado) con dos consultas."""
    exigidos_por_poliza = {p.pk: exigidos(p.ramo) for p in polizas}
    con_exigidos = [pk for pk, tipos in exigidos_por_poliza.items() if tipos]
    if not con_exigidos:
        return {pk: [] for pk in exigidos_por_poliza}
    presentes: dict[int, set] = defaultdict(set)
    for poliza_id, tipo in ArchivoPoliza.objects.filter(
        poliza_id__in=con_exigidos, eliminado=False
    ).values_list("poliza_id", "tipo_documento"):
        presentes[poliza_id].add(tipo)
    clientes = {p.pk: p.cliente_id for p in polizas}
    con_cedula = set(
        ArchivoCliente.objects.filter(
            cliente_id__in={clientes[pk] for pk in con_exigidos},
            eliminado=False,
            tipo_documento=ArchivoCliente.TipoDocumento.CEDULA,
        ).values_list("cliente_id", flat=True)
    )
    resultado = {}
    for pk, tipos in exigidos_por_poliza.items():
        tiene = presentes[pk] | ({CEDULA} if clientes[pk] in con_cedula else set())
        resultado[pk] = [t for t in tipos if t not in tiene]
    return resultado


def condicion_pendientes() -> Q:
    """El filtro «Documentos pendientes» en SQL (D6).

    Por cada tipo que exige alguna línea: póliza de una de esas líneas sin un archivo vigente de
    ese tipo (y, para la cédula, con un tomador sin cédula en su ficha).
    """
    lineas_por_tipo: dict[str, list[int]] = defaultdict(list)
    for pk, tipos in RamoPrincipal.objects.values_list("pk", "documentos_obligatorios"):
        for tipo in ordenar_documentos(tipos):
            lineas_por_tipo[tipo].append(pk)
    condicion = Q(pk__in=[])
    for tipo, lineas in lineas_por_tipo.items():
        falta = Q(ramo__ramo_principal_id__in=lineas) & ~Q(
            Exists(
                ArchivoPoliza.objects.filter(
                    poliza=OuterRef("pk"), eliminado=False, tipo_documento=tipo
                )
            )
        )
        if tipo == CEDULA:
            falta &= ~Q(
                Exists(
                    ArchivoCliente.objects.filter(
                        cliente=OuterRef("cliente"),
                        eliminado=False,
                        tipo_documento=ArchivoCliente.TipoDocumento.CEDULA,
                    )
                )
            )
        condicion |= falta
    return condicion
