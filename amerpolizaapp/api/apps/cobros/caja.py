"""Caja en curso y cuadre de caja por sede y día (HU-034 design D6).

- La **caja en curso** (el cuadre «Abierto») no se guarda: son los recibos de la sede sin cuadre y
  las anulaciones pendientes (recibos anulados cuyo cuadre ya se cerró y que ningún cuadre ha
  descontado).
- `cerrar(...)` guarda el `CuadreCaja` con el resumen congelado y le asocia lo que tomó.
"""

import math
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q

from apps.core.excepciones import ReglaDeNegocio
from apps.core.models import Bitacora
from apps.core.permisos import verificar_permiso
from apps.core.services import guardar, registrar_evento
from apps.polizas import services as polizas
from apps.sedes.models import Sede

from .models import MEDIOS, CuadreCaja, ReciboCaja
from .recibos import TAM_MAXIMO, TAM_PAGINA, con_relaciones, fila

CERO = Decimal("0")
EFECTIVO = "efectivo"
ESTADO_ABIERTA = "Abierta"
ESTADO_CERRADO = "Cerrado"

MENSAJE_SIN_MOVIMIENTOS = "La caja no tiene recibos ni anulaciones por cuadrar"
MENSAJE_CERRADA_HOY = (
    "La caja de esta sede ya se cerró hoy; lo que se reciba queda para el cuadre siguiente"
)
MENSAJE_CONTADO = "Indica el efectivo contado (cero o más)"
MENSAJE_OBSERVACION = "Explica la diferencia entre el efectivo contado y el esperado"
MENSAJE_SEDE = "Elige una sede"


def _pesos(valor) -> str:
    signo = "−" if valor < 0 else ""
    return f"{signo}$ " + f"{abs(valor):,.0f}".replace(",", ".")


def sede_de_caja(usuario, sede_id: int | None) -> Sede:
    """La sede pedida o, por omisión, la del usuario o la principal."""
    if sede_id:
        sede = Sede.objects.filter(pk=sede_id).first()
        if sede is None:
            raise ValidationError({"sede_id": MENSAJE_SEDE})
        return sede
    if getattr(usuario, "sede_id", None):
        return usuario.sede
    sede = Sede.objects.order_by("-es_principal", "pk").first()
    if sede is None:
        raise ReglaDeNegocio("sin_sede", MENSAJE_SEDE)
    return sede


def recibos_sin_cuadre(sede: Sede):
    return ReciboCaja.objects.filter(sede=sede, cuadre__isnull=True)


def anulaciones_pendientes(sede: Sede):
    """Recibos anulados después del cierre de su cuadre, aún sin descontar (D6)."""
    return ReciboCaja.objects.filter(
        sede=sede,
        estado=ReciboCaja.Estado.ANULADO,
        cuadre__isnull=False,
        cuadre_anulacion__isnull=True,
    )


def resumen(recibos: list[ReciboCaja], anulaciones: list[ReciboCaja]) -> dict:
    """Totales por medio: recibido (emitidos), anulado (anulaciones pendientes) y neto."""
    totales = {}
    for medio, _texto in MEDIOS:
        recibidos = [r for r in recibos if r.medio == medio and r.estado == "emitido"]
        anulados = [r for r in anulaciones if r.medio == medio]
        recibido = sum((r.valor for r in recibidos), CERO)
        anulado = sum((r.valor for r in anulados), CERO)
        if recibidos or anulados:
            totales[medio] = {
                "recibido": recibido,
                "anulado": anulado,
                "neto": recibido - anulado,
                "recibos": len(recibidos),
            }
    total_recibido = sum((t["recibido"] for t in totales.values()), CERO)
    total_anulado = sum((t["anulado"] for t in totales.values()), CERO)
    return {
        "totales": totales,
        "total_recibido": total_recibido,
        "total_anulado": total_anulado,
        "total_neto": total_recibido - total_anulado,
        "efectivo_esperado": totales.get(EFECTIVO, {}).get("neto", CERO),
    }


def _por_medio(totales: dict) -> list[dict]:
    textos = dict(MEDIOS)
    return [
        {"medio": medio, "medio_texto": textos.get(medio, medio), **valores}
        for medio, valores in totales.items()
    ]


def caja(usuario, sede_id: int | None = None) -> dict:
    """`GET /api/cobros/caja`: la caja en curso de la sede (con `caja.cuadrar`)."""
    sede = sede_de_caja(usuario, sede_id)
    recibos = list(con_relaciones(recibos_sin_cuadre(sede)).order_by("fecha", "consecutivo"))
    anulaciones = list(con_relaciones(anulaciones_pendientes(sede)).order_by("anulado_en", "id"))
    calculo = resumen(recibos, anulaciones)
    cerrada_hoy = CuadreCaja.objects.filter(sede=sede, fecha=polizas.hoy()).first()
    return {
        "estado": ESTADO_ABIERTA,
        "sede_id": sede.pk,
        "sede": sede.nombre,
        "fecha": polizas.hoy(),
        "desde": recibos[0].fecha if recibos else None,
        "recibos": [fila(r) for r in recibos],
        "anulaciones": [
            {**fila(r), "anulado_en": r.anulado_en, "motivo_anulacion": r.motivo_anulacion}
            for r in anulaciones
        ],
        **{k: v for k, v in calculo.items() if k != "totales"},
        "por_medio": _por_medio(calculo["totales"]),
        "cerrada_hoy_id": cerrada_hoy.pk if cerrada_hoy else None,
        "puede_cerrar": cerrada_hoy is None and bool(recibos or anulaciones),
        "sedes": [{"id": s.pk, "nombre": s.nombre} for s in Sede.objects.all()],
    }


@transaction.atomic
def cerrar(usuario, datos: dict, request=None) -> CuadreCaja:
    """`POST /api/cobros/caja/cerrar` (CA-3): congela los totales, calcula la diferencia contra el
    efectivo esperado y asocia al cuadre los recibos sin cuadre y las anulaciones pendientes."""
    verificar_permiso(usuario, "caja.cuadrar", request=request)
    sede = sede_de_caja(usuario, datos.get("sede_id"))
    Sede.objects.select_for_update().filter(pk=sede.pk).first()
    hoy = polizas.hoy()
    if CuadreCaja.objects.filter(sede=sede, fecha=hoy).exists():
        raise ReglaDeNegocio("caja_cerrada_hoy", MENSAJE_CERRADA_HOY)
    recibos = list(recibos_sin_cuadre(sede))
    anulaciones = list(anulaciones_pendientes(sede))
    if not recibos and not anulaciones:
        raise ReglaDeNegocio("caja_sin_movimientos", MENSAJE_SIN_MOVIMIENTOS)
    contado = datos.get("efectivo_contado")
    if contado is None or contado < 0:
        raise ValidationError({"efectivo_contado": MENSAJE_CONTADO})
    calculo = resumen(recibos, anulaciones)
    diferencia = contado - calculo["efectivo_esperado"]
    observacion = " ".join((datos.get("observacion") or "").split())[:300]
    if diferencia != 0 and not observacion:
        raise ValidationError({"observacion": MENSAJE_OBSERVACION})
    cuadre = guardar(
        CuadreCaja(
            sede=sede,
            fecha=hoy,
            total_recibido=calculo["total_recibido"],
            total_anulado=calculo["total_anulado"],
            efectivo_esperado=calculo["efectivo_esperado"],
            efectivo_contado=contado,
            diferencia=diferencia,
            totales=calculo["totales"],
            observacion=observacion,
        ),
        usuario,
    )
    ReciboCaja.objects.filter(pk__in=[r.pk for r in recibos]).update(cuadre=cuadre)
    ReciboCaja.objects.filter(pk__in=[r.pk for r in anulaciones]).update(cuadre_anulacion=cuadre)
    registrar_evento(
        usuario,
        Bitacora.Accion.CREAR,
        cuadre,
        resumen=f"Cerró la caja de {sede.nombre} del {hoy:%d/%m/%Y} · diferencia "
        f"{_pesos(diferencia)}",
        datos={
            "sede": sede.nombre,
            "recibos": len(recibos),
            "anulaciones": len(anulaciones),
            "efectivo_esperado": calculo["efectivo_esperado"],
            "efectivo_contado": contado,
            "diferencia": diferencia,
        },
    )
    return cuadre


# --- cuadres cerrados -----------------------------------------------------------------------


def _cuadre_fila(cuadre: CuadreCaja) -> dict:
    return {
        "id": cuadre.pk,
        "estado": ESTADO_CERRADO,
        "sede_id": cuadre.sede_id,
        "sede": cuadre.sede.nombre,
        "fecha": cuadre.fecha,
        "total_recibido": cuadre.total_recibido,
        "total_anulado": cuadre.total_anulado,
        "total_neto": cuadre.total_recibido - cuadre.total_anulado,
        "efectivo_esperado": cuadre.efectivo_esperado,
        "efectivo_contado": cuadre.efectivo_contado,
        "diferencia": cuadre.diferencia,
        "cerrado_por": cuadre.creado_por.nombre if cuadre.creado_por_id else None,
        "cerrado_en": cuadre.creado_en,
    }


def listar_cuadres(usuario, sede_id: int | None, pagina: int = 1, tam: int = TAM_PAGINA) -> dict:
    """`GET /api/cobros/cuadres`: del más reciente al más antiguo."""
    consulta = CuadreCaja.objects.select_related("sede", "creado_por")
    if sede_id:
        consulta = consulta.filter(sede_id=sede_id)
    total = consulta.count()
    tam = max(1, min(tam, TAM_MAXIMO))
    paginas = max(1, math.ceil(total / tam))
    pagina = max(1, min(pagina, paginas))
    inicio = (pagina - 1) * tam
    return {
        "resultados": [
            _cuadre_fila(c) for c in consulta.order_by("-fecha", "-id")[inicio : inicio + tam]
        ],
        "total": total,
        "pagina": pagina,
        "tam": tam,
        "paginas": paginas,
    }


def detalle_cuadre(usuario, cuadre_id: int) -> dict:
    """`GET /api/cobros/cuadres/{id}`: el resumen congelado, sus recibos y anulaciones."""
    cuadre = CuadreCaja.objects.select_related("sede", "creado_por").get(pk=cuadre_id)
    recibos = con_relaciones(ReciboCaja.objects.filter(cuadre=cuadre)).order_by("consecutivo")
    anulaciones = con_relaciones(ReciboCaja.objects.filter(Q(cuadre_anulacion=cuadre))).order_by(
        "anulado_en", "id"
    )
    return {
        **_cuadre_fila(cuadre),
        "observacion": cuadre.observacion,
        "por_medio": _por_medio(cuadre.totales),
        "recibos": [fila(r) for r in recibos],
        "anulaciones": [
            {**fila(r), "anulado_en": r.anulado_en, "motivo_anulacion": r.motivo_anulacion}
            for r in anulaciones
        ],
    }
