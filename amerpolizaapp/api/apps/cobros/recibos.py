"""Recibos de caja (HU-034, design D1–D5, D8, D9).

- `emitir(...)`: el recibo de un pago recibido por AMER, con el siguiente consecutivo de la sede
  (D2, D3). Lo llama `apps.polizas.cobros.registrar_pago` dentro de su transacción (D4).
- `anular(...)`: estado Anulado con motivo y un pago de reverso por cada pago del recibo (D5).
- `listar(...)` y `detalle(...)`: el listado de Recibos y caja y el recibo imprimible (D9).
"""

import math
from dataclasses import dataclass
from datetime import date

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Max, Q, QuerySet
from django.utils import timezone

from apps.clientes.models import documento_para_buscar
from apps.core.busqueda import normalizar
from apps.core.excepciones import ReglaDeNegocio
from apps.core.filtros import aplicar, total_de
from apps.core.models import Bitacora
from apps.core.permisos import verificar_permiso
from apps.core.services import guardar, registrar_evento
from apps.polizas import cobros as cobros_poliza
from apps.polizas import services as polizas
from apps.polizas.models import PagoCobro, Poliza
from apps.sedes.models import Sede
from apps.usuarios.permisos import puede

from .models import ReciboCaja

TAM_PAGINA = 25
TAM_MAXIMO = 100
MOTIVO_MINIMO = 10
MOTIVO_MAXIMO = 300

MENSAJE_SIN_SEDE = "No hay una sede para numerar el recibo: registra una en Configuración"
MENSAJE_YA_ANULADO = "El recibo ya está anulado"
MENSAJE_MOTIVO = f"Escribe el motivo de la anulación (al menos {MOTIVO_MINIMO} caracteres)"


def formato_numero(sede_id: int, consecutivo: int) -> str:
    """D2: `RC01-000042`."""
    return f"RC{sede_id:02d}-{consecutivo:06d}"


def _pesos(valor) -> str:
    return "$ " + f"{valor:,.0f}".replace(",", ".")


# --- emisión (D2–D4) ------------------------------------------------------------------------


def sede_para(usuario, poliza: Poliza) -> Sede:
    """D3: la sede de quien registra; si no tiene, la de la póliza; si no, la principal."""
    if getattr(usuario, "sede_id", None):
        return usuario.sede
    if poliza.sede_id:
        return poliza.sede
    principal = Sede.objects.order_by("-es_principal", "pk").first()
    if principal is None:
        raise ReglaDeNegocio("sin_sede", MENSAJE_SIN_SEDE)
    return principal


def siguiente_consecutivo(sede: Sede) -> int:
    """Con la fila de la sede bloqueada (en SQLite, la transacción IMMEDIATE ya serializa)."""
    Sede.objects.select_for_update().filter(pk=sede.pk).first()
    ultimo = ReciboCaja.objects.filter(sede=sede).aggregate(m=Max("consecutivo"))["m"]
    return (ultimo or 0) + 1


@transaction.atomic
def emitir(usuario, poliza: Poliza, *, valor, medio: str, referencia: str = "") -> ReciboCaja:
    """CA-1: el recibo de un pago recibido por AMER. El permiso (`cobros.registrar`) ya lo
    verificó el registro del pago."""
    sede = sede_para(usuario, poliza)
    consecutivo = siguiente_consecutivo(sede)
    recibo = guardar(
        ReciboCaja(
            sede=sede,
            consecutivo=consecutivo,
            numero=formato_numero(sede.pk, consecutivo),
            fecha=polizas.hoy(),
            cliente_id=poliza.cliente_id,
            valor=valor,
            medio=medio,
            referencia=referencia,
        ),
        usuario,
    )
    registrar_evento(
        usuario,
        Bitacora.Accion.CREAR,
        recibo,
        resumen=f"Emitió el recibo {recibo.numero} por {_pesos(valor)}",
        datos={
            "sede": sede.nombre,
            "poliza_id": poliza.pk,
            "cliente_id": poliza.cliente_id,
            "valor": valor,
            "medio": medio,
        },
    )
    return recibo


# --- anulación (D5) -------------------------------------------------------------------------


def _validar_motivo(motivo: str | None) -> str:
    texto = " ".join((motivo or "").split())
    if len(texto) < MOTIVO_MINIMO:
        raise ValidationError({"motivo": MENSAJE_MOTIVO})
    return texto[:MOTIVO_MAXIMO]


@transaction.atomic
def anular(usuario, recibo_id: int, motivo: str | None, request=None) -> ReciboCaja:
    """CA-4: Anulado con motivo; cada pago se revierte con un pago de reverso a las mismas cuotas.

    Si el cuadre del recibo ya está cerrado, la anulación queda pendiente para el cuadre siguiente
    de la sede (`cuadre_anulacion` nulo hasta entonces, D6).
    """
    verificar_permiso(usuario, "caja.anular", request=request)
    recibo = ReciboCaja.objects.select_for_update().get(pk=recibo_id)
    if recibo.estado == ReciboCaja.Estado.ANULADO:
        raise ReglaDeNegocio("recibo_anulado", MENSAJE_YA_ANULADO)
    texto = _validar_motivo(motivo)
    pagos = list(
        recibo.pagos.filter(reversa_de__isnull=True, reverso__isnull=True)
        .prefetch_related("aplicaciones")
        .order_by("id")
    )
    reversos = [cobros_poliza.revertir_pago(usuario, p, recibo.numero, texto) for p in pagos]
    recibo.estado = ReciboCaja.Estado.ANULADO
    recibo.motivo_anulacion = texto
    recibo.anulado_en = timezone.now()
    recibo.anulado_por = usuario
    guardar(recibo, usuario)
    registrar_evento(
        usuario,
        Bitacora.Accion.CAMBIAR_ESTADO,
        recibo,
        resumen=f"Anuló el recibo {recibo.numero}: {texto}",
        datos={
            "cambios": {"estado": {"antes": "emitido", "despues": "anulado"}},
            "motivo": texto,
            "valor": recibo.valor,
            "reversos": [r.pk for r in reversos],
            "cuadre_cerrado": recibo.cuadre_id,
        },
    )
    return recibo


# --- consulta (D9) --------------------------------------------------------------------------


@dataclass
class Filtros:
    """HU-047: estado y sede admiten un valor o una lista; `sede_excluir` excluye."""

    q: str | None = None
    estado: list[str] | str | None = None
    sede: list[int] | int | None = None
    sede_excluir: list[int] | int | None = None
    desde: date | None = None
    hasta: date | None = None


def _buscar(consulta: QuerySet, q: str | None) -> QuerySet:
    """Número de recibo, cliente (nombre o documento) o número de póliza."""
    termino = normalizar(q)
    if not termino:
        return consulta
    condicion = (
        Q(numero__icontains=(q or "").strip())
        | Q(cliente__nombre_normalizado__contains=termino)
        | Q(pagos__poliza__numero_normalizado__contains=termino)
    )
    documento = documento_para_buscar(q)
    if any(c.isdigit() for c in documento):
        condicion |= Q(cliente__documento_normalizado__contains=documento)
    return consulta.filter(condicion).distinct()


def _polizas_de(recibo: ReciboCaja) -> list[str]:
    numeros = []
    for pago in recibo.pagos.all():
        if pago.reversa_de_id is None and pago.poliza.numero not in numeros:
            numeros.append(pago.poliza.numero)
    return numeros


def fila(recibo: ReciboCaja) -> dict:
    return {
        "id": recibo.pk,
        "numero": recibo.numero,
        "fecha": recibo.fecha,
        "sede_id": recibo.sede_id,
        "sede": recibo.sede.nombre,
        "cliente_id": recibo.cliente_id,
        "cliente": recibo.cliente.nombre,
        "documento": recibo.cliente.documento,
        "polizas": _polizas_de(recibo),
        "valor": recibo.valor,
        "medio": recibo.medio,
        "medio_texto": recibo.get_medio_display(),
        "estado": recibo.estado,
        "estado_texto": recibo.get_estado_display(),
        "cuadre_id": recibo.cuadre_id,
        "cuadre_fecha": recibo.cuadre.fecha if recibo.cuadre_id else None,
    }


def con_relaciones(consulta: QuerySet) -> QuerySet:
    return consulta.select_related("sede", "cliente", "cuadre").prefetch_related("pagos__poliza")


def listar(usuario, filtros: Filtros, pagina: int = 1, tam: int = TAM_PAGINA) -> dict:
    """`GET /api/cobros/recibos`: del más reciente al más antiguo (con `cobros.ver`)."""
    consulta = _buscar(ReciboCaja.objects.all(), filtros.q)
    consulta = aplicar(consulta, "sede_id", filtros.sede, filtros.sede_excluir)
    if filtros.desde:
        consulta = consulta.filter(fecha__gte=filtros.desde)
    if filtros.hasta:
        consulta = consulta.filter(fecha__lte=filtros.hasta)
    conteos = {
        "todos": consulta.count(),
        "emitido": consulta.filter(estado=ReciboCaja.Estado.EMITIDO).count(),
        "anulado": consulta.filter(estado=ReciboCaja.Estado.ANULADO).count(),
    }
    filtradas = aplicar(consulta, "estado", filtros.estado)
    total = total_de(conteos, filtros.estado, filtradas, "todos")
    consulta = filtradas
    tam = max(1, min(tam, TAM_MAXIMO))
    paginas = max(1, math.ceil(total / tam))
    pagina = max(1, min(pagina, paginas))
    inicio = (pagina - 1) * tam
    recibos = con_relaciones(consulta).order_by("-fecha", "-creado_en", "-id")[
        inicio : inicio + tam
    ]
    return {
        "resultados": [fila(r) for r in recibos],
        "total": total,
        "pagina": pagina,
        "tam": tam,
        "paginas": paginas,
        "conteos": conteos,
        "sedes": [{"id": s.pk, "nombre": s.nombre} for s in Sede.objects.all()],
    }


def _cuotas_de(pago: PagoCobro) -> list[dict]:
    total = pago.poliza.cuotas.count()
    return [
        {
            "numero": a.cuota.numero,
            "etiqueta": f"{a.cuota.numero}/{total}",
            "fecha_vencimiento": a.cuota.fecha_vencimiento,
            "valor": a.valor,
        }
        for a in sorted(pago.aplicaciones.all(), key=lambda a: a.cuota.numero)
    ]


def detalle(usuario, recibo_id: int) -> dict:
    """`GET /api/cobros/recibos/{id}`: lo que se imprime (CA-1) y el estado de la anulación."""
    recibo = (
        ReciboCaja.objects.select_related(
            "sede", "cliente", "cuadre", "cuadre_anulacion", "creado_por", "anulado_por"
        )
        .prefetch_related(
            "pagos__poliza__aseguradora",
            "pagos__poliza__ramo__ramo_principal",
            "pagos__aplicaciones__cuota",
        )
        .get(pk=recibo_id)
    )
    pagos = [p for p in recibo.pagos.all() if p.reversa_de_id is None]
    sede = recibo.sede
    return {
        **fila(recibo),
        "consecutivo": recibo.consecutivo,
        "tipo_documento": recibo.cliente.tipo_documento,
        "referencia": recibo.referencia,
        "sede_detalle": {
            "nombre": sede.nombre,
            "direccion": sede.direccion,
            "ciudad": sede.ciudad,
            "telefono": sede.telefono,
            "correo": sede.correo,
        },
        "emitido_por": recibo.creado_por.nombre if recibo.creado_por_id else None,
        "emitido_en": recibo.creado_en,
        "motivo_anulacion": recibo.motivo_anulacion,
        "anulado_en": recibo.anulado_en,
        "anulado_por": recibo.anulado_por.nombre if recibo.anulado_por_id else None,
        "cuadre_anulacion_id": recibo.cuadre_anulacion_id,
        "pagos": [
            {
                "id": p.pk,
                "poliza_id": p.poliza_id,
                "poliza_numero": p.poliza.numero,
                "aseguradora": p.poliza.aseguradora.nombre,
                "ramo": polizas.nombre_ramo(p.poliza.ramo),
                "fecha": p.fecha,
                "valor": p.valor,
                "cuotas": _cuotas_de(p),
            }
            for p in pagos
        ],
        "puede_anular": recibo.estado == ReciboCaja.Estado.EMITIDO
        and puede(usuario, "caja.anular"),
    }
