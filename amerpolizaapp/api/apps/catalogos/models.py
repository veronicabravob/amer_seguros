"""Catálogos maestros: aseguradoras (HU-004), ramos principales y ramos con su comisión por
aseguradora (HU-005)."""

from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Count, QuerySet
from django.db.models.functions import Lower

from apps.core.busqueda import normalizar
from apps.core.models import ModeloAuditable
from apps.parametros.models import CatalogoSimple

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
    # HU-035 D4: AMER descuenta su comisión al girarle las primas que recibió.
    gira_neto = models.BooleanField("gira neto de comisión", default=False)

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


class TipoDocumentoPoliza(models.TextChoices):
    """Tipos de documento de los archivos de la póliza (HU-032 D1).

    Lista fija: todos salvo Otro son los que un ramo principal puede exigir (`EXIGIBLES`).
    HU-044 D1: el Contrato es exigible, pero ninguna línea lo exige por omisión.
    """

    POLIZA = "poliza", "Póliza"
    TARJETA_PROPIEDAD = "tarjeta_propiedad", "Tarjeta de propiedad"
    CEDULA = "cedula", "Cédula"
    CONTRATO = "contrato", "Contrato"
    OTRO = "otro", "Otro"


DOCUMENTOS_EXIGIBLES = (
    TipoDocumentoPoliza.POLIZA,
    TipoDocumentoPoliza.TARJETA_PROPIEDAD,
    TipoDocumentoPoliza.CEDULA,
    TipoDocumentoPoliza.CONTRATO,
)
MENSAJE_DOCUMENTO_DESCONOCIDO = (
    "Elige documentos de la lista: Póliza, Tarjeta de propiedad, Cédula o Contrato"
)


def ordenar_documentos(tipos) -> list[str]:
    """Sin repetidos y en el orden de la lista fija; descarta lo que no es exigible."""
    elegidos = {str(t) for t in tipos or ()}
    return [str(t) for t in DOCUMENTOS_EXIGIBLES if t in elegidos]


# HU-050 D2: palabras (normalizadas) del nombre de una línea de vehículos.
PALABRAS_VEHICULOS = ("auto", "vehicul", "moto")


class RamoPrincipal(CatalogoSimple):
    """Línea de negocio de los ramos: catálogo configurable (HU-005, design D13).

    Reemplaza la lista fija del prototipo (`Ramo.Principal`, design D1). Hereda de
    `CatalogoSimple`: nombre único sin distinguir mayúsculas, acentos ni espacios sobrantes,
    marca de activo y auditoría. Uno con ramos no se elimina (`apps.parametros.usos`): se
    inactiva, y entonces deja de ofrecerse al crear ramos.
    """

    CAMPOS_PROPIOS = (
        "admite_beneficiario_oneroso",
        "documentos_obligatorios",
        "aviso_cobro_por_correo",
    )

    # HU-013 CA-4: los ramos de esta línea piden beneficiario oneroso (acreedor de un vehículo
    # financiado, entidad de un contrato garantizado). Reemplaza la lista fija de D5.
    admite_beneficiario_oneroso = models.BooleanField("admite beneficiario oneroso", default=False)
    # HU-032 D2: documentos que deben cargarse al emitir una póliza de esta línea.
    documentos_obligatorios = models.JSONField("documentos obligatorios", default=list, blank=True)
    # HU-060 CA-7: el correo automático de cuota por vencer sale sólo en estas líneas (AMER lo
    # quiere sobre todo en Cumplimiento y Responsabilidad Civil).
    aviso_cobro_por_correo = models.BooleanField("aviso de cobro por correo", default=False)

    class Meta(CatalogoSimple.Meta):
        verbose_name = "ramo principal"
        verbose_name_plural = "ramos principales"

    def clean_fields(self, exclude=None):
        tipos = self.documentos_obligatorios
        if not isinstance(tipos, list | tuple) or any(t not in DOCUMENTOS_EXIGIBLES for t in tipos):
            raise ValidationError({"documentos_obligatorios": MENSAJE_DOCUMENTO_DESCONOCIDO})
        super().clean_fields(exclude=exclude)

    def _normalizar(self):
        super()._normalizar()
        if isinstance(self.documentos_obligatorios, list | tuple):
            self.documentos_obligatorios = ordenar_documentos(self.documentos_obligatorios)

    @property
    def riesgos_con_placa(self) -> bool:
        """HU-050 D2: ¿es una línea de vehículos? Exige la tarjeta de propiedad o su nombre habla
        de autos, vehículos o motos. En ella los riesgos de la colectiva llevan placa."""
        if TipoDocumentoPoliza.TARJETA_PROPIEDAD in (self.documentos_obligatorios or []):
            return True
        nombre = self.nombre_normalizado or normalizar(self.nombre)
        return any(palabra in nombre for palabra in PALABRAS_VEHICULOS)

    @classmethod
    def anotar_listado(cls, consulta: QuerySet) -> QuerySet:
        """El listado muestra cuántos ramos usa cada línea (aviso al inactivar)."""
        return consulta.annotate(ramos_asociados=Count("ramos"))


class Ramo(ModeloAuditable):
    """Ramo (línea de negocio + subramo) con sus comisiones por aseguradora (HU-005, D2).

    La combinación ramo principal + subramo es única sin distinguir mayúsculas. Un ramo con
    pólizas no se elimina: sólo se inactiva (RN-3, `services.eliminar_ramo`).
    """

    ramo_principal = models.ForeignKey(
        RamoPrincipal,
        verbose_name="ramo principal",
        on_delete=models.PROTECT,
        related_name="ramos",
    )
    subramo = models.CharField("subramo", max_length=120)
    calcular_iva_gastos = models.BooleanField("calcular IVA a gastos de expedición", default=False)
    # HU-015 CA-2: un ramo exento (p. ej. Vida) liquida con IVA cero.
    aplica_iva = models.BooleanField("aplica IVA a la prima", default=True)
    mostrar_mapa_oportunidad = models.BooleanField("mostrar en mapa de oportunidad", default=True)
    activo = models.BooleanField("activo", default=True)

    class Meta:
        verbose_name = "ramo"
        verbose_name_plural = "ramos"
        ordering = ["ramo_principal__nombre", "subramo", "id"]
        constraints = [
            models.UniqueConstraint(
                "ramo_principal",
                Lower("subramo"),
                name="ramo_principal_subramo_unico",
                violation_error_message="Ya existe un ramo con este ramo principal y subramo",
            )
        ]

    def __str__(self):
        return f"{self.ramo_principal.nombre} · {self.subramo}"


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
