"""Sede de la agencia (HU-007, design D1)."""

from django.db import models
from django.db.models import Q

from apps.core.busqueda import normalizar
from apps.core.limites import ajustar_normalizados
from apps.core.models import ModeloAuditable


class Sede(ModeloAuditable):
    """Oficina o punto de atención.

    `nombre_normalizado` y `ciudad_normalizada` se derivan en `save()` (ver
    `apps.core.busqueda`): la primera garantiza en la base el nombre único (RN-2) y ambas
    sirven a la búsqueda sin mayúsculas ni acentos (CA-5). La invariante de sede principal
    única (RN-1) la sostiene `services.py`; la restricción parcial es la red de seguridad.
    """

    nombre = models.CharField("nombre", max_length=80)
    nombre_normalizado = models.CharField(
        "nombre normalizado", max_length=80, unique=True, editable=False
    )
    correo = models.EmailField("correo", max_length=254)
    telefono = models.CharField("teléfono", max_length=30)
    direccion = models.CharField("dirección", max_length=160)
    ciudad = models.CharField("ciudad", max_length=80)
    ciudad_normalizada = models.CharField("ciudad normalizada", max_length=80, editable=False)
    es_principal = models.BooleanField("sede principal", default=False)

    class Meta:
        verbose_name = "sede"
        verbose_name_plural = "sedes"
        ordering = ["-es_principal", "nombre"]
        constraints = [
            models.UniqueConstraint(
                fields=["es_principal"],
                condition=Q(es_principal=True),
                name="sedes_una_sola_principal",
            )
        ]

    def __str__(self):
        return self.nombre

    def _normalizar_campos(self):
        self.nombre = " ".join((self.nombre or "").split())
        self.ciudad = " ".join((self.ciudad or "").split())
        self.correo = (self.correo or "").strip().lower()
        self.telefono = (self.telefono or "").strip()
        self.direccion = (self.direccion or "").strip()
        self.nombre_normalizado = normalizar(self.nombre)
        self.ciudad_normalizada = normalizar(self.ciudad)
        ajustar_normalizados(self)

    def clean_fields(self, exclude=None):
        # Se normaliza antes de validar para que "  " cuente como vacío.
        self._normalizar_campos()
        super().clean_fields(exclude=exclude)

    def save(self, *args, **kwargs):
        self._normalizar_campos()
        super().save(*args, **kwargs)
