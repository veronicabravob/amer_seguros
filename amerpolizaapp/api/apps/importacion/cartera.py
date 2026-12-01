"""Cartera por cobrar del sistema anterior (HU-039): `manage.py importar_cartera`.

El listado «Por cobrar» que exporta el sistema anterior es la verdad de lo que los clientes deben
al migrar. Una fila por cuota pendiente: `NÚMERO PÓLIZA`, `NUMERO DE PAGO` (`n/N`), `SALDO
PENDIENTE OFICINA`, `FECHA LÍMITE DE PAGO`… La importación deja la cartera de la aplicación igual
al listado (design D1–D6 del cambio `hu-039-importar-cartera`):

- **Pólizas del listado**: el plan queda de `N` cuotas (si la periodicidad actual da otro número
  se cambia por la que dé `N`; si ninguna lo da, se conserva la más cercana y el plan es el del
  origen). Cada cuota listada queda con su saldo y vence en su fecha límite; las demás se dan por
  pagadas en el sistema anterior.
- **Pólizas importadas que no están en el listado**: se dan por pagadas en el sistema anterior.
- Lo pagado en el sistema anterior es **un** `PagoCobro` por póliza con `recibido_por = sin_dato`,
  medio «Otro» y la referencia `REFERENCIA` (`pagos_del_sistema_anterior`), aplicado a sus cuotas
  con `cuotas.aplicar`. No genera recibos (HU-034), deuda con la aseguradora (HU-035) ni comisión
  (HU-036). Es lo único que esta importación reemplaza al reconciliar: los pagos registrados en
  la aplicación nunca se tocan, y una póliza del listado que ya tiene alguno se reporta y no se
  ajusta.
- Las pólizas creadas en la aplicación (sin `RegistroImportado` de pólizas) nunca se tocan.
- Idempotente: si la cartera de una póliza ya es la del listado, no se escribe nada. Con un
  listado más nuevo reconcilia: la póliza que sale queda pagada y la que entra vuelve a deber.
- Procedencia: cada fila deja un `RegistroImportado` (fuente `cartera`, el `IDENTIFICADOR` del
  pago en el origen) apuntando a su cuota, con las columnas del origen.
"""

import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from django.core.exceptions import ValidationError
from django.db import DatabaseError, transaction
from django.db.models import DecimalField, F, OuterRef, Subquery, Sum, Value
from django.db.models.functions import Coalesce

from apps.core.busqueda import normalizar
from apps.core.limites import MAXIMO_CUOTAS_POLIZA
from apps.core.models import Bitacora
from apps.core.services import guardar, registrar_evento
from apps.polizas import cuotas
from apps.polizas import services as polizas
from apps.polizas.models import AplicacionPago, Cuota, PagoCobro, Poliza, numero_para_buscar
from apps.polizas.vigencia import meses_de_vigencia, sumar_meses

from . import valores as v
from .contexto import clave_de_origen, registrar_origen
from .lector import Fila, leer_libro
from .models import RegistroImportado

FUENTE = RegistroImportado.Fuente.CARTERA
P = Poliza.Periodicidad
CERO = Decimal("0")
CENTAVO = Decimal("0.01")
TOLERANCIA = Decimal("1")  # un peso: diferencias de redondeo del origen
DINERO = DecimalField(max_digits=14, decimal_places=2)

# D2: marca del pago del sistema anterior (los usuarios no pueden registrar `sin_dato`).
REFERENCIA = "Pagado en el sistema anterior"
SUFIJO = "(importado del sistema anterior)"

HOJAS = ("por cobrar",)
C_ID = ("identificador",)
C_NUMERO = ("numero poliza", "numero de poliza")
C_ANEXO = ("numero anexo",)
C_ASEGURADORA = ("aseguradora",)
C_VALOR_TOTAL = ("valor prima total",)
C_PRIMA_PAGO = ("prima total del pago",)
C_NUMERO_PAGO = ("numero de pago",)
C_SALDO = ("saldo pendiente oficina",)
C_FECHA_LIMITE = ("fecha limite de pago",)
C_INICIO = ("fecha inicio vigencia poliza",)
C_OBSERVACIONES = ("observaciones pago",)
REQUERIDAS = (C_NUMERO, C_NUMERO_PAGO, C_SALDO)

NUMERO_PAGO = re.compile(r"^\s*(\d{0,9})\s*/\s*(\d{0,9})\s*$")
# D3: orden en que se busca una periodicidad que dé el número de cuotas del origen.
PERIODICIDADES = (P.UNICA, P.ANUAL, P.SEMESTRAL, P.TRIMESTRAL, P.BIMESTRAL, P.MENSUAL)

ERROR = "error"
AVISO = "aviso"


class ArchivoInvalido(ValueError):
    """El libro no es el listado «Por cobrar» (falta la hoja o una columna)."""


@dataclass
class Aviso:
    nivel: str
    poliza: str
    motivo: str
    fila: int | None = None


@dataclass
class Cartera:
    polizas: int = 0
    cuotas: int = 0
    saldo: Decimal = CERO


@dataclass
class Resumen:
    filas: int = 0
    contadores: Counter = field(default_factory=Counter)
    avisos: list[Aviso] = field(default_factory=list)
    antes: Cartera = field(default_factory=Cartera)
    despues: Cartera = field(default_factory=Cartera)
    saldo_listado: Decimal = CERO

    def avisar(self, nivel: str, poliza, motivo: str, fila: Fila | None = None) -> None:
        self.avisos.append(Aviso(nivel, str(poliza), motivo, fila.numero if fila else None))


@dataclass
class Objetivo:
    """Una cuota del plan deseado: lo que debe quedar en la base."""

    numero: int
    fecha: date
    valor: Decimal
    pagado: Decimal
    fila: Fila | None = None

    def estado(self) -> tuple:
        return (self.numero, self.fecha, self.valor, self.pagado)


# --- pagos del sistema anterior (D2) -------------------------------------------------------


def pagos_del_sistema_anterior():
    """Los pagos que dejó esta importación: no son dinero recibido por la aplicación."""
    return PagoCobro.objects.filter(
        recibido_por=PagoCobro.RecibidoPor.SIN_DATO, referencia=REFERENCIA
    )


def es_del_sistema_anterior(pago: PagoCobro) -> bool:
    return pago.recibido_por == PagoCobro.RecibidoPor.SIN_DATO and pago.referencia == REFERENCIA


def _quitar_pagos_del_sistema_anterior(poliza: Poliza) -> Decimal:
    """D4: borra el pago del sistema anterior de la póliza y recalcula lo pagado de sus cuotas
    con las aplicaciones que quedan. Devuelve el valor quitado."""
    pagos = pagos_del_sistema_anterior().filter(poliza=poliza)
    valor = pagos.aggregate(t=Sum("valor"))["t"] or CERO
    if not valor:
        return CERO
    ids = list(AplicacionPago.objects.filter(pago__in=pagos).values_list("cuota_id", flat=True))
    # `QuerySet.delete` no pasa por `RegistroInmutable.delete`: sólo se borra lo que dejó esta
    # importación (nunca un pago registrado por un usuario).
    pagos.delete()
    suma = (
        AplicacionPago.objects.filter(cuota=OuterRef("pk"))
        .order_by()
        .values("cuota")
        .annotate(t=Sum("valor"))
        .values("t")
    )
    Cuota.objects.filter(pk__in=ids).update(
        valor_pagado=Coalesce(Subquery(suma, output_field=DINERO), Value(CERO), output_field=DINERO)
    )
    return valor


def _registrar_pago(poliza: Poliza, usuario, valor: Decimal) -> PagoCobro:
    return guardar(
        PagoCobro(
            poliza=poliza,
            valor=valor,
            fecha=polizas.hoy(),
            referencia=REFERENCIA,
            recibido_por=PagoCobro.RecibidoPor.SIN_DATO,
            medio=PagoCobro.Medio.OTRO,
        ),
        usuario,
    )


def _saldo(poliza: Poliza) -> Decimal:
    """`cuotas.saldo` al centavo (la suma en SQLite trae más decimales)."""
    return Decimal(cuotas.saldo(poliza)).quantize(CENTAVO)


def _pesos(valor: Decimal) -> str:
    return "$ " + f"{valor:,.0f}".replace(",", ".")


# --- lectura ---------------------------------------------------------------------------------


def leer(origen: Path) -> list[Fila]:
    if not origen.is_file():
        raise FileNotFoundError(f"No existe el archivo {origen}")
    hojas = leer_libro(origen)
    hoja = next((h for h in hojas if normalizar(h.nombre) in HOJAS), None)
    if hoja is None and len(hojas) == 1:
        hoja = hojas[0]
    if hoja is None:
        raise ArchivoInvalido(f"El libro {origen.name} no tiene la hoja «Por cobrar»")
    presentes = {normalizar(e) for e in hoja.encabezados}
    faltan = [g[0].upper() for g in REQUERIDAS if not presentes.intersection(g)]
    if faltan:
        raise ArchivoInvalido(f"Faltan columnas en «{hoja.nombre}»: {', '.join(faltan)}")
    return hoja.filas


def _identificador(fila: Fila) -> str:
    return v.texto(fila.get(*C_ID)) or f"fila-{fila.numero}"


def _indice_importadas() -> dict[str, set[int]]:
    """Número normalizado → ids de las pólizas importadas (también por su número en el origen,
    cuando la importación le agregó un sufijo « (2)»)."""
    indice: dict[str, set[int]] = defaultdict(set)
    registros = RegistroImportado.objects.filter(
        fuente=RegistroImportado.Fuente.POLIZAS, entidad=Poliza._meta.label
    ).values_list("objeto_id", "datos")
    origen = {pk: (datos or {}).get("Número en el origen") for pk, datos in registros}
    for pk, numero in Poliza.objects.filter(pk__in=origen).values_list("pk", "numero_normalizado"):
        indice[numero].add(pk)
        if origen[pk]:
            indice[numero_para_buscar(str(origen[pk]))].add(pk)
    return indice


def _candidatas(indice: dict, fila: Fila) -> list[Poliza]:
    """Las pólizas importadas con ese número; varias → la de la misma aseguradora y, si siguen
    varias, la del mismo inicio de vigencia."""
    numero = numero_para_buscar(v.texto(fila.get(*C_NUMERO)))
    ids = indice.get(numero, set())
    candidatas = list(Poliza.objects.filter(pk__in=ids).select_related("aseguradora"))
    if len(candidatas) > 1:
        aseguradora = normalizar(v.texto(fila.get(*C_ASEGURADORA)))
        mismas = [p for p in candidatas if normalizar(p.aseguradora.nombre) == aseguradora]
        candidatas = mismas or candidatas
    if len(candidatas) > 1:
        try:
            inicio = v.fecha(fila.get(*C_INICIO))
        except v.ValorInvalido:
            inicio = None
        mismas = [p for p in candidatas if p.fecha_inicio == inicio]
        candidatas = mismas or candidatas
    return candidatas


# --- pólizas del listado (D3) ----------------------------------------------------------------


@dataclass
class PagoOrigen:
    fila: Fila
    numero: int
    de: int
    valor: Decimal
    saldo: Decimal
    vence: date | None


def _numero_de_pago(texto: str) -> tuple[int, int] | None:
    """`"3/10"` → (3, 10); vacío, `/0`, incoherente o con más de nueve dígitos → None.

    El máximo de cuotas (`MAXIMO_CUOTAS_POLIZA`) lo revisa quien llama, con su propio error."""
    coincide = NUMERO_PAGO.match(texto)
    if not coincide or not coincide.group(1) or not coincide.group(2):
        return None
    n, total = int(coincide.group(1)), int(coincide.group(2))
    if n < 1 or total < 1 or n > total:
        return None
    return n, total


def _pagos_de_origen(poliza: Poliza, filas: list[Fila], r: Resumen) -> list[PagoOrigen] | None:
    """Las filas de la póliza convertidas; None (con el error en el resumen) si no se pueden
    ajustar."""
    pagos = []
    for fila in filas:
        texto = v.texto(fila.get(*C_NUMERO_PAGO))
        numero = _numero_de_pago(texto)
        if numero is None:
            if len(filas) > 1:
                r.avisar(ERROR, poliza, f"Número de pago «{texto}» no válido", fila)
                return None
            r.avisar(AVISO, poliza, f"Número de pago «{texto}»: se toma como cuota única", fila)
            numero = (1, 1)
        if numero[1] > MAXIMO_CUOTAS_POLIZA:
            r.avisar(ERROR, poliza, f"Número de pago «{texto}»: el número de cuotas supera el "
                     f"máximo ({MAXIMO_CUOTAS_POLIZA})", fila)  # fmt: skip
            return None
        try:
            saldo = v.dinero(fila.get(*C_SALDO))
            valor = v.dinero(fila.get(*C_PRIMA_PAGO))
        except v.ValorInvalido as error:
            r.avisar(ERROR, poliza, f"Valor no válido: {error}", fila)
            return None
        if saldo is None:
            r.avisar(ERROR, poliza, "Sin saldo pendiente", fila)
            return None
        if saldo == CERO:
            r.avisar(AVISO, poliza, "Saldo cero: la cuota queda pagada", fila)
        if valor is None or valor < saldo:
            if valor is not None:
                r.avisar(
                    AVISO, poliza, "La prima del pago es menor que el saldo: vale el saldo", fila
                )
            valor = saldo
        try:
            vence = v.fecha(fila.get(*C_FECHA_LIMITE))
        except v.ValorInvalido:
            vence = None
        if vence is None:
            r.avisar(AVISO, poliza, "Sin fecha límite de pago: vence en la fecha del plan", fila)
        pagos.append(PagoOrigen(fila, numero[0], numero[1], valor, saldo, vence))
    if len({p.de for p in pagos}) > 1:
        r.avisar(ERROR, poliza, "Las filas no coinciden en el número de cuotas (n/N)")
        return None
    if len({p.numero for p in pagos}) < len(pagos):
        r.avisar(ERROR, poliza, "Hay un número de pago repetido")
        return None
    return sorted(pagos, key=lambda p: p.numero)


def periodicidad_para(poliza: Poliza, n: int) -> tuple[str, bool]:
    """D3: (periodicidad, ¿da exactamente `n` cuotas?). La actual si ya da `n`; si no, la primera
    que lo dé; si ninguna, la que más se acerca (la actual en un empate)."""
    actual = poliza.periodicidad or cuotas.periodicidad_inicial(poliza)[0]
    inicio, fin = poliza.fecha_inicio, poliza.fecha_fin
    if cuotas.numero_de_cuotas(actual, inicio, fin) == n:
        return actual, True
    for periodicidad in PERIODICIDADES:
        if cuotas.numero_de_cuotas(periodicidad, inicio, fin) == n:
            return periodicidad, True
    distancia = {p: abs(cuotas.numero_de_cuotas(p, inicio, fin) - n) for p in PERIODICIDADES}
    return min(PERIODICIDADES, key=lambda p: (distancia[p], p != actual)), False


def _fechas(poliza: Poliza, periodicidad: str, exacta: bool, pagos: list[PagoOrigen]) -> list:
    """Vencimiento de cada cuota 1..N: la fecha límite del origen; las demás, a intervalos
    regulares desde la primera listada (o el plan de HU-033 si ninguna trae fecha)."""
    n = pagos[0].de
    paso = max(1, round(meses_de_vigencia(poliza.fecha_inicio, poliza.fecha_fin) / n))
    ancla = next((p for p in pagos if p.vence), None)
    if ancla is not None:
        fechas = [sumar_meses(ancla.vence, (k - ancla.numero) * paso) for k in range(1, n + 1)]
    elif exacta:
        fechas = cuotas.fechas_de_vencimiento(periodicidad, poliza.fecha_inicio, poliza.fecha_fin)
    else:
        plazo = timedelta(days=cuotas.DIAS_PLAZO_PAGO)
        fechas = [sumar_meses(poliza.fecha_inicio, k * paso) + plazo for k in range(n)]
    for p in pagos:
        if p.vence:
            fechas[p.numero - 1] = p.vence
    return fechas


def plan_deseado(poliza: Poliza, pagos: list[PagoOrigen], r: Resumen) -> tuple[str, list]:
    """D3: la periodicidad y las cuotas que deben quedar (valor y lo pagado de cada una)."""
    n = pagos[0].de
    periodicidad, exacta = periodicidad_para(poliza, n)
    if not exacta:
        etiqueta = Poliza.Periodicidad(periodicidad).label
        r.avisar(AVISO, poliza, f"Ninguna periodicidad da {n} cuotas: queda {etiqueta} con el plan "
                 f"de {n} cuotas del origen")  # fmt: skip
    fechas = _fechas(poliza, periodicidad, exacta, pagos)
    listadas = {p.numero: p for p in pagos}
    total = Decimal(poliza.total_pagar)
    resto = total - sum((p.valor for p in pagos), CERO)
    libres = [k for k in range(1, n + 1) if k not in listadas]
    if resto < -TOLERANCIA:
        r.avisar(AVISO, poliza, f"Lo listado ({_pesos(total - resto)}) supera el total a pagar "
                 f"({_pesos(total)}): se conserva el saldo del origen")  # fmt: skip
    valores_libres = cuotas.repartir(resto, len(libres)) if libres else []
    valores_libres += [CERO] * (len(libres) - len(valores_libres))
    extra = CERO
    if not libres and resto > TOLERANCIA:
        r.avisar(AVISO, poliza, f"Lo listado es menor que el total a pagar: la diferencia "
                 f"({_pesos(resto)}) se toma como pagada en el sistema anterior")  # fmt: skip
        extra = resto
    objetivo = []
    for k in range(1, n + 1):
        if k in listadas:
            p = listadas[k]
            valor = p.valor + extra
            extra = CERO
            objetivo.append(Objetivo(k, fechas[k - 1], valor, valor - p.saldo, p.fila))
        else:
            valor = valores_libres[libres.index(k)]
            objetivo.append(Objetivo(k, fechas[k - 1], valor, valor))
    return periodicidad, objetivo


def _tiene_pagos_propios(poliza: Poliza) -> bool:
    return (
        PagoCobro.objects.filter(poliza=poliza)
        .exclude(pk__in=pagos_del_sistema_anterior().values("pk"))
        .exists()
    )


def _al_dia(poliza: Poliza, periodicidad: str, objetivo: list[Objetivo]) -> bool:
    """¿La cartera de la póliza ya es la deseada? (entonces no se escribe nada)."""
    actuales = [
        (c.numero, c.fecha_vencimiento, c.valor, c.valor_pagado)
        for c in Cuota.objects.filter(poliza=poliza).order_by("numero")
    ]
    pagos = list(pagos_del_sistema_anterior().filter(poliza=poliza).values_list("valor", flat=True))
    pagado = sum((o.pagado for o in objetivo), CERO)
    return (
        poliza.periodicidad == periodicidad
        and actuales == [o.estado() for o in objetivo]
        and pagos == ([pagado] if pagado else [])
    )


@transaction.atomic
def ajustar_listada(poliza: Poliza, filas: list[Fila], usuario, r: Resumen) -> None:
    """D3: deja la cartera de la póliza igual a sus filas del listado."""
    if _tiene_pagos_propios(poliza):
        r.avisar(
            ERROR, poliza, "Tiene pagos registrados en la aplicación: ajusta su cartera a mano"
        )
        r.contadores["listadas omitidas (pagos de la aplicación)"] += 1
        return
    pagos = _pagos_de_origen(poliza, filas, r)
    if pagos is None:
        r.contadores["listadas omitidas (datos del origen)"] += 1
        return
    try:
        total_origen = v.dinero(filas[0].get(*C_VALOR_TOTAL))
    except v.ValorInvalido:
        total_origen = None
    if total_origen is not None and abs(total_origen - poliza.total_pagar) > TOLERANCIA:
        r.avisar(AVISO, poliza, f"El total del origen ({_pesos(total_origen)}) difiere del total a "
                 f"pagar ({_pesos(poliza.total_pagar)}): no se cambia la prima")  # fmt: skip
        r.contadores["listadas con total distinto (reportadas)"] += 1
    if poliza.estado == Poliza.Estado.CANCELADA:
        r.avisar(AVISO, poliza, "La póliza está cancelada: sus cuotas no aparecen en Por cobrar")
    periodicidad, objetivo = plan_deseado(poliza, pagos, r)
    if _al_dia(poliza, periodicidad, objetivo):
        r.contadores["listadas sin cambios"] += 1
    else:
        _escribir_plan(poliza, periodicidad, objetivo, usuario, pagos, r)
    por_numero = {c.numero: c for c in Cuota.objects.filter(poliza=poliza)}
    for o in objetivo:
        if o.fila is not None:
            datos = o.fila.no_vacias(C_ID)
            registrar_origen(FUENTE, _identificador(o.fila), o.fila, por_numero[o.numero], datos)


def _escribir_plan(poliza, periodicidad, objetivo, usuario, pagos, r: Resumen) -> None:
    saldo_antes = _saldo(poliza)
    quitado = _quitar_pagos_del_sistema_anterior(poliza)
    anterior = poliza.periodicidad
    if periodicidad != anterior:
        poliza.periodicidad = periodicidad
        poliza.forma_pago = cuotas.forma_para(
            periodicidad, poliza.fecha_inicio, poliza.fecha_fin, poliza.forma_pago
        )
        Poliza.objects.filter(pk=poliza.pk).update(
            periodicidad=periodicidad, forma_pago=poliza.forma_pago
        )
        r.contadores["listadas con periodicidad cambiada"] += 1
    existentes = {c.numero: c for c in Cuota.objects.filter(poliza=poliza)}
    Cuota.objects.filter(poliza=poliza, numero__gt=len(objetivo)).delete()
    for o in objetivo:
        cuota = existentes.get(o.numero)
        if cuota is None:
            Cuota.objects.create(
                poliza=poliza,
                numero=o.numero,
                fecha_vencimiento=o.fecha,
                valor=o.valor,
                creado_por=usuario,
                actualizado_por=usuario,
            )
        else:
            Cuota.objects.filter(pk=cuota.pk).update(
                fecha_vencimiento=o.fecha, valor=o.valor, valor_pagado=CERO, actualizado_por=usuario
            )
    pagado = sum((o.pagado for o in objetivo), CERO)
    pago = None
    if pagado > CERO:
        pago = _registrar_pago(poliza, usuario, pagado)
        por_numero = {c.numero: c for c in Cuota.objects.filter(poliza=poliza)}
        for o in objetivo:
            if o.pagado > CERO:
                cuotas.aplicar(pago, o.pagado, por_numero[o.numero])
    saldo = _saldo(poliza)
    pendientes = sum(1 for o in objetivo if o.valor > o.pagado)
    observaciones = [
        v.texto(p.fila.get(*C_OBSERVACIONES)) for p in pagos if p.fila.get(*C_OBSERVACIONES)
    ]
    resumen = (
        f"Ajustó la cartera: {pendientes} de {len(objetivo)} cuotas por cobrar · saldo "
        f"{_pesos(saldo)}"
    )
    if observaciones:
        resumen += f" · {'; '.join(observaciones)}"
    registrar_evento(
        usuario,
        Bitacora.Accion.EDITAR,
        poliza,
        resumen=_con_sufijo(resumen),
        datos={
            "tipo": "pago",
            "origen": "cartera del sistema anterior",
            "identificadores": [_identificador(p.fila) for p in pagos],
            "pago_id": pago.pk if pago else None,
            "pago_anterior_quitado": quitado,
            "periodicidad": {"antes": anterior, "despues": periodicidad},
            "cuotas": [
                {"numero": o.numero, "vence": o.fecha, "valor": o.valor, "pagado": o.pagado}
                for o in objetivo
            ],
            "observaciones": observaciones,
            "cambios": {"saldo": {"antes": saldo_antes, "despues": saldo}},
        },
    )
    r.contadores["listadas ajustadas"] += 1


def _con_sufijo(resumen: str) -> str:
    """El resumen de la bitácora cabe en 255 caracteres y siempre termina con el sufijo."""
    largo = 255 - len(SUFIJO) - 1
    if len(resumen) > largo:
        resumen = resumen[: largo - 1] + "…"
    return f"{resumen} {SUFIJO}"


# --- pólizas que no están en el listado (D2) ------------------------------------------------


@transaction.atomic
def marcar_pagada(poliza: Poliza, usuario, r: Resumen) -> None:
    """D2: lo que la póliza aún deba se da por pagado en el sistema anterior."""
    if poliza.estado == Poliza.Estado.CANCELADA:
        r.contadores["no listadas canceladas (sin tocar)"] += 1
        return
    cuotas.asegurar(poliza, usuario)
    if poliza.total_pagar <= CERO or not Cuota.objects.filter(poliza=poliza).exists():
        r.contadores["no listadas sin valor por cobrar"] += 1
        return
    saldo_antes = _saldo(poliza)
    if saldo_antes == CERO:
        r.contadores["no listadas ya pagadas (sin cambios)"] += 1
        return
    quitado = _quitar_pagos_del_sistema_anterior(poliza)
    valor = _saldo(poliza)
    pago = _registrar_pago(poliza, usuario, valor)
    aplicaciones = cuotas.aplicar(pago, valor)
    registrar_evento(
        usuario,
        Bitacora.Accion.CREAR,
        poliza,
        resumen=_con_sufijo(f"Pagado en el sistema anterior: {_pesos(valor)} · saldo $ 0"),
        datos={
            "tipo": "pago",
            "origen": "cartera del sistema anterior",
            "pago_id": pago.pk,
            "pago_anterior_quitado": quitado,
            "recibido_por": pago.recibido_por,
            "medio": pago.medio,
            "cuotas": [{"cuota_id": a.cuota_id, "valor": a.valor} for a in aplicaciones],
            "cambios": {"saldo": {"antes": saldo_antes, "despues": CERO}},
        },
    )
    r.contadores["no listadas marcadas como pagadas"] += 1
    r.contadores["cuotas dadas por pagadas"] += len(aplicaciones)


# --- conjunto --------------------------------------------------------------------------------


def cartera_por_cobrar() -> Cartera:
    """Lo que muestra Por cobrar (sin filtros de perfil): cuotas con saldo de pólizas no
    canceladas."""
    consulta = Cuota.objects.filter(cuotas.CON_SALDO).exclude(
        poliza__estado=Poliza.Estado.CANCELADA
    )
    agregado = consulta.aggregate(t=Sum(F("valor") - F("valor_pagado")))
    return Cartera(
        polizas=consulta.values("poliza").distinct().count(),
        cuotas=consulta.count(),
        saldo=(agregado["t"] or CERO).quantize(CENTAVO),
    )


# HU-048: lo que puede lanzar una póliza con datos fuera de rango (una validación del modelo, un
# `DataError` de PostgreSQL, un decimal o un entero desbordado).
ERRORES_DE_DATOS = (ValidationError, DatabaseError, ArithmeticError, ValueError)


def _aislada(paso, poliza: Poliza, *args) -> None:
    """Corre `paso` (atómico: un *savepoint* dentro de la importación) para una póliza.

    Si sus datos no se pueden guardar, el *savepoint* se revierte, la póliza queda reportada como
    error y la importación sigue con las demás (antes una celda mala revertía toda la corrida,
    también en la simulación con PostgreSQL). El detalle técnico no va al reporte: puede traer
    valores del origen.
    """
    r: Resumen = args[-1]
    contadores = r.contadores.copy()
    try:
        paso(poliza, *args)
    except ERRORES_DE_DATOS as error:
        r.contadores = contadores  # lo que contó la póliza se revirtió con ella
        motivo = (
            "; ".join(error.messages)
            if isinstance(error, ValidationError)
            else "algún valor está fuera de rango"
        )
        r.avisar(ERROR, poliza, f"No se pudo ajustar su cartera: {motivo}")
        r.contadores["pólizas con error (sin cambios)"] += 1


def importar(origen: Path, usuario, *, aplicar: bool = False) -> Resumen:
    """Simulación por omisión: todo corre en una transacción que se revierte sin `aplicar`."""
    filas = leer(origen)
    r = Resumen(filas=len(filas))
    with transaction.atomic():
        r.antes = cartera_por_cobrar()
        indice = _indice_importadas()
        importadas = set().union(*indice.values()) if indice else set()
        grupos: dict[int, list[Fila]] = defaultdict(list)
        en_listado: set[int] = set()
        for fila in filas:
            try:
                r.saldo_listado += v.dinero(fila.get(*C_SALDO)) or CERO
            except v.ValorInvalido:
                pass
            numero = v.texto(fila.get(*C_NUMERO))
            if not numero:
                r.avisar(ERROR, "—", "Fila sin número de póliza", fila)
                continue
            candidatas = _candidatas(indice, fila)
            en_listado.update(p.pk for p in candidatas)
            if v.texto(fila.get(*C_ANEXO)):
                r.avisar(ERROR, numero, "Pago de un anexo: no se importa (revísalo a mano)", fila)
                continue
            if not candidatas:
                r.avisar(ERROR, numero, "No hay una póliza importada con ese número", fila)
                continue
            if len(candidatas) > 1:
                r.avisar(ERROR, numero, "Varias pólizas importadas con ese número", fila)
                continue
            grupos[candidatas[0].pk].append(fila)
        r.contadores["pólizas en el listado"] = len(grupos)
        for poliza in Poliza.objects.filter(pk__in=grupos).order_by("pk"):
            _aislada(ajustar_listada, poliza, grupos[poliza.pk], usuario, r)
        for poliza in Poliza.objects.filter(pk__in=importadas - en_listado).order_by("pk"):
            _aislada(marcar_pagada, poliza, usuario, r)
        vigentes = [clave_de_origen(_identificador(f)) for f in filas]
        viejos = RegistroImportado.objects.filter(fuente=FUENTE).exclude(identificador__in=vigentes)
        r.contadores["procedencias de filas que ya no están"] = viejos.delete()[0]
        r.despues = cartera_por_cobrar()
        if not aplicar:
            transaction.set_rollback(True)
    return r
