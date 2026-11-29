"""Tablero: indicadores (HU-021), bandeja "Requiere tu atención" (HU-022), producción mensual y
cartera por ramo (HU-023).

Todo parte de `cartera(usuario)`, que a su vez parte de `polizas.services.polizas_visibles`: el
tablero no decide por su cuenta qué pólizas ve cada perfil ni cada sede. Encima de eso sólo
recorta la cartera propia cuando la matriz de HU-020 da a `dashboard.ver` alcance `propias`
(el Asesor comercial ve las pólizas donde es el asesor asignado).

Los valores monetarios se leen de la liquidación congelada en cada póliza (HU-015 RN-3): nunca se
recalculan. El estado de vigencia se traduce a rangos de `fecha_fin` contra `hoy()`, en la hora de
Colombia, con las mismas constantes de `apps.polizas.vigencia`.
"""

import calendar
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.db.models import Count, DecimalField, Exists, OuterRef, Q, QuerySet, Sum, Value
from django.db.models.functions import Coalesce, TruncMonth

from apps.core.busqueda import normalizar
from apps.polizas import cobros, vigencia
from apps.polizas import services as polizas_services
from apps.polizas.models import Poliza
from apps.usuarios.permisos import Alcance, alcance, puede

# D3: una renovación sigue "abierta" hasta 30 días después del vencimiento sin renovar.
DIAS_RENOVACION_VENCIDA = 30

CERO = Decimal("0")


def hoy() -> date:
    """La fecha del sistema (la misma de pólizas, para que las pruebas la congelen una vez)."""
    return polizas_services.hoy()


# --- alcance (D1) ---------------------------------------------------------------------------


def es_cartera_propia(usuario) -> bool:
    """HU-021 CA-4: ¿el perfil ve sólo su cartera? Lo decide la matriz (`dashboard.ver`)."""
    return alcance(getattr(usuario, "rol", None), "dashboard.ver") is Alcance.PROPIAS


def cartera(usuario) -> QuerySet:
    """Pólizas sobre las que se calcula el tablero del usuario.

    Parte siempre de `polizas_visibles` (sin filtros de sede propios) y, con alcance `propias`,
    deja sólo las pólizas donde el usuario es el asesor asignado (HU-020 design D2).
    """
    polizas = polizas_services.polizas_visibles(usuario)
    if es_cartera_propia(usuario):
        polizas = polizas.filter(asesor_id=usuario.pk)
    return polizas


# --- fechas de comparación (D2) -------------------------------------------------------------


def cierre_mes_anterior(dia: date) -> date:
    """Último día del mes anterior a `dia`: el corte contra el que se compara."""
    return dia.replace(day=1) - timedelta(days=1)


# --- condiciones (D2, D3) -------------------------------------------------------------------


def _vigentes_hoy() -> Q:
    """Hoy manda el ciclo de vida guardado: sólo `estado = Vigente` (igual que los chips)."""
    return Q(estado=Poliza.Estado.VIGENTE)


def _vigentes_al(corte: date) -> Q:
    """Pólizas que en `corte` figuraban con `estado = Vigente`, reconstruidas por fechas.

    - Ya estaban expedidas (`fecha_expedicion <= corte`).
    - No están Canceladas: la fecha de cancelación no se guarda y se excluyen siempre (D2).
    - Una Renovada sigue contando mientras su renovación no se había expedido en `corte`.
    """
    renovada_antes = Exists(
        Poliza.objects.filter(poliza_origen=OuterRef("pk"), fecha_expedicion__lte=corte)
    )
    return (
        Q(fecha_expedicion__lte=corte)
        & ~Q(estado=Poliza.Estado.CANCELADA)
        & ~(Q(estado=Poliza.Estado.RENOVADA) & Q(renovada_antes))
    )


def condiciones(dia: date, es_hoy: bool) -> dict[str, Q]:
    """Las condiciones de cada indicador evaluadas en `dia`.

    - Activas: vigentes en sentido amplio (Vigente y Por vencer), `fecha_fin >= dia`.
    - Por vencer: `dia <= fecha_fin <= dia + 30` (HU-012 RN-1, la misma regla del listado).
    - Renovaciones abiertas: renovables, con `dia - 30 <= fecha_fin <= dia + 30` (D3).
    """
    base = _vigentes_hoy() if es_hoy else _vigentes_al(dia)
    limite = dia + timedelta(days=vigencia.DIAS_POR_VENCER)
    abiertas_desde = dia - timedelta(days=DIAS_RENOVACION_VENCIDA)
    renovaciones = base & Q(renovable=True, fecha_fin__gte=abiertas_desde, fecha_fin__lte=limite)
    return {
        "activas": base & Q(fecha_fin__gte=dia),
        "por_vencer": base & Q(fecha_fin__gte=dia, fecha_fin__lte=limite),
        "renovaciones": renovaciones,
        "renovaciones_vencidas": renovaciones & Q(fecha_fin__lt=dia),
    }


def _suma(campo: str, condicion: Q):
    return Coalesce(
        Sum(campo, filter=condicion),
        Value(CERO),
        output_field=DecimalField(max_digits=16, decimal_places=2),
    )


# --- variación (D2) -------------------------------------------------------------------------


def variacion(actual, anterior) -> float | None:
    """% de cambio frente al corte anterior, con un decimal; `None` sin historia (CA-3).

    Sin valor en el corte anterior no hay base para un porcentaje: se omite en lugar de
    mostrarse como 0 % o como infinito.
    """
    anterior = Decimal(anterior or 0)
    if anterior == 0:
        return None
    cambio = (Decimal(actual) - anterior) * 100 / anterior
    return float(cambio.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def pesos(valor) -> Decimal:
    """Un agregado monetario con dos decimales (SQLite devuelve la suma sin escala)."""
    return Decimal(valor or 0).quantize(Decimal("0.01"))


def _indicador(actual, anterior, **extra) -> dict:
    return {
        "valor": actual,
        "anterior": anterior,
        "variacion": variacion(actual, anterior),
        **extra,
    }


# --- indicadores (HU-021) -------------------------------------------------------------------


def kpis(usuario) -> dict:
    """`GET /api/dashboard/kpis`: los cuatro indicadores con su comparativo, en una consulta.

    RN-3: un solo `aggregate` con agregados condicionales (la reconstrucción de las Renovadas
    va como subconsulta dentro de la misma sentencia).
    """
    dia = hoy()
    corte = cierre_mes_anterior(dia)
    actual = condiciones(dia, es_hoy=True)
    previo = condiciones(corte, es_hoy=False)
    datos = (
        cartera(usuario)
        .order_by()
        .aggregate(
            activas=Count("pk", filter=actual["activas"]),
            activas_ant=Count("pk", filter=previo["activas"]),
            prima=_suma("prima_total", actual["activas"]),
            prima_ant=_suma("prima_total", previo["activas"]),
            por_vencer=Count("pk", filter=actual["por_vencer"]),
            por_vencer_ant=Count("pk", filter=previo["por_vencer"]),
            renovaciones=Count("pk", filter=actual["renovaciones"]),
            renovaciones_ant=Count("pk", filter=previo["renovaciones"]),
            renovaciones_vencidas=Count("pk", filter=actual["renovaciones_vencidas"]),
        )
    )
    return {
        "fecha_corte": dia,
        "fecha_comparacion": corte,
        "alcance": "propia" if es_cartera_propia(usuario) else "agencia",
        "polizas_activas": _indicador(datos["activas"], datos["activas_ant"]),
        "prima_cartera": _indicador(pesos(datos["prima"]), pesos(datos["prima_ant"])),
        "por_vencer": _indicador(datos["por_vencer"], datos["por_vencer_ant"]),
        "renovaciones_abiertas": _indicador(
            datos["renovaciones"],
            datos["renovaciones_ant"],
            vencidas=datos["renovaciones_vencidas"],
        ),
    }


# --- bandeja "Requiere tu atención" (HU-022) ------------------------------------------------

MAX_ATENCION = 10  # RN-2

# Tipos de la bandeja en orden de urgencia (RN-1) y su color del semáforo (CA-2).
VENCIDA = "vencida"
POR_VENCER = "por_vencer"
RENOVACION = "renovacion"
COBRO = "cobro"
TIPOS = (VENCIDA, POR_VENCER, RENOVACION, COBRO)
ETIQUETAS = {
    VENCIDA: "Vencida",
    POR_VENCER: "Por vencer",
    RENOVACION: "Renovación",
    COBRO: "Cobro",
}
COLORES = {VENCIDA: "red", POR_VENCER: "amb", RENOVACION: "teal", COBRO: "amb"}
ACCIONES = {
    "renovar": "Renovar",
    "contactar": "Contactar",
    "gestionar": "Gestionar",
    "recordar": "Recordar",
}


def _detalle(poliza: Poliza, calculo) -> str:
    """ "AUT-4451-08 · Autos · vencida hace 26 días" (el texto de la fila del prototipo)."""
    etiqueta = calculo.etiqueta
    principal = poliza.ramo.ramo_principal.nombre
    return f"{poliza.numero} · {principal} · {etiqueta[0].lower()}{etiqueta[1:]}"


def _detalle_cobro(poliza: Poliza) -> str:
    """ "AUT-4451-08 · Autos · saldo $ 1.190.000" (HU-029 CA-5): lo que falta por cobrar.

    HU-033 D7: con cuotas vencidas, "… · 2 cuotas vencidas · saldo $ 2.380.000".
    """
    saldo = cobros.saldo_de_fila(poliza)
    pesos_saldo = "$ " + f"{saldo:,.0f}".replace(",", ".")
    vencidas = getattr(poliza, "cuotas_vencidas", 0) or 0
    partes = [poliza.numero, poliza.ramo.ramo_principal.nombre]
    if vencidas:
        partes.append("1 cuota vencida" if vencidas == 1 else f"{vencidas} cuotas vencidas")
    partes.append(f"saldo {pesos_saldo}")
    return " · ".join(partes)


def _accion(usuario, poliza: Poliza, tipo: str) -> str:
    """CA-3: "Renovar" si la póliza es renovable y el usuario puede editarla (HU-020).

    Las filas de cobro (HU-029 CA-5) siempre llevan "Recordar": abren la bitácora de cobro.
    """
    if tipo == COBRO:
        return "recordar"
    if poliza.renovable and polizas_services.puede_editar(usuario, poliza):
        return "renovar"
    return "gestionar" if tipo == VENCIDA else "contactar"


def _elemento(usuario, poliza: Poliza, tipo: str, dia: date) -> dict:
    calculo = vigencia.calcular(poliza, dia)
    accion = _accion(usuario, poliza, tipo)
    return {
        "poliza_id": poliza.pk,
        "numero": poliza.numero,
        "cliente_id": poliza.cliente_id,
        "cliente": poliza.cliente.nombre,
        "ramo": polizas_services.nombre_ramo(poliza.ramo),
        "tipo": tipo,
        "etiqueta_tipo": ETIQUETAS[tipo],
        "color": COLORES[tipo],
        "dias_restantes": calculo.dias_restantes,
        "detalle": _detalle_cobro(poliza) if tipo == COBRO else _detalle(poliza, calculo),
        "accion": accion,
        "etiqueta_accion": ACCIONES[accion],
    }


def renovaciones_en_curso(polizas: QuerySet) -> QuerySet:
    """Punto de extensión (HU-016): renovaciones iniciadas y sin emitir.

    Siguen sin existir: la renovación de HU-016 emite la póliza nueva y cierra la de origen en una
    sola operación (`polizas.renovacion.renovar`), sin estado intermedio. Si algún día la renovación
    guarda borradores enlazados a su origen, aquí se filtran las pólizas con borrador abierto.
    """
    return polizas.none()


def cobros_pendientes(polizas: QuerySet, incluir_vencidas: bool = True) -> QuerySet:
    """HU-029 CA-5: pólizas con saldo cuyo próximo contacto de cobro ya llegó (hoy o antes) y,
    con `incluir_vencidas` (HU-033 D7), las que tienen cuotas vencidas."""
    return cobros.con_cobro_pendiente(polizas, hoy(), incluir_vencidas=incluir_vencidas)


def atencion(usuario, limite: int = MAX_ATENCION) -> dict:
    """`GET /api/dashboard/atencion`: hasta 10 elementos priorizados y el total por tipo."""
    dia = hoy()
    base = cartera(usuario).filter(estado=Poliza.Estado.VIGENTE)
    limite_por_vencer = dia + timedelta(days=vigencia.DIAS_POR_VENCER)
    grupos = {
        VENCIDA: base.filter(fecha_fin__lt=dia),
        POR_VENCER: base.filter(fecha_fin__gte=dia, fecha_fin__lte=limite_por_vencer),
        RENOVACION: renovaciones_en_curso(base),
        # HU-029 CA-4: las filas de cobro sólo para quien ve la bitácora de cobro. HU-033 D7: las
        # cuotas vencidas, sólo para quien gestiona cobros (`cobros.registrar`).
        COBRO: cobros_pendientes(base, incluir_vencidas=puede(usuario, "cobros.registrar")),
    }
    if not puede(usuario, "cobros.ver"):
        grupos[COBRO] = grupos[COBRO].none()
    orden = {COBRO: ("fecha_cobro", "fecha_fin", "id")}
    por_tipo = {tipo: grupos[tipo].count() for tipo in TIPOS}
    elementos = []
    for tipo in TIPOS:
        faltan = limite - len(elementos)
        if faltan <= 0:
            break
        polizas = (
            grupos[tipo]
            .select_related("cliente", "ramo__ramo_principal")
            .order_by(*orden.get(tipo, ("fecha_fin", "id")))
        )
        elementos += [_elemento(usuario, p, tipo, dia) for p in polizas[:faltan]]
    return {
        "total": sum(por_tipo.values()),
        "por_tipo": por_tipo,
        "elementos": elementos,
        "ver_todo": ver_todo(por_tipo, limite),
    }


def ver_todo(por_tipo: dict, limite: int) -> str | None:
    """CA-6: el filtro del listado para "Ver todo".

    El del primer tipo que no cupo completo en la bandeja (el resto se consulta allí, RN-2); si
    todo cupo, el del tipo más urgente presente. Sólo vencidas y por vencer tienen chip.
    """
    acumulado = 0
    presentes = [t for t in (VENCIDA, POR_VENCER) if por_tipo[t]]
    for tipo in TIPOS:
        acumulado += por_tipo[tipo]
        if acumulado > limite and tipo in (VENCIDA, POR_VENCER):
            return tipo
    return presentes[0] if presentes else None


# --- producción mensual y cartera por ramo (HU-023) -----------------------------------------

MESES_PRODUCCION = 6
MESES_MAXIMO = 24
NOMBRES_MES = ("Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic")


def inicio_de_mes(dia: date, meses_atras: int = 0) -> date:
    """Primer día del mes que está `meses_atras` meses antes del de `dia`."""
    indice = dia.year * 12 + (dia.month - 1) - meses_atras
    return date(indice // 12, indice % 12 + 1, 1)


def fin_de_mes(dia: date) -> date:
    return dia.replace(day=calendar.monthrange(dia.year, dia.month)[1])


def produccion(usuario, meses: int = MESES_PRODUCCION) -> dict:
    """`GET /api/dashboard/produccion?meses=6`: pólizas expedidas por mes (RN-1), en una consulta.

    Los `meses` incluyen el actual y aparecen todos, también los que no tuvieron pólizas (CA-4).
    `nuevas` cuenta las que no son renovación (el gráfico); `renovaciones` y `prima` van aparte.
    """
    dia = hoy()
    meses = max(1, min(meses, MESES_MAXIMO))
    desde = inicio_de_mes(dia, meses - 1)
    filas = (
        cartera(usuario)
        .filter(fecha_expedicion__gte=desde, fecha_expedicion__lte=fin_de_mes(dia))
        .annotate(mes=TruncMonth("fecha_expedicion"))
        .order_by()
        .values("mes")
        .annotate(
            nuevas=Count("pk", filter=Q(es_renovacion=False)),
            renovaciones=Count("pk", filter=Q(es_renovacion=True)),
            prima=_suma("prima_total", Q(es_renovacion=False)),
        )
    )
    por_mes = {_como_fecha(f["mes"]): f for f in filas}
    serie = []
    for atras in range(meses - 1, -1, -1):
        inicio = inicio_de_mes(dia, atras)
        fila = por_mes.get(inicio, {})
        serie.append(
            {
                "mes": inicio.strftime("%Y-%m"),
                "etiqueta": NOMBRES_MES[inicio.month - 1],
                "nuevas": fila.get("nuevas", 0),
                "renovaciones": fila.get("renovaciones", 0),
                "prima": pesos(fila.get("prima")),
                "actual": atras == 0,
            }
        )
    anterior = serie[-2]["nuevas"] if len(serie) > 1 else 0
    return {
        "serie": serie,
        "mes_actual": serie[-1]["nuevas"],
        "variacion": variacion(serie[-1]["nuevas"], anterior),
    }


def _como_fecha(valor) -> date:
    """`TruncMonth` devuelve `date` o `datetime` según el motor."""
    return valor.date() if hasattr(valor, "date") and callable(valor.date) else valor


def cartera_por_ramo(usuario) -> list[dict]:
    """`GET /api/dashboard/cartera-ramo`: pólizas en vigor por ramo principal (RN-2).

    Ordenado de mayor a menor prima (empates por nombre); `porcentaje` es la barra frente al ramo
    de mayor prima (CA-3). La comisión sólo sale con `comisiones.ver` (HU-020 RN-2).
    """
    ve_comision = puede(usuario, "comisiones.ver")
    filas = (
        cartera(usuario)
        .filter(_vigentes_hoy(), fecha_fin__gte=hoy())
        .order_by()
        .values("ramo__ramo_principal__nombre")
        .annotate(
            polizas=Count("pk"),
            prima=_suma("prima_total", Q()),
            comision=_suma("valor_comision", Q()),
        )
    )
    ramos = [
        {
            "ramo": f["ramo__ramo_principal__nombre"],
            "polizas": f["polizas"],
            "prima": pesos(f["prima"]),
            "comision": pesos(f["comision"]) if ve_comision else None,
        }
        for f in filas
    ]
    ramos.sort(key=lambda r: (-r["prima"], normalizar(r["ramo"])))
    mayor = ramos[0]["prima"] if ramos else CERO
    for r in ramos:
        r["porcentaje"] = _proporcion(r["prima"], mayor)
    return ramos


def _proporcion(valor: Decimal, mayor: Decimal) -> int:
    """% de `valor` frente a `mayor`, redondeado (CA-3); 0 si no hay mayor."""
    if not mayor:
        return 0
    return int((valor * 100 / mayor).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
