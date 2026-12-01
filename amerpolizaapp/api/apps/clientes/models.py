"""Cliente de la agencia (HU-008, design D1)."""

import re

from django.conf import settings
from django.core.validators import MaxLengthValidator, MinValueValidator
from django.db import models
from django.db.models import Q

from apps.core.busqueda import normalizar
from apps.core.limites import (
    ajustar_normalizados,
    recortar,
    validar_anio_razonable,
    validar_no_futura,
)
from apps.core.models import ModeloAuditable

# HU-048: el formulario y el API admiten hasta 2000 caracteres de observaciones.
LIMITE_OBSERVACIONES = 2000
MARCA_RECORTE = "… [recortado]"


def recortar_observaciones(texto: str | None) -> str:
    """Las observaciones sin pasar de `LIMITE_OBSERVACIONES` (la unificación y la importación
    juntan textos que pueden pasarse; lo que no cabe queda en la bitácora o en la procedencia)."""
    return recortar((texto or "").strip(), LIMITE_OBSERVACIONES, marca=MARCA_RECORTE)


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

    class Genero(models.TextChoices):
        FEMENINO = "Femenino", "Femenino"
        MASCULINO = "Masculino", "Masculino"
        OTRO = "Otro", "Otro"

    class EstadoCivil(models.TextChoices):
        SOLTERO = "Soltero(a)", "Soltero(a)"
        CASADO = "Casado(a)", "Casado(a)"
        UNION_LIBRE = "Unión libre", "Unión libre"
        DIVORCIADO = "Divorciado(a)", "Divorciado(a)"
        VIUDO = "Viudo(a)", "Viudo(a)"

    class Categoria(models.TextChoices):
        VIP = "VIP", "VIP"
        CORPORATIVO = "Corporativo", "Corporativo"
        REFERIDO = "Referido", "Referido"

    # Campos que sólo tienen sentido para una persona natural (HU-009 D1).
    CAMPOS_PERSONA = (
        "nombres",
        "apellidos",
        "fecha_nacimiento",
        "genero",
        "estado_civil",
        "tiene_hijos",
    )

    # HU-043: representante legal de una empresa o consorcio (nunca de una persona natural).
    CAMPOS_REPRESENTANTE = (
        "representante_nombre",
        "representante_tipo_documento",
        "representante_documento",
        "representante_fecha_nacimiento",
    )

    # Preferencias de notificación (HU-009 D1, HU-010 CA-4). Se guardan siempre; sin
    # autorización de datos no se envían (RN-3, `services.puede_notificar`).
    PREFERENCIAS = (
        "notif_poliza_por_vencer",
        "notif_cobros_por_vencer",
        "notif_soat_por_vencer",
        "notif_cumpleanos",
        "notif_aviso_cancelacion",
    )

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

    # --- HU-009: datos principales de persona natural -----------------------------------
    fecha_nacimiento = models.DateField(
        "fecha de nacimiento",
        null=True,
        blank=True,
        validators=[validar_anio_razonable, validar_no_futura],
    )
    genero = models.CharField("género", max_length=12, choices=Genero.choices, blank=True)
    estado_civil = models.CharField(
        "estado civil", max_length=16, choices=EstadoCivil.choices, blank=True
    )

    # --- HU-009: contacto -----------------------------------------------------------------
    pais = models.CharField("país", max_length=60, default="Colombia", blank=True)
    departamento = models.CharField("departamento", max_length=60, blank=True)

    # --- HU-009: perfil comercial y patrimonial (RN-4: no negativos) --------------------
    categoria = models.CharField("categoría", max_length=20, choices=Categoria.choices, blank=True)
    referido_por = models.CharField("referido por", max_length=120, blank=True)
    ingreso_mensual = models.DecimalField(
        "ingreso mensual",
        max_digits=14,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0)],
    )
    patrimonio = models.DecimalField(
        "patrimonio",
        max_digits=14,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0)],
    )
    casa_propia = models.BooleanField("casa propia", default=False)
    tiene_hijos = models.BooleanField("tiene hijos", default=False)
    vehiculo_propio = models.BooleanField("vehículo propio", default=False)
    # HU-048: `TextField.max_length` no se valida solo; el validador lo hace en `full_clean`.
    observaciones = models.TextField(
        "observaciones",
        max_length=LIMITE_OBSERVACIONES,
        blank=True,
        validators=[MaxLengthValidator(LIMITE_OBSERVACIONES)],
    )

    # --- HU-043: representante legal (Empresa y Consorcio), todo opcional --------------
    representante_nombre = models.CharField(
        "nombre del representante legal", max_length=160, blank=True
    )
    representante_tipo_documento = models.CharField(
        "tipo de documento del representante legal",
        max_length=12,
        choices=[
            (TipoDocumento.CC.value, TipoDocumento.CC.label),
            (TipoDocumento.CE.value, TipoDocumento.CE.label),
            (TipoDocumento.PASAPORTE.value, TipoDocumento.PASAPORTE.label),
        ],
        blank=True,
    )
    representante_documento = models.CharField(
        "documento del representante legal", max_length=20, blank=True
    )
    representante_documento_normalizado = models.CharField(
        "documento del representante legal normalizado",
        max_length=20,
        blank=True,
        editable=False,
        db_index=True,
    )
    representante_fecha_nacimiento = models.DateField(
        "fecha de nacimiento del representante legal", null=True, blank=True
    )

    # --- HU-009 CA-5: autorización de tratamiento de datos (Ley 1581 de 2012) ----------
    autoriza_datos = models.BooleanField("autoriza tratamiento de datos", default=False)
    autoriza_datos_en = models.DateTimeField("autorizó datos en", null=True, blank=True)
    autoriza_datos_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="registró la autorización",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )

    # --- HU-009: preferencias de notificación ---------------------------------------------
    notif_poliza_por_vencer = models.BooleanField("póliza por vencer", default=True)
    notif_cobros_por_vencer = models.BooleanField("cobros por vencer", default=True)
    notif_soat_por_vencer = models.BooleanField("SOAT / tecnomecánica por vencer", default=False)
    notif_cumpleanos = models.BooleanField("tarjeta de cumpleaños", default=False)
    notif_aviso_cancelacion = models.BooleanField("aviso de cancelación", default=False)

    # --- HU-009 CA-6: borrador (no aparece en el listado ni en los selectores) ---------
    es_borrador = models.BooleanField("borrador", default=False, db_index=True)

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
        for campo in ("pais", "departamento", "referido_por", "representante_nombre"):
            setattr(self, campo, " ".join((getattr(self, campo) or "").split()))
        self.observaciones = (self.observaciones or "").strip()
        if self.es_persona:
            self.nombre = " ".join(p for p in (self.nombres, self.apellidos) if p)
        else:
            self.nombre = self.razon_social
        self.nombre_normalizado = normalizar(self.nombre)
        self.ciudad_normalizada = normalizar(self.ciudad)
        self.documento_normalizado = documento_para_buscar(self.documento)
        self.representante_documento = (self.representante_documento or "").strip()
        self.representante_documento_normalizado = documento_para_buscar(
            self.representante_documento
        )
        ajustar_normalizados(self)

    def clean_fields(self, exclude=None):
        self._normalizar_campos()
        super().clean_fields(exclude=exclude)

    def save(self, *args, **kwargs):
        self._normalizar_campos()
        super().save(*args, **kwargs)


def ruta_archivo_cliente(instancia, nombre: str) -> str:
    """HU-031 (HU-028 D1): `clientes/<id del cliente>/<nombre interno aleatorio>`."""
    return f"clientes/{instancia.cliente_id}/{nombre}"


class ArchivoCliente(ModeloAuditable):
    """Documento de la ficha del cliente (HU-031): cédula, RUT, cámara de comercio…

    Mismos campos y reglas que `ArchivoPoliza` (HU-028) más un tipo de documento opcional. La
    validación, el almacenamiento y la eliminación lógica son los de `apps.core.adjuntos`.
    """

    class TipoDocumento(models.TextChoices):
        CEDULA = "cedula", "Cédula"
        RUT = "rut", "RUT"
        CAMARA_COMERCIO = "camara_comercio", "Cámara de comercio"
        AUTORIZACION_DATOS = "autorizacion_datos", "Autorización de datos"
        OTRO = "otro", "Otro"

    cliente = models.ForeignKey(
        Cliente, verbose_name="cliente", on_delete=models.CASCADE, related_name="archivos"
    )
    tipo_documento = models.CharField(
        "tipo de documento", max_length=20, choices=TipoDocumento.choices, blank=True, default=""
    )
    archivo = models.FileField("archivo", upload_to=ruta_archivo_cliente, max_length=255)
    nombre = models.CharField("nombre original", max_length=255)
    tamano = models.PositiveIntegerField("tamaño en bytes")
    tipo_contenido = models.CharField("tipo de contenido", max_length=100)
    sha256 = models.CharField("huella SHA-256", max_length=64)
    eliminado = models.BooleanField("eliminado", default=False, db_index=True)
    eliminado_en = models.DateTimeField("eliminado en", null=True, blank=True)
    eliminado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="eliminado por",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="archivos_cliente_eliminados",
    )

    class Meta:
        verbose_name = "archivo de cliente"
        verbose_name_plural = "archivos de cliente"
        ordering = ["-creado_en", "-id"]

    def __str__(self):
        return self.nombre
