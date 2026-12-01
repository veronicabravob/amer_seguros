"""Comisiones por cobrar a las aseguradoras (HU-036, design D2–D9).

- **Causada** por cuota (D2): lo pagado que causa = Σ `AplicacionPago.valor` de pagos recibidos
  por AMER o por la aseguradora (los reversos de HU-034 entran en negativo); `sin_dato` (los pagos
  anteriores a HU-033 y lo «Pagado en el sistema anterior» de HU-039) nunca. La proporción y el
  redondeo son los de `apps.comisiones.causacion` (los mismos del giro neto de HU-035).
- **Cobrada** (D3): `AplicacionComision` de pagos de comisiones registrados + `DetalleGiro.comision`
  de giros registrados (lo que AMER retuvo al girar neto). Anular un pago o un giro lo descuenta.
- **Por cobrar** = causada − cobrada; negativo = cobrado de más, que el pago siguiente descuenta
  siempre (D5).
- `registrar(...)` (D4), `anular(...)` (D6) y la bitácora (D8). Todo exige `comisiones.cobrar`
  (sólo el Administrador, que es el único con `comisiones.ver`, D7); anular, `comisiones.anular`.
"""

import math
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Max, Min, Q, Sum
from django.utils import timezone

from apps.catalogos.models import Aseguradora
from apps.comisiones import causacion
from apps.core.busqueda import normalizar
from apps.core.excepciones import ReglaDeNegocio
from apps.core.filtros import aplicar
from apps.core.limites import MENSAJE_ANIO, fecha_razonable
from apps.core.models import Bitacora
from apps.core.permisos import verificar_permiso
from apps.core.services import guardar, registrar_evento
from apps.polizas import services as polizas
from apps.polizas.models import AplicacionPago, Cuota, PagoCobro
from apps.usuarios.permisos import puede

from .giros import CENTAVO, CERO, _datos_aseguradora, _etiqueta, _pesos, _total_cuotas
from .models import AplicacionComision, DetalleGiro, GiroAseguradora, PagoComisionAseguradora
from .recibos import _validar_motivo

TAM_PAGINA = 25
TAM_MAXIMO = 100
CAUSAN = (PagoCobro.RecibidoPor.AMER, PagoCobro.RecibidoPor.ASEGURADORA)
REGISTRADO = PagoComisionAseguradora.Estado.REGISTRADO
ANULADO = PagoComisionAseguradora.Estado.ANULADO
VIAS = dict(PagoCobro.RecibidoPor.choices)

MENSAJE_ASEGURADORA = "Elige la aseguradora que pagó las comisiones"
MENSAJE_FECHA = "La fecha del pago no puede ser posterior a hoy"
MENSAJE_MEDIO = "Elige un medio válido"
MENSAJE_REFERENCIA = "Escribe la referencia del pago (número de la consignación o soporte)"
MENSAJE_RETENCIONES = "Las retenciones no pueden ser negativas"
MENSAJE_SIN_SELECCION = "Selecciona al menos una cuota o registra todo lo pendiente"
MENSAJE_CUOTA = "Una de las cuotas no es de esta aseguradora o ya no tiene comisión por cobrar"
MENSAJE_VALOR = (
    "El valor a cobrar de la cuota {etiqueta} debe ser mayor que cero y no mayor que {pendiente}"
)
MENSAJE_VALOR_TOTAL = "El valor recibido debe ser mayor que cero y no mayor que {pendiente}"
MENSAJE_SIN_SALDO = (
    "El pago no tiene saldo: lo cobrado de más a esta aseguradora cubre lo seleccionado"
)
MENSAJE_YA_ANULADO = "El pago de comisiones ya está anulado"


def formato_numero(consecutivo: int) -> str:
    """D1: `PC-000042`."""
    return f"PC-{consecutivo:06d}"


def _dec(valor) -> Decimal:
    """SQLite devuelve las sumas sin escala: siempre dos decimales."""
    return Decimal(valor or 0).quantize(CENTAVO)


# --- causada y cobrada (D2, D3) -------------------------------------------------------------


@dataclass
class CuotaComision:
    """La comisión de una cuota: lo pagado que la causa, causada, cobrada y por cobrar."""

    cuota: Cuota
    pagado: Decimal = CERO
    desde: date | None = None
    vias: set = field(default_factory=set)
    causada: causacion.Causada = causacion.Causada(CERO, CERO)
    cobrada_pagos: Decimal = CERO
    cobrada_giros: Decimal = CERO

    @property
    def cobrada(self) -> Decimal:
        return self.cobrada_pagos + self.cobrada_giros

    @property
    def pendiente(self) -> Decimal:
        return self.causada.neta - self.cobrada

    @property
    def orden(self) -> tuple:
        """La que se pagó hace más tiempo primero (D4: «todo» con valor)."""
        return (self.desde or date.max, self.cuota.poliza.numero, self.cuota.numero)


def _filtro(consulta, campo_cuota: str, aseguradora_id: int | None):
    if aseguradora_id is None:
        return consulta
    return consulta.filter(**{f"{campo_cuota}__poliza__aseguradora_id": aseguradora_id})


def cuotas_comision(aseguradora_id: int | None = None) -> dict[int, CuotaComision]:
    """Todas las cuotas con comisión causada o cobrada (de una aseguradora o de todas), por id."""
    pagado = (
        _filtro(
            AplicacionPago.objects.filter(pago__recibido_por__in=CAUSAN), "cuota", aseguradora_id
        )
        .order_by()
        .values("cuota_id", "pago__recibido_por")
        .annotate(t=Sum("valor"), desde=Min("pago__fecha", filter=Q(valor__gt=0)))
    )
    cobrado_pagos = (
        _filtro(AplicacionComision.objects.filter(pago__estado=REGISTRADO), "cuota", aseguradora_id)
        .order_by()
        .values("cuota_id")
        .annotate(t=Sum("valor"))
    )
    cobrado_giros = (
        _filtro(
            DetalleGiro.objects.filter(giro__estado=GiroAseguradora.Estado.REGISTRADO).exclude(
                comision=0
            ),
            "aplicacion__cuota",
            aseguradora_id,
        )
        .order_by()
        .values("aplicacion__cuota_id")
        .annotate(t=Sum("comision"))
    )
    datos: dict[int, dict] = defaultdict(
        lambda: {"pagado": CERO, "desde": None, "vias": set(), "pagos": CERO, "giros": CERO}
    )
    for f in pagado:
        d = datos[f["cuota_id"]]
        d["pagado"] += _dec(f["t"])
        d["vias"].add(f["pago__recibido_por"])
        if f["desde"] is not None and (d["desde"] is None or f["desde"] < d["desde"]):
            d["desde"] = f["desde"]
    for f in cobrado_pagos:
        datos[f["cuota_id"]]["pagos"] += _dec(f["t"])
    for f in cobrado_giros:
        datos[f["aplicacion__cuota_id"]]["giros"] += _dec(f["t"])

    cuotas = Cuota.objects.filter(pk__in=list(datos)).select_related(
        "poliza__cliente", "poliza__aseguradora"
    )
    resultado: dict[int, CuotaComision] = {}
    por_poliza: dict[int, list[CuotaComision]] = defaultdict(list)
    for cuota in cuotas:
        d = datos[cuota.pk]
        c = CuotaComision(
            cuota=cuota,
            pagado=d["pagado"],
            desde=d["desde"],
            vias={VIAS[v] for v in d["vias"]},
            cobrada_pagos=d["pagos"],
            cobrada_giros=d["giros"],
        )
        resultado[cuota.pk] = c
        por_poliza[cuota.poliza_id].append(c)
    for lista in por_poliza.values():
        poliza = lista[0].cuota.poliza
        causadas = causacion.causada_por_cuota(
            poliza, [(c.cuota.numero, c.cuota.pk, c.pagado) for c in lista]
        )
        for c in lista:
            c.causada = causadas[c.cuota.pk]
    return {
        pk: c for pk, c in resultado.items() if c.causada.neta or c.cobrada_pagos or c.cobrada_giros
    }


def resumen(usuario) -> dict:
    """`GET /api/cobros/comisiones-por-cobrar`: por aseguradora (D3)."""
    por_aseguradora: dict[int, list[CuotaComision]] = defaultdict(list)
    for c in cuotas_comision().values():
        por_aseguradora[c.cuota.poliza.aseguradora_id].append(c)
    filas = []
    for aseguradora in Aseguradora.objects.filter(pk__in=list(por_aseguradora)):
        cuotas = por_aseguradora[aseguradora.pk]
        con_saldo = [c for c in cuotas if c.pendiente > 0]
        causada = sum((c.causada.neta for c in cuotas), CERO)
        cobrada = sum((c.cobrada for c in cuotas), CERO)
        filas.append(
            {
                "aseguradora_id": aseguradora.pk,
                "aseguradora": aseguradora.nombre,
                "nit": aseguradora.nit,
                "gira_neto": aseguradora.gira_neto,
                "causada": causada,
                "cobrada": cobrada,
                "cobrada_giros": sum((c.cobrada_giros for c in cuotas), CERO),
                "por_cobrar": causada - cobrada,
                "cobrado_de_mas": sum((c.pendiente for c in cuotas if c.pendiente < 0), CERO),
                "cuotas": len(con_saldo),
                "desde": min((c.desde for c in con_saldo if c.desde), default=None),
            }
        )
    filas.sort(key=lambda f: (-f["por_cobrar"], normalizar(f["aseguradora"])))
    return {
        "resultados": filas,
        "totales": {
            clave: sum((f[clave] for f in filas), CERO)
            for clave in ("causada", "cobrada", "cobrada_giros", "por_cobrar")
        }
        | {"cuotas": sum(f["cuotas"] for f in filas)},
    }


def _fila_cuota(c: CuotaComision, totales: dict[int, int]) -> dict:
    poliza = c.cuota.poliza
    return {
        "cuota_id": c.cuota.pk,
        "etiqueta": _etiqueta(c.cuota, totales),
        "poliza_id": poliza.pk,
        "poliza_numero": poliza.numero,
        "cliente": poliza.cliente.nombre,
        "documento": poliza.cliente.documento,
        "estado_poliza": poliza.estado,
        "fecha_pago": c.desde,
        "vias": sorted(c.vias),
        "pagado": c.pagado,
        "bruta": c.causada.bruta,
        "retenciones": c.causada.retenciones,
        "causada": c.causada.neta,
        "cobrada_pagos": c.cobrada_pagos,
        "cobrada_giros": c.cobrada_giros,
        "cobrada": c.cobrada,
        "por_cobrar": c.pendiente,
        "cobrado_de_mas": c.pendiente < 0,
    }


def detalle(usuario, aseguradora_id: int, saldadas: bool = False) -> dict:
    """`GET /api/cobros/comisiones-por-cobrar/{id}`: cuotas con saldo (y las saldadas si se
    piden), totales de la aseguradora (D3)."""
    aseguradora = Aseguradora.objects.get(pk=aseguradora_id)
    todas = list(cuotas_comision(aseguradora.pk).values())
    visibles = todas if saldadas else [c for c in todas if c.pendiente != 0]
    visibles.sort(key=lambda c: c.orden)
    totales_cuotas = _total_cuotas({c.cuota.poliza_id for c in visibles})
    por_cobrar = sum((c.pendiente for c in todas if c.pendiente > 0), CERO)
    de_mas = sum((c.pendiente for c in todas if c.pendiente < 0), CERO)
    return {
        "aseguradora": _datos_aseguradora(aseguradora),
        "cuotas": [_fila_cuota(c, totales_cuotas) for c in visibles],
        "totales": {
            "causada": sum((c.causada.neta for c in todas), CERO),
            "cobrada": sum((c.cobrada for c in todas), CERO),
            "cobrada_giros": sum((c.cobrada_giros for c in todas), CERO),
            "por_cobrar": por_cobrar,
            "cobrado_de_mas": de_mas,
            "saldo": por_cobrar + de_mas,
            "cuotas": sum(1 for c in todas if c.pendiente > 0),
        },
        "puede_registrar": por_cobrar + de_mas > 0,
    }


# --- registrar (D4, D5) ---------------------------------------------------------------------


def _validar_cabecera(datos: dict) -> dict:
    hoy = polizas.hoy()
    fecha = datos.get("fecha") or hoy
    errores = {}
    if fecha > hoy:
        errores["fecha"] = MENSAJE_FECHA
    elif not fecha_razonable(fecha):
        errores["fecha"] = MENSAJE_ANIO
    medio = datos.get("medio") or ""
    if medio not in GiroAseguradora.Medio.values:
        errores["medio"] = MENSAJE_MEDIO
    referencia = " ".join((datos.get("referencia") or "").split())[:120]
    if not referencia:
        errores["referencia"] = MENSAJE_REFERENCIA
    retenciones = datos.get("retenciones") or CERO
    if retenciones < 0:
        errores["retenciones"] = MENSAJE_RETENCIONES
    if errores:
        raise ValidationError(errores)
    observacion = " ".join((datos.get("observacion") or "").split())[:300]
    return {
        "fecha": fecha,
        "medio": medio,
        "referencia": referencia,
        "observacion": observacion,
        "retenciones": retenciones,
    }


def _todo(cuotas: dict[int, CuotaComision], valor: Decimal | None) -> dict[int, Decimal]:
    """D4: todo lo pendiente o, con `valor`, de la cuota pagada hace más tiempo a la más nueva."""
    positivas = sorted((c for c in cuotas.values() if c.pendiente > 0), key=lambda c: c.orden)
    if valor is None:
        return {c.cuota.pk: c.pendiente for c in positivas}
    de_mas = sum((c.pendiente for c in cuotas.values() if c.pendiente < 0), CERO)
    disponible = sum((c.pendiente for c in positivas), CERO) + de_mas
    if valor <= 0 or valor > disponible:
        raise ValidationError(
            {"valor": MENSAJE_VALOR_TOTAL.format(pendiente=_pesos(max(disponible, CERO)))}
        )
    restante = valor - de_mas  # lo cobrado de más se descuenta siempre (D5)
    seleccion = {}
    for c in positivas:
        if restante <= 0:
            break
        parte = min(c.pendiente, restante)
        seleccion[c.cuota.pk] = parte
        restante -= parte
    return seleccion


def _seleccion(cuotas: dict[int, CuotaComision], datos: dict) -> dict[int, Decimal]:
    """Cuota → valor a cobrar de las cuotas con saldo (todo, todo con valor o lo elegido)."""
    if datos.get("todo"):
        return _todo(cuotas, datos.get("valor"))
    elegidas = datos.get("cuotas") or []
    if not elegidas:
        raise ValidationError({"cuotas": MENSAJE_SIN_SELECCION})
    seleccion = {}
    totales = _total_cuotas({c.cuota.poliza_id for c in cuotas.values()})
    for item in elegidas:
        cuota = cuotas.get(item["cuota_id"])
        if cuota is None or cuota.pendiente <= 0 or item["cuota_id"] in seleccion:
            raise ValidationError({"cuotas": MENSAJE_CUOTA})
        valor = item.get("valor")
        valor = cuota.pendiente if valor is None else valor
        if valor <= 0 or valor > cuota.pendiente:
            raise ValidationError(
                {
                    "cuotas": MENSAJE_VALOR.format(
                        etiqueta=_etiqueta(cuota.cuota, totales), pendiente=_pesos(cuota.pendiente)
                    )
                }
            )
        seleccion[item["cuota_id"]] = valor
    return seleccion


def siguiente_consecutivo() -> int:
    ultimo = PagoComisionAseguradora.objects.aggregate(m=Max("consecutivo"))["m"]
    return (ultimo or 0) + 1


@transaction.atomic
def registrar(usuario, datos: dict, request=None) -> PagoComisionAseguradora:
    """`POST /api/cobros/pagos-comision` (CA-3): pago de comisiones aplicado a las cuotas
    elegidas (o a todo lo pendiente), con lo cobrado de más descontado (D4, D5)."""
    verificar_permiso(usuario, "comisiones.cobrar", request=request)
    aseguradora = (
        Aseguradora.objects.select_for_update().filter(pk=datos.get("aseguradora_id") or 0).first()
    )
    if aseguradora is None:
        raise ValidationError({"aseguradora_id": MENSAJE_ASEGURADORA})
    cabecera = _validar_cabecera(datos)
    cuotas = cuotas_comision(aseguradora.pk)
    seleccion = _seleccion(cuotas, datos)
    partes = {pk: c.pendiente for pk, c in cuotas.items() if c.pendiente < 0}
    partes.update(seleccion)
    valor = sum(partes.values(), CERO)
    if valor <= 0:
        raise ReglaDeNegocio("pago_comision_sin_saldo", MENSAJE_SIN_SALDO)
    consecutivo = siguiente_consecutivo()
    pago = guardar(
        PagoComisionAseguradora(
            consecutivo=consecutivo,
            numero=formato_numero(consecutivo),
            aseguradora=aseguradora,
            valor=valor,
            **cabecera,
        ),
        usuario,
    )
    AplicacionComision.objects.bulk_create(
        AplicacionComision(pago=pago, cuota_id=pk, valor=v) for pk, v in partes.items()
    )
    de_mas = sum((v for v in partes.values() if v < 0), CERO)
    n = len(seleccion)
    registrar_evento(
        usuario,
        Bitacora.Accion.CREAR,
        pago,
        resumen=f"Registró el pago de comisiones {pago.numero} de {aseguradora.nombre} por "
        f"{_pesos(valor)} ({n} cuota{'s' if n != 1 else ''})",
        datos={
            "aseguradora_id": aseguradora.pk,
            "referencia": pago.referencia,
            "medio": pago.medio,
            "valor": valor,
            "retenciones": pago.retenciones,
            "cobrado_de_mas": de_mas,
            "cuotas": sorted(seleccion),
            "todo": bool(datos.get("todo")),
        },
    )
    return pago


@transaction.atomic
def anular(usuario, pago_id: int, motivo: str | None, request=None) -> PagoComisionAseguradora:
    """D6: Anulado con motivo; lo cobrado vuelve a quedar por cobrar."""
    verificar_permiso(usuario, "comisiones.anular", request=request)
    pago = PagoComisionAseguradora.objects.select_for_update().get(pk=pago_id)
    if pago.estado == ANULADO:
        raise ReglaDeNegocio("pago_comision_anulado", MENSAJE_YA_ANULADO)
    texto = _validar_motivo(motivo)
    pago.estado = ANULADO
    pago.motivo_anulacion = texto
    pago.anulado_en = timezone.now()
    pago.anulado_por = usuario
    guardar(pago, usuario)
    registrar_evento(
        usuario,
        Bitacora.Accion.CAMBIAR_ESTADO,
        pago,
        resumen=f"Anuló el pago de comisiones {pago.numero}: {texto}",
        datos={
            "cambios": {"estado": {"antes": "registrado", "despues": "anulado"}},
            "motivo": texto,
            "valor": pago.valor,
        },
    )
    return pago


# --- consulta (D9) --------------------------------------------------------------------------


def fila(pago: PagoComisionAseguradora) -> dict:
    return {
        "id": pago.pk,
        "numero": pago.numero,
        "fecha": pago.fecha,
        "aseguradora_id": pago.aseguradora_id,
        "aseguradora": pago.aseguradora.nombre,
        "medio": pago.medio,
        "medio_texto": pago.get_medio_display(),
        "referencia": pago.referencia,
        "valor": pago.valor,
        "retenciones": pago.retenciones,
        "estado": pago.estado,
        "estado_texto": pago.get_estado_display(),
    }


def listar(
    usuario,
    aseguradora_id: list[int] | int | None,
    pagina: int = 1,
    tam: int = TAM_PAGINA,
    aseguradora_excluir: list[int] | int | None = None,
) -> dict:
    """`GET /api/cobros/pagos-comision`: del más reciente al más antiguo."""
    consulta = PagoComisionAseguradora.objects.select_related("aseguradora")
    # HU-047: una o varias aseguradoras, o todas menos `aseguradora_excluir`.
    consulta = aplicar(consulta, "aseguradora_id", aseguradora_id, aseguradora_excluir)
    total = consulta.count()
    tam = max(1, min(tam, TAM_MAXIMO))
    paginas = max(1, math.ceil(total / tam))
    pagina = max(1, min(pagina, paginas))
    inicio = (pagina - 1) * tam
    pagos = consulta.order_by("-fecha", "-consecutivo")[inicio : inicio + tam]
    aseguradoras = Aseguradora.objects.filter(
        pk__in=PagoComisionAseguradora.objects.values("aseguradora_id")
    )
    return {
        "resultados": [fila(p) for p in pagos],
        "total": total,
        "pagina": pagina,
        "tam": tam,
        "paginas": paginas,
        "aseguradoras": sorted(
            ({"id": a.pk, "nombre": a.nombre} for a in aseguradoras),
            key=lambda o: normalizar(o["nombre"]),
        ),
    }


def detalle_pago(usuario, pago_id: int) -> dict:
    """`GET /api/cobros/pagos-comision/{id}`: el comprobante con las cuotas cobradas."""
    pago = PagoComisionAseguradora.objects.select_related(
        "aseguradora", "creado_por", "anulado_por"
    ).get(pk=pago_id)
    aplicaciones = list(
        AplicacionComision.objects.filter(pago=pago).select_related("cuota__poliza__cliente")
    )
    totales = _total_cuotas({a.cuota.poliza_id for a in aplicaciones})
    aplicaciones.sort(key=lambda a: (a.cuota.poliza.numero, a.cuota.numero))
    return {
        **fila(pago),
        "observacion": pago.observacion,
        "aseguradora_detalle": _datos_aseguradora(pago.aseguradora),
        "registrado_por": pago.creado_por.nombre if pago.creado_por_id else None,
        "registrado_en": pago.creado_en,
        "motivo_anulacion": pago.motivo_anulacion,
        "anulado_en": pago.anulado_en,
        "anulado_por": pago.anulado_por.nombre if pago.anulado_por_id else None,
        "cobrado_de_mas": sum((a.valor for a in aplicaciones if a.valor < 0), CERO),
        "cuotas": [
            {
                "cuota_id": a.cuota_id,
                "etiqueta": _etiqueta(a.cuota, totales),
                "poliza_id": a.cuota.poliza_id,
                "poliza_numero": a.cuota.poliza.numero,
                "cliente": a.cuota.poliza.cliente.nombre,
                "documento": a.cuota.poliza.cliente.documento,
                "valor": a.valor,
            }
            for a in aplicaciones
        ],
        "puede_anular": pago.estado == REGISTRADO and puede(usuario, "comisiones.anular"),
    }
