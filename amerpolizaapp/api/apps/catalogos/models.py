"""Catálogos maestros: aseguradoras (HU-004) y ramos con su comisión por aseguradora (HU-005)."""

from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models.functions import Lower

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


class Ramo(ModeloAuditable):
    """Ramo (línea de negocio + subramo) con sus comisiones por aseguradora (HU-005, D2).

    La combinación ramo principal + subramo es única sin distinguir mayúsculas. Un ramo con
    pólizas no se elimina: sólo se inactiva (RN-3, `services.eliminar_ramo`).
    """

    class Principal(models.TextChoices):
        """Líneas de negocio del prototipo (design.md D1): lista fija en código."""

        AUTOS = "Autos/Vehículos", "Autos/Vehículos"
        CUMPLIMIENTO = "Cumplimiento", "Cumplimiento"
        RESPONSABILIDAD_CIVIL = "Responsabilidad Civil", "Responsabilidad Civil"
        VIDA = "Vida", "Vida"
        SALUD = "Salud", "Salud"
        TRANSPORTE = "Transporte", "Transporte"
        TODO_RIESGO = "Todo Riesgo", "Todo Riesgo"
        MANEJO = "Manejo", "Manejo"

    ramo_principal = models.CharField("ramo principal", max_length=40, choices=Principal.choices)
    subramo = models.CharField("subramo", max_length=120)
    calcular_iva_gastos = models.BooleanField("calcular IVA a gastos de expedición", default=False)
    # HU-015 CA-2: un ramo exento (p. ej. Vida) liquida con IVA cero.
    aplica_iva = models.BooleanField("aplica IVA a la prima", default=True)
    mostrar_mapa_oportunidad = models.BooleanField("mostrar en mapa de oportunidad", default=True)
    activo = models.BooleanField("activo", default=True)

    class Meta:
        verbose_name = "ramo"
        verbose_name_plural = "ramos"
        ordering = ["ramo_principal", "subramo", "id"]
        constraints = [
            models.UniqueConstraint(
                "ramo_principal",
                Lower("subramo"),
                name="ramo_principal_subramo_unico",
                violation_error_message="Ya existe un ramo con este ramo principal y subramo",
            )
        ]

    def __str__(self):
        return f"{self.ramo_principal} · {self.subramo}"


class ComisionRamo(models.Model):
    """Comisión que paga una aseguradora por un ramo (HU-005 RN-2).

    La de menor `orden` es la aseguradora principal que muestra el listado.
    """

    ramo = models.ForeignKey(Ramo, on_delete=models.CASCADE, related_name="comisiones")
    aseguradora = models.ForeignKey(
        Aseguradora, on_delete=models.PROTECT, related_name="comisiones_ramo"
    )
    pct = models.DecimalField(
        "% comisión", max_digits=5, decimal_places=2, validators=[validar_porcentaje]
    )
    gastos_defecto = models.DecimalField(
        "gastos de expedición por defecto",
        max_digits=14,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0"), "Los gastos no pueden ser negativos")],
    )
    orden = models.PositiveSmallIntegerField("orden", default=0)

    class Meta:
        verbose_name = "comisión por aseguradora"
        verbose_name_plural = "comisiones por aseguradora"
        ordering = ["orden", "id"]
        constraints = [
            models.UniqueConstraint(fields=["ramo", "aseguradora"], name="comision_ramo_unica")
        ]

    def __str__(self):
        return f"{self.ramo} · {self.aseguradora} · {self.pct}%"
