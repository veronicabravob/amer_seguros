"""Catálogos simples (HU-006, design D1 y D2).

Cuatro tablas sobre una base abstracta común: cada una tiene su propio `unique` sobre
`nombre_normalizado`, así que el nombre es único *dentro de cada catálogo* (RN-1).
"""

from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models
from django.db.models import QuerySet

from apps.core.busqueda import normalizar
from apps.core.limites import ajustar_normalizados
from apps.core.models import ModeloAuditable


class CatalogoSimple(ModeloAuditable):
    """Base de los catálogos simples: nombre único normalizado y marca de activo (RN-3).

    `articulo` y `_meta.verbose_name` arman los mensajes ("Ya existe una cobertura…").
    `CAMPOS_PROPIOS` lista los atributos extra que se reciben al crear y editar.
    """

    articulo = "un"
    CAMPOS_PROPIOS: tuple[str, ...] = ()

    nombre = models.CharField("nombre", max_length=120)
    nombre_normalizado = models.CharField(
        "nombre normalizado", max_length=120, unique=True, editable=False
    )
    activo = models.BooleanField("activo", default=True)

    class Meta:
        abstract = True
        ordering = ["nombre"]

    def __str__(self):
        return self.nombre

    @classmethod
    def anotar_listado(cls, consulta: QuerySet) -> QuerySet:
        """Columnas calculadas del listado; cada catálogo agrega las suyas (p. ej. conteos)."""
        return consulta

    def _normalizar(self):
        self.nombre = " ".join((self.nombre or "").split())
        self.nombre_normalizado = normalizar(self.nombre)
        ajustar_normalizados(self)

    def clean_fields(self, exclude=None):
        # Antes de validar, para que "   " cuente como nombre vacío.
        self._normalizar()
        super().clean_fields(exclude=exclude)

    def save(self, *args, **kwargs):
        self._normalizar()
        super().save(*args, **kwargs)


class Cobertura(CatalogoSimple):
    articulo = "una"

    class Meta(CatalogoSimple.Meta):
        verbose_name = "cobertura"
        verbose_name_plural = "coberturas"


class MotivoPoliza(CatalogoSimple):
    """Motivo de estado de póliza. Puede aplicar a varias acciones, al menos a una (D2)."""

    class Accion(models.TextChoices):
        CANCELACION = "cancelacion", "Cancelación"
        NO_RENOVACION = "no_renovacion", "No renovación"
        ANEXO = "anexo", "Creación de anexo"

    CAMPOS_PROPIOS = ("cancelacion", "no_renovacion", "anexo")

    cancelacion = models.BooleanField("cancelación", default=False)
    no_renovacion = models.BooleanField("no renovación", default=False)
    anexo = models.BooleanField("creación de anexo", default=False)

    class Meta(CatalogoSimple.Meta):
        verbose_name = "motivo de estado de póliza"
        verbose_name_plural = "motivos de estado de póliza"

    def clean(self):
        super().clean()
        if not (self.cancelacion or self.no_renovacion or self.anexo):
            raise ValidationError(
                {"cancelacion": "Marca al menos una acción en la que aplica el motivo."}
            )


validar_color = RegexValidator(
    r"^#[0-9A-Fa-f]{6}$", "El color debe ser hexadecimal con el formato #RRGGBB."
)


class EstadoSiniestro(CatalogoSimple):
    CAMPOS_PROPIOS = ("color",)

    color = models.CharField("color", max_length=7, validators=[validar_color])

    class Meta(CatalogoSimple.Meta):
        verbose_name = "estado de siniestro"
        verbose_name_plural = "estados de siniestro"

    def _normalizar(self):
        super()._normalizar()
        self.color = (self.color or "").strip().upper()


class TipoAfiliacion(CatalogoSimple):
    class Meta(CatalogoSimple.Meta):
        verbose_name = "tipo de afiliación"
        verbose_name_plural = "tipos de afiliación"
