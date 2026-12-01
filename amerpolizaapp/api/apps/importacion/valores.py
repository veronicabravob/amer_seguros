"""Conversión de las celdas del Excel de origen a valores del dominio. Funciones puras.

Cada conversión devuelve el valor ya listo para el modelo o lanza `ValorInvalido` con un
motivo legible: quien llama lo convierte en una incidencia del reporte (archivo, hoja, fila,
columna, valor, motivo).
"""

import re
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from django.core.validators import EmailValidator

from apps.catalogos.nit import digito_verificacion
from apps.clientes.models import documento_para_buscar
from apps.core.busqueda import normalizar
from apps.core.limites import MAXIMO_DINERO

CERO = Decimal("0")
CIEN = Decimal("100")
CENTAVO = Decimal("0.01")


class ValorInvalido(ValueError):
    """La celda no se puede convertir; el mensaje es el motivo del reporte."""


def vacio(valor) -> bool:
    return valor is None or (isinstance(valor, str) and not valor.strip())


def texto(valor) -> str:
    """Texto con los espacios colapsados. Un número entero no arrastra el `.0` de Excel."""
    if vacio(valor):
        return ""
    if isinstance(valor, float) and valor.is_integer():
        valor = int(valor)
    if isinstance(valor, datetime | date):
        valor = valor.strftime("%d/%m/%Y")
    return " ".join(str(valor).split())


def _decimal(valor) -> Decimal | None:
    if vacio(valor):
        return None
    if isinstance(valor, bool):
        raise ValorInvalido("No es un número")
    if isinstance(valor, int | float | Decimal):
        numero = Decimal(str(valor))
        if not numero.is_finite():  # NaN o infinito: compararlos lanza InvalidOperation
            raise ValorInvalido("No es un número")
        return numero
    limpio = str(valor).strip().replace("$", "").replace(" ", "")
    if re.fullmatch(r"-?\d+(\.\d+)?", limpio):
        return Decimal(limpio)
    # 1.234.567,89 (formato colombiano) y 1,234,567.89.
    if re.fullmatch(r"-?\d{1,3}(\.\d{3})+(,\d+)?", limpio) or re.fullmatch(r"-?\d+,\d+", limpio):
        return Decimal(limpio.replace(".", "").replace(",", "."))
    if re.fullmatch(r"-?\d{1,3}(,\d{3})+(\.\d+)?", limpio):
        return Decimal(limpio.replace(",", ""))
    raise ValorInvalido("No es un número")


MENSAJE_DINERO_MAXIMO = "El valor supera el máximo permitido (14 dígitos)"


def dinero(valor) -> Decimal | None:
    """Monto en pesos con dos decimales, tal cual el origen (sin recalcular). Vacío → None.

    HU-048: cabe en `DecimalField(max_digits=14, decimal_places=2)`; un valor mayor, infinito o
    no numérico lanza `ValorInvalido` (antes llegaba a la base y PostgreSQL lo rechazaba).
    """
    try:
        numero = _decimal(valor)
        if numero is None:
            return None
        if not numero.is_finite():
            raise ValorInvalido("No es un número")
        if numero < 0:
            raise ValorInvalido("El valor no puede ser negativo")
        redondeado = numero.quantize(CENTAVO, rounding=ROUND_HALF_UP)
    except ValorInvalido:
        raise
    except (InvalidOperation, ValueError, OverflowError) as error:
        raise ValorInvalido(MENSAJE_DINERO_MAXIMO) from error
    if redondeado > MAXIMO_DINERO:
        raise ValorInvalido(MENSAJE_DINERO_MAXIMO)
    return redondeado


def porcentaje(valor) -> Decimal | None:
    """Porcentaje de 0 a 100. El origen los exporta como fracción: `0.19` → `19.00`.

    Un texto con `%` explícito (`"19%"`) ya está en porcentaje. Un número mayor que 1 también
    (nadie escribe 1900 % de IVA). Vacío o sólo `" %"` → None.
    """
    if isinstance(valor, str):
        limpio = valor.strip()
        if limpio.endswith("%"):
            limpio = limpio[:-1].strip()
            if not limpio:
                return None
            numero = _decimal(limpio)
            return _rango_porcentaje(numero)
    numero = _decimal(valor)
    if numero is None:
        return None
    if numero <= 1:
        numero = numero * CIEN
    return _rango_porcentaje(numero)


def _rango_porcentaje(numero: Decimal) -> Decimal:
    if not CERO <= numero <= CIEN:
        raise ValorInvalido("El porcentaje debe estar entre 0 y 100")
    return numero.quantize(CENTAVO, rounding=ROUND_HALF_UP)


_FORMATOS_FECHA = ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%d/%m/%y")


def fecha(valor) -> date | None:
    if vacio(valor):
        return None
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    limpio = str(valor).strip().split(" ")[0]
    for formato in _FORMATOS_FECHA:
        try:
            return datetime.strptime(limpio, formato).date()
        except ValueError:
            continue
    raise ValorInvalido("No es una fecha (se espera dd/mm/aaaa)")


def fecha_hora(valor) -> datetime | None:
    """La fecha y hora de creación del origen, sin zona (quien llama la ubica en Bogotá)."""
    if vacio(valor):
        return None
    if isinstance(valor, datetime):
        return valor
    dia = fecha(valor)
    return datetime(dia.year, dia.month, dia.day)


def si_no(valor) -> bool | None:
    clave = normalizar(texto(valor))
    if not clave:
        return None
    if clave in {"si", "s", "x", "true", "verdadero", "1"}:
        return True
    if clave in {"no", "n", "false", "falso", "0"}:
        return False
    raise ValorInvalido("Se espera Sí o No")


_VALIDAR_CORREO = EmailValidator()


def correo(valor) -> str:
    """Correo en minúsculas. Uno mal escrito lanza `ValorInvalido` (se deja vacío y se reporta)."""
    limpio = texto(valor).replace(" ", "").lower()
    if not limpio:
        return ""
    try:
        _VALIDAR_CORREO(limpio)
    except ValidationError as error:
        raise ValorInvalido("Correo no válido: se deja vacío") from error
    return limpio


def correos(valor) -> list[str]:
    """Lista de correos separados por coma, punto y coma, espacio o salto de línea."""
    return [c for c in re.split(r"[,;\s]+", texto(valor).lower()) if c]


def telefono(valor) -> str:
    """Teléfono con sus dígitos (y el `+` inicial). Menos de 7 dígitos es un dato incompleto."""
    crudo = texto(valor)
    if not crudo:
        return ""
    digitos = re.sub(r"\D", "", crudo)
    if not 7 <= len(digitos) <= 13:
        raise ValorInvalido("Teléfono incompleto o no válido: se deja vacío")
    return ("+" if crudo.startswith("+") else "") + digitos


# --- documentos -------------------------------------------------------------------------------

_NIT = re.compile(r"^(\d{9})-?(\d)?$")


def base_nit(documento: str) -> str | None:
    """Los nueve dígitos de la base de un NIT escrito con o sin DV (`900.123.456-7`)."""
    limpio = re.sub(r"[\s.,]", "", documento or "")
    coincidencia = _NIT.match(limpio)
    return coincidencia.group(1) if coincidencia else None


def claves_documento(documento: str, *, es_nit: bool = False) -> list[str]:
    """Llaves con las que se reconoce a un cliente por su documento (sin puntos ni guiones).

    - Siempre el documento sin separadores (`79.512.334` → `79512334`).
    - En un NIT, además su base sin el DV: `900123456-7`, `900.123.456-7` y `900123456` son el
      mismo NIT aunque en un archivo traiga DV y en otro no.
    - Sin tipo conocido (el documento del tomador en la hoja de pólizas): nueve dígitos, o diez
      cuyo último es el DV de los nueve primeros, también se reconocen como ese NIT.

    Las llaves `nit:` sólo se indexan para clientes con tipo NIT (`IndiceClientes`): para un
    documento sin tipo son candidatas de búsqueda, no una afirmación de que sea un NIT.
    """
    if not documento:
        return []
    claves = [documento_para_buscar(documento)]
    limpio = re.sub(r"[\s.,]", "", documento)
    base = None
    if es_nit or "-" in limpio or re.fullmatch(r"\d{9}", limpio):
        base = base_nit(limpio)
    elif re.fullmatch(r"\d{10}", limpio) and digito_verificacion(limpio[:9]) == int(limpio[9]):
        base = limpio[:9]
    if base and f"nit:{base}" not in claves:
        claves.append(f"nit:{base}")
    return [c for c in claves if c]


def nit_con_dv(documento: str) -> str | None:
    """`NNN.NNN.NNN-D` con el DV de la DIAN calculado sobre la base (corrige o completa el DV)."""
    base = base_nit(documento)
    if base is None:
        return None
    return f"{base[:3]}.{base[3:6]}.{base[6:]}-{digito_verificacion(base)}"
