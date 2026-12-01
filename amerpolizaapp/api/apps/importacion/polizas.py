"""Pólizas (HU-012 a HU-015) desde la hoja «Polizas».

Llave natural: (aseguradora, número normalizado). La liquidación se copia **tal cual** del origen
y queda congelada (HU-015 RN-3): no se recalcula con `liquidacion`. Lo que la póliza del origen
trae y la aplicación no tiene (quién la creó, observaciones, estado de cartera…) queda en su
`RegistroImportado`.

HU-033 D9: la periodicidad del origen pasa a la póliza y se generan sus cuotas
(`cuotas.sincronizar`). El estado de cartera del origen **nunca** crea pagos: "Pendiente por
pagar" y "Sin pagos Asignados" dejan todas las cuotas pendientes.

El sistema anterior repite números de póliza dentro de una misma aseguradora (otra vigencia u
otro ramo con el mismo número). La aplicación exige número único por aseguradora (HU-014 RN-1):
la de inicio más antiguo conserva el número y las demás lo llevan con sufijo « (2)», « (3)»…
"""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from apps.core.busqueda import normalizar
from apps.polizas import cuotas
from apps.polizas.models import DIAS_EXPEDICION_ANTES_DEL_INICIO, Poliza, numero_para_buscar

from . import clientes as cli
from . import valores as v
from .contexto import (
    ERROR,
    INFO,
    Aviso,
    Contexto,
    Mapeo,
    asignar,
    fijar_creado_en,
    persistir,
    registrar_origen,
)
from .lector import Fila
from .ramos import llave_ramo
from .vendedores import elegir_vendedor

ENTIDAD = "polizas"
LARGO_NUMERO = Poliza._meta.get_field("numero").max_length
TOLERANCIA = Decimal("1")  # un peso: diferencias de redondeo del origen

C_ID = ("identificador",)
C_NUMERO = ("numero poliza", "numero de poliza")
C_RIESGO = ("riesgo",)
C_VALOR_ASEGURADO = ("valor asegurado", "valor riesgo asegurado")
C_ASEGURADORA = ("aseguradora",)
C_PRINCIPAL = ("ramo principal",)
C_SUBRAMO = ("subramo",)
C_NUEVA = ("nueva / renovada", "nueva/renovada")
C_PRIMA = ("prima neta",)
C_PCT_IVA = ("porcentaje de iva", "% iva")
C_GASTOS = ("gastos de expedicion",)
C_IVA = ("iva",)
C_TOTAL = ("total",)
C_PCT_COMISION = ("porcentaje de comision", "% comision")
C_COMISION = ("comision",)
C_FORMA_PAGO = ("forma de pago",)
C_VENDEDOR = ("vendedor",)
C_EXPEDICION = ("fecha expedicion", "fecha de expedicion")
C_INICIO = ("fecha inicio", "fecha inicio vigencia poliza")
C_FIN = ("fecha fin", "fecha fin vigencia poliza")
C_CREACION = ("fecha creacion",)
C_ESTADO = ("estado",)
C_SEDE = ("sede",)
C_BENEFICIARIO = ("nombre del beneficiario",)
C_BENEFICIARIO_DOC = ("cedula del beneficiario",)
C_ONEROSO = ("beneficiario oneroso",)
C_BANCO = ("banco",)
C_TIPO = ("tipo poliza", "tipo de poliza")
C_PERIODICIDAD = (cuotas.COLUMNA_PERIODICIDAD,)  # HU-033
C_ESTADO_CARTERA = (cuotas.COLUMNA_ESTADO_CARTERA,)  # HU-033: se queda en la procedencia
# Estados de cartera del origen que se entienden sin pagos (HU-033 D9).
CARTERA_SIN_PAGOS = {"", "pendiente por pagar", "sin pagos asignados"}
USADAS = {
    c
    for g in (
        C_ID, C_NUMERO, C_RIESGO, C_VALOR_ASEGURADO, C_ASEGURADORA, C_PRINCIPAL, C_SUBRAMO,
        C_NUEVA, C_PRIMA, C_PCT_IVA, C_GASTOS, C_IVA, C_TOTAL, C_PCT_COMISION, C_COMISION,
        C_FORMA_PAGO, C_VENDEDOR, C_EXPEDICION, C_INICIO, C_FIN, C_CREACION, C_ESTADO, C_SEDE,
        C_ONEROSO, C_TIPO, C_PERIODICIDAD,
    )
    for c in g
} | cli.COLUMNAS_PARTES_POLIZA  # fmt: skip
# Columnas que el origen llena con relleno sin significado (`BANCO = "as"`, ceros de moneda).
SIN_SIGNIFICADO = {"banco": {"as"}, "valor financiacion": {0}, "tasa de cambio": {0},
                   "prima equivalente": {0}}  # fmt: skip

TIPOS = {"individual": Poliza.Tipo.INDIVIDUAL, "colectiva": Poliza.Tipo.COLECTIVA,
         "agrupadora": Poliza.Tipo.AGRUPADORA}  # fmt: skip
FORMAS_PAGO = {
    "contado": Poliza.FormaPago.CONTADO,
    "financiado": Poliza.FormaPago.FINANCIADO,
    "fraccionado": Poliza.FormaPago.FRACCIONADO,
    "acuerdo de pago": Poliza.FormaPago.FRACCIONADO,
}
# Estado del origen → ciclo de vida guardado. Vigente/Vencida no se guardan: se calculan.
ESTADOS = {
    "": Poliza.Estado.VIGENTE,
    "vigente": Poliza.Estado.VIGENTE,
    "vencida": Poliza.Estado.VIGENTE,
    "por vencer": Poliza.Estado.VIGENTE,
    "cancelada": Poliza.Estado.CANCELADA,
    "anulada": Poliza.Estado.CANCELADA,
    "renovada": Poliza.Estado.RENOVADA,
}


def en_vigor_en_origen(fila: Fila, hoy: date) -> bool:
    """¿La póliza del origen está en vigor hoy? (HU-012 RN-1: Vigente y sin vencer)."""
    estado = ESTADOS.get(normalizar(v.texto(fila.get(*C_ESTADO))), Poliza.Estado.VIGENTE)
    try:
        fin = v.fecha(fila.get(*C_FIN))
    except v.ValorInvalido:
        return False
    return estado == Poliza.Estado.VIGENTE and fin is not None and fin >= hoy


def _redondear(valor: Decimal) -> Decimal:
    return valor.quantize(Decimal("1"))


def liquidacion_origen(
    prima: Decimal, gastos: Decimal, pct_iva: Decimal, iva: Decimal, total: Decimal | None,
    pct_comision: Decimal, comision: Decimal,
) -> tuple[dict, list[tuple[str, str]]]:  # fmt: skip
    """La liquidación congelada a partir de los valores del origen, sin recalcularlos.

    El origen da el IVA total; la aplicación guarda la prima con IVA (`prima_total`) y deriva el
    IVA de los gastos como `valor_iva − (prima_total − prima_neta)`. Si el IVA del origen es el
    de la prima sola, todo el IVA va a la prima; si no, el exceso se atribuye a los gastos.
    Devuelve (campos de la póliza, [(columna, motivo)] con las inconsistencias del origen).
    """
    avisos = []
    iva_prima_esperado = _redondear(prima * pct_iva / 100)
    if abs(iva - iva_prima_esperado) <= TOLERANCIA:
        iva_gastos = Decimal("0.00")
    else:
        iva_gastos = min(max(iva - iva_prima_esperado, Decimal("0")), iva).quantize(v.CENTAVO)
    iva_prima = iva - iva_gastos
    suma = prima + gastos + iva
    if total is None:
        total = suma
        avisos.append(("TOTAL", "Sin total: se usa prima neta + gastos + IVA"))
    elif abs(total - suma) > TOLERANCIA:
        avisos.append(("TOTAL", f"El total del origen no es prima neta + gastos + IVA ({suma})"))
    esperado = (prima * pct_comision / 100).quantize(v.CENTAVO)
    if abs(comision - esperado) > TOLERANCIA:
        avisos.append(
            ("COMISIÓN", f"La comisión del origen no es prima neta × % comisión ({esperado})")
        )
    return (
        {
            "prima_neta": prima,
            "gastos_expedicion": gastos,
            "pct_iva": pct_iva,
            "valor_iva": iva,
            "prima_total": prima + iva_prima,
            "total_pagar": total,
            "pct_comision": pct_comision,
            "valor_comision": comision,
            # El origen no trae las retenciones de la aseguradora: comisión neta = comisión.
            "pct_retencion": Decimal("0"),
            "valor_retencion": Decimal("0"),
            "pct_retencion_iva": Decimal("0"),
            "valor_retencion_iva": Decimal("0"),
            "pct_retencion_ica": Decimal("0"),
            "valor_retencion_ica": Decimal("0"),
            "comision_neta": comision,
        },
        avisos,
    )


def _monto(fila: Fila, columnas, avisos: list, *, obligatorio=False) -> Decimal:
    try:
        valor = v.dinero(fila.get(*columnas))
    except v.ValorInvalido as error:
        avisos.append(Aviso(fila.columna(*columnas), fila.get(*columnas), f"{error}: se usa 0"))
        return Decimal("0.00")
    if valor is None:
        if obligatorio:
            columna = fila.columna(*columnas)
            avisos.append(Aviso(columna, "", f"{columna.capitalize()} vacía: se usa 0"))
        return Decimal("0.00")
    return valor


def _pct(fila: Fila, columnas, avisos: list) -> Decimal:
    try:
        valor = v.porcentaje(fila.get(*columnas))
    except v.ValorInvalido as error:
        avisos.append(Aviso(fila.columna(*columnas), fila.get(*columnas), f"{error}: se usa 0"))
        return Decimal("0.00")
    if valor is None:
        if not v.vacio(fila.get(*columnas)):
            avisos.append(
                Aviso(fila.columna(*columnas), fila.get(*columnas), "Porcentaje vacío: se usa 0")
            )
        return Decimal("0.00")
    return valor


def valores_economicos(fila: Fila, avisos: list) -> dict:
    """Prima, gastos, IVA, total y comisión del origen (comunes a pólizas y anexos)."""
    prima = _monto(fila, C_PRIMA, avisos, obligatorio=True)
    gastos = _monto(fila, C_GASTOS, avisos)
    iva = _monto(fila, C_IVA, avisos)
    try:
        total = v.dinero(fila.get(*C_TOTAL))
    except v.ValorInvalido:
        total = None
    pct_iva = _pct(fila, C_PCT_IVA, avisos)
    pct_comision = _pct(fila, C_PCT_COMISION, avisos)
    comision = _monto(fila, C_COMISION, avisos)
    campos, inconsistencias = liquidacion_origen(
        prima, gastos, pct_iva, iva, total, pct_comision, comision
    )
    for columna, motivo in inconsistencias:
        avisos.append(Aviso(columna, "", motivo, INFO))
    if prima <= 0:
        avisos.append(Aviso(fila.columna(*C_PRIMA), fila.get(*C_PRIMA), "Prima neta en cero"))
    return campos


def mapear(fila: Fila, hoy: date) -> Mapeo:
    """Campos propios de la póliza (sin partes ni catálogos, que se resuelven en la base)."""
    avisos: list[Aviso] = []
    numero = v.texto(fila.get(*C_NUMERO))
    if not numero:
        return Mapeo(
            {}, [Aviso(fila.columna(*C_NUMERO), "", "Falta el número de póliza", ERROR)], False
        )
    if len(numero) > LARGO_NUMERO:
        motivo = f"El número de póliza supera los {LARGO_NUMERO} caracteres"
        return Mapeo({}, [Aviso(fila.columna(*C_NUMERO), numero, motivo, ERROR)], False)
    try:
        inicio = v.fecha(fila.get(*C_INICIO))
        fin = v.fecha(fila.get(*C_FIN))
    except v.ValorInvalido as error:
        return Mapeo({}, [Aviso("FECHA INICIO / FECHA FIN", "", str(error), ERROR)], False)
    if inicio is None or fin is None:
        return Mapeo({}, [Aviso("FECHA INICIO / FECHA FIN", "", "Falta la vigencia", ERROR)], False)
    if fin <= inicio:
        avisos.append(Aviso(fila.columna(*C_FIN), fin, "La fecha de fin no es posterior al inicio"))
    try:
        expedicion = v.fecha(fila.get(*C_EXPEDICION))
    except v.ValorInvalido:
        expedicion = None
    if expedicion is None:
        expedicion = inicio - timedelta(days=DIAS_EXPEDICION_ANTES_DEL_INICIO)
        avisos.append(
            Aviso(
                fila.columna(*C_EXPEDICION),
                "",
                "Sin fecha de expedición: inicio − 8 días (HU-013 RN-1)",
                INFO,
            )
        )
    elif expedicion > inicio:
        avisos.append(
            Aviso(
                fila.columna(*C_EXPEDICION),
                expedicion,
                "Expedición posterior al inicio de vigencia",
                INFO,
            )
        )

    estado_texto = normalizar(v.texto(fila.get(*C_ESTADO)))
    estado = ESTADOS.get(estado_texto)
    if estado is None:
        estado = Poliza.Estado.VIGENTE
        avisos.append(
            Aviso(fila.columna(*C_ESTADO), fila.get(*C_ESTADO), "Estado desconocido: queda Vigente")
        )
    elif estado_texto == "vencida" and fin >= hoy:
        avisos.append(
            Aviso(
                fila.columna(*C_ESTADO),
                "Vencida",
                "Marcada Vencida en el origen pero su fin aún no llega: la app la calcula "
                "por fechas",
                INFO,
            )
        )

    tipo_texto = normalizar(v.texto(fila.get(*C_TIPO)))
    tipo = TIPOS.get(tipo_texto or "individual")
    if tipo is None:
        tipo = Poliza.Tipo.INDIVIDUAL
        avisos.append(
            Aviso(
                fila.columna(*C_TIPO),
                fila.get(*C_TIPO),
                "Tipo de póliza desconocido: queda Individual",
            )
        )
    forma_texto = normalizar(v.texto(fila.get(*C_FORMA_PAGO)))
    forma = FORMAS_PAGO.get(forma_texto or "contado")
    if forma is None:
        forma = Poliza.FormaPago.CONTADO
        avisos.append(
            Aviso(
                fila.columna(*C_FORMA_PAGO),
                fila.get(*C_FORMA_PAGO),
                "Forma de pago desconocida: queda Contado",
            )
        )
    elif forma_texto == "acuerdo de pago":
        avisos.append(
            Aviso(
                fila.columna(*C_FORMA_PAGO),
                fila.get(*C_FORMA_PAGO),
                "«Acuerdo de pago» se registra como Fraccionado",
                INFO,
            )
        )

    periodicidad = _periodicidad(fila, forma, avisos)
    _estado_cartera(fila, avisos)

    renovacion = normalizar(v.texto(fila.get(*C_NUEVA))) in {"renovada", "renovacion"}

    valores = {
        "numero": numero,
        "tipo": tipo,
        "riesgo": v.texto(fila.get(*C_RIESGO))[:200],
        "fecha_expedicion": expedicion,
        "fecha_inicio": inicio,
        "fecha_fin": fin,
        "renovable": True,
        "estado": estado,
        "es_renovacion": renovacion,
        "forma_pago": forma,
        "periodicidad": periodicidad,
        "beneficiario_en_remision": False,
        **valores_economicos(fila, avisos),
    }
    valor_asegurado = _monto(fila, C_VALOR_ASEGURADO, avisos)
    if Decimal("0") < valor_asegurado < Decimal("1000"):
        avisos.append(
            Aviso(
                fila.columna(*C_VALOR_ASEGURADO),
                valor_asegurado,
                "Valor asegurado sospechosamente bajo",
                INFO,
            )
        )
    valores["valor_asegurado"] = valor_asegurado
    valores.update(_beneficiario(fila, avisos))
    return Mapeo(valores, avisos)


def _periodicidad(fila: Fila, forma: str, avisos: list) -> str:
    """HU-033 D9: la del origen; vacía o desconocida, la que corresponde a la forma de pago."""
    texto = v.texto(fila.get(*C_PERIODICIDAD))
    periodicidad = cuotas.periodicidad_de_texto(texto)
    if periodicidad is not None:
        return periodicidad
    por_forma = cuotas.PERIODICIDAD_POR_FORMA.get(forma, Poliza.Periodicidad.UNICA)
    etiqueta = Poliza.Periodicidad(por_forma).label
    if texto:
        motivo = f"Periodicidad desconocida: se usa la de la forma de pago ({etiqueta})"
        avisos.append(Aviso(fila.columna(*C_PERIODICIDAD), texto, motivo))
    else:
        motivo = f"Sin periodicidad: se usa la de la forma de pago ({etiqueta})"
        avisos.append(Aviso(fila.columna(*C_PERIODICIDAD), "", motivo, INFO))
    return por_forma


def _estado_cartera(fila: Fila, avisos: list) -> None:
    """HU-033 D9: el estado de cartera no crea pagos; uno desconocido se reporta."""
    texto = v.texto(fila.get(*C_ESTADO_CARTERA))
    if normalizar(texto) not in CARTERA_SIN_PAGOS:
        avisos.append(
            Aviso(
                fila.columna(*C_ESTADO_CARTERA),
                texto,
                "El estado de cartera no se traduce a pagos: las cuotas quedan pendientes; "
                "registra los pagos en la cartera de la póliza",
                INFO,
            )
        )


def _beneficiario(fila: Fila, avisos: list) -> dict:
    """HU-013 CA-3: sólo el beneficiario **oneroso** (la entidad que financia) tiene lugar."""
    try:
        oneroso = v.si_no(fila.get(*C_ONEROSO))
    except v.ValorInvalido as error:
        avisos.append(Aviso(fila.columna(*C_ONEROSO), fila.get(*C_ONEROSO), str(error)))
        oneroso = None
    vacio = {"beneficiario_oneroso_nombre": "", "beneficiario_oneroso_documento": ""}
    if not oneroso:
        return vacio
    banco = v.texto(fila.get(*C_BANCO))
    if normalizar(banco) in {"", "as", "otro"}:
        banco = ""
    nombre = v.texto(fila.get(*C_BENEFICIARIO))
    documento = v.texto(fila.get(*C_BENEFICIARIO_DOC))
    tomador = v.texto(fila.get(*cli.C_TOMADOR_DOCUMENTO))
    es_tomador = bool(documento) and set(v.claves_documento(documento)) & set(
        v.claves_documento(tomador)
    )
    if banco and (es_tomador or not nombre):
        return {"beneficiario_oneroso_nombre": banco[:160], "beneficiario_oneroso_documento": ""}
    if es_tomador:
        avisos.append(
            Aviso(
                fila.columna(*C_ONEROSO),
                "Si",
                "Beneficiario oneroso igual al tomador y sin entidad financiera: revísalo",
            )
        )
    return {
        "beneficiario_oneroso_nombre": nombre[:160],
        "beneficiario_oneroso_documento": documento[:30],
    }


@dataclass
class Pendiente:
    fila: Fila
    mapeo: Mapeo
    aseguradora: object
    ramo: object
    llave_ramo: tuple
    numero_origen: str


def importar(ctx: Contexto, filas: list[Fila], hoy: date) -> None:
    ctx.resumen_extra.setdefault("polizas", defaultdict(int))
    pendientes = [p for p in (_preparar(ctx, fila, hoy) for fila in filas) if p is not None]
    grupos: dict[tuple, list[Pendiente]] = defaultdict(list)
    for p in pendientes:
        grupos[(p.aseguradora.pk, numero_para_buscar(p.numero_origen))].append(p)
    vistos: set = set()
    renovaciones: list[tuple[Fila, Poliza]] = []
    for _llave, miembros in grupos.items():
        miembros.sort(key=lambda p: (p.mapeo.valores["fecha_inicio"], cli._orden(p.fila)))
        if len(miembros) > 1:
            _reportar_repetidos(ctx, miembros)
        for posicion, pendiente in enumerate(miembros, start=1):
            numero = pendiente.numero_origen
            if posicion > 1:
                numero = f"{numero} ({posicion})"
                if len(numero) > LARGO_NUMERO:
                    # HU-048: el sufijo no cabe en la columna (40): se reporta, no se recorta
                    # (un número recortado podría confundirse con el de otra póliza).
                    ctx.error(
                        ENTIDAD,
                        pendiente.fila,
                        pendiente.fila.columna(*C_NUMERO),
                        pendiente.numero_origen,
                        f"Número repetido: con el sufijo « ({posicion})» supera los "
                        f"{LARGO_NUMERO} caracteres. No se importa: revísala a mano",
                    )
                    continue
                ctx.resumen_extra["polizas"]["número repetido: importada con sufijo"] += 1
            poliza = _importar_una(ctx, pendiente, numero, vistos)
            if poliza is not None and poliza.es_renovacion:
                renovaciones.append((pendiente.fila, poliza))
    _enlazar_renovaciones(ctx, renovaciones)


def _enlazar_renovaciones(ctx: Contexto, renovaciones: list[tuple[Fila, Poliza]]) -> None:
    """HU-016: la renovación apunta a su póliza de origen sólo si se puede deducir sin dudas.

    Origen = la única póliza de la misma aseguradora, tomador y ramo que termina el día en que
    empieza la renovación (± 1 día). Si no hay una sola, se reporta y queda sin enlazar.
    """
    for fila, poliza in renovaciones:
        if poliza.poliza_origen_id:
            continue
        inicio = poliza.fecha_inicio
        candidatas = list(
            Poliza.objects.filter(
                aseguradora_id=poliza.aseguradora_id,
                cliente_id=poliza.cliente_id,
                ramo_id=poliza.ramo_id,
                fecha_fin__range=(inicio - timedelta(days=1), inicio + timedelta(days=1)),
            ).exclude(pk=poliza.pk)[:2]
        )
        if len(candidatas) == 1:
            poliza.poliza_origen = candidatas[0]
            poliza.save(update_fields=["poliza_origen"])
            ctx.resumen_extra["polizas"]["renovaciones enlazadas a su origen"] += 1
        else:
            ctx.resumen_extra["polizas"]["renovaciones sin origen deducible"] += 1
            ctx.anotar(
                ENTIDAD,
                fila,
                Aviso(
                    fila.columna(*C_NUEVA),
                    "Renovada",
                    "Renovación sin póliza de origen deducible: queda sin enlazar",
                    INFO,
                ),
            )


def _preparar(ctx: Contexto, fila: Fila, hoy: date) -> Pendiente | None:
    mapeo = mapear(fila, hoy)
    ctx.anotar_todos(ENTIDAD, fila, mapeo.avisos)
    if not mapeo.valido:
        ctx.contadores[ENTIDAD].errores += 1
        return None
    aseguradora = ctx.aseguradoras.get(normalizar(v.texto(fila.get(*C_ASEGURADORA))))
    if aseguradora is None:
        ctx.error(
            ENTIDAD,
            fila,
            fila.columna(*C_ASEGURADORA),
            fila.get(*C_ASEGURADORA),
            "Aseguradora desconocida",
        )
        return None
    llave = llave_ramo(v.texto(fila.get(*C_PRINCIPAL)), v.texto(fila.get(*C_SUBRAMO)))
    ramo = ctx.ramos.get(llave) if llave else None
    if ramo is None:
        ctx.error(
            ENTIDAD,
            fila,
            fila.columna(*C_SUBRAMO),
            f"{fila.get(*C_PRINCIPAL)} · {fila.get(*C_SUBRAMO)}",
            "Ramo desconocido",
        )
        return None
    return Pendiente(fila, mapeo, aseguradora, ramo, llave, mapeo.valores["numero"])


def _reportar_repetidos(ctx: Contexto, miembros: list[Pendiente]) -> None:
    """Número repetido en la aseguradora: ¿parece la misma póliza en vigencias contiguas?"""
    ctx.resumen_extra["polizas"]["números repetidos (grupos)"] += 1
    for anterior, siguiente in zip(miembros, miembros[1:], strict=False):
        a, b = anterior.mapeo.valores, siguiente.mapeo.valores
        mismo_tomador = normalizar(
            v.texto(anterior.fila.get(*cli.C_TOMADOR_DOCUMENTO))
        ) == normalizar(v.texto(siguiente.fila.get(*cli.C_TOMADOR_DOCUMENTO)))
        contiguas = abs((b["fecha_inicio"] - a["fecha_fin"]).days) <= 1
        if mismo_tomador and anterior.llave_ramo == siguiente.llave_ramo and contiguas:
            ctx.resumen_extra["polizas"][
                "número repetido en vigencias contiguas (¿renovación?)"
            ] += 1
    for posicion, p in enumerate(miembros[1:], start=2):
        ctx.anotar(
            ENTIDAD,
            p.fila,
            Aviso(
                p.fila.columna(*C_NUMERO),
                p.numero_origen,
                f"Número repetido en la aseguradora ({len(miembros)} filas): se importa como "
                f"«{p.numero_origen} ({posicion})»",
            ),
        )


def _importar_una(ctx: Contexto, p: Pendiente, numero: str, vistos: set) -> Poliza | None:
    fila = p.fila
    tomador = cli.parte_de_poliza(ctx, fila)
    if tomador is None:
        ctx.error(
            ENTIDAD,
            fila,
            fila.columna(*cli.C_TOMADOR_DOCUMENTO),
            fila.get(*cli.C_TOMADOR_DOCUMENTO),
            "No se pudo resolver el tomador",
        )
        return None
    cedula_cliente = v.texto(fila.get(*cli.COLUMNAS_POLIZA["documento"]))
    if cedula_cliente:
        del_listado = ctx.clientes.buscar(cedula_cliente)
        if del_listado is not None:
            cli.comparar_con_listado(ctx, fila, del_listado, vistos)
    asegurado = None
    documento_asegurado = v.texto(fila.get(*cli.C_ASEGURADO_DOCUMENTO))
    if documento_asegurado:
        candidato = cli.parte_de_poliza(ctx, fila, asegurado=True)
        if candidato is not None and candidato.pk != tomador.pk:
            asegurado = candidato
    vendedor_nombre, aviso = elegir_vendedor(fila.get(*C_VENDEDOR))
    if aviso:
        ctx.anotar(
            ENTIDAD, fila, Aviso(fila.columna(*C_VENDEDOR), fila.get(*C_VENDEDOR), aviso, INFO)
        )
    valores = {
        **p.mapeo.valores,
        "numero": numero,
        "aseguradora": p.aseguradora,
        "ramo": p.ramo,
        "cliente": tomador,
        "asegurado": asegurado,
        "relacion_asegurado": Poliza.Relacion.OTRA if asegurado else Poliza.Relacion.MISMA_PERSONA,
        "sede": ctx.sedes.get(normalizar(v.texto(fila.get(*C_SEDE))), ctx.sede_principal),
        # La cuenta dueña (HU-020): el sistema anterior no tiene cuentas de la app.
        "asesor": ctx.usuario,
        "vendedor": ctx.vendedores.get(normalizar(vendedor_nombre)) if vendedor_nombre else None,
    }
    poliza = (
        Poliza.objects.filter(
            aseguradora=p.aseguradora, numero_normalizado=numero_para_buscar(numero)
        ).first()
        or Poliza()
    )
    cambios = asignar(poliza, valores)
    if not persistir(ctx, ENTIDAD, fila, poliza, cambios):
        return None
    try:
        creado = v.fecha_hora(fila.get(*C_CREACION))
    except v.ValorInvalido:
        creado = None
    fijar_creado_en(poliza, creado)
    # HU-033 D9: el plan de cuotas (idempotente: si nada cambió no se escribe).
    cambio = cuotas.sincronizar(poliza, ctx.usuario)
    if cambio.creadas:
        ctx.resumen_extra["polizas"]["con cuotas generadas o regeneradas"] += 1
    extra = {
        k: val
        for k, val in fila.no_vacias(USADAS).items()
        if val not in SIN_SIGNIFICADO.get(normalizar(k), set())
    }
    ctx.contar_sin_lugar(fila, extra)
    if numero != p.numero_origen:
        extra["Número en el origen"] = p.numero_origen
    if vendedor_nombre and normalizar(vendedor_nombre) != normalizar(
        v.texto(fila.get(*C_VENDEDOR))
    ):
        extra["Vendedor en el origen"] = v.texto(fila.get(*C_VENDEDOR))
    extra["Estado en el origen"] = v.texto(fila.get(*C_ESTADO))
    registrar_origen(
        "polizas", v.texto(fila.get(*C_ID)) or f"fila-{fila.numero}", fila, poliza, extra
    )
    ctx.polizas.setdefault((p.aseguradora.pk, numero_para_buscar(p.numero_origen)), []).append(
        {"poliza": poliza, "ramo": p.llave_ramo}
    )
    return poliza
