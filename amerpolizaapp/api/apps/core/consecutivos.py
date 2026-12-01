"""Consecutivos globales sin choques entre operaciones simultáneas (HU-046).

Antes, giros (`GA-…`) y pagos de comisión (`PC-…`) tomaban `Max(consecutivo) + 1` bloqueando sólo
la fila de la aseguradora: dos registros simultáneos de aseguradoras distintas leían el mismo
máximo y el segundo fallaba con `IntegrityError` (409). Ahora se bloquea una fila por serie en
`Contador`, y el número sale del mayor entre lo que dice el contador y lo que hay en la tabla
(así una tabla con datos anteriores al contador o cargados por otra vía no choca).

Debe llamarse dentro de la transacción que guarda el registro: el candado dura hasta el final.
En SQLite la transacción `IMMEDIATE` ya serializa las escrituras.
"""

from django.db import IntegrityError, models, transaction
from django.db.models import Max

from .models import Contador


def _fila_bloqueada(clave: str) -> Contador:
    fila = Contador.objects.select_for_update().filter(clave=clave).first()
    if fila is not None:
        return fila
    try:
        with transaction.atomic():
            Contador.objects.create(clave=clave)
    except IntegrityError:
        pass  # otra transacción la creó al mismo tiempo
    return Contador.objects.select_for_update().get(clave=clave)


def siguiente(clave: str, modelo: type[models.Model], campo: str = "consecutivo") -> int:
    """El siguiente número de la serie `clave` (la tabla `modelo`, columna `campo`)."""
    if not transaction.get_connection().in_atomic_block:
        raise RuntimeError("consecutivos.siguiente debe llamarse dentro de una transacción")
    fila = _fila_bloqueada(clave)
    en_tabla = modelo.objects.aggregate(m=Max(campo))["m"] or 0
    fila.ultimo = max(fila.ultimo, en_tabla) + 1
    fila.save(update_fields=["ultimo"])
    return fila.ultimo
