"""Servicios transversales: guardado auditado y bitácora.

Los `services.py` de cada app los usan así::

    from apps.core.models import Bitacora
    from apps.core.services import guardar, registrar_evento

    def crear_aseguradora(usuario, data):
        aseguradora = guardar(Aseguradora(**data.dict()), usuario)
        registrar_evento(usuario, Bitacora.Accion.CREAR, aseguradora,
                         resumen=f"Creó la aseguradora {aseguradora.nombre}")
        return aseguradora
"""

from django.db import models

from .models import Bitacora


def guardar(obj: models.Model, usuario=None, *, validar: bool = True) -> models.Model:
    """Valida y guarda `obj` dejando constancia de quién lo hizo.

    - En un alta (`obj._state.adding`) fija `creado_por = usuario` si no venía puesto.
    - Siempre fija `actualizado_por = usuario`.
    - Con `validar=True` (por defecto) llama a `full_clean()` antes de guardar: un error
      lanza `django.core.exceptions.ValidationError`, que el API traduce a 422.

    Funciona con cualquier modelo; los campos de auditoría sólo se tocan si existen
    (todo modelo que herede de `ModeloAuditable` los tiene). Devuelve el mismo objeto.
    """
    campos = {f.name for f in obj._meta.get_fields()}
    if usuario is not None:
        if obj._state.adding and "creado_por" in campos and obj.creado_por_id is None:
            obj.creado_por = usuario
        if "actualizado_por" in campos:
            obj.actualizado_por = usuario
    if validar:
        obj.full_clean()
    obj.save()
    return obj


def registrar_evento(
    usuario,
    accion: str,
    entidad: models.Model | str,
    entidad_id=None,
    *,
    resumen: str = "",
    datos: dict | None = None,
) -> Bitacora:
    """Escribe un evento en la bitácora y lo devuelve.

    - `accion`: un `Bitacora.Accion` (crear, editar, cambiar_estado, eliminar,
      acceso_denegado).
    - `entidad`: una instancia de modelo (se toman `app_label.Modelo` y su `pk`) o el
      nombre de la entidad como texto, acompañado de `entidad_id`.
    - `datos`: información adicional serializable a JSON (admite `Decimal`, fechas y
      UUID), p. ej. `{"antes": {...}, "despues": {...}}`.
    """
    if accion not in Bitacora.Accion.values:
        raise ValueError(f"Acción de bitácora desconocida: {accion!r}")
    if isinstance(entidad, models.Model):
        if entidad_id is None:
            entidad_id = entidad.pk
        entidad = entidad._meta.label
    return Bitacora.objects.create(
        usuario=usuario,
        accion=accion,
        entidad=entidad,
        entidad_id="" if entidad_id is None else str(entidad_id),
        resumen=resumen[:255],
        datos=datos or {},
    )
