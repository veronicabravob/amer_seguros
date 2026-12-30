"""Póliza de seguro (HU-012 design D1).

La póliza guarda su ciclo de vida (`estado`) y su liquidación (HU-015 RN-3: recalcular después
no cambia el histórico). El **estado de vigencia** (Vigente, Por vencer, Vencida) no se guarda:
se calcula contra la fecha del sistema en `apps.polizas.vigencia` (RN-3 de HU-012).
"""

from datetime import date, timedelta
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.serializers.json import DjangoJSONEncoder
from django.core.validators import MaxLengthValidator, MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.catalogos.models import TipoDocumentoPoliza
from apps.core.busqueda import normalizar
from apps.core.limites import ajustar_normalizados, validar_anio_razonable
from apps.core.models import ModeloAuditable

DIAS_EXPEDICION_ANTES_DEL_INICIO = 8  # HU-013 RN-1
MENSAJE_FIN_ANTES_DEL_INICIO = "La fecha de fin debe ser posterior al inicio"
MENSAJE_NUMERO_DUPLICADO = "Ya existe una póliza con este número en la aseguradora"
MAX_OBSERVACIONES = 2000  # HU-044 D4


def numero_para_buscar(numero: str | None) -> str:
    """El número en minúsculas, sin acentos y con los espacios colapsados: `AUT-4451-08` →
    `aut-4451-08`. Es la columna de búsqueda y de unicidad por aseguradora (HU-014 RN-1)."""
    return normalizar(numero)


def texto_sin_separadores(texto: str | None) -> str:
    """HU-063: minúsculas, sin acentos y sólo letras y dígitos: `ABC-123 Mazda` → `abc123mazda`.

    Así la placa se encuentra la escriban con o sin espacios o guiones."""
    return "".join(c for c in normalizar(texto) if c.isalnum())


def _monto(nombre: str) -> models.DecimalField:
    """Monto con signo (HU-054: los de un anexo de devolución son negativos)."""
    return models.DecimalField(nombre, max_digits=14, decimal_places=2, default=Decimal("0"))


def _dinero(nombre: str, **extra) -> models.DecimalField:
    return models.DecimalField(
        nombre,
        max_digits=14,
        decimal_places=2,
        default=Decimal("0"),
        validators=[MinValueValidator(Decimal("0"), "El valor no puede ser negativo")],
        **extra,
    )


def _porcentaje(nombre: str) -> models.DecimalField:
    from apps.catalogos.models import validar_porcentaje

    return models.DecimalField(
        nombre,
        max_digits=5,
        decimal_places=2,
        default=Decimal("0"),
        validators=[validar_porcentaje],
    )


class PolizaQuerySet(models.QuerySet):
    """Consultas de pólizas que usan otras apps (clientes, catálogos) sin importar servicios."""

    def de_cliente(self, cliente) -> "PolizaQuerySet":
        """Pólizas donde el cliente es tomador **o** asegurado (HU-010 RN-1)."""
        return self.filter(Q(cliente=cliente) | Q(asegurado=cliente))

    def en_vigor(self, hoy: date | None = None) -> "PolizaQuerySet":
        """Vigentes en sentido amplio: `estado = Vigente` y aún no vencidas (HU-012 RN-1).

        Incluye las "Por vencer" (siguen cubriendo) y excluye Canceladas y Renovadas.
        """
        hoy = hoy or timezone.localdate()
        return self.filter(estado=Poliza.Estado.VIGENTE, fecha_fin__gte=hoy)


class Poliza(ModeloAuditable):
    """Póliza emitida por una aseguradora a un cliente de la agencia."""

    class Tipo(models.TextChoices):
        INDIVIDUAL = "Individual", "Individual"
        COLECTIVA = "Colectiva", "Colectiva"
        AGRUPADORA = "Agrupadora", "Agrupadora"

    class Estado(models.TextChoices):
        """Ciclo de vida almacenado (D1). La vigencia por fechas se calcula aparte."""

        VIGENTE = "Vigente", "Vigente"
        CANCELADA = "Cancelada", "Cancelada"
        RENOVADA = "Renovada", "Renovada"

    class FormaPago(models.TextChoices):
        CONTADO = "Contado", "Contado"
        FINANCIADO = "Financiado", "Financiado"
        FRACCIONADO = "Fraccionado", "Fraccionado"
        # HU-059: cuotas acordadas con el cliente; sus valores pueden ser distintos.
        ACUERDO = "Acuerdo", "Acuerdo de pago"

    class Periodicidad(models.TextChoices):
        """HU-033 D1: cada cuánto se paga. Única = un solo pago sin importar la vigencia."""

        UNICA = "Unica", "Única (contado)"
        ANUAL = "Anual", "Anual"
        SEMESTRAL = "Semestral", "Semestral"
        TRIMESTRAL = "Trimestral", "Trimestral"
        BIMESTRAL = "Bimestral", "Bimestral"
        MENSUAL = "Mensual", "Mensual"

    class Relacion(models.TextChoices):
        """Relación entre el tomador y el asegurado (HU-013 CA-3)."""

        MISMA_PERSONA = "Tomador y asegurado", "Tomador y asegurado"
        FAMILIAR = "Familiar", "Familiar"
        LABORAL = "Laboral", "Laboral"
        CONTRACTUAL = "Contractual", "Contractual"
        OTRA = "Otra", "Otra"

    class TipoColectivo(models.TextChoices):
        EMPLEADOS = "Empleados", "Empleados"
        DEUDORES = "Deudores", "Deudores"
        ESTUDIANTES = "Estudiantes", "Estudiantes"
        ASOCIADOS = "Asociados", "Asociados"
        EMPRESARIAL = "Empresarial", "Empresarial"  # HU-050

    class CriterioAgrupacion(models.TextChoices):
        POR_CLIENTE = "Por cliente", "Por cliente"
        POR_RAMO = "Por ramo", "Por ramo"
        POR_ASEGURADORA = "Por aseguradora", "Por aseguradora"

    # --- identificación -------------------------------------------------------------------
    numero = models.CharField("número de póliza", max_length=40)
    numero_normalizado = models.CharField(
        "número normalizado", max_length=40, editable=False, db_index=True
    )
    tipo = models.CharField("tipo", max_length=12, choices=Tipo.choices, default=Tipo.INDIVIDUAL)
    aseguradora = models.ForeignKey(
        "catalogos.Aseguradora",
        verbose_name="aseguradora",
        on_delete=models.PROTECT,
        related_name="polizas",
    )
    ramo = models.ForeignKey(
        "catalogos.Ramo", verbose_name="ramo", on_delete=models.PROTECT, related_name="polizas"
    )

    # --- partes -----------------------------------------------------------------------------
    cliente = models.ForeignKey(
        "clientes.Cliente",
        verbose_name="tomador",
        on_delete=models.PROTECT,
        related_name="polizas_como_tomador",
    )
    asegurado = models.ForeignKey(
        "clientes.Cliente",
        verbose_name="asegurado",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="polizas_como_asegurado",
        help_text="Vacío cuando el asegurado es el mismo tomador",
    )
    relacion_asegurado = models.CharField(
        "relación tomador / asegurado",
        max_length=24,
        choices=Relacion.choices,
        default=Relacion.MISMA_PERSONA,
    )

    # --- operación --------------------------------------------------------------------------
    sede = models.ForeignKey(
        "sedes.Sede",
        verbose_name="sede",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="polizas",
    )
    asesor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="asesor asignado",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="polizas_asignadas",
    )
    # HU-017 D1: el vendedor (con su esquema de comisión). `asesor` sigue siendo la cuenta dueña
    # que decide "sus pólizas" en HU-020. Nulo en pólizas heredadas (HU-018 CA-3).
    vendedor = models.ForeignKey(
        "comisiones.Vendedor",
        verbose_name="vendedor",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="polizas",
    )
    forma_pago = models.CharField(
        "forma de pago", max_length=12, choices=FormaPago.choices, default=FormaPago.CONTADO
    )
    # HU-033 D1: vacío sólo en pólizas anteriores hasta que se materializan sus cuotas
    # (`cuotas.asegurar` o `manage.py generar_cuotas`); toda póliza nueva nace con un valor.
    periodicidad = models.CharField(
        "periodicidad del pago", max_length=12, choices=Periodicidad.choices, blank=True
    )
    # HU-059: el plan acordado. Vacíos = la regla de HU-033 (cuotas según la vigencia, cada una
    # 30 días después del inicio de su periodo).
    dia_pago = models.PositiveSmallIntegerField(
        "día de pago",
        null=True,
        blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(31)],
    )
    numero_cuotas = models.PositiveSmallIntegerField(
        "número de cuotas",
        null=True,
        blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(12)],
    )
    # HU-059: sólo en Acuerdo de pago, el valor de cada cuota (texto decimal); vacío = iguales.
    valores_cuotas = models.JSONField("valores de las cuotas", default=list, blank=True)

    # --- campos por tipo (HU-014 CA-3) ------------------------------------------------------
    tipo_colectivo = models.CharField(
        "tipo de colectivo", max_length=20, choices=TipoColectivo.choices, blank=True
    )
    numero_asegurados = models.PositiveIntegerField("número de asegurados", null=True, blank=True)
    criterio_agrupacion = models.CharField(
        "criterio de agrupación", max_length=20, choices=CriterioAgrupacion.choices, blank=True
    )
    polizas_a_agrupar = models.PositiveIntegerField(
        "nº de pólizas a agrupar", null=True, blank=True
    )

    # --- vigencia y riesgo -----------------------------------------------------------------
    riesgo = models.CharField("riesgo", max_length=200, blank=True)
    # HU-063: el riesgo (en autos, la placa) sin separadores, para buscar por placa.
    riesgo_normalizado = models.CharField(
        "riesgo normalizado", max_length=200, blank=True, default="", editable=False
    )
    fecha_expedicion = models.DateField("fecha de expedición", null=True, blank=True)
    fecha_inicio = models.DateField("fecha de inicio")
    fecha_fin = models.DateField("fecha de fin", db_index=True)
    renovable = models.BooleanField("es renovable", default=True)
    # HU-016 D3: motivo del catálogo (HU-006) por el que no se renueva; bloquea "Renovar".
    motivo_no_renovacion = models.ForeignKey(
        "parametros.MotivoPoliza",
        verbose_name="motivo de no renovación",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        limit_choices_to={"no_renovacion": True},
        related_name="polizas_no_renovadas",
    )

    # --- ciclo de vida y renovación ---------------------------------------------------------
    estado = models.CharField(
        "estado", max_length=12, choices=Estado.choices, default=Estado.VIGENTE, db_index=True
    )
    es_renovacion = models.BooleanField("proviene de una renovación", default=False)
    poliza_origen = models.ForeignKey(
        "self",
        verbose_name="póliza de origen",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="renovaciones",
    )

    # HU-045: la cancelación (y su reactivación) vive en `CancelacionPoliza` (`cancelaciones`).

    # --- beneficiario oneroso (HU-013 CA-3, CA-4) -------------------------------------------
    beneficiario_oneroso_nombre = models.CharField(
        "beneficiario oneroso", max_length=160, blank=True
    )
    beneficiario_oneroso_documento = models.CharField(
        "documento del beneficiario oneroso", max_length=30, blank=True
    )
    beneficiario_en_remision = models.BooleanField("beneficiario en la remisión", default=False)

    # --- HU-044 D4: notas libres de la póliza, editables después por quien puede editarla ----
    observaciones = models.TextField(
        "observaciones",
        blank=True,
        default="",
        validators=[MaxLengthValidator(MAX_OBSERVACIONES)],
    )

    # --- liquidación guardada (HU-015 RN-3) -------------------------------------------------
    prima_neta = _dinero("prima neta")
    gastos_expedicion = _dinero("gastos de expedición")
    pct_iva = _porcentaje("% IVA")
    valor_iva = _dinero("IVA")
    prima_total = _dinero("prima anual (IVA incluido)")
    total_pagar = _dinero("total a pagar")
    pct_comision = _porcentaje("% comisión")
    valor_comision = _dinero("comisión")
    valor_asegurado = _dinero("valor asegurado")
    # HU-015 CA-5 (design D10): retenciones de la aseguradora sobre la comisión, congeladas.
    pct_retencion = _porcentaje("% retención")
    valor_retencion = _dinero("retención")
    pct_retencion_iva = _porcentaje("% retención de IVA")
    valor_retencion_iva = _dinero("retención de IVA")
    pct_retencion_ica = _porcentaje("% retención de ICA")
    valor_retencion_ica = _dinero("retención de ICA")
    comision_neta = _dinero("comisión neta")

    # --- comisión del vendedor congelada (HU-018 D1) ----------------------------------------
    vendedor_base = models.CharField("base de la comisión del vendedor", max_length=24, blank=True)
    vendedor_anio = models.PositiveSmallIntegerField("año de vigencia", default=1)
    vendedor_valor_base = _dinero("valor de la base del vendedor")
    vendedor_pct_comision = _porcentaje("% comisión del vendedor")
    vendedor_valor_comision = _dinero("comisión bruta del vendedor")
    vendedor_pct_retencion = _porcentaje("% retención del vendedor")
    vendedor_valor_retencion = _dinero("retención del vendedor")
    vendedor_pct_retencion_ica = _porcentaje("% ICA del vendedor")
    vendedor_valor_retencion_ica = _dinero("ICA del vendedor")
    vendedor_pct_iva = _porcentaje("% IVA del vendedor")
    vendedor_valor_iva = _dinero("IVA del vendedor")
    vendedor_neto = _dinero("neto del vendedor")
    vendedor_total_pagar = _dinero("total a pagar al vendedor")

    objects = PolizaQuerySet.as_manager()

    class Meta:
        verbose_name = "póliza"
        verbose_name_plural = "pólizas"
        ordering = ["-fecha_expedicion", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["aseguradora", "numero_normalizado"],
                name="polizas_numero_unico_por_aseguradora",
                violation_error_message=MENSAJE_NUMERO_DUPLICADO,
            )
        ]

    def __str__(self):
        return self.numero or f"Póliza #{self.pk}"

    @property
    def asegurado_efectivo(self):
        """El asegurado, o el tomador cuando no se registró otro."""
        return self.asegurado if self.asegurado_id else self.cliente

    def _normalizar_campos(self):
        self.numero = " ".join((self.numero or "").split())
        self.numero_normalizado = numero_para_buscar(self.numero)
        ajustar_normalizados(self)
        self.riesgo = " ".join((self.riesgo or "").split())
        self.riesgo_normalizado = texto_sin_separadores(self.riesgo)[:200]
        nombre = self.beneficiario_oneroso_nombre or ""
        self.beneficiario_oneroso_nombre = " ".join(nombre.split())
        self.beneficiario_oneroso_documento = (self.beneficiario_oneroso_documento or "").strip()
        self.observaciones = (self.observaciones or "").strip()
        if self.fecha_expedicion is None and self.fecha_inicio is not None:
            self.fecha_expedicion = self.fecha_inicio - timedelta(
                days=DIAS_EXPEDICION_ANTES_DEL_INICIO
            )

    def clean_fields(self, exclude=None):
        self._normalizar_campos()
        super().clean_fields(exclude=exclude)

    def clean(self):
        errores = {}
        if self.fecha_inicio and self.fecha_fin and self.fecha_fin <= self.fecha_inicio:
            errores["fecha_fin"] = MENSAJE_FIN_ANTES_DEL_INICIO
        # HU-051 (ajuste 06-dic): la expedición puede ser posterior al inicio (se expide
        # después de que la vigencia empezó); sólo se exigen sus años razonables.
        if self.prima_neta is not None and self.prima_neta <= 0:
            errores["prima_neta"] = "La prima debe ser mayor que cero"
        if errores:
            raise ValidationError(errores)

    def save(self, *args, **kwargs):
        self._normalizar_campos()
        super().save(*args, **kwargs)


class BorradorPoliza(models.Model):
    """Borrador del asistente de emisión (HU-014 CA-8, design D5).

    Uno por usuario y privado: sólo su dueño lo ve. Guarda lo escrito tal cual, sin validar, y se
    borra al emitir la póliza o al descartarlo.
    """

    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        verbose_name="usuario",
        on_delete=models.CASCADE,
        related_name="borrador_poliza",
    )
    datos = models.JSONField("datos capturados", default=dict, blank=True)
    paso = models.PositiveSmallIntegerField("paso del asistente", default=1)
    actualizado_en = models.DateTimeField("actualizado en", auto_now=True)

    class Meta:
        verbose_name = "borrador de póliza"
        verbose_name_plural = "borradores de póliza"

    def __str__(self):
        return f"Borrador de {self.usuario}"


# --- expediente de la póliza (E9) ----------------------------------------------------------


class Anexo(ModeloAuditable):
    """Anexo que modifica una póliza en vigor (HU-027 design D1; HU-054 design D2).

    Pertenece siempre a una póliza y nunca cambia su número (RN-1). `numero` es el consecutivo de
    la póliza (RN-2). HU-054: la prima del anexo es un valor **adicional** (o una devolución, con
    signo negativo) liquidado con los porcentajes congelados de la póliza; sus montos se suman a
    los de la póliza. `prima_neta` en `None` = anexo sin movimiento de prima. El valor asegurado
    sigue siendo un reemplazo. `liquidacion_anterior/nueva` guardan la liquidación de la póliza
    antes y después del anexo (vacías si el anexo no cambió valores).
    """

    class TipoMovimiento(models.TextChoices):
        COBRO = "cobro", "Cobro adicional"
        DEVOLUCION = "devolucion", "Devolución"

    poliza = models.ForeignKey(
        Poliza, verbose_name="póliza", on_delete=models.CASCADE, related_name="anexos"
    )
    numero = models.PositiveIntegerField("número de anexo")
    motivo = models.ForeignKey(
        "parametros.MotivoPoliza",
        verbose_name="motivo",
        on_delete=models.PROTECT,
        limit_choices_to={"anexo": True},
        related_name="anexos",
    )
    fecha_inicio = models.DateField("fecha de inicio del anexo")
    # HU-054 D7: nula sólo en la base (los anexos anteriores la toman de su fecha en la migración);
    # el servicio y la importación siempre la escriben.
    fecha_expedicion = models.DateField(
        "fecha de expedición del anexo",
        null=True,
        blank=True,
        validators=[validar_anio_razonable],
    )
    descripcion = models.CharField("descripción", max_length=500)
    prima_neta = models.DecimalField(
        "prima neta del anexo", max_digits=14, decimal_places=2, null=True, blank=True
    )
    valor_iva = _monto("IVA del anexo")
    prima_total = _monto("prima del anexo con IVA")
    total_pagar = _monto("total a pagar del anexo")
    valor_comision = _monto("comisión del anexo")
    valor_retencion = _monto("retención del anexo")
    valor_retencion_iva = _monto("ReteIVA del anexo")
    valor_retencion_ica = _monto("ReteICA del anexo")
    comision_neta = _monto("comisión neta del anexo")
    valor_asegurado = models.DecimalField(
        "nuevo valor asegurado", max_digits=14, decimal_places=2, null=True, blank=True
    )
    liquidacion_anterior = models.JSONField(
        "liquidación anterior", default=dict, blank=True, encoder=DjangoJSONEncoder
    )
    liquidacion_nueva = models.JSONField(
        "liquidación nueva", default=dict, blank=True, encoder=DjangoJSONEncoder
    )

    class Meta:
        verbose_name = "anexo"
        verbose_name_plural = "anexos"
        ordering = ["-numero"]
        constraints = [
            models.UniqueConstraint(fields=["poliza", "numero"], name="polizas_anexo_consecutivo")
        ]

    def __str__(self):
        return f"Anexo {self.numero} de {self.poliza}"

    @property
    def cambia_valores(self) -> bool:
        return bool(self.liquidacion_nueva)

    @property
    def tiene_prima(self) -> bool:
        return bool(self.prima_neta)

    @property
    def tipo_movimiento(self) -> str | None:
        """`cobro`, `devolucion` o `None` (sin prima), según el signo de la prima."""
        if not self.prima_neta:
            return None
        if self.prima_neta < 0:
            return self.TipoMovimiento.DEVOLUCION
        return self.TipoMovimiento.COBRO


# HU-054 D2: los montos del anexo que se suman a la liquidación de la póliza.
MONTOS_ANEXO = (
    "prima_neta",
    "valor_iva",
    "prima_total",
    "total_pagar",
    "valor_comision",
    "valor_retencion",
    "valor_retencion_iva",
    "valor_retencion_ica",
    "comision_neta",
)


def ruta_archivo(instancia, nombre: str) -> str:
    """HU-028 D1: `polizas/<id de la póliza>/<nombre interno aleatorio>`."""
    return f"polizas/{instancia.poliza_id}/{nombre}"


LARGO_DESCRIPCION_ARCHIVO = 120


class ArchivoPoliza(ModeloAuditable):
    """Soporte del expediente de la póliza (HU-028, design D2).

    El contenido vive en `MEDIA_ROOT`, fuera del repositorio (RN-2); `nombre` es el original, que
    se muestra y se usa en la descarga. Eliminar es lógico (RN-3): se marca y se conserva.
    `tipo_documento` (HU-032 D1) es opcional: vacío en los archivos anteriores. `descripcion`
    (HU-052) dice qué es el documento y, si está, es lo que se muestra y nombra la descarga.
    """

    TipoDocumento = TipoDocumentoPoliza

    poliza = models.ForeignKey(
        Poliza, verbose_name="póliza", on_delete=models.CASCADE, related_name="archivos"
    )
    tipo_documento = models.CharField(
        "tipo de documento",
        max_length=20,
        choices=TipoDocumentoPoliza.choices,
        blank=True,
        default="",
    )
    # HU-050 D6: la tarjeta de propiedad de un riesgo de la colectiva (vacío en los demás).
    riesgo = models.ForeignKey(
        "RiesgoPoliza",
        verbose_name="riesgo",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="archivos",
    )
    archivo = models.FileField("archivo", upload_to=ruta_archivo, max_length=255)
    nombre = models.CharField("nombre original", max_length=255)
    # HU-052: qué es el documento («Cámara de comercio», «Pagaré»…); obligatorio en tipo Otro.
    descripcion = models.CharField(
        "nombre del documento", max_length=LARGO_DESCRIPCION_ARCHIVO, blank=True, default=""
    )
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
        related_name="archivos_poliza_eliminados",
    )

    class Meta:
        verbose_name = "archivo de póliza"
        verbose_name_plural = "archivos de póliza"
        ordering = ["-creado_en", "-id"]

    def __str__(self):
        return self.nombre


class RegistroInmutable(ModeloAuditable):
    """Base de los registros que no se editan ni se borran (HU-029 RN-2): se corrigen con otro."""

    MENSAJE_INMUTABLE = "Este registro no se edita ni se borra: registra uno nuevo que lo corrija"

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError(self.MENSAJE_INMUTABLE)
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError(self.MENSAJE_INMUTABLE)


class GestionCobro(RegistroInmutable):
    """Gestión de cobro sobre una póliza (HU-029, design D1)."""

    class Canal(models.TextChoices):
        """RN-1."""

        LLAMADA = "llamada", "Llamada"
        WHATSAPP = "whatsapp", "WhatsApp"
        CORREO = "correo", "Correo"
        VISITA = "visita", "Visita"

    class Resultado(models.TextChoices):
        """D2: lista fija mientras el producto no pida un catálogo."""

        NO_CONTESTA = "no_contesta", "No contesta"
        VOLVER_A_LLAMAR = "volver_a_llamar", "Volver a llamar"
        PAGO_COMPROMETIDO = "pago_comprometido", "Pago comprometido"
        INFORMACION_ENVIADA = "informacion_enviada", "Información enviada"
        SE_NIEGA = "se_niega", "Se niega a pagar"
        RECORDATORIO_ENVIADO = "recordatorio_enviado", "Recordatorio enviado"  # HU-060 CA-6

    poliza = models.ForeignKey(
        Poliza, verbose_name="póliza", on_delete=models.CASCADE, related_name="gestiones_cobro"
    )
    canal = models.CharField("canal", max_length=12, choices=Canal.choices)
    resultado = models.CharField("resultado", max_length=24, choices=Resultado.choices)
    observacion = models.CharField("observación", max_length=500)
    fecha_compromiso = models.DateField(
        "fecha comprometida", null=True, blank=True, validators=[validar_anio_razonable]
    )
    proximo_contacto = models.DateField(
        "próximo contacto",
        null=True,
        blank=True,
        db_index=True,
        validators=[validar_anio_razonable],
    )

    class Meta:
        verbose_name = "gestión de cobro"
        verbose_name_plural = "gestiones de cobro"
        ordering = ["-creado_en", "-id"]

    def __str__(self):
        return f"{self.get_resultado_display()} ({self.poliza})"


class PagoCobro(RegistroInmutable):
    """Pago registrado por Cobros (HU-029 CA-3). Disminuye el saldo pendiente (D4).

    HU-033 D6: quién lo recibió (AMER o la aseguradora directamente) y el medio; se reparte entre
    las cuotas con `AplicacionPago`. Los pagos anteriores a HU-033 quedan con `sin_dato`.
    """

    class RecibidoPor(models.TextChoices):
        AMER = "amer", "AMER"
        ASEGURADORA = "aseguradora", "Aseguradora directo"
        SIN_DATO = "sin_dato", "Sin dato"

    class Medio(models.TextChoices):
        EFECTIVO = "efectivo", "Efectivo"
        TRANSFERENCIA = "transferencia", "Transferencia"
        CONSIGNACION = "consignacion", "Consignación"
        TARJETA = "tarjeta", "Tarjeta"
        LINK_ASEGURADORA = "link_aseguradora", "Link de pago de la aseguradora"
        OTRO = "otro", "Otro"

    MENSAJE_VALOR = "El valor del pago debe ser mayor que cero"
    MENSAJE_REVERSO = "El reverso de un pago lleva el valor en negativo"

    poliza = models.ForeignKey(
        Poliza, verbose_name="póliza", on_delete=models.CASCADE, related_name="pagos_cobro"
    )
    # Positivo; negativo sólo en un reverso (HU-034 D5). Lo valida `clean` y la restricción.
    valor = models.DecimalField("valor", max_digits=14, decimal_places=2)
    fecha = models.DateField("fecha del pago", validators=[validar_anio_razonable])
    referencia = models.CharField("referencia", max_length=120, blank=True)
    recibido_por = models.CharField(
        "recibido por", max_length=12, choices=RecibidoPor.choices, default=RecibidoPor.AMER
    )
    medio = models.CharField("medio de pago", max_length=20, choices=Medio.choices, blank=True)
    # HU-034 D1/D4: el recibo de caja del pago recibido por AMER (nunca en los de la aseguradora).
    recibo = models.ForeignKey(
        "cobros.ReciboCaja",
        verbose_name="recibo de caja",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="pagos",
    )
    # HU-034 D5: el pago que este registro revierte al anular su recibo (valor negativo).
    reversa_de = models.OneToOneField(
        "self",
        verbose_name="reverso del pago",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="reverso",
    )

    class Meta:
        verbose_name = "pago"
        verbose_name_plural = "pagos"
        ordering = ["-creado_en", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(reversa_de__isnull=True, valor__gt=0)
                | Q(reversa_de__isnull=False, valor__lt=0),
                name="polizas_pago_signo_del_valor",
            )
        ]

    def __str__(self):
        return f"Pago de {self.valor} ({self.poliza})"

    def clean(self):
        super().clean()
        if self.valor is None:
            return
        if self.reversa_de_id is None and self.valor <= 0:
            raise ValidationError({"valor": self.MENSAJE_VALOR})
        if self.reversa_de_id is not None and self.valor >= 0:
            raise ValidationError({"valor": self.MENSAJE_REVERSO})


class Cuota(ModeloAuditable):
    """Cuota del plan de pagos de la póliza (HU-033 D4).

    `valor_pagado` es la suma de sus `AplicacionPago` (desnormalizada para filtrar y sumar en el
    listado Por cobrar); sólo la escribe `apps.polizas.cuotas`. El estado (Pendiente, Parcial,
    Vencida, Pagada) no se guarda: depende de hoy (`cuotas.estado_de_cuota`).
    """

    poliza = models.ForeignKey(
        Poliza, verbose_name="póliza", on_delete=models.CASCADE, related_name="cuotas"
    )
    numero = models.PositiveSmallIntegerField("número de cuota")
    fecha_vencimiento = models.DateField("fecha de vencimiento", db_index=True)
    valor = _dinero("valor")
    valor_pagado = _dinero("valor pagado")
    # HU-060 CA-4b: el recibo de facturación de la aseguradora cambia cada mes (la póliza no).
    numero_recibo_aseguradora = models.CharField(
        "n.º de recibo de la aseguradora", max_length=40, blank=True, default=""
    )

    class Meta:
        verbose_name = "cuota"
        verbose_name_plural = "cuotas"
        ordering = ["poliza", "numero"]
        constraints = [
            models.UniqueConstraint(fields=["poliza", "numero"], name="polizas_cuota_consecutiva")
        ]

    def __str__(self):
        return f"Cuota {self.numero} de {self.poliza}"

    @property
    def saldo(self) -> Decimal:
        """Lo que falta por pagar; menos de un peso cuenta como pagada (HU-058)."""
        saldo = self.valor - self.valor_pagado
        return saldo if saldo >= Decimal("1") else Decimal("0")


class AplicacionPago(models.Model):
    """Parte de un pago aplicada a una cuota (HU-033 D6). Un reverso (HU-034 D5) aplica a las
    mismas cuotas del pago original el valor en negativo.

    `RESTRICT` sobre la cuota: una cuota con abonos no se borra (la regeneración la conserva),
    salvo cuando cae con su póliza (el pago también cae en cascada).
    """

    pago = models.ForeignKey(
        PagoCobro, verbose_name="pago", on_delete=models.CASCADE, related_name="aplicaciones"
    )
    cuota = models.ForeignKey(
        Cuota, verbose_name="cuota", on_delete=models.RESTRICT, related_name="aplicaciones"
    )
    # Negativo en las aplicaciones de un reverso (HU-034 D5); nunca cero.
    valor = models.DecimalField("valor aplicado", max_digits=14, decimal_places=2)

    class Meta:
        verbose_name = "aplicación de pago"
        verbose_name_plural = "aplicaciones de pago"
        ordering = ["pago", "cuota__numero"]
        constraints = [
            models.UniqueConstraint(fields=["pago", "cuota"], name="polizas_aplicacion_unica"),
            models.CheckConstraint(
                condition=~Q(valor=0), name="polizas_aplicacion_distinta_de_cero"
            ),
        ]

    def __str__(self):
        return f"{self.valor} del pago {self.pago_id} a la cuota {self.cuota_id}"


LARGO_RADICADO = 40
MAX_OBSERVACION_SINIESTRO = 2000


class Siniestro(ModeloAuditable):
    """Reclamación sobre una póliza (HU-030, design D1). Pertenece a una sola póliza (RN-1)."""

    poliza = models.ForeignKey(
        Poliza, verbose_name="póliza", on_delete=models.CASCADE, related_name="siniestros"
    )
    numero = models.PositiveIntegerField("número de siniestro")
    fecha_ocurrencia = models.DateField("fecha de ocurrencia")
    descripcion = models.CharField("descripción", max_length=500)
    valor_reclamado = models.DecimalField(
        "valor reclamado",
        max_digits=14,
        decimal_places=2,
        validators=[
            MinValueValidator(Decimal("0.01"), "El valor reclamado debe ser mayor que cero")
        ],
    )
    estado = models.ForeignKey(
        "parametros.EstadoSiniestro",
        verbose_name="estado",
        on_delete=models.PROTECT,
        related_name="siniestros",
    )
    fuera_de_vigencia = models.BooleanField(
        "registrado fuera de la vigencia (confirmado)", default=False
    )
    # HU-053: el radicado ante la aseguradora y lo que ha pasado en la gestión; cada cambio queda
    # en `EdicionSiniestro` y en la actividad de la póliza.
    numero_radicado = models.CharField(
        "número de radicado", max_length=LARGO_RADICADO, blank=True, default=""
    )
    observacion = models.TextField(
        "observación de la gestión",
        blank=True,
        default="",
        validators=[MaxLengthValidator(MAX_OBSERVACION_SINIESTRO)],
    )

    class Meta:
        verbose_name = "siniestro"
        verbose_name_plural = "siniestros"
        ordering = ["-numero"]
        constraints = [
            models.UniqueConstraint(
                fields=["poliza", "numero"], name="polizas_siniestro_consecutivo"
            )
        ]

    def __str__(self):
        return f"Siniestro {self.numero} de {self.poliza}"


class CambioEstadoSiniestro(RegistroInmutable):
    """Traza de estados del siniestro (HU-030 RN-1): quién y cuándo, sin edición posible."""

    siniestro = models.ForeignKey(
        Siniestro, verbose_name="siniestro", on_delete=models.CASCADE, related_name="cambios"
    )
    estado_anterior = models.ForeignKey(
        "parametros.EstadoSiniestro",
        verbose_name="estado anterior",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )
    estado_nuevo = models.ForeignKey(
        "parametros.EstadoSiniestro",
        verbose_name="estado nuevo",
        on_delete=models.PROTECT,
        related_name="cambios_de_siniestro",
    )

    class Meta:
        verbose_name = "cambio de estado de siniestro"
        verbose_name_plural = "cambios de estado de siniestro"
        ordering = ["-creado_en", "-id"]


class EdicionSiniestro(RegistroInmutable):
    """HU-053: traza de los cambios del número de radicado y de la observación del siniestro.

    Guarda el valor anterior y el nuevo con quién y cuándo, para no perder la historia de la
    gestión aunque la observación se reescriba.
    """

    class Campo(models.TextChoices):
        NUMERO_RADICADO = "numero_radicado", "Número de radicado"
        OBSERVACION = "observacion", "Observación"

    siniestro = models.ForeignKey(
        Siniestro, verbose_name="siniestro", on_delete=models.CASCADE, related_name="ediciones"
    )
    campo = models.CharField("campo", max_length=20, choices=Campo.choices)
    antes = models.TextField("valor anterior", blank=True, default="")
    despues = models.TextField("valor nuevo", blank=True, default="")

    class Meta:
        verbose_name = "edición de siniestro"
        verbose_name_plural = "ediciones de siniestro"
        ordering = ["-creado_en", "-id"]


class CancelacionPoliza(ModeloAuditable):
    """Una cancelación de la póliza (HU-045 D1, ampliado con la respuesta de AMER).

    Guarda la fecha, el motivo, la observación y la devolución de prima a prorrata (sugerida y la
    registrada, que la aseguradora puede liquidar distinto) con el ajuste de comisión de la
    agencia. Quién y cuándo son `creado_por` / `creado_en`. Al reactivar la póliza se completa la
    reactivación y la cancelación queda en el historial: ya no es la vigente y su devolución se
    da por anulada. Una póliza tiene a lo sumo una cancelación sin reactivar.
    """

    poliza = models.ForeignKey(
        Poliza, verbose_name="póliza", on_delete=models.CASCADE, related_name="cancelaciones"
    )
    fecha = models.DateField("fecha de cancelación")
    motivo = models.ForeignKey(
        "parametros.MotivoPoliza",
        verbose_name="motivo",
        on_delete=models.PROTECT,
        limit_choices_to={"cancelacion": True},
        related_name="cancelaciones_de_poliza",
    )
    observacion = models.TextField("observación")
    # --- devolución a prorrata (prima con IVA, sin gastos de expedición) ---------------------
    dias_vigencia = models.PositiveIntegerField("días de vigencia", default=0)
    dias_no_causados = models.PositiveIntegerField("días no causados", default=0)
    devolucion_sugerida = _dinero("devolución sugerida")
    valor_devolucion = _dinero("devolución registrada")
    ajuste_comision_sugerido = _dinero("ajuste de comisión sugerido")
    ajuste_comision = _dinero("ajuste de comisión registrado")
    # --- reactivación -----------------------------------------------------------------------
    fecha_reactivacion = models.DateField("fecha de reactivación", null=True, blank=True)
    observacion_reactivacion = models.TextField("observación de la reactivación", blank=True)
    reactivada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="reactivada por",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="polizas_reactivadas",
    )
    reactivada_en = models.DateTimeField("reactivación registrada en", null=True, blank=True)

    class Meta:
        verbose_name = "cancelación de póliza"
        verbose_name_plural = "cancelaciones de póliza"
        ordering = ["-creado_en", "-id"]

    def __str__(self):
        return f"Cancelación de {self.poliza} ({self.fecha})"

    @property
    def vigente(self) -> bool:
        return self.reactivada_en is None


class RiesgoPoliza(ModeloAuditable):
    """Riesgo de una póliza colectiva (HU-050, design D1): un vehículo o una persona asegurada.

    No se borra: se retira con fecha (RN-7). La placa se guarda normalizada (mayúsculas, sólo letras
    y números) y es única entre los riesgos activos de la póliza; vacía fuera de los ramos de
    vehículos. Quién y cuándo ingresó son `creado_por` / `creado_en`.
    """

    class Estado(models.TextChoices):
        ACTIVO = "Activo", "Activo"
        RETIRADO = "Retirado", "Retirado"

    poliza = models.ForeignKey(
        Poliza, verbose_name="póliza", on_delete=models.CASCADE, related_name="riesgos"
    )
    fecha_ingreso = models.DateField("fecha de ingreso", validators=[validar_anio_razonable])
    placa = models.CharField("placa", max_length=10, blank=True, db_index=True)
    nombre_asegurado = models.CharField("nombre del asegurado", max_length=160)
    numero_identificacion = models.CharField("número de identificación", max_length=20)
    prima_neta = models.DecimalField(
        "prima neta",
        max_digits=14,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"), "La prima debe ser mayor que cero")],
    )
    estado = models.CharField(
        "estado", max_length=10, choices=Estado.choices, default=Estado.ACTIVO, db_index=True
    )
    fecha_retiro = models.DateField(
        "fecha de retiro", null=True, blank=True, validators=[validar_anio_razonable]
    )
    observacion_retiro = models.CharField("observación del retiro", max_length=500, blank=True)
    retirado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="retirado por",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="riesgos_retirados",
    )
    retirado_en = models.DateTimeField("retiro registrado en", null=True, blank=True)

    class Meta:
        verbose_name = "riesgo de póliza"
        verbose_name_plural = "riesgos de póliza"
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["poliza", "placa"],
                condition=Q(estado="Activo") & ~Q(placa=""),
                name="polizas_riesgo_placa_activa_unica",
                violation_error_message="La placa ya está activa en esta póliza",
            )
        ]

    def __str__(self):
        return f"{self.placa or self.nombre_asegurado} ({self.poliza})"

    @property
    def activo(self) -> bool:
        return self.estado == self.Estado.ACTIVO
