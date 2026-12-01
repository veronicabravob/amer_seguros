"""Por pagar a aseguradoras y giros (HU-035, design D2–D9).

- Lo adeudado se calcula por **aplicación** de un pago recibido por AMER (D2):
  `pendiente = valor − Σ DetalleGiro.valor de giros registrados`. Los reversos de HU-034 son
  aplicaciones negativas, así que todo queda neto; `aseguradora` y `sin_dato` nunca entran.
- Se muestra **por cuota**; una cuota con pendiente negativo es saldo a favor de AMER (D5).
- `registrar(...)`: reparte el valor de cada cuota entre sus aplicaciones (D3), descuenta siempre
  los saldos a favor, la comisión si la aseguradora gira neto (D4) y deja la bitácora (D8).
- `anular(...)`: el giro deja de contar como girado (D6).
- HU-020 RN-2 (D7): los valores de comisión sólo van a quien tiene `comisiones.ver`; los demás
  reciben `null` y el neto a girar (lo que necesitan para transferir).
"""

import math
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Count, DecimalField, F, Max, Q, QuerySet, Sum, Value
from django.db.models.functions import Coalesce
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
from apps.polizas.models import AplicacionPago, Cuota, PagoCobro, Poliza
from apps.usuarios.permisos import puede

from .models import DetalleGiro, GiroAseguradora
from .recibos import _validar_motivo

CERO = Decimal("0.00")
CENTAVO = Decimal("0.01")
TAM_PAGINA = 25
TAM_MAXIMO = 100
DINERO = DecimalField(max_digits=14, decimal_places=2)
AMER = PagoCobro.RecibidoPor.AMER
REGISTRADO = GiroAseguradora.Estado.REGISTRADO
ANULADO = GiroAseguradora.Estado.ANULADO

MENSAJE_ASEGURADORA = "Elige la aseguradora a la que se gira"
MENSAJE_FECHA = "La fecha del giro no puede ser posterior a hoy"
MENSAJE_MEDIO = "Elige un medio válido"
MENSAJE_REFERENCIA = "Escribe la referencia del giro (número de la transferencia o soporte)"
MENSAJE_SIN_SELECCION = "Selecciona al menos una cuota o gira todo lo pendiente"
MENSAJE_CUOTA = "Una de las cuotas no es de esta aseguradora o ya no tiene saldo por girar"
MENSAJE_VALOR = (
    "El valor a girar de la cuota {etiqueta} debe ser mayor que cero y no mayor que {pendiente}"
)
MENSAJE_SIN_SALDO = "El giro no tiene saldo: los saldos a favor de AMER cubren lo seleccionado"
MENSAJE_YA_ANULADO = "El giro ya está anulado"

GIRADO = Coalesce(
    Sum("detalles_giro__valor", filter=Q(detalles_giro__giro__estado=REGISTRADO)),
    Value(CERO),
    output_field=DINERO,
)


def _pesos(valor) -> str:
    signo = "−" if valor < 0 else ""
    return f"{signo}$ " + f"{abs(valor):,.0f}".replace(",", ".")


def formato_numero(consecutivo: int) -> str:
    """D1: `GA-000042`."""
    return f"GA-{consecutivo:06d}"


def comision_de(poliza: Poliza, valor: Decimal) -> Decimal:
    """D4: comisión neta de la agencia proporcional a lo girado, redondeada al peso (la misma
    proporción con la que HU-036 causa la comisión, `apps.comisiones.causacion`)."""
    return causacion.comision_neta_de(poliza, valor)


def ve_comisiones(usuario) -> bool:
    """HU-020 RN-2: sólo con `comisiones.ver` el API entrega valores de comisión (D7)."""
    return puede(usuario, "comisiones.ver")


def _sumas(consulta: QuerySet, clave: str) -> dict:
    """Σ `valor` agrupada por `clave`, con dos decimales (SQLite devuelve la suma sin escala)."""
    filas = consulta.order_by().values(clave).annotate(t=Sum("valor")).values_list(clave, "t")
    return {k: Decimal(t).quantize(CENTAVO) for k, t in filas}


# --- lo adeudado (D2) -----------------------------------------------------------------------


def aplicaciones_amer() -> QuerySet:
    """Aplicaciones de pagos recibidos por AMER (los reversos incluidos, en negativo)."""
    return AplicacionPago.objects.filter(pago__recibido_por=AMER)


def aplicaciones_con_pendiente(aseguradora_id: int | None = None) -> QuerySet:
    """Aplicaciones `amer` con algo por girar (o un saldo a favor), con `girado` y `pendiente`."""
    consulta = aplicaciones_amer()
    if aseguradora_id is not None:
        consulta = consulta.filter(cuota__poliza__aseguradora_id=aseguradora_id)
    return (
        consulta.annotate(girado=GIRADO)
        .annotate(pendiente=F("valor") - F("girado"))
        .exclude(pendiente=0)
    )


def _numero_de_recibo(pago: PagoCobro) -> str | None:
    if pago.recibo_id:
        return pago.recibo.numero
    original = pago.reversa_de
    if original is not None and original.recibo_id:
        return original.recibo.numero
    return None


@dataclass
class CuotaPorGirar:
    """Una cuota con sus aplicaciones pendientes (D2)."""

    cuota: Cuota
    aplicaciones: list = field(default_factory=list)

    @property
    def pendiente(self) -> Decimal:
        return sum((a.pendiente for a in self.aplicaciones), CERO)

    @property
    def desde(self) -> date:
        positivas = [a.pago.fecha for a in self.aplicaciones if a.pendiente > 0]
        return min(positivas or [a.pago.fecha for a in self.aplicaciones])

    def comision(self, gira_neto: bool) -> Decimal:
        if not gira_neto:
            return CERO
        poliza = self.cuota.poliza
        return sum((comision_de(poliza, a.pendiente) for a in self.aplicaciones), CERO)


def cuotas_por_girar(aseguradora_id: int | None = None) -> dict[int, CuotaPorGirar]:
    """Las cuotas con aplicaciones pendientes, por id (incluye las de pendiente ≤ 0)."""
    aplicaciones = aplicaciones_con_pendiente(aseguradora_id).select_related(
        "cuota__poliza__cliente",
        "cuota__poliza__aseguradora",
        "pago__recibo",
        "pago__reversa_de__recibo",
    )
    cuotas: dict[int, CuotaPorGirar] = {}
    for aplicacion in aplicaciones.order_by("pago__fecha", "pk"):
        cuotas.setdefault(aplicacion.cuota_id, CuotaPorGirar(aplicacion.cuota)).aplicaciones.append(
            aplicacion
        )
    return cuotas


def resumen(usuario) -> dict:
    """`GET /api/cobros/por-pagar`: por aseguradora, recibido, girado y saldo (D2)."""
    recibido = _sumas(aplicaciones_amer(), "cuota__poliza__aseguradora_id")
    girado = _sumas(DetalleGiro.objects.filter(giro__estado=REGISTRADO), "giro__aseguradora_id")
    por_aseguradora: dict[int, list[CuotaPorGirar]] = defaultdict(list)
    for cuota in cuotas_por_girar().values():
        por_aseguradora[cuota.cuota.poliza.aseguradora_id].append(cuota)
    filas = []
    for aseguradora in Aseguradora.objects.filter(pk__in=set(recibido) | set(girado)):
        cuotas = por_aseguradora.get(aseguradora.pk, [])
        con_saldo = [c for c in cuotas if c.pendiente > 0]
        saldo = recibido.get(aseguradora.pk, CERO) - girado.get(aseguradora.pk, CERO)
        comision = sum((c.comision(aseguradora.gira_neto) for c in cuotas), CERO)
        filas.append(
            {
                "aseguradora_id": aseguradora.pk,
                "aseguradora": aseguradora.nombre,
                "nit": aseguradora.nit,
                "gira_neto": aseguradora.gira_neto,
                "recibido": recibido.get(aseguradora.pk, CERO),
                "girado": girado.get(aseguradora.pk, CERO),
                "saldo": saldo,
                "a_favor": sum((c.pendiente for c in cuotas if c.pendiente < 0), CERO),
                "comision": comision,
                "neto": saldo - comision,
                "cuotas": len(con_saldo),
                "desde": min((c.desde for c in con_saldo), default=None),
            }
        )
    filas.sort(key=lambda f: (-f["saldo"], normalizar(f["aseguradora"])))
    if not ve_comisiones(usuario):
        for f in filas:
            f["comision"] = None
    return {
        "resultados": filas,
        "totales": {
            "recibido": sum((f["recibido"] for f in filas), CERO),
            "girado": sum((f["girado"] for f in filas), CERO),
            "saldo": sum((f["saldo"] for f in filas), CERO),
            "cuotas": sum(f["cuotas"] for f in filas),
        },
    }


def _total_cuotas(poliza_ids) -> dict[int, int]:
    return dict(
        Cuota.objects.filter(poliza_id__in=poliza_ids)
        .order_by()
        .values("poliza_id")
        .annotate(n=Count("pk"))
        .values_list("poliza_id", "n")
    )


def _etiqueta(cuota: Cuota, totales: dict[int, int]) -> str:
    return f"{cuota.numero}/{totales.get(cuota.poliza_id, cuota.numero)}"


def _datos_aseguradora(aseguradora: Aseguradora) -> dict:
    return {
        "id": aseguradora.pk,
        "nombre": aseguradora.nombre,
        "nit": aseguradora.nit,
        "cuenta_bancaria": aseguradora.cuenta_bancaria,
        "email": aseguradora.email,
        "gira_neto": aseguradora.gira_neto,
    }


def detalle(usuario, aseguradora_id: int) -> dict:
    """`GET /api/cobros/por-pagar/{id}`: las cuotas por girar y los saldos a favor (D2, D5)."""
    aseguradora = Aseguradora.objects.get(pk=aseguradora_id)
    cuotas = [c for c in cuotas_por_girar(aseguradora.pk).values() if c.pendiente != 0]
    ids = [c.cuota.pk for c in cuotas]
    recibido_cuota = _sumas(aplicaciones_amer().filter(cuota_id__in=ids), "cuota_id")
    girado_cuota = _sumas(
        DetalleGiro.objects.filter(giro__estado=REGISTRADO, aplicacion__cuota_id__in=ids),
        "aplicacion__cuota_id",
    )
    totales_cuotas = _total_cuotas({c.cuota.poliza_id for c in cuotas})
    cuotas.sort(key=lambda c: (c.desde, c.cuota.poliza.numero, c.cuota.numero))
    filas = []
    for c in cuotas:
        poliza = c.cuota.poliza
        recibos = []
        for aplicacion in c.aplicaciones:
            numero = _numero_de_recibo(aplicacion.pago)
            if numero and numero not in recibos:
                recibos.append(numero)
        filas.append(
            {
                "cuota_id": c.cuota.pk,
                "etiqueta": _etiqueta(c.cuota, totales_cuotas),
                "poliza_id": poliza.pk,
                "poliza_numero": poliza.numero,
                "cliente": poliza.cliente.nombre,
                "documento": poliza.cliente.documento,
                "fecha_pago": c.desde,
                "recibos": recibos,
                "recibido": recibido_cuota.get(c.cuota.pk, CERO),
                "girado": girado_cuota.get(c.cuota.pk, CERO),
                "pendiente": c.pendiente,
                "comision": c.comision(aseguradora.gira_neto),
                "neto": c.pendiente - c.comision(aseguradora.gira_neto),
                "a_favor": c.pendiente < 0,
            }
        )
    por_girar = sum((f["pendiente"] for f in filas if f["pendiente"] > 0), CERO)
    a_favor = sum((f["pendiente"] for f in filas if f["pendiente"] < 0), CERO)
    comision = sum((f["comision"] for f in filas), CERO)
    ve = ve_comisiones(usuario)
    if not ve:
        for f in filas:
            f["comision"] = None
    return {
        "aseguradora": _datos_aseguradora(aseguradora),
        "cuotas": filas,
        "totales": {
            "por_girar": por_girar,
            "a_favor": a_favor,
            "saldo": por_girar + a_favor,
            "comision": comision if ve else None,
            "neto": por_girar + a_favor - comision,
            "cuotas": sum(1 for f in filas if f["pendiente"] > 0),
        },
        "puede_girar": por_girar + a_favor > 0,
    }


# --- registrar (D3–D5) ----------------------------------------------------------------------


def _repartir(cuota: CuotaPorGirar, valor: Decimal) -> list[tuple]:
    """D3: las aplicaciones negativas completas y luego las positivas, de la más antigua."""
    negativas = [a for a in cuota.aplicaciones if a.pendiente < 0]
    partes = [(a, a.pendiente) for a in negativas]
    restante = valor - sum((a.pendiente for a in negativas), CERO)
    for aplicacion in (a for a in cuota.aplicaciones if a.pendiente > 0):
        if restante <= 0:
            break
        parte = min(aplicacion.pendiente, restante)
        partes.append((aplicacion, parte))
        restante -= parte
    return partes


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
    if errores:
        raise ValidationError(errores)
    observacion = " ".join((datos.get("observacion") or "").split())[:300]
    return {"fecha": fecha, "medio": medio, "referencia": referencia, "observacion": observacion}


def _seleccion(cuotas: dict[int, CuotaPorGirar], datos: dict) -> dict[int, Decimal]:
    """Cuota → valor a girar de las cuotas con saldo (todo o lo elegido, D3)."""
    if datos.get("todo"):
        return {pk: c.pendiente for pk, c in cuotas.items() if c.pendiente > 0}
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
    ultimo = GiroAseguradora.objects.aggregate(m=Max("consecutivo"))["m"]
    return (ultimo or 0) + 1


@transaction.atomic
def registrar(usuario, datos: dict, request=None) -> GiroAseguradora:
    """`POST /api/cobros/giros` (CA-3, CA-4): giro de las cuotas elegidas (o de todo lo
    pendiente), con los saldos a favor descontados y la comisión si la aseguradora gira neto."""
    verificar_permiso(usuario, "giros.registrar", request=request)
    aseguradora = (
        Aseguradora.objects.select_for_update().filter(pk=datos.get("aseguradora_id") or 0).first()
    )
    if aseguradora is None:
        raise ValidationError({"aseguradora_id": MENSAJE_ASEGURADORA})
    cabecera = _validar_cabecera(datos)
    cuotas = cuotas_por_girar(aseguradora.pk)
    seleccion = _seleccion(cuotas, datos)
    partes = []
    for cuota in cuotas.values():
        if cuota.pendiente <= 0:  # D5: saldos a favor y aplicaciones que se anulan entre sí.
            partes += [(a, a.pendiente) for a in cuota.aplicaciones]
    for pk, valor in seleccion.items():
        partes += _repartir(cuotas[pk], valor)
    total_primas = sum((valor for _a, valor in partes), CERO)
    if total_primas <= 0:
        raise ReglaDeNegocio("giro_sin_saldo", MENSAJE_SIN_SALDO)
    gira_neto = aseguradora.gira_neto
    detalles = [
        DetalleGiro(
            aplicacion=aplicacion,
            valor=valor,
            comision=comision_de(aplicacion.cuota.poliza, valor) if gira_neto else CERO,
        )
        for aplicacion, valor in partes
    ]
    total_comision = sum((d.comision for d in detalles), CERO)
    consecutivo = siguiente_consecutivo()
    giro = guardar(
        GiroAseguradora(
            consecutivo=consecutivo,
            numero=formato_numero(consecutivo),
            aseguradora=aseguradora,
            gira_neto=gira_neto,
            total_primas=total_primas,
            total_comision=total_comision,
            valor=total_primas - total_comision,
            **cabecera,
        ),
        usuario,
    )
    for detalle_giro in detalles:
        detalle_giro.giro = giro
    DetalleGiro.objects.bulk_create(detalles)
    a_favor = sum((v for _a, v in partes if v < 0), CERO)
    n_cuotas = len(seleccion)
    registrar_evento(
        usuario,
        Bitacora.Accion.CREAR,
        giro,
        resumen=f"Registró el giro {giro.numero} a {aseguradora.nombre} por {_pesos(giro.valor)} "
        f"({n_cuotas} cuota{'s' if n_cuotas != 1 else ''})",
        datos={
            "aseguradora_id": aseguradora.pk,
            "referencia": giro.referencia,
            "medio": giro.medio,
            "total_primas": total_primas,
            "total_comision": total_comision,
            "saldo_a_favor": a_favor,
            "cuotas": sorted(seleccion),
            "todo": bool(datos.get("todo")),
        },
    )
    return giro


@transaction.atomic
def anular(usuario, giro_id: int, motivo: str | None, request=None) -> GiroAseguradora:
    """D6: Anulado con motivo; lo girado vuelve a quedar pendiente."""
    verificar_permiso(usuario, "giros.anular", request=request)
    giro = GiroAseguradora.objects.select_for_update().get(pk=giro_id)
    if giro.estado == ANULADO:
        raise ReglaDeNegocio("giro_anulado", MENSAJE_YA_ANULADO)
    texto = _validar_motivo(motivo)
    giro.estado = ANULADO
    giro.motivo_anulacion = texto
    giro.anulado_en = timezone.now()
    giro.anulado_por = usuario
    guardar(giro, usuario)
    registrar_evento(
        usuario,
        Bitacora.Accion.CAMBIAR_ESTADO,
        giro,
        resumen=f"Anuló el giro {giro.numero}: {texto}",
        datos={
            "cambios": {"estado": {"antes": "registrado", "despues": "anulado"}},
            "motivo": texto,
            "valor": giro.valor,
        },
    )
    return giro


# --- consulta (D9) --------------------------------------------------------------------------


def fila(giro: GiroAseguradora, ve: bool = True) -> dict:
    return {
        "id": giro.pk,
        "numero": giro.numero,
        "fecha": giro.fecha,
        "aseguradora_id": giro.aseguradora_id,
        "aseguradora": giro.aseguradora.nombre,
        "medio": giro.medio,
        "medio_texto": giro.get_medio_display(),
        "referencia": giro.referencia,
        "gira_neto": giro.gira_neto,
        "total_primas": giro.total_primas,
        "total_comision": giro.total_comision if ve else None,
        "valor": giro.valor,
        "estado": giro.estado,
        "estado_texto": giro.get_estado_display(),
    }


def listar(
    usuario,
    aseguradora_id: list[int] | int | None,
    pagina: int = 1,
    tam: int = TAM_PAGINA,
    aseguradora_excluir: list[int] | int | None = None,
) -> dict:
    """`GET /api/cobros/giros`: del más reciente al más antiguo."""
    consulta = GiroAseguradora.objects.select_related("aseguradora")
    # HU-047: una o varias aseguradoras, o todas menos `aseguradora_excluir`.
    consulta = aplicar(consulta, "aseguradora_id", aseguradora_id, aseguradora_excluir)
    total = consulta.count()
    tam = max(1, min(tam, TAM_MAXIMO))
    paginas = max(1, math.ceil(total / tam))
    pagina = max(1, min(pagina, paginas))
    inicio = (pagina - 1) * tam
    giros = consulta.order_by("-fecha", "-consecutivo")[inicio : inicio + tam]
    aseguradoras = Aseguradora.objects.filter(
        pk__in=GiroAseguradora.objects.values("aseguradora_id")
    )
    return {
        "resultados": [fila(g, ve_comisiones(usuario)) for g in giros],
        "total": total,
        "pagina": pagina,
        "tam": tam,
        "paginas": paginas,
        "aseguradoras": sorted(
            ({"id": a.pk, "nombre": a.nombre} for a in aseguradoras),
            key=lambda o: normalizar(o["nombre"]),
        ),
    }


def detalle_giro(usuario, giro_id: int) -> dict:
    """`GET /api/cobros/giros/{id}`: el comprobante con las cuotas giradas."""
    giro = GiroAseguradora.objects.select_related("aseguradora", "creado_por", "anulado_por").get(
        pk=giro_id
    )
    detalles = DetalleGiro.objects.filter(giro=giro).select_related(
        "aplicacion__cuota__poliza__cliente",
        "aplicacion__pago__recibo",
        "aplicacion__pago__reversa_de__recibo",
    )
    por_cuota: dict[int, dict] = {}
    cuotas: dict[int, Cuota] = {}
    for d in detalles:
        cuota = d.aplicacion.cuota
        cuotas[cuota.pk] = cuota
        datos = por_cuota.setdefault(cuota.pk, {"valor": CERO, "comision": CERO, "recibos": []})
        datos["valor"] += d.valor
        datos["comision"] += d.comision
        numero = _numero_de_recibo(d.aplicacion.pago)
        if numero and numero not in datos["recibos"]:
            datos["recibos"].append(numero)
    totales = _total_cuotas({c.poliza_id for c in cuotas.values()})
    orden = sorted(cuotas.values(), key=lambda c: (c.poliza.numero, c.numero))
    ve = ve_comisiones(usuario)
    return {
        **fila(giro, ve),
        "observacion": giro.observacion,
        "aseguradora_detalle": _datos_aseguradora(giro.aseguradora),
        "registrado_por": giro.creado_por.nombre if giro.creado_por_id else None,
        "registrado_en": giro.creado_en,
        "motivo_anulacion": giro.motivo_anulacion,
        "anulado_en": giro.anulado_en,
        "anulado_por": giro.anulado_por.nombre if giro.anulado_por_id else None,
        "saldo_a_favor": sum((d["valor"] for d in por_cuota.values() if d["valor"] < 0), CERO),
        "cuotas": [
            {
                "cuota_id": c.pk,
                "etiqueta": _etiqueta(c, totales),
                "poliza_id": c.poliza_id,
                "poliza_numero": c.poliza.numero,
                "cliente": c.poliza.cliente.nombre,
                "documento": c.poliza.cliente.documento,
                "recibos": por_cuota[c.pk]["recibos"],
                "valor": por_cuota[c.pk]["valor"],
                "comision": por_cuota[c.pk]["comision"] if ve else None,
            }
            for c in orden
        ],
        "puede_anular": giro.estado == REGISTRADO and puede(usuario, "giros.anular"),
    }
