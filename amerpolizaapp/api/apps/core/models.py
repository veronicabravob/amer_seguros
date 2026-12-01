"""Modelos base del proyecto.

Todo modelo del dominio hereda de `ModeloAuditable` para que quede registrado quién creó
y quién modificó cada fila, y cuándo. Los cambios relevantes, además, dejan un evento en
la `Bitacora`.
"""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.serializers.json import DjangoJSONEncoder
from django.db import models


class ModeloAuditable(models.Model):
    """Base con las cuatro columnas de auditoría del proyecto.

    Las fechas las estampa Django; `creado_por` y `actualizado_por` los fija
    `apps.core.services.guardar(obj, usuario)`, que es como deben guardar los servicios.
    """

    creado_en = models.DateTimeField("creado en", auto_now_add=True)
    actualizado_en = models.DateTimeField("actualizado en", auto_now=True)
    creado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="creado por",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="%(app_label)s_%(class)s_creados",
    )
    actualizado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="actualizado por",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="%(app_label)s_%(class)s_actualizados",
    )

    class Meta:
        abstract = True


class Bitacora(models.Model):
    """Evento de auditoría: quién hizo qué sobre qué entidad, y cuándo.

    Es genérica a propósito: `entidad` es la etiqueta del modelo (`"polizas.Poliza"`) y
    `entidad_id` su llave como texto, para no atarla con llaves foráneas a cada app. Se
    escribe con `apps.core.services.registrar_evento`, nunca a mano.
    """

    class Accion(models.TextChoices):
        CREAR = "crear", "Crear"
        EDITAR = "editar", "Editar"
        CAMBIAR_ESTADO = "cambiar_estado", "Cambiar estado"
        ELIMINAR = "eliminar", "Eliminar"
        # HU-020 RN-3: intento denegado por la matriz de permisos.
        ACCESO_DENEGADO = "acceso_denegado", "Acceso denegado"
        # HU-024 RN-3: una acción masiva queda auditada como un lote.
        ACCION_MASIVA = "accion_masiva", "Acción masiva"
        # HU-025 RN-3: cada exportación queda auditada.
        EXPORTAR = "exportar", "Exportar"
        # HU-026 RN-3: aviso enviado (o no entregado) al cliente.
        NOTIFICAR = "notificar", "Notificar"

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="usuario",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="eventos_bitacora",
    )
    accion = models.CharField("acción", max_length=20, choices=Accion.choices)
    entidad = models.CharField("entidad", max_length=100)
    entidad_id = models.CharField("id de la entidad", max_length=64, blank=True)
    resumen = models.CharField("resumen", max_length=255, blank=True)
    datos = models.JSONField("datos", default=dict, blank=True, encoder=DjangoJSONEncoder)
    fecha = models.DateTimeField("fecha", auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "evento de bitácora"
        verbose_name_plural = "bitácora"
        ordering = ["-fecha", "-id"]
        indexes = [models.Index(fields=["entidad", "entidad_id"])]

    def __str__(self):
        return f"{self.get_accion_display()} {self.entidad}#{self.entidad_id}"

    # HU-030 RN-2 / CA-5: la bitácora es de sólo escritura por el sistema (append-only).
    MENSAJE_INALTERABLE = "Los eventos de la bitácora no se editan ni se borran"

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError(self.MENSAJE_INALTERABLE)
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError(self.MENSAJE_INALTERABLE)


class Contador(models.Model):
    """Fila de bloqueo para los consecutivos globales (HU-046).

    `apps.core.consecutivos.siguiente` bloquea la fila de la `clave` (`SELECT … FOR UPDATE`) antes
    de calcular el siguiente número, para que dos operaciones simultáneas no tomen el mismo.
    `ultimo` es el último número entregado.
    """

    clave = models.CharField("clave", max_length=60, unique=True)
    ultimo = models.PositiveBigIntegerField("último número", default=0)

    class Meta:
        verbose_name = "contador"
        verbose_name_plural = "contadores"

    def __str__(self):
        return f"{self.clave}: {self.ultimo}"
