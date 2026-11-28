"""NIT colombiano: normalización y dígito de verificación (HU-004 RN-1, design.md D2).

El NIT se guarda siempre como `NNN.NNN.NNN-D`. Se acepta escrito con o sin puntos, con o sin
guion y con espacios sueltos; el dígito de verificación (DV) se comprueba con el algoritmo de
la DIAN.
"""

import re

from django.core.exceptions import ValidationError

MENSAJE_FORMATO = "El NIT debe tener el formato NNN.NNN.NNN-D"
MENSAJE_DV = "El dígito de verificación del NIT no es válido"

# Pesos de la DIAN, aplicados a los dígitos de la base de derecha a izquierda.
_PESOS = (3, 7, 13, 17, 19, 23, 29, 37, 41)

_CON_GUION = re.compile(r"^(\d{9})-(\d)$")
_SOLO_DIGITOS = re.compile(r"^(\d{9})(\d)$")


def digito_verificacion(base: str) -> int:
    """DV de una base de nueve dígitos (algoritmo DIAN).

    `r = Σ(dígito × peso) mod 11`; el DV es `r` si `r < 2` y `11 − r` en otro caso.
    """
    residuo = sum(int(d) * p for d, p in zip(reversed(base), _PESOS, strict=True)) % 11
    return residuo if residuo < 2 else 11 - residuo


def solo_digitos(texto: str) -> str:
    """El NIT sin puntos, guion ni espacios: sirve para buscar `860026` en `860.026.182-5`."""
    return re.sub(r"\D", "", texto or "")


def normalizar_nit(texto: str) -> str:
    """Devuelve el NIT como `NNN.NNN.NNN-D` o lanza `ValidationError`.

    Formatos aceptados (los espacios y los puntos se ignoran): `NNNNNNNNN-D` y diez dígitos
    seguidos, en cuyo caso el último es el DV.
    """
    limpio = re.sub(r"[\s.]", "", texto or "")
    coincidencia = _CON_GUION.match(limpio) or _SOLO_DIGITOS.match(limpio)
    if coincidencia is None:
        raise ValidationError(MENSAJE_FORMATO, code="formato")
    base, dv = coincidencia.groups()
    if digito_verificacion(base) != int(dv):
        raise ValidationError(MENSAJE_DV, code="dv")
    return f"{base[:3]}.{base[3:6]}.{base[6:]}-{dv}"
