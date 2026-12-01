"""Estado de vigencia, avance y etiqueta de días (HU-012 RN-1..RN-3, design D2 y D3).

Funciones puras: reciben `hoy` y no tocan la base de datos. Nada de esto se almacena; se calcula
en cada consulta contra `timezone.localdate()` (hora de Colombia, `TIME_ZONE`).
"""

import calendar
from dataclasses import dataclass
from datetime import date, timedelta

DIAS_POR_VENCER = 30  # RN-1
DIAS_NUEVA = 30  # D3

VIGENTE = "Vigente"
POR_VENCER = "Por vencer"
VENCIDA = "Vencida"


def estado_por_fechas(fecha_fin: date, hoy: date) -> str:
    """RN-1: Vencida antes de hoy; Por vencer de hoy a 30 días; Vigente después."""
    dias = (fecha_fin - hoy).days
    if dias < 0:
        return VENCIDA
    if dias <= DIAS_POR_VENCER:
        return POR_VENCER
    return VIGENTE


def avance(fecha_inicio: date, fecha_fin: date, hoy: date) -> int:
    """RN-2: % de días transcurridos entre inicio y fin, redondeado y acotado a 0–100."""
    total = (fecha_fin - fecha_inicio).days
    if total <= 0:
        return 100 if hoy >= fecha_fin else 0
    transcurridos = (hoy - fecha_inicio).days
    return max(0, min(100, round(transcurridos * 100 / total)))


def _dias(n: int) -> str:
    return f"{n} día" if n == 1 else f"{n} días"


def etiqueta_dias(dias_restantes: int) -> str:
    """Texto de la columna de vigencia: "Vencida hace 26 días", "Vence en 12 días"…"""
    if dias_restantes < 0:
        return f"Vencida hace {_dias(-dias_restantes)}"
    if dias_restantes == 0:
        return "Vence hoy"
    if dias_restantes <= DIAS_POR_VENCER:
        return f"Vence en {_dias(dias_restantes)}"
    return f"{_dias(dias_restantes)} restantes"


def es_nueva(fecha_expedicion: date | None, es_renovacion: bool, hoy: date) -> bool:
    """D3: no es renovación y se expidió en los últimos 30 días (hoy incluido)."""
    if es_renovacion or fecha_expedicion is None:
        return False
    return hoy - timedelta(days=DIAS_NUEVA) <= fecha_expedicion <= hoy


@dataclass(frozen=True)
class Vigencia:
    estado: str
    dias_restantes: int
    avance: int
    etiqueta: str


def calcular(poliza, hoy: date) -> Vigencia:
    """Vigencia de una póliza. Una Cancelada o Renovada muestra su propio estado (D1)."""
    dias = (poliza.fecha_fin - hoy).days
    if poliza.estado == VIGENTE:
        estado = estado_por_fechas(poliza.fecha_fin, hoy)
    else:
        estado = poliza.estado
    return Vigencia(
        estado=estado,
        dias_restantes=dias,
        avance=avance(poliza.fecha_inicio, poliza.fecha_fin, hoy),
        etiqueta=etiqueta_dias(dias),
    )


# --- meses calendario (HU-016 RN-1, HU-033 D2) --------------------------------------------


def sumar_meses(dia: date, meses: int) -> date:
    """`dia` + `meses`; si el día no existe en el mes de llegada, el último.

    29-feb-2024 + 12 meses → 28-feb-2025.
    """
    total = dia.month - 1 + meses
    anio, mes = dia.year + total // 12, total % 12 + 1
    return date(anio, mes, min(dia.day, calendar.monthrange(anio, mes)[1]))


def meses_de_vigencia(inicio: date, fin: date) -> int:
    """Meses calendario entre inicio y fin (al menos 1): 12 en una póliza anual."""
    meses = (fin.year - inicio.year) * 12 + fin.month - inicio.month
    return max(1, meses)


# --- límites de la vigencia (HU-046) -------------------------------------------------------
# Una fecha mal digitada (año 20206, 2206…) generaba miles de cuotas en una sola petición. Las
# pólizas de la agencia caben de sobra en estos límites; las de cumplimiento con amparo de
# estabilidad de obra (contrato + 5 años) son las más largas que se conocen.

ANIO_MINIMO = 2000
ANIO_MAXIMO = 2100
ANIOS_MAXIMOS_VIGENCIA = 10
MENSAJE_ANIO_FUERA_DE_RANGO = f"El año debe estar entre {ANIO_MINIMO} y {ANIO_MAXIMO}"
MENSAJE_VIGENCIA_DEMASIADO_LARGA = (
    f"La vigencia no puede superar {ANIOS_MAXIMOS_VIGENCIA} años; revisa las fechas"
)


def anio_valido(dia: date | None) -> bool:
    """¿El año de `dia` está entre `ANIO_MINIMO` y `ANIO_MAXIMO`? (vacío cuenta como válido)."""
    return dia is None or ANIO_MINIMO <= dia.year <= ANIO_MAXIMO


def vigencia_demasiado_larga(inicio: date, fin: date) -> bool:
    """¿Supera `ANIOS_MAXIMOS_VIGENCIA` años? (un fin igual al límite todavía vale)."""
    return fin > sumar_meses(inicio, ANIOS_MAXIMOS_VIGENCIA * 12)


def errores_de_fechas(
    inicio: date | None, fin: date | None, expedicion: date | None = None
) -> dict[str, str]:
    """Errores de rango por campo (año fuera de rango, vigencia demasiado larga). Puro."""
    errores = {
        campo: MENSAJE_ANIO_FUERA_DE_RANGO
        for campo, dia in (
            ("fecha_inicio", inicio),
            ("fecha_fin", fin),
            ("fecha_expedicion", expedicion),
        )
        if not anio_valido(dia)
    }
    if inicio and fin and not errores and fin > inicio and vigencia_demasiado_larga(inicio, fin):
        errores["fecha_fin"] = MENSAJE_VIGENCIA_DEMASIADO_LARGA
    return errores


def validar_anio(dia: date | None) -> date | None:
    """Validador de los esquemas de entrada: 422 si el año está fuera de rango."""
    if not anio_valido(dia):
        raise ValueError(MENSAJE_ANIO_FUERA_DE_RANGO)
    return dia
