"""Reglas para reconocer clientes duplicados (HU-040). Funciones puras.

Las usan la importación del sistema anterior (`apps.importacion.clientes`) y el comando
`unificar_clientes`:

- `limpiar_nombre`: quita la puntuación sobrante al inicio y al final de un nombre
  (`"- ANA PRUEBA"` → `"ANA PRUEBA"`). El punto final se respeta (`S.A.S.`).
- `nombre_clave`: el nombre limpio y normalizado (sin mayúsculas ni acentos) con que se comparan.
- `documento_plausible`: si un número puede ser una cédula (no vacío, de 5 a 10 dígitos sin cero
  inicial, que no parece un celular ni coincide con un teléfono conocido).
- `un_error_de_digitacion`: dos documentos que difieren en un solo dígito o en dos dígitos
  vecinos intercambiados.
"""

import re

from apps.core.busqueda import normalizar

from .models import documento_para_buscar

# Puntuación que el origen deja pegada al nombre: guiones, puntos, asteriscos, comas…
_SOBRANTE_INICIO = re.compile(r"^[\s\-–—.*,;:_/\\·•+]+")
_SOBRANTE_FIN = re.compile(r"(?:[\s\-–—*,;:_/\\·•+]|\s\.)+$")


def limpiar_nombre(texto: str | None) -> str:
    """El nombre sin puntuación sobrante al inicio ni al final y con los espacios colapsados."""
    limpio = " ".join((texto or "").split())
    anterior = None
    while anterior != limpio:
        anterior = limpio
        limpio = _SOBRANTE_FIN.sub("", _SOBRANTE_INICIO.sub("", limpio))
    return limpio


def tiene_sobrante(texto: str | None) -> bool:
    """¿El nombre trae puntuación sobrante al inicio o al final?"""
    return limpiar_nombre(texto) != " ".join((texto or "").split())


_NUMERO_FINAL = re.compile(r"\s+(\d[\d.\-]{5,})$")


def _partir(*partes: str | None) -> tuple[str, str]:
    """(nombre comparable, documento escrito al final del nombre)."""
    texto = normalizar(" ".join(limpio for p in partes if (limpio := limpiar_nombre(p))))
    documento = ""
    coincidencia = _NUMERO_FINAL.search(texto)
    if coincidencia:
        documento = coincidencia.group(1)
        texto = texto[: coincidencia.start()]
    palabras, sueltas = [], ""
    for palabra in re.sub(r"[.,]", " ", texto).split():
        if len(palabra) == 1 and palabra.isalpha():
            sueltas += palabra  # «S A S», «S.A.S.» → «sas»
            continue
        if sueltas:
            palabras.append(sueltas)
            sueltas = ""
        palabras.append(palabra)
    if sueltas:
        palabras.append(sueltas)
    return " ".join(palabras), documento


def nombre_clave(*partes: str | None) -> str:
    """Las partes del nombre en una sola llave de comparación: limpias, sin mayúsculas, acentos,
    puntos ni comas (`S.A.S.` = `S A S` = `SAS`) y sin un número de documento escrito al final."""
    return _partir(*partes)[0]


def documento_en_nombre(*partes: str | None) -> str:
    """El documento que alguien escribió al final del nombre (`«ACME SAS 900.123.456-7»`)."""
    return _partir(*partes)[1]


def solo_digitos(texto: str | None) -> str:
    return re.sub(r"\D", "", texto or "")


def parece_celular(documento: str | None) -> bool:
    """Un celular colombiano: diez dígitos que empiezan por 3 (una cédula de diez empieza por 1)."""
    return bool(re.fullmatch(r"3\d{9}", solo_digitos(documento)))


def documento_plausible(documento: str | None, telefonos=()) -> bool:
    """¿Puede ser la cédula de una persona?

    No lo es si está vacío, si no tiene de 5 a 10 dígitos (o empieza por cero), si parece un
    celular o si es igual a alguno de los `telefonos` conocidos de la persona.
    """
    digitos = solo_digitos(documento)
    if not digitos or digitos != documento_para_buscar(documento):
        return False
    if not 5 <= len(digitos) <= 10 or digitos.startswith("0") or parece_celular(digitos):
        return False
    return not any(_mismo_telefono(digitos, t) for t in telefonos)


def _mismo_telefono(digitos: str, telefono: str | None) -> bool:
    """El número es el teléfono (con o sin el indicativo +57 delante)."""
    numero = solo_digitos(telefono)
    return len(digitos) >= 7 and numero in (digitos, f"57{digitos}")


def un_error_de_digitacion(a: str | None, b: str | None) -> bool:
    """¿Los documentos difieren en un solo dígito o en dos vecinos intercambiados?

    Iguales, vacíos o de distinta longitud no cuentan.
    """
    x, y = documento_para_buscar(a), documento_para_buscar(b)
    if not x or not y or x == y or len(x) != len(y):
        return False
    distintos = [i for i, (c, d) in enumerate(zip(x, y, strict=True)) if c != d]
    if len(distintos) == 1:
        return True
    if len(distintos) == 2:
        i, j = distintos
        return j == i + 1 and x[i] == y[j] and x[j] == y[i]
    return False
