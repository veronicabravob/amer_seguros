"""Bitácora de cobro y cartera de la póliza (HU-029 design D1–D9, HU-033 D5–D8).

- `estado_de_cobro(poliza)`: saldo pendiente (suma de los saldos de las cuotas; sin cuotas, total a
  pagar − pagos; RN-3 y D4) y estado de cobro derivado (Pagada, Pago comprometido, En mora,
  Pendiente; D3). HU-033 D7: una cuota vencida también deja la póliza En mora.
- `bitacora(usuario, poliza_id)`: estado, cuotas, gestiones y pagos (CA-1 y la cartera de HU-033).
- `registrar_gestion(...)`: canal (RN-1), resultado, observación y próximo contacto (CA-1, CA-2).
- `registrar_pago(...)`: valor ≤ saldo (RN-3), quién lo recibió y el medio (HU-033 D6), aplicado a
  las cuotas, recibo de caja si lo recibió AMER (HU-034 D4) y evento en la actividad (CA-3).
- `revertir_pago(...)`: HU-034 D5, el pago de reverso al anular su recibo de caja.
- `cambiar_periodicidad(...)`: HU-033 D5, regenera sólo las cuotas sin abonos.
- `con_cobro_pendiente(polizas, dia)`: las pólizas cuyo próximo contacto ya llegó y aún deben
  (CA-5) y, con `incluir_vencidas`, las que tienen cuotas vencidas (HU-033 D7). Sin las vencidas,
  alimenta los compromisos de cobro de «Para hoy» del tablero (HU-038 D7).

Gestiones y pagos no se editan ni se borran (RN-2): se corrigen con un registro nuevo.
"""

from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import (
    Count,
    DecimalField,
    F,
    IntegerField,
    Min,
    OuterRef,
    Q,
    QuerySet,
    Subquery,
    Sum,
    Value,
)
from django.db.models.functions import Coalesce, Least

from apps.core.excepciones import ReglaDeNegocio
from apps.core.limites import MENSAJE_ANIO, fecha_razonable
from apps.core.models import Bitacora
from apps.core.permisos import verificar_permiso
from apps.core.services import guardar, registrar_evento
from apps.usuarios.permisos import puede

from . import cuotas, plan_pago, services
from .models import Cuota, GestionCobro, PagoCobro, Poliza

CERO = Decimal("0")
PESO = Decimal("1")
CENTAVO = Decimal("0.01")

ESTADO_PAGADA = "Pagada"
ESTADO_COMPROMETIDO = "Pago comprometido"
ESTADO_MORA = "En mora"
ESTADO_PENDIENTE = "Pendiente"

MENSAJE_FECHA_COMPROMISO = "Indica la fecha en que el cliente se comprometió a pagar"
MENSAJE_COMPROMISO_PASADO = "La fecha comprometida no puede ser anterior a hoy"
MENSAJE_PROXIMO_PASADO = "El próximo contacto no puede ser anterior a hoy"
MENSAJE_OBSERVACION = "Escribe qué se habló con el cliente"
MENSAJE_VALOR = "El valor del pago debe ser mayor que cero"
MENSAJE_EXCEDE = "El pago no puede exceder el saldo pendiente ({saldo})"
MENSAJE_FECHA_FUTURA = "La fecha del pago no puede ser posterior a hoy"
MENSAJE_SIN_SALDO = "La póliza no tiene saldo pendiente"
MENSAJE_RECIBIDO = "Indica quién recibió el pago: AMER o la aseguradora"
MENSAJE_MEDIO = "Elige un medio de pago válido"
MENSAJE_CUOTA = "La cuota no es de esta póliza o ya está pagada"
MENSAJE_PERIODICIDAD = "Elige una periodicidad válida"
MENSAJE_CANCELADA = "La póliza está cancelada: su plan de cuotas no cambia"

# HU-033 D6: quién recibió un pago nuevo (`sin_dato` sólo lo deja la migración).
RECIBIDO_VALIDO = (PagoCobro.RecibidoPor.AMER.value, PagoCobro.RecibidoPor.ASEGURADORA.value)
DINERO = DecimalField(max_digits=14, decimal_places=2)


def _pesos(valor: Decimal) -> str:
    return "$ " + f"{al_peso(valor):,.0f}".replace(",", ".")


def al_peso(valor: Decimal) -> Decimal:
    """HU-058: el valor como lo muestra la pantalla (al peso, la mitad hacia arriba)."""
    return Decimal(valor).quantize(PESO, ROUND_HALF_UP)


def sin_centavos_pendientes(saldo: Decimal) -> Decimal:
    """HU-058: un saldo de menos de un peso no se cobra."""
    return saldo if saldo >= PESO else CERO


@dataclass(frozen=True)
class EstadoCobro:
    estado: str
    total_pagar: Decimal
    pagado: Decimal
    saldo: Decimal
    fecha_compromiso: date | None
    proximo_contacto: date | None
    pendiente: bool
    # HU-033 D7.
    periodicidad: str | None = None
    cuotas_vencidas: int = 0
    saldo_vencido: Decimal = CERO


def _ultima_gestion(poliza: Poliza) -> GestionCobro | None:
    return poliza.gestiones_cobro.order_by("-creado_en", "-id").first()


def estado_de_cobro(poliza: Poliza, hoy: date | None = None) -> EstadoCobro:
    """D3 y D4: estado y saldo derivados; nunca se guardan ni se capturan a mano."""
    hoy = hoy or services.hoy()
    pagado = (poliza.pagos_cobro.aggregate(t=Sum("valor"))["t"] or CERO).quantize(CENTAVO)
    plan = list(Cuota.objects.filter(poliza=poliza))
    if plan:
        saldo = sum((c.saldo for c in plan), CERO)
    else:
        saldo = sin_centavos_pendientes(poliza.total_pagar - pagado)
    vencidas = (
        [c for c in plan if c.saldo > CERO and c.fecha_vencimiento < hoy]
        if cuotas.se_cobra(poliza)
        else []
    )
    ultima = _ultima_gestion(poliza)
    compromiso = (
        ultima.fecha_compromiso
        if ultima is not None and ultima.resultado == GestionCobro.Resultado.PAGO_COMPROMETIDO
        else None
    )
    proximo = ultima.proximo_contacto if ultima is not None else None
    if saldo == CERO:
        estado = ESTADO_PAGADA
    elif compromiso is not None and compromiso >= hoy:
        estado = ESTADO_COMPROMETIDO
    elif compromiso is not None or vencidas:
        estado = ESTADO_MORA
    else:
        estado = ESTADO_PENDIENTE
    return EstadoCobro(
        estado=estado,
        total_pagar=poliza.total_pagar,
        pagado=pagado,
        saldo=saldo,
        fecha_compromiso=compromiso,
        proximo_contacto=proximo,
        pendiente=saldo > CERO and proximo is not None and proximo <= hoy,
        periodicidad=poliza.get_periodicidad_display() if poliza.periodicidad else None,
        cuotas_vencidas=len(vencidas),
        saldo_vencido=sum((c.saldo for c in vencidas), CERO),
    )


# --- CA-5: cobros pendientes para la bandeja ------------------------------------------------


def con_cobro_pendiente(
    polizas: QuerySet, dia: date | None = None, incluir_vencidas: bool = True
) -> QuerySet:
    """Pólizas de `polizas` con saldo cuyo próximo contacto (de la última gestión) es hoy o antes
    y, con `incluir_vencidas` (HU-033 D7), las no canceladas con alguna cuota vencida.

    Anota `proximo_cobro`, `pagado_cobro`, `primera_vencida`, `cuotas_vencidas`, `saldo_cuotas`
    y `fecha_cobro` (la más antigua entre el próximo contacto y la primera cuota vencida), que
    ordena los compromisos de cobro de «Para hoy» (`apps.tablero.services.para_hoy`, HU-038).
    """
    dia = dia or services.hoy()
    ultima = GestionCobro.objects.filter(poliza=OuterRef("pk")).order_by("-creado_en", "-id")
    pagado = (
        PagoCobro.objects.filter(poliza=OuterRef("pk"))
        .order_by()
        .values("poliza")
        .annotate(t=Sum("valor"))
        .values("t")
    )
    de_la_poliza = Cuota.objects.filter(poliza=OuterRef("pk")).order_by().values("poliza")
    vencidas = de_la_poliza.filter(cuotas.condicion_estado("vencida", dia))
    con_saldo = de_la_poliza.filter(cuotas.CON_SALDO)
    anotadas = polizas.annotate(
        proximo_cobro=Subquery(ultima.values("proximo_contacto")[:1]),
        pagado_cobro=Coalesce(
            Subquery(pagado, output_field=DINERO), Value(CERO), output_field=DINERO
        ),
        primera_vencida=Subquery(vencidas.annotate(m=Min("fecha_vencimiento")).values("m")),
        cuotas_vencidas=Coalesce(
            Subquery(vencidas.annotate(n=Count("pk")).values("n"), output_field=IntegerField()),
            Value(0),
        ),
        saldo_cuotas=Subquery(
            con_saldo.annotate(t=Sum(F("valor") - F("valor_pagado"))).values("t"),
            output_field=DINERO,
        ),
    )
    condicion = Q(proximo_cobro__isnull=False, proximo_cobro__lte=dia) & Q(
        total_pagar__gte=F("pagado_cobro") + Value(PESO, output_field=DINERO)
    )
    if not incluir_vencidas:
        return anotadas.filter(condicion).annotate(fecha_cobro=F("proximo_cobro"))
    condicion |= Q(primera_vencida__isnull=False) & ~Q(estado=Poliza.Estado.CANCELADA)
    # LEAST con nulos difiere entre motores: se le pasan dos valores nunca nulos a la vez.
    return anotadas.filter(condicion).annotate(
        fecha_cobro=Least(
            Coalesce("proximo_cobro", "primera_vencida"),
            Coalesce("primera_vencida", "proximo_cobro"),
        )
    )


def saldo_de_fila(poliza: Poliza) -> Decimal:
    """El saldo de una póliza anotada por `con_cobro_pendiente`: el de sus cuotas o, si no
    tiene, total − pagos."""
    saldo_cuotas = getattr(poliza, "saldo_cuotas", None)
    if saldo_cuotas is not None:
        return saldo_cuotas
    if Cuota.objects.filter(poliza=poliza).exists():
        return CERO
    return sin_centavos_pendientes(
        poliza.total_pagar - (getattr(poliza, "pagado_cobro", None) or CERO)
    )


# --- consulta (CA-1, CA-4, HU-033 cartera) --------------------------------------------------


def _puede_cambiar_periodicidad(usuario, poliza: Poliza) -> bool:
    return cuotas.se_cobra(poliza) and services.puede_editar(usuario, poliza)


def bitacora(usuario, poliza_id: int) -> dict:
    """`GET /api/polizas/{id}/cobros`: estado, cuotas, gestiones y pagos (con `cobros.ver`).

    HU-033 D8: si la póliza es anterior y aún no tiene cuotas, se materializan aquí (una vez).
    """
    poliza = services.obtener_poliza(usuario, poliza_id)
    cuotas.asegurar(poliza, usuario)
    hoy = services.hoy()
    estado = estado_de_cobro(poliza, hoy)
    return {
        **estado.__dict__,
        "periodicidad_valor": poliza.periodicidad or None,
        "puede_registrar": puede(usuario, "cobros.registrar"),
        "puede_cambiar_periodicidad": _puede_cambiar_periodicidad(usuario, poliza),
        # HU-059.
        "forma_pago": poliza.forma_pago,
        "dia_pago": poliza.dia_pago,
        "numero_cuotas": poliza.numero_cuotas,
        "valores_cuotas": poliza.valores_cuotas or [],
        "puede_cambiar_plan": plan_pago.puede_cambiar(usuario, poliza),
        "plan_texto": plan_pago.texto(poliza),
        "cuotas": cuotas.filas(poliza, hoy),
        "gestiones": list(
            poliza.gestiones_cobro.select_related("creado_por").order_by("-creado_en", "-id")
        ),
        "pagos": list(
            poliza.pagos_cobro.select_related("creado_por", "recibo", "reversa_de__recibo")
            .prefetch_related("aplicaciones__cuota", "reverso")
            .order_by("-creado_en", "-id")
        ),
    }


# --- registro de gestiones (CA-1, CA-2) -----------------------------------------------------


def _validar_gestion(datos: dict, hoy: date) -> dict:
    errores = {}
    resultado = datos.get("resultado")
    compromiso = datos.get("fecha_compromiso")
    proximo = datos.get("proximo_contacto")
    if not (datos.get("observacion") or "").strip():
        errores["observacion"] = MENSAJE_OBSERVACION
    if resultado == GestionCobro.Resultado.PAGO_COMPROMETIDO:
        if compromiso is None:
            errores["fecha_compromiso"] = MENSAJE_FECHA_COMPROMISO
        elif compromiso < hoy:
            errores["fecha_compromiso"] = MENSAJE_COMPROMISO_PASADO
        elif not fecha_razonable(compromiso):
            errores["fecha_compromiso"] = MENSAJE_ANIO
    else:
        compromiso = None
    if proximo is not None and proximo < hoy:
        errores["proximo_contacto"] = MENSAJE_PROXIMO_PASADO
    elif not fecha_razonable(proximo):
        errores["proximo_contacto"] = MENSAJE_ANIO
    if errores:
        raise ValidationError(errores)
    # D5: con compromiso y sin próximo contacto, se vuelve a llamar el día comprometido.
    if proximo is None and compromiso is not None:
        proximo = compromiso
    return {"fecha_compromiso": compromiso, "proximo_contacto": proximo}


@transaction.atomic
def registrar_gestion(usuario, poliza_id: int, datos: dict, request=None) -> GestionCobro:
    """`POST /api/polizas/{id}/cobros`. Sin `cobros.registrar` → 403 (auditado)."""
    verificar_permiso(usuario, "cobros.registrar", request=request)
    poliza = services.obtener_poliza(usuario, poliza_id)
    fechas = _validar_gestion(datos, services.hoy())
    gestion = guardar(
        GestionCobro(
            poliza=poliza,
            canal=datos.get("canal"),
            resultado=datos.get("resultado"),
            observacion=" ".join(datos["observacion"].split()),
            **fechas,
        ),
        usuario,
    )
    resumen = (
        f"Gestión de cobro por {gestion.get_canal_display()}: {gestion.get_resultado_display()}"
    )
    if gestion.fecha_compromiso:
        resumen += f" para el {gestion.fecha_compromiso.strftime('%d/%m/%Y')}"
    registrar_evento(
        usuario,
        Bitacora.Accion.CREAR,
        poliza,
        resumen=resumen,
        datos={"tipo": "cobro", "gestion_id": gestion.pk, "resultado": gestion.resultado},
    )
    return gestion


# --- registro de pagos (CA-3, RN-3, HU-033 D6) ----------------------------------------------


def _validar_pago(poliza: Poliza, datos: dict, saldo: Decimal, hoy: date) -> tuple:
    """Errores de formato (422) del pago; devuelve (fecha, recibido_por, medio, cuota)."""
    valor = datos.get("valor")
    errores = {}
    if valor is None or valor <= 0:
        errores["valor"] = MENSAJE_VALOR
    elif saldo == CERO:
        errores["valor"] = MENSAJE_SIN_SALDO
    elif valor > al_peso(saldo):
        # HU-058: se puede pagar el saldo redondeado que ve el usuario (p. ej. $ 350.200 de un
        # saldo de $ 350.199,60); los centavos de más no se aplican a ninguna cuota.
        errores["valor"] = MENSAJE_EXCEDE.format(saldo=_pesos(saldo))
    fecha = datos.get("fecha") or hoy
    if fecha > hoy:
        errores["fecha"] = MENSAJE_FECHA_FUTURA
    elif not fecha_razonable(fecha):
        errores["fecha"] = MENSAJE_ANIO
    recibido_por = datos.get("recibido_por") or PagoCobro.RecibidoPor.AMER
    if recibido_por not in RECIBIDO_VALIDO:
        errores["recibido_por"] = MENSAJE_RECIBIDO
    medio = datos.get("medio") or PagoCobro.Medio.OTRO
    if medio not in PagoCobro.Medio.values:
        errores["medio"] = MENSAJE_MEDIO
    cuota = None
    if datos.get("cuota_id") is not None:
        cuota = (
            Cuota.objects.filter(pk=datos["cuota_id"], poliza=poliza)
            .filter(cuotas.CON_SALDO)
            .first()
        )
        if cuota is None:
            errores["cuota_id"] = MENSAJE_CUOTA
    if errores:
        raise ValidationError(errores)
    return fecha, recibido_por, medio, cuota


@transaction.atomic
def registrar_pago(usuario, poliza_id: int, datos: dict, request=None) -> PagoCobro:
    """`POST /api/polizas/{id}/pagos`. El valor no puede exceder el saldo (RN-3).

    HU-033 D6: registra quién lo recibió y el medio, y lo aplica a las cuotas más antiguas (o
    primero a la cuota elegida).
    """
    verificar_permiso(usuario, "cobros.registrar", request=request)
    poliza = services.obtener_poliza(usuario, poliza_id)
    poliza = Poliza.objects.select_for_update().get(pk=poliza.pk)
    cuotas.asegurar(poliza, usuario)
    hoy = services.hoy()
    saldo = estado_de_cobro(poliza, hoy).saldo
    fecha, recibido_por, medio, cuota = _validar_pago(poliza, datos, saldo, hoy)
    valor = datos["valor"]
    referencia = " ".join((datos.get("referencia") or "").split())
    recibo = None
    if recibido_por == PagoCobro.RecibidoPor.AMER:
        # HU-034 D4 (CA-1): el pago inmutable nace con su recibo; los de la aseguradora, nunca.
        from apps.cobros import recibos

        recibo = recibos.emitir(usuario, poliza, valor=valor, medio=medio, referencia=referencia)
    pago = guardar(
        PagoCobro(
            poliza=poliza,
            valor=valor,
            fecha=fecha,
            referencia=referencia,
            recibido_por=recibido_por,
            medio=medio,
            recibo=recibo,
        ),
        usuario,
    )
    aplicaciones = cuotas.aplicar(pago, valor, cuota)
    nuevo = sin_centavos_pendientes(max(CERO, saldo - valor))
    registrar_evento(
        usuario,
        Bitacora.Accion.CREAR,
        poliza,
        resumen=f"Registró un pago de {_pesos(valor)} · saldo {_pesos(nuevo)}",
        datos={
            "tipo": "pago",
            "pago_id": pago.pk,
            "recibido_por": recibido_por,
            "medio": medio,
            "recibo": recibo.numero if recibo else None,
            "cuotas": [{"cuota_id": a.cuota_id, "valor": a.valor} for a in aplicaciones],
            "cambios": {"saldo": {"antes": saldo, "despues": nuevo}},
        },
    )
    return pago


# --- reverso al anular un recibo (HU-034 D5) ------------------------------------------------


def revertir_pago(usuario, pago: PagoCobro, recibo_numero: str, motivo: str) -> PagoCobro:
    """Crea el pago de reverso de `pago` (valor negativo a las mismas cuotas) y deja el evento en
    la actividad de la póliza. Lo llama `apps.cobros.recibos.anular` dentro de su transacción."""
    poliza = Poliza.objects.select_for_update().get(pk=pago.poliza_id)
    saldo = estado_de_cobro(poliza).saldo
    reverso = guardar(
        PagoCobro(
            poliza=poliza,
            valor=-pago.valor,
            fecha=services.hoy(),
            referencia=f"Anulación {recibo_numero}"[:120],
            recibido_por=pago.recibido_por,
            medio=pago.medio,
            reversa_de=pago,
        ),
        usuario,
    )
    aplicaciones = cuotas.revertir(reverso, pago)
    nuevo = saldo + pago.valor
    registrar_evento(
        usuario,
        Bitacora.Accion.CREAR,
        poliza,
        resumen=f"Anuló el pago de {_pesos(pago.valor)} (recibo {recibo_numero}) · saldo "
        f"{_pesos(nuevo)}",
        datos={
            "tipo": "reverso",
            "pago_id": pago.pk,
            "reverso_id": reverso.pk,
            "recibo": recibo_numero,
            "motivo": motivo,
            "cuotas": [{"cuota_id": a.cuota_id, "valor": a.valor} for a in aplicaciones],
            "cambios": {"saldo": {"antes": saldo, "despues": nuevo}},
        },
    )
    return reverso


# --- periodicidad (HU-033 D5) ---------------------------------------------------------------


@transaction.atomic
def cambiar_periodicidad(usuario, poliza_id: int, periodicidad: str | None, request=None) -> Poliza:
    """`PUT /api/polizas/{id}/periodicidad`: exige poder editar la póliza (403) y que no esté
    cancelada (409). Regenera sólo las cuotas sin abonos."""
    poliza = services.obtener_poliza(usuario, poliza_id)
    services.exigir_edicion(usuario, poliza, request)
    poliza = Poliza.objects.select_for_update().get(pk=poliza.pk)
    if not cuotas.se_cobra(poliza):
        raise ReglaDeNegocio("poliza_cancelada", MENSAJE_CANCELADA)
    if periodicidad not in Poliza.Periodicidad.values:
        raise ValidationError({"periodicidad": MENSAJE_PERIODICIDAD})
    cuotas.asegurar(poliza, usuario)
    anterior = poliza.periodicidad
    if anterior == periodicidad:
        return poliza
    poliza.periodicidad = periodicidad
    poliza.forma_pago = cuotas.forma_para(
        periodicidad, poliza.fecha_inicio, poliza.fecha_fin, poliza.forma_pago
    )
    guardar(poliza, usuario)
    cambio = cuotas.sincronizar(poliza, usuario)
    etiquetas = dict(Poliza.Periodicidad.choices)
    registrar_evento(
        usuario,
        Bitacora.Accion.EDITAR,
        poliza,
        resumen=f"Cambió la periodicidad de {etiquetas.get(anterior, '—')} a "
        f"{etiquetas[periodicidad]}",
        datos={
            "tipo": "periodicidad",
            "cambios": {"periodicidad": {"antes": anterior, "despues": periodicidad}},
            "cuotas_creadas": cambio.creadas,
            "cuotas_borradas": cambio.borradas,
        },
    )
    return poliza
