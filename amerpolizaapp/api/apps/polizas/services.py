"""Lógica de negocio de las pólizas (HU-012 listado, HU-013 detalle).

Toda consulta parte de `polizas_visibles(usuario)` (design D4): es el único lugar donde se decide
qué pólizas ve cada perfil (hoy, todas las de todas las sedes). El estado de vigencia se calcula con
`apps.polizas.vigencia` contra `hoy()`; para filtrar y contar en la base se traduce a rangos de
`fecha_fin` (`_condicion_estado`).
"""

import math
from dataclasses import dataclass
from datetime import date, timedelta

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Count, Exists, OuterRef, Q, QuerySet
from django.utils import timezone

from apps.catalogos.models import Aseguradora, Ramo
from apps.clientes.models import documento_para_buscar
from apps.clientes.services import marcar_cliente_por_poliza_vigente
from apps.core.busqueda import normalizar
from apps.core.filtros import aplicar, filtrar_por_condiciones, total_de
from apps.core.models import Bitacora
from apps.core.permisos import verificar_permiso
from apps.core.services import guardar, registrar_evento
from apps.usuarios.permisos import puede

from . import cuotas, documentos, liquidacion, vigencia
from .models import Poliza, RiesgoPoliza, texto_sin_separadores

TAM_PAGINA = 25  # RN-4
TAM_MAXIMO = 100

# Claves del chip de estado (`?estado=`) y de `conteos`.
# HU-045: "cancelada" deja sólo las pólizas con estado Cancelada.
ESTADOS_FILTRO = ("vigente", "por_vencer", "vencida", "no_renovable", "nueva", "cancelada")


def hoy() -> date:
    """La fecha del sistema en la hora de Colombia (`TIME_ZONE`, design D2)."""
    return timezone.localdate()


# --- alcance (D4) ---------------------------------------------------------------------------


def polizas_visibles(usuario) -> QuerySet:
    """Pólizas que el usuario puede consultar: todas, de todas las sedes.

    Decisión del producto (2026-11-27): todo usuario, sea cual sea su perfil, ve las pólizas de
    todas las sedes. Lo que cada perfil puede **editar** lo decide `puede_editar` (HU-020).
    Se conserva como único punto de alcance por si el producto vuelve a acotarlo.
    """
    return Poliza.objects.all()


def _con_relaciones(queryset: QuerySet) -> QuerySet:
    return queryset.select_related(
        "cliente", "asegurado", "aseguradora", "ramo__ramo_principal", "asesor", "sede", "vendedor"
    )


# --- presentación ---------------------------------------------------------------------------


def nombre_ramo(ramo) -> str:
    """ "Ramo principal · Subramo", o sólo el principal si el subramo lo repite (D5)."""
    principal = ramo.ramo_principal.nombre
    if normalizar(ramo.subramo) == normalizar(principal):
        return principal
    return f"{principal} · {ramo.subramo}"


def fila(poliza: Poliza, dia: date, pendientes: list[str] | None = None) -> dict:
    """Una póliza del listado (`PolizaFilaOut`) con su vigencia calculada.

    `pendientes` (HU-032 D6): los documentos obligatorios que le faltan, si ya se calcularon
    para toda la página; si no, se calculan para esta póliza.
    """
    calculo = vigencia.calcular(poliza, dia)
    if pendientes is None:
        pendientes = documentos.pendientes(poliza)
    return {
        "id": poliza.pk,
        "numero": poliza.numero,
        "tipo": poliza.tipo,
        "riesgo": poliza.riesgo,
        "cliente_id": poliza.cliente_id,
        "cliente": poliza.cliente.nombre,
        "documento": poliza.cliente.documento,
        "aseguradora_id": poliza.aseguradora_id,
        "aseguradora": poliza.aseguradora.nombre,
        "ramo_id": poliza.ramo_id,
        "ramo": nombre_ramo(poliza.ramo),
        "prima_total": poliza.prima_total,
        "fecha_inicio": poliza.fecha_inicio,
        "fecha_fin": poliza.fecha_fin,
        "estado": poliza.estado,
        "estado_vigencia": calculo.estado,
        "dias_restantes": calculo.dias_restantes,
        "avance": calculo.avance,
        "etiqueta_dias": calculo.etiqueta,
        "nueva": vigencia.es_nueva(poliza.fecha_expedicion, poliza.es_renovacion, dia),
        "renovacion": poliza.es_renovacion,
        "asesor": poliza.asesor.nombre if poliza.asesor_id else None,
        "documentos_pendientes": [documentos.como_dict(t) for t in pendientes],
    }


# --- filtros --------------------------------------------------------------------------------


def _condicion_estado(estado: str, dia: date) -> Q:
    """El chip como condición SQL (RN-1 y D3). Los de vigencia, sólo con `estado = Vigente`."""
    if estado == "cancelada":
        return Q(estado=Poliza.Estado.CANCELADA)
    vigentes = Q(estado=Poliza.Estado.VIGENTE)
    limite = dia + timedelta(days=vigencia.DIAS_POR_VENCER)
    if estado == "vencida":
        return vigentes & Q(fecha_fin__lt=dia, renovable=True)
    if estado == "no_renovable":  # HU-064
        return vigentes & Q(fecha_fin__lt=dia, renovable=False)
    if estado == "por_vencer":
        return vigentes & Q(fecha_fin__gte=dia, fecha_fin__lte=limite)
    if estado == "vigente":
        return vigentes & Q(fecha_fin__gt=limite)
    if estado == "nueva":
        desde = dia - timedelta(days=vigencia.DIAS_NUEVA)
        return Q(es_renovacion=False, fecha_expedicion__gte=desde, fecha_expedicion__lte=dia)
    raise ValueError(f"Estado de filtro desconocido: {estado!r}")


def _aseguradoras_que_coinciden(termino: str) -> list[int]:
    """Ids de las aseguradoras cuyo nombre normalizado contiene `termino` (HU-003 D1).

    El catálogo es pequeño y no tiene columna normalizada: se normaliza en memoria.
    """
    return [
        pk
        for pk, nombre in Aseguradora.objects.values_list("pk", "nombre")
        if termino in normalizar(nombre)
    ]


def buscar_texto(queryset: QuerySet, q: str | None) -> QuerySet:
    """HU-003 D2: número, tomador o asegurado (nombre o documento) y aseguradora; HU-063: placa
    (en el riesgo de la póliza o en un vehículo de una colectiva).

    Sin mayúsculas ni acentos (`apps.core.busqueda`); el documento y la placa se comparan sólo por
    letras y dígitos. Con `q` vacío devuelve el queryset sin filtrar.
    """
    termino = normalizar(q)
    if not termino:
        return queryset
    condicion = (
        Q(numero_normalizado__contains=termino)
        | Q(cliente__nombre_normalizado__contains=termino)
        | Q(asegurado__nombre_normalizado__contains=termino)
        | Q(aseguradora_id__in=_aseguradoras_que_coinciden(termino))
    )
    documento = documento_para_buscar(q)
    if any(c.isdigit() for c in documento):
        condicion |= Q(cliente__documento_normalizado__contains=documento) | Q(
            asegurado__documento_normalizado__contains=documento
        )
    placa = texto_sin_separadores(q)
    if len(placa) >= LARGO_MINIMO_PLACA:
        condicion |= Q(riesgo_normalizado__contains=placa) | Q(
            Exists(
                RiesgoPoliza.objects.filter(poliza=OuterRef("pk"), placa__contains=placa.upper())
            )
        )
    return queryset.filter(condicion)


# HU-063: con menos letras o dígitos la búsqueda por placa traería casi todo.
LARGO_MINIMO_PLACA = 3


@dataclass
class Filtros:
    """HU-047: estado, aseguradora y ramo admiten un valor o una lista; `_excluir` excluye."""

    q: str | None = None
    estado: list[str] | str | None = None
    aseguradora: list[int] | int | None = None
    aseguradora_excluir: list[int] | int | None = None
    ramo: list[int] | int | None = None
    ramo_excluir: list[int] | int | None = None
    # HU-032 D6: "pendientes" deja sólo las pólizas a las que les falta un documento obligatorio.
    documentos: str | None = None


def _filtrar_sin_estado(usuario, filtros: Filtros) -> QuerySet:
    polizas = buscar_texto(polizas_visibles(usuario), filtros.q)
    polizas = aplicar(polizas, "aseguradora_id", filtros.aseguradora, filtros.aseguradora_excluir)
    polizas = aplicar(polizas, "ramo_id", filtros.ramo, filtros.ramo_excluir)
    if filtros.documentos == "pendientes":
        polizas = polizas.filter(documentos.condicion_pendientes())
    return polizas


def contar_por_estado(queryset: QuerySet, dia: date) -> dict:
    """Contadores de los chips en una sola consulta agregada."""
    agregados = {"todas": Count("pk")}
    for estado in ESTADOS_FILTRO:
        agregados[estado] = Count("pk", filter=_condicion_estado(estado, dia))
    return queryset.order_by().aggregate(**agregados)


def _opciones(queryset: QuerySet, campo: str, etiqueta) -> list[dict]:
    """Aseguradoras o ramos distintos de `queryset`, ordenados por su etiqueta."""
    modelo = Poliza._meta.get_field(campo).related_model
    ids = queryset.order_by().values_list(f"{campo}_id", flat=True).distinct()
    consulta = modelo.objects.filter(pk__in=ids)
    if modelo is Ramo:
        consulta = consulta.select_related("ramo_principal")
    opciones = [{"id": o.pk, "nombre": etiqueta(o)} for o in consulta]
    return sorted(opciones, key=lambda o: normalizar(o["nombre"]))


@dataclass
class Pagina:
    resultados: list
    total: int
    total_agencia: int
    pagina: int
    tam: int
    paginas: int
    conteos: dict
    aseguradoras: list
    ramos: list


def listar_polizas(usuario, filtros: Filtros, pagina: int = 1, tam: int = TAM_PAGINA) -> Pagina:
    """Listado paginado del lado del servidor (design D5)."""
    dia = hoy()
    tam = max(1, min(tam, TAM_MAXIMO))
    visibles = polizas_visibles(usuario)
    sin_estado = _filtrar_sin_estado(usuario, filtros)
    conteos = contar_por_estado(sin_estado, dia)
    # HU-047: varios chips a la vez son la unión de sus condiciones.
    filtradas = filtrar_por_condiciones(
        sin_estado, filtros.estado, lambda e: _condicion_estado(e, dia)
    )
    total = total_de(conteos, filtros.estado, filtradas, "todas")
    paginas = max(1, math.ceil(total / tam))
    pagina = max(1, min(pagina, paginas))
    inicio = (pagina - 1) * tam
    polizas = list(
        _con_relaciones(filtradas).order_by("-fecha_expedicion", "-id")[inicio : inicio + tam]
    )
    pendientes = documentos.pendientes_por_poliza(polizas)
    return Pagina(
        resultados=[fila(p, dia, pendientes[p.pk]) for p in polizas],
        total=total,
        total_agencia=visibles.count(),
        pagina=pagina,
        tam=tam,
        paginas=paginas,
        conteos=conteos,
        aseguradoras=_opciones(visibles, "aseguradora", lambda a: a.nombre),
        ramos=_opciones(visibles, "ramo", nombre_ramo),
    )


def polizas_filtradas(usuario, filtros: Filtros) -> QuerySet:
    """Todas las pólizas del filtro (todas las páginas), en el orden del listado (HU-025 CA-1)."""
    dia = hoy()
    polizas = filtrar_por_condiciones(
        _filtrar_sin_estado(usuario, filtros), filtros.estado, lambda e: _condicion_estado(e, dia)
    )
    return polizas.order_by("-fecha_expedicion", "-id")


def resumen(usuario, filtros: Filtros) -> dict:
    """Conteos por chip con los filtros salvo el estado (`GET /api/polizas/resumen`)."""
    return contar_por_estado(_filtrar_sin_estado(usuario, filtros), hoy())


# --- alta común (HU-014 la completa) --------------------------------------------------------


@transaction.atomic
def registrar_alta(usuario, poliza: Poliza) -> Poliza:
    """Guarda una póliza nueva, deja el evento y aplica HU-009 RN-2 (design D6).

    Si la póliza queda en vigor, su tomador pasa de Prospecto a Cliente
    (`marcar_cliente_por_poliza_vigente`). La emisión de HU-014 y la semilla pasan por aquí.
    HU-033 D5: aquí nace su plan de cuotas (emisión, renovación, multipart de HU-032, semilla).
    """
    guardar(poliza, usuario)
    cuotas.sincronizar(poliza, usuario)
    registrar_evento(
        usuario,
        Bitacora.Accion.CREAR,
        poliza,
        resumen=f"Registró la póliza {poliza.numero}"
        + (f" (renovación de la {poliza.poliza_origen.numero})" if poliza.poliza_origen_id else ""),
        datos={"cliente_id": poliza.cliente_id, "aseguradora_id": poliza.aseguradora_id},
    )
    if Poliza.objects.en_vigor(hoy()).filter(pk=poliza.pk).exists():
        marcar_cliente_por_poliza_vigente(usuario, poliza.cliente)
    return poliza


# --- detalle (HU-013) -----------------------------------------------------------------------

LIMITE_ACTIVIDAD = 20
ENTIDAD = Poliza._meta.label  # "polizas.Poliza", como la escribe `registrar_evento`


def beneficiario_aplica(ramo) -> bool:
    """CA-4: ¿el ramo exige beneficiario oneroso? Lo decide su ramo principal (HU-005 D13).

    Reemplaza la lista fija de D5 (Autos/Vehículos y Cumplimiento): ahora es la marca
    "Admite beneficiario oneroso" de cada línea, configurable en Configuración.
    """
    return ramo.ramo_principal.admite_beneficiario_oneroso


def contadores(poliza: Poliza) -> dict:
    """RN-3: registros reales de las pestañas del expediente (E9).

    Los archivos eliminados (lógicamente) no cuentan.
    """
    return {
        "anexos": poliza.anexos.count(),
        "archivos": poliza.archivos.filter(eliminado=False).count(),
        "siniestros": poliza.siniestros.count(),
        # HU-050: riesgos activos de la colectiva.
        "riesgos": poliza.riesgos.filter(estado="Activo").count(),
    }


def _propietario(poliza: Poliza) -> int:
    """El asesor asignado; una póliza sin asesor no es de nadie (0 nunca es un usuario)."""
    return poliza.asesor_id or 0


def puede_editar(usuario, poliza: Poliza) -> bool:
    """HU-020 CA-2 (D4): el Administrador todas; el asesor sólo las suyas."""
    return puede(usuario, "polizas.editar", _propietario(poliza))


def exigir_edicion(usuario, poliza: Poliza, request=None) -> None:
    """Lanza `AccesoNegado` (403, auditado) si el usuario no puede editar esta póliza.

    Es la verificación que usarán Editar (HU-014) y Renovar (HU-016).
    """
    propietario = _propietario(poliza)
    verificar_permiso(usuario, "polizas.editar", propietario_id=propietario, request=request)


def obtener_poliza(usuario, poliza_id: int) -> Poliza:
    """La póliza visible para el usuario o `Poliza.DoesNotExist` (404, D1)."""
    return _con_relaciones(polizas_visibles(usuario)).get(pk=poliza_id)


def _parte(cliente) -> dict:
    return {
        "id": cliente.pk,
        "nombre": cliente.nombre,
        "tipo_documento": cliente.tipo_documento,
        "documento": cliente.documento,
        "tipo_persona": "Natural" if cliente.es_persona else "Jurídica",
    }


def detalle(usuario, poliza_id: int) -> dict:
    """`PolizaDetalleOut` (D1): fila + resumen, partes, beneficiario, liquidación y contadores."""
    poliza = obtener_poliza(usuario, poliza_id)
    ve_comision = puede(usuario, "comisiones.ver")
    base = fila(poliza, hoy())
    return {
        **base,
        "fecha_expedicion": poliza.fecha_expedicion,
        "renovable": poliza.renovable,
        # HU-059: el texto («Acuerdo de pago»), como la periodicidad.
        "forma_pago": poliza.get_forma_pago_display(),
        "periodicidad": poliza.get_periodicidad_display() if poliza.periodicidad else None,
        "asesor_id": poliza.asesor_id,
        "vendedor_id": poliza.vendedor_id,
        "vendedor": poliza.vendedor.nombre if poliza.vendedor_id else None,
        "sede": poliza.sede.nombre if poliza.sede_id else None,
        "tomador": _parte(poliza.cliente),
        "asegurado": _parte(poliza.asegurado_efectivo),
        "relacion": poliza.relacion_asegurado,
        "beneficiario": {
            "aplica": beneficiario_aplica(poliza.ramo),
            "nombre": poliza.beneficiario_oneroso_nombre,
            "documento": poliza.beneficiario_oneroso_documento,
            "en_remision": poliza.beneficiario_en_remision,
        },
        # HU-020 RN-2 (D3): sin `comisiones.ver` la comisión no sale del backend.
        "liquidacion": liquidacion_guardada(poliza, ve_comision),
        # HU-054 CA-7: la póliza guarda el total; aquí, la prima inicial y la de los anexos.
        "anexos_valores": _valores_de_anexos(poliza),
        "contadores": contadores(poliza),
        "puede_editar": puede_editar(usuario, poliza),
        # HU-016 D4 y D7: si se puede renovar (y por qué no) y la cadena de renovaciones.
        # Es `renovar` y no `renovacion`: ésa ya es la etiqueta RENOV de la fila.
        "renovar": _disponibilidad(poliza),
        # HU-027 D4: ¿admite anexos? y, si no, por qué.
        "anexos": _disponibilidad_anexos(poliza),
        "poliza_origen": (
            {"id": poliza.poliza_origen_id, "numero": poliza.poliza_origen.numero}
            if poliza.poliza_origen_id
            else None
        ),
        "renovaciones": [
            {"id": r.pk, "numero": r.numero} for r in poliza.renovaciones.order_by("id")
        ],
        # HU-032 D6: los documentos que exige su línea y los que le faltan.
        "documentos": {
            "exigidos": [documentos.como_dict(t) for t in documentos.exigidos(poliza.ramo)],
            "pendientes": base["documentos_pendientes"],
        },
        "observaciones": poliza.observaciones,
        # HU-045: ¿se puede cancelar? (y por qué no), si este usuario puede, y la cancelación.
        "cancelar": _disponibilidad_cancelacion(poliza),
        "puede_cancelar": puede(usuario, "polizas.cancelar"),
        "cancelacion": _datos_cancelacion(poliza, ve_comision),
        # HU-045 D8: ¿se puede reactivar? (mismo permiso que cancelar).
        "reactivar": _disponibilidad_reactivar(poliza),
    }


def _disponibilidad_cancelacion(poliza: Poliza) -> dict:
    from dataclasses import asdict

    from .cancelacion import disponibilidad

    return asdict(disponibilidad(poliza, hoy()))


def _datos_cancelacion(poliza: Poliza, ve_comision: bool) -> dict | None:
    from .cancelacion import datos_de

    return datos_de(poliza, ve_comision)


def _disponibilidad_reactivar(poliza: Poliza) -> dict:
    from dataclasses import asdict

    from .cancelacion import disponibilidad_reactivar

    return asdict(disponibilidad_reactivar(poliza))


# --- HU-044 D4: observaciones ---------------------------------------------------------------


@transaction.atomic
def editar_observaciones(usuario, poliza_id: int, observaciones: str, request=None) -> Poliza:
    """Cambia las observaciones de la póliza (quien puede editarla) y deja la edición en la
    bitácora con el texto anterior y el nuevo. Sin cambio real no escribe nada."""
    poliza = obtener_poliza(usuario, poliza_id)
    exigir_edicion(usuario, poliza, request)
    antes = poliza.observaciones
    poliza.observaciones = (observaciones or "").strip()
    if poliza.observaciones == antes:
        return poliza
    # Sólo este campo: una póliza importada con datos que hoy no pasarían `full_clean` (p. ej.
    # prima en cero) también admite notas. El largo lo limita el esquema de entrada.
    poliza.actualizado_por = usuario
    poliza.save(update_fields=["observaciones", "actualizado_por", "actualizado_en"])
    registrar_evento(
        usuario,
        Bitacora.Accion.EDITAR,
        poliza,
        resumen="Editó las observaciones",
        datos={"cambios": {"observaciones": {"antes": antes, "despues": poliza.observaciones}}},
    )
    return poliza


def documentos_requeridos(
    usuario,
    ramo_id: int,
    cliente_id: int | None = None,
    origen_id: int | None = None,
    tipo: str | None = None,
) -> list[dict]:
    """`GET /api/polizas/documentos-requeridos` (HU-032 D4): lo que pedirá la emisión."""
    from apps.clientes.models import Cliente

    ramo = Ramo.objects.select_related("ramo_principal").get(pk=ramo_id)
    cliente = Cliente.objects.filter(pk=cliente_id).first() if cliente_id else None
    origen = obtener_poliza(usuario, origen_id) if origen_id else None
    return documentos.requeridos(ramo, cliente, origen, tipo)


def _disponibilidad_anexos(poliza: Poliza) -> dict:
    from dataclasses import asdict

    from .anexos import disponibilidad

    return asdict(disponibilidad(poliza, hoy()))


def _disponibilidad(poliza: Poliza) -> dict:
    from dataclasses import asdict

    from .renovacion import disponibilidad

    return asdict(disponibilidad(poliza, hoy()))


# --- liquidación (HU-015) -------------------------------------------------------------------

# HU-020 RN-2: datos de comisión que no salen del backend sin `comisiones.ver`.
CAMPOS_DE_COMISION = (
    "pct_comision",
    "valor_comision",
    "pct_retencion",
    "valor_retencion",
    "pct_retencion_iva",
    "valor_retencion_iva",
    "pct_retencion_ica",
    "valor_retencion_ica",
    "comision_neta",
)
CAMPOS_GUARDADOS = (
    "prima_neta",
    "gastos_expedicion",
    "pct_iva",
    "valor_iva",
    "prima_total",
    "total_pagar",
    "valor_asegurado",
    *CAMPOS_DE_COMISION,
)


def _sin_comision(datos: dict, ve_comision: bool) -> dict:
    if not ve_comision:
        datos.update(dict.fromkeys(CAMPOS_DE_COMISION))
    return datos


def _valores_de_anexos(poliza: Poliza) -> dict | None:
    from .anexos import resumen_valores

    return resumen_valores(poliza)


def liquidacion_guardada(poliza: Poliza, ve_comision: bool) -> dict:
    """La liquidación congelada con la póliza (HU-015 RN-3); los IVA parciales se derivan."""
    datos = {campo: getattr(poliza, campo) for campo in CAMPOS_GUARDADOS}
    datos["iva_prima"] = poliza.prima_total - poliza.prima_neta
    datos["iva_gastos"] = poliza.valor_iva - datos["iva_prima"]
    return _sin_comision(datos, ve_comision)


def _catalogo(modelo, pk: int, campo: str, mensaje: str):
    """El registro del catálogo o `ValidationError` en su campo (422)."""
    registro = modelo.objects.filter(pk=pk).first()
    if registro is None:
        raise ValidationError({campo: mensaje})
    return registro


def calcular_liquidacion(usuario, datos: dict, ramo=None, aseguradora=None):
    """Liquida con los ajustes permitidos al usuario (HU-015 design D8).

    `datos`: `ramo_id`, `aseguradora_id`, `prima` y opcionales `modo`, `gastos_expedicion`,
    `pct_iva`, `pct_comision` y `valor_asegurado`. El % de comisión sólo lo ajusta quien tiene
    `comisiones.ver`; a los demás se les aplica el del ramo para la aseguradora.
    """
    ramo = ramo or _catalogo(Ramo, datos["ramo_id"], "ramo_id", "El ramo no existe")
    aseguradora = aseguradora or _catalogo(
        Aseguradora, datos["aseguradora_id"], "aseguradora_id", "La aseguradora no existe"
    )
    pct_comision = datos.get("pct_comision") if puede(usuario, "comisiones.ver") else None
    return liquidacion.liquidar_para(
        ramo,
        aseguradora,
        datos["prima"],
        modo=datos.get("modo") or "neta",
        gastos_expedicion=datos.get("gastos_expedicion"),
        pct_iva=datos.get("pct_iva"),
        pct_comision=pct_comision,
        valor_asegurado=datos.get("valor_asegurado"),
    )


def previsualizar_liquidacion(usuario, datos: dict) -> dict:
    """`POST /api/polizas/liquidar` (D9): la liquidación sin guardar nada."""
    ramo = _catalogo(Ramo, datos["ramo_id"], "ramo_id", "El ramo no existe")
    calculo = calcular_liquidacion(usuario, datos, ramo=ramo)
    return {
        **_sin_comision(calculo.como_dict(), puede(usuario, "comisiones.ver")),
        "modo": datos.get("modo") or "neta",
        "aplica_iva": ramo.aplica_iva,
        "calcular_iva_gastos": ramo.calcular_iva_gastos,
        "base_comision": liquidacion.BASE_COMISION,
    }


def actividad(usuario, poliza_id: int, limite: int = LIMITE_ACTIVIDAD) -> list[Bitacora]:
    """Últimos eventos de la póliza, del más reciente al más antiguo (D8)."""
    poliza = obtener_poliza(usuario, poliza_id)
    return list(
        Bitacora.objects.filter(entidad=ENTIDAD, entidad_id=str(poliza.pk))
        .select_related("usuario")
        .order_by("-fecha", "-id")[:limite]
    )
