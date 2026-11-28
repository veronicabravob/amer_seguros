"""Bitácora de cobro de la póliza (HU-029, design D1–D9).

- `estado_de_cobro(poliza)`: saldo pendiente (total a pagar − pagos, RN-3 y D4) y estado de cobro
  derivado (Pagada, Pago comprometido, En mora, Pendiente; D3).
- `bitacora(usuario, poliza_id)`: estado, gestiones y pagos, del más reciente al más antiguo (CA-1).
- `registrar_gestion(...)`: canal (RN-1), resultado, observación y próximo contacto (CA-1, CA-2).
- `registrar_pago(...)`: valor ≤ saldo (RN-3) y evento en la actividad (CA-3).
- `con_cobro_pendiente(polizas, dia)`: las pólizas cuyo próximo contacto ya llegó y aún deben
  (CA-5). Es lo que conecta `apps.tablero.services.cobros_pendientes` (HU-022).

Gestiones y pagos no se editan ni se borran (RN-2): se corrigen con un registro nuevo.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import DecimalField, F, OuterRef, QuerySet, Subquery, Sum, Value
from django.db.models.functions import Coalesce

from apps.core.models import Bitacora
from apps.core.permisos import verificar_permiso
from apps.core.services import guardar, registrar_evento
from apps.usuarios.permisos import puede

from . import services
from .models import GestionCobro, PagoCobro, Poliza

CERO = Decimal("0")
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


def _pesos(valor: Decimal) -> str:
    return "$ " + f"{valor:,.0f}".replace(",", ".")


@dataclass(frozen=True)
class EstadoCobro:
    estado: str
    total_pagar: Decimal
    pagado: Decimal
    saldo: Decimal
    fecha_compromiso: date | None
    proximo_contacto: date | None
    pendiente: bool


def _ultima_gestion(poliza: Poliza) -> GestionCobro | None:
    return poliza.gestiones_cobro.order_by("-creado_en", "-id").first()


def estado_de_cobro(poliza: Poliza, hoy: date | None = None) -> EstadoCobro:
    """D3 y D4: estado y saldo derivados; nunca se guardan ni se capturan a mano."""
    hoy = hoy or services.hoy()
    pagado = (poliza.pagos_cobro.aggregate(t=Sum("valor"))["t"] or CERO).quantize(CENTAVO)
    saldo = max(CERO, poliza.total_pagar - pagado)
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
    elif compromiso is not None:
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
    )


# --- CA-5: cobros pendientes para la bandeja ------------------------------------------------


def con_cobro_pendiente(polizas: QuerySet, dia: date | None = None) -> QuerySet:
    """Pólizas de `polizas` con saldo cuyo próximo contacto (de la última gestión) es hoy o antes.

    Punto de conexión de la bandeja "Requiere tu atención" (HU-022): en E7,
    `apps.tablero.services.cobros_pendientes(polizas)` debe devolver
    `cobros.con_cobro_pendiente(polizas, hoy())`.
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
    dinero = DecimalField(max_digits=14, decimal_places=2)
    return (
        polizas.annotate(
            proximo_cobro=Subquery(ultima.values("proximo_contacto")[:1]),
            pagado_cobro=Coalesce(
                Subquery(pagado, output_field=dinero), Value(CERO), output_field=dinero
            ),
        )
        .filter(proximo_cobro__isnull=False, proximo_cobro__lte=dia)
        .filter(total_pagar__gt=F("pagado_cobro"))
    )


# --- consulta (CA-1, CA-4) ------------------------------------------------------------------


def bitacora(usuario, poliza_id: int) -> dict:
    """`GET /api/polizas/{id}/cobros`: estado, gestiones y pagos (lectura con `cobros.ver`)."""
    poliza = services.obtener_poliza(usuario, poliza_id)
    estado = estado_de_cobro(poliza)
    return {
        **estado.__dict__,
        "puede_registrar": puede(usuario, "cobros.registrar"),
        "gestiones": list(
            poliza.gestiones_cobro.select_related("creado_por").order_by("-creado_en", "-id")
        ),
        "pagos": list(
            poliza.pagos_cobro.select_related("creado_por").order_by("-creado_en", "-id")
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
    else:
        compromiso = None
    if proximo is not None and proximo < hoy:
        errores["proximo_contacto"] = MENSAJE_PROXIMO_PASADO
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


# --- registro de pagos (CA-3, RN-3) ---------------------------------------------------------


@transaction.atomic
def registrar_pago(usuario, poliza_id: int, datos: dict, request=None) -> PagoCobro:
    """`POST /api/polizas/{id}/pagos`. El valor no puede exceder el saldo (RN-3)."""
    verificar_permiso(usuario, "cobros.registrar", request=request)
    poliza = services.obtener_poliza(usuario, poliza_id)
    poliza = Poliza.objects.select_for_update().get(pk=poliza.pk)
    hoy = services.hoy()
    saldo = estado_de_cobro(poliza, hoy).saldo
    valor = datos.get("valor")
    errores = {}
    if valor is None or valor <= 0:
        errores["valor"] = MENSAJE_VALOR
    elif saldo == CERO:
        errores["valor"] = MENSAJE_SIN_SALDO
    elif valor > saldo:
        errores["valor"] = MENSAJE_EXCEDE.format(saldo=_pesos(saldo))
    fecha = datos.get("fecha") or hoy
    if fecha > hoy:
        errores["fecha"] = MENSAJE_FECHA_FUTURA
    if errores:
        raise ValidationError(errores)
    pago = guardar(
        PagoCobro(
            poliza=poliza,
            valor=valor,
            fecha=fecha,
            referencia=" ".join((datos.get("referencia") or "").split()),
        ),
        usuario,
    )
    nuevo = saldo - valor
    registrar_evento(
        usuario,
        Bitacora.Accion.CREAR,
        poliza,
        resumen=f"Registró un pago de {_pesos(valor)} · saldo {_pesos(nuevo)}",
        datos={
            "tipo": "pago",
            "pago_id": pago.pk,
            "cambios": {"saldo": {"antes": saldo, "despues": nuevo}},
        },
    )
    return pago
