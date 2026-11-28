"""Documento de identidad del cliente: formato por tipo (HU-009 RN-1, design D2).

`normalizar_documento(tipo_documento, texto)` devuelve el documento tal como se guarda y se
presenta, o lanza `ValidationError` con un mensaje para el campo `documento`:

| Tipo      | Acepta                                  | Guarda            |
|-----------|-----------------------------------------|-------------------|
| C.C.      | 5 a 10 dígitos, con o sin puntos        | `79.512.334`      |
| C.E.      | 3 a 15 letras o dígitos                 | en mayúsculas     |
| NIT       | `apps.catalogos.nit` (con DV de la DIAN) | `800.451.223-2`   |
| Pasaporte | 5 a 20 letras o dígitos                 | en mayúsculas     |
"""

import re

from django.core.exceptions import ValidationError

from apps.catalogos.nit import normalizar_nit

MENSAJE_OBLIGATORIO = "Este campo es obligatorio"
MENSAJE_CC = "La cédula debe tener entre 5 y 10 dígitos"
MENSAJE_CE = "La cédula de extranjería debe tener entre 3 y 15 letras o dígitos"
MENSAJE_PASAPORTE = "El pasaporte debe tener entre 5 y 20 letras o dígitos"
MENSAJE_TIPO = "Tipo de documento no válido"

_SEPARADORES = re.compile(r"[\s.\-]")


def _con_puntos(digitos: str) -> str:
    """`79512334` → `79.512.334`."""
    return f"{int(digitos):,}".replace(",", ".")


def normalizar_documento(tipo_documento: str, texto: str | None) -> str:
    """El documento en su forma guardada, o `ValidationError` si no cumple el formato."""
    crudo = (texto or "").strip()
    if not crudo:
        raise ValidationError(MENSAJE_OBLIGATORIO, code="obligatorio")
    limpio = _SEPARADORES.sub("", crudo).upper()
    if tipo_documento == "C.C.":
        if not re.fullmatch(r"\d{5,10}", limpio) or limpio.startswith("0"):
            raise ValidationError(MENSAJE_CC, code="formato")
        return _con_puntos(limpio)
    if tipo_documento == "C.E.":
        if not re.fullmatch(r"[0-9A-Z]{3,15}", limpio):
            raise ValidationError(MENSAJE_CE, code="formato")
        return limpio
    if tipo_documento == "Pasaporte":
        if not re.fullmatch(r"[0-9A-Z]{5,20}", limpio):
            raise ValidationError(MENSAJE_PASAPORTE, code="formato")
        return limpio
    if tipo_documento == "NIT":
        return normalizar_nit(crudo)
    raise ValidationError(MENSAJE_TIPO, code="tipo")
