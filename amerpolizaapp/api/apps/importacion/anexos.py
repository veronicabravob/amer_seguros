"""Anexos (HU-027) desde la hoja «Anexos» de pólizas.

El anexo del origen es un movimiento con su propia prima (una prórroga cobra su prima aparte, y
«producción total» suma pólizas y anexos). Desde HU-054 la aplicación también trata la prima del
anexo como adicional, pero sumarla obligaría a tocar los valores de la póliza importada (que ya
vienen del origen); por eso aquí se sigue registrando sin prima (pregunta abierta 4 de HU-054) y
los valores propios del anexo quedan congelados en su `RegistroImportado`
(`datos.valores_propios`) y legibles en la descripción (sin la comisión: HU-020 RN-2).

Llave natural: (póliza, número de anexo del origen). El `numero` de la aplicación es el
consecutivo de la póliza (RN-2): se asigna al crearlo, en orden de expedición.
"""

from collections import defaultdict
from datetime import date
from decimal import Decimal

from django.db.models import Max

from apps.core.busqueda import normalizar
from apps.core.limites import recortar
from apps.core.services import guardar
from apps.parametros.models import MotivoPoliza
from apps.polizas.models import Anexo, numero_para_buscar

from . import clientes as cli
from . import valores as v
from .contexto import (
    INFO,
    Aviso,
    Contexto,
    asignar,
    fijar_creado_en,
    objeto_de_origen,
    persistir,
    registrar_origen,
)
from .lector import Fila
from .polizas import (
    C_ASEGURADORA,
    C_CREACION,
    C_EXPEDICION,
    C_FIN,
    C_ID,
    C_INICIO,
    C_NUMERO,
    C_PRINCIPAL,
    C_RIESGO,
    C_SUBRAMO,
    SIN_SIGNIFICADO,
    valores_economicos,
)
from .polizas import USADAS as USADAS_POLIZA
from .ramos import llave_ramo

ENTIDAD = "anexos"
C_NUMERO_ANEXO = ("numero anexo", "numero de anexo")
C_MOTIVO = ("motivo anexo", "motivo creacion anexo")
C_OBSERVACIONES = ("observaciones",)
USADAS = USADAS_POLIZA | {c for g in (C_NUMERO_ANEXO, C_MOTIVO, C_OBSERVACIONES) for c in g}
MOTIVO_SIN_DATO = "Sin motivo (sistema anterior)"
LARGO_MOTIVO = MotivoPoliza._meta.get_field("nombre").max_length
LIMITE_DESCRIPCION = 500


def pesos(valor: Decimal) -> str:
    """`1234567.5` → `$1.234.567,50`; sin centavos si es entero."""
    entero = valor == valor.to_integral_value()
    texto = f"{valor:,.0f}" if entero else f"{valor:,.2f}"
    return "$" + texto.replace(",", "_").replace(".", ",").replace("_", ".")


def descripcion(
    numero_origen: str, inicio, fin, valores: dict, riesgo: str, observaciones: str
) -> str:
    partes = [f"Anexo {numero_origen} del sistema anterior"]
    if inicio and fin:
        partes.append(f"vigencia {inicio:%d/%m/%Y} a {fin:%d/%m/%Y}")
    partes.append(
        f"prima neta {pesos(valores['prima_neta'])}, gastos {pesos(valores['gastos_expedicion'])}, "
        f"IVA {pesos(valores['valor_iva'])}, total {pesos(valores['total_pagar'])}"
    )
    if riesgo:
        partes.append(f"riesgo: {riesgo}")
    if observaciones:
        partes.append(observaciones)
    texto = " · ".join(partes)
    return texto if len(texto) <= LIMITE_DESCRIPCION else texto[: LIMITE_DESCRIPCION - 1] + "…"


def _motivo(ctx: Contexto, nombre: str) -> MotivoPoliza:
    # HU-048: el nombre sale de una celda cruda; se recorta al ancho del catálogo (120) y se
    # valida como en el alta en pantalla (`guardar` → `full_clean`).
    nombre = recortar(" ".join(nombre.split()), LARGO_MOTIVO).rstrip() or MOTIVO_SIN_DATO
    nuevo = MotivoPoliza(nombre=nombre, anexo=True)
    nuevo._normalizar()
    clave = nuevo.nombre_normalizado
    cache = ctx.resumen_extra.setdefault("motivos", {})
    if clave not in cache:
        motivo = MotivoPoliza.objects.filter(nombre_normalizado=clave).first()
        if motivo is None:
            motivo = guardar(nuevo, ctx.usuario)
        elif not motivo.anexo:
            motivo.anexo = True
            motivo.save(update_fields=["anexo"])
        cache[clave] = motivo
    return cache[clave]


def _orden(fila: Fila):
    try:
        expedicion = v.fecha(fila.get(*C_EXPEDICION)) or date.max
        inicio = v.fecha(fila.get(*C_INICIO)) or date.max
    except v.ValorInvalido:
        expedicion = inicio = date.max
    return (expedicion, inicio, cli._orden(fila))


def _elegir_poliza(candidatas: list[dict], inicio, llave):
    """Entre pólizas con el mismo número: la que cubre la fecha del anexo y el mismo ramo."""
    if len(candidatas) == 1:
        return candidatas[0]["poliza"], None
    en_vigencia = [
        c for c in candidatas
        if inicio and c["poliza"].fecha_inicio <= inicio <= c["poliza"].fecha_fin
    ]  # fmt: skip
    for grupo in (
        [c for c in en_vigencia if c["ramo"] == llave],
        en_vigencia,
        [c for c in candidatas if c["ramo"] == llave],
    ):
        if len(grupo) == 1:
            return grupo[0]["poliza"], None
        if grupo:
            return grupo[0][
                "poliza"
            ], "Varias pólizas con ese número: se asocia a la primera que coincide"
    return candidatas[0][
        "poliza"
    ], "Varias pólizas con ese número y ninguna coincide: se asocia a la primera"


def importar(ctx: Contexto, filas: list[Fila]) -> None:
    ctx.resumen_extra.setdefault("anexos", defaultdict(int))
    for fila in sorted(filas, key=_orden):
        _importar_uno(ctx, fila)


def _importar_uno(ctx: Contexto, fila: Fila) -> None:
    numero_poliza = v.texto(fila.get(*C_NUMERO))
    numero_anexo = v.texto(fila.get(*C_NUMERO_ANEXO))
    aseguradora = ctx.aseguradoras.get(normalizar(v.texto(fila.get(*C_ASEGURADORA))))
    if aseguradora is None:
        ctx.error(
            ENTIDAD,
            fila,
            fila.columna(*C_ASEGURADORA),
            fila.get(*C_ASEGURADORA),
            "Aseguradora desconocida",
        )
        return
    if not numero_anexo:
        ctx.error(ENTIDAD, fila, fila.columna(*C_NUMERO_ANEXO), "", "Falta el número de anexo")
        return
    candidatas = ctx.polizas.get((aseguradora.pk, numero_para_buscar(numero_poliza)), [])
    if not candidatas:
        ctx.error(
            ENTIDAD,
            fila,
            fila.columna(*C_NUMERO),
            numero_poliza,
            "La póliza del anexo no está en la hoja de pólizas (o no se importó)",
        )
        return
    avisos: list[Aviso] = []
    try:
        inicio = v.fecha(fila.get(*C_INICIO))
        fin = v.fecha(fila.get(*C_FIN))
        expedicion = v.fecha(fila.get(*C_EXPEDICION))
    except v.ValorInvalido as error:
        ctx.error(ENTIDAD, fila, "FECHA", "", str(error))
        return
    llave = llave_ramo(v.texto(fila.get(*C_PRINCIPAL)), v.texto(fila.get(*C_SUBRAMO)))
    poliza, aviso = _elegir_poliza(candidatas, inicio, llave)
    if aviso:
        avisos.append(Aviso(fila.columna(*C_NUMERO), numero_poliza, aviso))
    fecha = inicio or expedicion
    if fecha is None:
        ctx.error(ENTIDAD, fila, fila.columna(*C_INICIO), "", "Falta la fecha del anexo")
        return
    if not poliza.fecha_inicio <= fecha <= poliza.fecha_fin:
        avisos.append(
            Aviso(
                fila.columna(*C_INICIO),
                fecha,
                "La fecha del anexo está fuera de la vigencia de la póliza",
                INFO,
            )
        )
    propios = valores_economicos(fila, avisos)
    motivo_texto = v.texto(fila.get(*C_MOTIVO))
    motivo = _motivo(ctx, motivo_texto or MOTIVO_SIN_DATO)
    riesgo = v.texto(fila.get(*C_RIESGO))
    texto = descripcion(
        numero_anexo,
        inicio,
        fin,
        propios,
        riesgo if normalizar(riesgo) != normalizar(poliza.riesgo) else "",
        v.texto(fila.get(*C_OBSERVACIONES)),
    )
    ctx.anotar_todos(ENTIDAD, fila, avisos)

    identificador = (
        f"{aseguradora.nit}|{numero_para_buscar(numero_poliza)}|{normalizar(numero_anexo)}"
    )
    anexo = objeto_de_origen("anexos", identificador, Anexo)
    if anexo is not None and anexo.poliza_id != poliza.pk:
        anexo = None  # la póliza cambió: se registra de nuevo en la que corresponde
    if anexo is None:
        siguiente = (poliza.anexos.aggregate(m=Max("numero"))["m"] or 0) + 1
        anexo = Anexo(poliza=poliza, numero=siguiente)
    valores = {
        "motivo": motivo,
        "fecha_inicio": fecha,
        # HU-054: la expedición del origen si no es posterior al inicio; si no, el inicio.
        "fecha_expedicion": expedicion if expedicion and expedicion <= fecha else fecha,
        "descripcion": texto,
        "prima_neta": None,
        "valor_asegurado": None,
        "liquidacion_anterior": {},
        "liquidacion_nueva": {},
    }
    cambios = asignar(anexo, valores)
    if not persistir(ctx, ENTIDAD, fila, anexo, cambios):
        return
    try:
        creado = v.fecha_hora(fila.get(*C_CREACION))
    except v.ValorInvalido:
        creado = None
    fijar_creado_en(anexo, creado)
    extra = {
        k: val
        for k, val in fila.no_vacias(USADAS).items()
        if val not in SIN_SIGNIFICADO.get(normalizar(k), set())
    }
    ctx.contar_sin_lugar(fila, extra)
    if not motivo_texto:
        ctx.resumen_extra["anexos"]["sin motivo en el origen"] += 1
    registrar_origen(
        "anexos",
        identificador,
        fila,
        anexo,
        {
            **extra,
            "Número de anexo en el origen": numero_anexo,
            "Identificador en el origen": v.texto(fila.get(*C_ID)),
            "valores_propios": {
                "prima_neta": propios["prima_neta"],
                "gastos_expedicion": propios["gastos_expedicion"],
                "pct_iva": propios["pct_iva"],
                "valor_iva": propios["valor_iva"],
                "total_pagar": propios["total_pagar"],
                "pct_comision": propios["pct_comision"],
                "valor_comision": propios["valor_comision"],
                "fecha_inicio": inicio,
                "fecha_fin": fin,
                "fecha_expedicion": expedicion,
            },
        },
    )
