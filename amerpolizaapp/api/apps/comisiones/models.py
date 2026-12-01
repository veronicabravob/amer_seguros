"""Vendedores y su esquema de comisión (HU-017, design D2).

El vendedor es un registro propio, enlazado de forma opcional a una cuenta de usuario (D1). Su
esquema (porcentaje, base de cálculo, IVA y retenciones) lo consume la liquidación de la comisión
del vendedor (HU-018); el porcentaje por año de vigencia, la renovación (HU-016).
"""

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models

from apps.catalogos.models import campo_porcentaje
from apps.clientes.models import documento_para_buscar
from apps.core.busqueda import normalizar
from apps.core.limites import ajustar_normalizados
from apps.core.models import ModeloAuditable

MENSAJE_DOCUMENTO_DUPLICADO = "Ya existe un vendedor con este documento"


class Vendedor(ModeloAuditable):
    """Asesor o agencia asociada a quien la agencia le paga comisión."""

    class TipoPersona(models.TextChoices):
        NATURAL = "Natural", "Natural"
        JURIDICA = "Jurídica", "Jurídica"

    class TipoDocumento(models.TextChoices):
        CC = "C.C.", "Cédula de ciudadanía"
        CE = "C.E.", "Cédula de extranjería"
        NIT = "NIT", "NIT"
        PASAPORTE = "Pasaporte", "Pasaporte"

    class BaseComision(models.TextChoices):
        """Sobre qué se calcula la comisión del vendedor (CA-4, design D4)."""

        PRIMA_NETA = "prima_neta", "Prima neta"
        AGENCIA_CON_DEDUCCIONES = "agencia_con_deducciones", "Comisión agencia con deducciones"
        AGENCIA_SIN_DEDUCCIONES = "agencia_sin_deducciones", "Comisión agencia sin deducciones"

    nombre = models.CharField("nombre", max_length=120)
    nombre_normalizado = models.CharField("nombre normalizado", max_length=120, editable=False)
    tipo_persona = models.CharField(
        "tipo de persona", max_length=10, choices=TipoPersona.choices, default=TipoPersona.NATURAL
    )
    tipo_documento = models.CharField(
        "tipo de documento", max_length=12, choices=TipoDocumento.choices, default=TipoDocumento.CC
    )
    documento = models.CharField("número de documento", max_length=20)
    documento_normalizado = models.CharField(
        "documento normalizado", max_length=20, unique=True, editable=False
    )
    celular = models.CharField("celular", max_length=30, blank=True)
    correo = models.EmailField("correo", max_length=254, blank=True)
    cuenta_bancaria = models.CharField("cuenta bancaria", max_length=40, blank=True)
    sede = models.ForeignKey(
        "sedes.Sede", verbose_name="sede", on_delete=models.PROTECT, related_name="vendedores"
    )
    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        verbose_name="cuenta de usuario",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="vendedor",
        help_text="Cuenta del asesor, si la tiene (design D1)",
    )

    # --- esquema de comisión ----------------------------------------------------------------
    pct_comision = campo_porcentaje("% comisión")
    base_comision = models.CharField(
        "calcular comisión sobre",
        max_length=24,
        choices=BaseComision.choices,
        default=BaseComision.PRIMA_NETA,
    )
    pct_iva = campo_porcentaje("% IVA", "19.00")
    pct_retencion = campo_porcentaje("% retención")
    pct_retencion_ica = campo_porcentaje("% retención de ICA")
    es_agencia = models.BooleanField("es agencia", default=False)
    comisiones_por_anio = models.BooleanField("comisiones diferentes por año", default=False)
    activo = models.BooleanField("activo", default=True)

    class Meta:
        verbose_name = "vendedor"
        verbose_name_plural = "vendedores"
        ordering = ["nombre_normalizado", "id"]

    def __str__(self):
        return self.nombre

    def _normalizar_campos(self):
        self.nombre = " ".join((self.nombre or "").split())
        self.nombre_normalizado = normalizar(self.nombre)
        self.documento = " ".join((self.documento or "").split())
        self.documento_normalizado = documento_para_buscar(self.documento)
        self.celular = (self.celular or "").strip()
        self.correo = (self.correo or "").strip().lower()
        self.cuenta_bancaria = (self.cuenta_bancaria or "").strip()
        ajustar_normalizados(self)

    def clean_fields(self, exclude=None):
        self._normalizar_campos()
        super().clean_fields(exclude=exclude)

    def save(self, *args, **kwargs):
        self._normalizar_campos()
        super().save(*args, **kwargs)


class ComisionAnualVendedor(models.Model):
    """Porcentaje del vendedor para un año de vigencia (CA-5, design D5)."""

    vendedor = models.ForeignKey(
        Vendedor, on_delete=models.CASCADE, related_name="comisiones_anuales"
    )
    anio = models.PositiveSmallIntegerField(
        "año de vigencia", validators=[MinValueValidator(1, "El año debe ser 1 o mayor")]
    )
    pct = campo_porcentaje("% comisión")

    class Meta:
        verbose_name = "comisión por año"
        verbose_name_plural = "comisiones por año"
        ordering = ["anio"]
        constraints = [
            models.UniqueConstraint(fields=["vendedor", "anio"], name="comisiones_anio_unico")
        ]

    def __str__(self):
        return f"{self.vendedor} · año {self.anio}: {self.pct} %"
