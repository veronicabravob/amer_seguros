"""Cliente de la agencia (HU-008, design D1)."""

import re

from django.db import models
from django.db.models import Q

from apps.core.busqueda import normalizar
from apps.core.models import ModeloAuditable


def documento_para_buscar(texto: str | None) -> str:
    """El documento sin puntos, guion ni espacios, en minúsculas: `79.512.334` → `79512334`."""
    return re.sub(r"[^0-9a-z]", "", normalizar(texto))


class Cliente(ModeloAuditable):
    """Persona natural, empresa o consorcio al que la agencia le emite pólizas.

    `nombre` se deriva de `nombres + apellidos` (persona) o de `razon_social` (empresa y
    consorcio). Las columnas `*_normalizad*` se rellenan en `save()` y sirven para buscar sin
    mayúsculas ni acentos (`apps.core.busqueda`) y para la unicidad del documento.
    """

    class Tipo(models.TextChoices):
        PERSONA = "Persona", "Persona"
        EMPRESA = "Empresa", "Empresa"
        CONSORCIO = "Consorcio", "Consorcio"

    class TipoDocumento(models.TextChoices):
        CC = "C.C.", "Cédula de ciudadanía"
        CE = "C.E.", "Cédula de extranjería"
        NIT = "NIT", "NIT"
        PASAPORTE = "Pasaporte", "Pasaporte"

    class Estado(models.TextChoices):
        PROSPECTO = "Prospecto", "Prospecto"
        CLIENTE = "Cliente", "Cliente"
        INACTIVO = "Inactivo", "Inactivo"

    tipo = models.CharField("tipo de cliente", max_length=12, choices=Tipo.choices)
    tipo_documento = models.CharField(
        "tipo de documento", max_length=12, choices=TipoDocumento.choices
    )
    documento = models.CharField("número de documento", max_length=20, blank=True)
    documento_normalizado = models.CharField(
        "documento normalizado", max_length=20, blank=True, editable=False
    )
    nombres = models.CharField("nombres", max_length=80, blank=True)
    apellidos = models.CharField("apellidos", max_length=80, blank=True)
    razon_social = models.CharField("razón social", max_length=160, blank=True)
    nombre = models.CharField("nombre", max_length=200, blank=True, editable=False)
    nombre_normalizado = models.CharField(
        "nombre normalizado", max_length=200, blank=True, editable=False
    )
    correo = models.EmailField("correo", max_length=254, blank=True)
    telefono = models.CharField("teléfono", max_length=30, blank=True)
    direccion = models.CharField("dirección", max_length=160, blank=True)
    ciudad = models.CharField("ciudad", max_length=80, blank=True)
    ciudad_normalizada = models.CharField(
        "ciudad normalizada", max_length=80, blank=True, editable=False, db_index=True
    )
    estado = models.CharField(
        "estado", max_length=12, choices=Estado.choices, default=Estado.PROSPECTO, db_index=True
    )

    class Meta:
        verbose_name = "cliente"
        verbose_name_plural = "clientes"
        ordering = ["-creado_en", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["tipo_documento", "documento_normalizado"],
                condition=~Q(documento_normalizado=""),
                name="clientes_documento_unico",
            )
        ]

    def __str__(self):
        return self.nombre or f"Cliente #{self.pk}"

    @property
    def es_persona(self) -> bool:
        return self.tipo == self.Tipo.PERSONA

    def _normalizar_campos(self):
        for campo in ("nombres", "apellidos", "razon_social", "ciudad"):
            setattr(self, campo, " ".join((getattr(self, campo) or "").split()))
        self.documento = (self.documento or "").strip()
        self.telefono = (self.telefono or "").strip()
        self.direccion = (self.direccion or "").strip()
        self.correo = (self.correo or "").strip().lower()
        if self.es_persona:
            self.nombre = " ".join(p for p in (self.nombres, self.apellidos) if p)
        else:
            self.nombre = self.razon_social
        self.nombre_normalizado = normalizar(self.nombre)
        self.ciudad_normalizada = normalizar(self.ciudad)
        self.documento_normalizado = documento_para_buscar(self.documento)

    def clean_fields(self, exclude=None):
        self._normalizar_campos()
        super().clean_fields(exclude=exclude)

    def save(self, *args, **kwargs):
        self._normalizar_campos()
        super().save(*args, **kwargs)
