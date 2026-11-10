"""Catálogos maestros: aseguradoras (HU-004)."""

from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import models

from apps.core.models import ModeloAuditable

from .nit import normalizar_nit

MENSAJE_PORCENTAJE = "El porcentaje debe estar entre 0 y 100"


def validar_porcentaje(valor: Decimal) -> None:
    """RN-2 (HU-004): un porcentaje está entre 0 y 100, ambos incluidos."""
    if valor is not None and not (Decimal("0") <= valor <= Decimal("100")):
        raise ValidationError(MENSAJE_PORCENTAJE, code="rango_porcentaje")


def campo_porcentaje(nombre: str, por_defecto: str = "0.00") -> models.DecimalField:
    return models.DecimalField(
        nombre,
        max_digits=5,
        decimal_places=2,
        default=Decimal(por_defecto),
        validators=[validar_porcentaje],
    )


class Aseguradora(ModeloAuditable):
    """Compañía de seguros con la que opera la agencia (design.md D1).

    El NIT se guarda normalizado (`NNN.NNN.NNN-D`) y es único. `activa` sólo se cambia con
    `services.cambiar_estado`, que protege a las aseguradoras con pólizas vigentes.
    """

    nombre = models.CharField("nombre", max_length=150)
    nit = models.CharField("NIT", max_length=13, unique=True)
    email = models.EmailField("email", blank=True)
    telefono = models.CharField("teléfono", max_length=40, blank=True)
    direccion = models.CharField("dirección", max_length=200, blank=True)
    codigo_intermediario = models.CharField("código de intermediario", max_length=40, blank=True)
    cuenta_bancaria = models.CharField("cuenta bancaria", max_length=60, blank=True)
    link_pago = models.CharField("link de pago", max_length=255, blank=True)
    pct_iva = campo_porcentaje("% IVA", "19.00")
    pct_retencion = campo_porcentaje("% retención")
    pct_retencion_iva = campo_porcentaje("% retención de IVA")
    pct_retencion_ica = campo_porcentaje("% retención de ICA")
    activa = models.BooleanField("activa", default=True)

    class Meta:
        verbose_name = "aseguradora"
        verbose_name_plural = "aseguradoras"
        ordering = ["nombre", "id"]

    def __str__(self):
        return self.nombre

    def clean(self):
        # Red de seguridad: los servicios ya normalizan, pero nada entra sin hacerlo.
        if self.nit:
            try:
                self.nit = normalizar_nit(self.nit)
            except ValidationError as error:
                raise ValidationError({"nit": error.messages}) from error
