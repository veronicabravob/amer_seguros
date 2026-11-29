"""Clientes que parecen repetidos (HU-040): `unificar_clientes --sugerir`. Sólo lectura.

Agrupa por nombre comparable (`duplicados.nombre_clave`, sin importar el tipo de cliente) y por
documento igual con otro tipo de documento, y clasifica cada grupo según la evidencia (ver
`Grupo`). Las reglas de compatibilidad son las mismas de `unificacion.motivo_de_rechazo`: lo que
se sugiere como claro, el comando lo acepta.
"""

from collections import defaultdict
from dataclasses import dataclass

from django.db import models

from .duplicados import (
    documento_en_nombre,
    documento_plausible,
    solo_digitos,
    tiene_sobrante,
    un_error_de_digitacion,
)
from .models import Cliente, documento_para_buscar
from .unificacion import ENTIDAD, _nombre, _telefonos, motivo_de_rechazo

CLARO = "claro"
AMBIGUO = "ambiguo"
HOMONIMOS = "homónimos"

MISMO_TELEFONO = "mismo teléfono"
MISMO_CORREO = "mismo correo"
SIN_DOCUMENTO = "uno sin documento"
DOCUMENTO_NO_VALIDO = "documento que no es una cédula (¿teléfono?)"
ERROR_DIGITACION = "documentos con un error de digitación"
OTRO_TIPO = "mismo documento con otro tipo"
MISMO_NIT = "mismo NIT (la base de 9 dígitos)"
DOCUMENTO_EN_NOMBRE = "el nombre trae el documento del otro"
# Evidencia suficiente por sí sola para una empresa (para una persona basta cualquiera).
FUERTES_EMPRESA = {MISMO_NIT, DOCUMENTO_EN_NOMBRE, OTRO_TIPO}


@dataclass
class Grupo:
    """Clientes con el mismo nombre (o documento) y la evidencia de que son (o no) el mismo.

    - `claro`: hay evidencia y los documentos son compatibles; se sugiere el comando.
    - `ambiguo`: hay algo de evidencia pero algo no cuadra (documentos válidos distintos con el
      mismo teléfono, una empresa con sólo el nombre igual…): que lo decida una persona.
    - `homónimos`: mismo nombre y documentos válidos distintos (o NIT distintos) sin otra
      evidencia: no se unen.
    """

    nombre: str
    clientes: list[Cliente]
    clase: str
    evidencias: list[str]
    conservar: Cliente
    motivo: str = ""

    @property
    def comando(self) -> str:
        otros = " ".join(str(c.pk) for c in self.clientes if c.pk != self.conservar.pk)
        return f"unificar_clientes --conservar {self.conservar.pk} --absorber {otros}"


def _origen_listado(ids) -> set[int]:
    from apps.importacion.models import RegistroImportado

    return set(
        RegistroImportado.objects.filter(entidad=ENTIDAD, objeto_id__in=ids, fuente="clientes")
        .exclude(identificador__startswith="poliza:")
        .values_list("objeto_id", flat=True)
    )


def _polizas(ids) -> dict[int, int]:
    from apps.polizas.models import Poliza

    conteo: dict[int, int] = defaultdict(int)
    for campo in ("cliente_id", "asegurado_id"):
        filas = (
            Poliza._base_manager.filter(**{f"{campo}__in": ids})
            .values(campo)
            .annotate(n=models.Count("id"))
        )
        for fila in filas:
            conteo[fila[campo]] += fila["n"]
    return conteo


def elegir_conservar(clientes: list[Cliente], del_listado: set, polizas: dict) -> Cliente:
    """El que viene del listado, tiene documento válido, tiene más pólizas y es más antiguo."""

    def orden(c):
        valido = c.tipo_documento == Cliente.TipoDocumento.NIT or documento_plausible(
            c.documento, _telefonos(c)
        )
        return (c.pk not in del_listado, not c.documento, not valido, -polizas.get(c.pk, 0), c.pk)

    return min(clientes, key=orden)


def _telefono(c: Cliente) -> str:
    numero = solo_digitos(c.telefono)[-10:]
    return numero if len(numero) >= 7 else ""


def _correo(c: Cliente) -> str:
    return c.correo


def _misma_base(a: str, b: str) -> bool:
    return bool(a) and bool(b) and solo_digitos(a)[:9] == solo_digitos(b)[:9]


def evidencias(clientes: list[Cliente], usos: dict) -> list[str]:
    """La evidencia de que los clientes (de igual nombre) son el mismo.

    Un teléfono o correo cuenta sólo si ningún otro cliente de la base lo usa: los de la agencia
    se repiten en decenas de clientes y no prueban nada."""
    halladas = []
    for etiqueta, valor in ((MISMO_TELEFONO, _telefono), (MISMO_CORREO, _correo)):
        valores = [valor(c) for c in clientes if valor(c)]
        repetidos = {x for x in valores if valores.count(x) > 1}
        if any(usos[etiqueta][x] == valores.count(x) for x in repetidos):
            halladas.append(etiqueta)
    if any(not c.documento for c in clientes):
        halladas.append(SIN_DOCUMENTO)
    todos = _telefonos(*clientes)
    if any(
        c.documento
        and c.tipo_documento != Cliente.TipoDocumento.NIT
        and not documento_plausible(c.documento, todos)
        for c in clientes
    ):
        halladas.append(DOCUMENTO_NO_VALIDO)
    for i, a in enumerate(clientes):
        for b in clientes[i + 1 :]:
            for x, y in ((a, b), (b, a)):
                en_nombre = documento_en_nombre(x.nombres, x.apellidos, x.razon_social)
                if _misma_base(en_nombre, y.documento):
                    halladas.append(DOCUMENTO_EN_NOMBRE)
            if not a.documento or not b.documento:
                continue
            if documento_para_buscar(a.documento) == documento_para_buscar(b.documento):
                halladas.append(OTRO_TIPO)
            elif Cliente.TipoDocumento.NIT in (a.tipo_documento, b.tipo_documento):
                if _misma_base(a.documento, b.documento):
                    halladas.append(MISMO_NIT)
            elif un_error_de_digitacion(a.documento, b.documento):
                halladas.append(ERROR_DIGITACION)
    return list(dict.fromkeys(halladas))


def clasificar(miembros: list[Cliente], conservar: Cliente, halladas: list[str]):
    """(clase, motivo) del grupo."""
    motivos = [
        m for c in miembros if c.pk != conservar.pk and (m := motivo_de_rechazo(conservar, c, None))
    ]
    if motivos:
        return (AMBIGUO if halladas else HOMONIMOS), "; ".join(motivos)
    if not halladas:  # pragma: no cover - sin conflicto siempre hay alguna evidencia
        return AMBIGUO, "sin evidencia"
    empresa = any(c.tipo != Cliente.Tipo.PERSONA for c in miembros)
    if empresa and not FUERTES_EMPRESA & set(halladas):
        return AMBIGUO, "empresa: el mismo nombre no basta, confirma que es la misma"
    if ERROR_DIGITACION in halladas:
        return CLARO, "confirma cuál documento es el correcto (--documento)"
    return CLARO, ""


def sugerir() -> tuple[list[Grupo], list[Cliente]]:
    """(grupos de posibles duplicados, clientes con puntuación sobrante en el nombre)."""
    clientes = list(Cliente.objects.filter(es_borrador=False).order_by("id"))
    usos = {MISMO_TELEFONO: defaultdict(int), MISMO_CORREO: defaultdict(int)}
    por_nombre: dict[str, list[Cliente]] = defaultdict(list)
    por_documento: dict[str, list[Cliente]] = defaultdict(list)
    for c in clientes:
        if _telefono(c):
            usos[MISMO_TELEFONO][_telefono(c)] += 1
        if c.correo:
            usos[MISMO_CORREO][c.correo] += 1
        if _nombre(c):
            por_nombre[_nombre(c)].append(c)
        if c.documento_normalizado:
            por_documento[c.documento_normalizado].append(c)
    candidatos = [g for g in por_nombre.values() if len(g) > 1]
    vistos = {c.pk for g in candidatos for c in g}
    candidatos += [
        g for g in por_documento.values() if len(g) > 1 and not {c.pk for c in g} <= vistos
    ]
    ids = [c.pk for g in candidatos for c in g]
    del_listado, polizas = _origen_listado(ids), _polizas(ids)
    grupos = []
    for miembros in sorted(candidatos, key=lambda g: g[0].pk):
        conservar = elegir_conservar(miembros, del_listado, polizas)
        halladas = evidencias(miembros, usos)
        clase, motivo = clasificar(miembros, conservar, halladas)
        grupos.append(Grupo(_nombre(miembros[0]), miembros, clase, halladas, conservar, motivo))
    con_sobrante = [
        c for c in clientes if tiene_sobrante(c.nombres) or tiene_sobrante(c.apellidos)
        or tiene_sobrante(c.razon_social)
    ]  # fmt: skip
    return grupos, con_sobrante
