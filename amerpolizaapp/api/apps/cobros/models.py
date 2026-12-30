"""Módulo Cobros de la agencia (épica HU-033 a HU-037, design D10 y D12 de HU-033).

Los datos por póliza (`Cuota`, `PagoCobro`, `AplicacionPago`) viven en `apps.polizas` junto a la
bitácora de HU-029. Aquí van los modelos de agencia:

- HU-034 (design D1): `ReciboCaja` (un recibo por pago recibido por AMER, consecutivo por sede) y
  `CuadreCaja` (cierre diario de la caja de una sede). El vínculo del pago con su recibo es
  `PagoCobro.recibo`; la anulación revierte los pagos con un pago de reverso (D5).
- HU-035 (design D1): `GiroAseguradora` (lo que AMER le gira a una aseguradora de las primas que
  recibió) y `DetalleGiro` (cada peso girado atado a la `AplicacionPago` que lo originó).
- HU-036 (design D1): `PagoComisionAseguradora` (lo que una aseguradora le paga a AMER de
  comisiones) y `AplicacionComision` (cada peso cobrado atado a la `Cuota` cuya comisión salda).
- Siguen: `LiquidacionVendedor` y `DetalleLiquidacion` (HU-037).
"""

from decimal import Decimal

from django.conf import settings
from django.core.serializers.json import DjangoJSONEncoder
from django.db import models
from django.db.models import Q

from apps.core.limites import validar_anio_razonable
from apps.core.models import ModeloAuditable

# Las opciones de medio son las de `PagoCobro.Medio` (HU-033 D6); se repiten aquí para no atar la
# migración de esta app a la de pólizas (polizas 0013 depende de cobros 0001, no al revés).
MEDIOS = (
    ("efectivo", "Efectivo"),
    ("transferencia", "Transferencia"),
    ("consignacion", "Consignación"),
    ("tarjeta", "Tarjeta"),
    ("link_aseguradora", "Link de pago de la aseguradora"),
    ("otro", "Otro"),
)


def _dinero(nombre: str, **extra) -> models.DecimalField:
    return models.DecimalField(
        nombre, max_digits=14, decimal_places=2, default=Decimal("0"), **extra
    )


class CuadreCaja(ModeloAuditable):
    """Cierre de la caja de una sede en un día (HU-034 D6). Sólo se guardan los cuadres cerrados:
    la caja «Abierta» es la caja en curso, calculada de los recibos sin cuadre.

    `totales` congela el resumen por medio al cerrar: `{medio: {recibido, anulado, neto, recibos}}`.
    """

    sede = models.ForeignKey(
        "sedes.Sede", verbose_name="sede", on_delete=models.PROTECT, related_name="cuadres_caja"
    )
    fecha = models.DateField("fecha del cuadre", db_index=True)
    total_recibido = _dinero("total recibido")
    total_anulado = _dinero("total anulado")
    efectivo_esperado = _dinero("efectivo esperado")
    efectivo_contado = _dinero("efectivo contado")
    diferencia = _dinero("diferencia")
    totales = models.JSONField("totales por medio", default=dict, encoder=DjangoJSONEncoder)
    observacion = models.CharField("observación", max_length=300, blank=True)

    class Meta:
        verbose_name = "cuadre de caja"
        verbose_name_plural = "cuadres de caja"
        ordering = ["-fecha", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["sede", "fecha"], name="cobros_un_cuadre_por_dia")
        ]

    def __str__(self):
        return f"Cuadre {self.sede} {self.fecha:%d/%m/%Y}"


class ReciboCaja(ModeloAuditable):
    """Recibo de caja de un pago recibido por AMER (HU-034 D1–D5).

    `numero` = `RC{sede:02d}-{consecutivo:06d}` (D2). Sólo cambian el estado y los datos de la
    anulación y, al cerrar la caja, `cuadre` y `cuadre_anulacion`.
    """

    class Estado(models.TextChoices):
        EMITIDO = "emitido", "Emitido"
        ANULADO = "anulado", "Anulado"

    sede = models.ForeignKey(
        "sedes.Sede", verbose_name="sede", on_delete=models.PROTECT, related_name="recibos_caja"
    )
    consecutivo = models.PositiveIntegerField("consecutivo")
    numero = models.CharField("número", max_length=20, unique=True)
    fecha = models.DateField("fecha de emisión", db_index=True, validators=[validar_anio_razonable])
    cliente = models.ForeignKey(
        "clientes.Cliente",
        verbose_name="cliente",
        on_delete=models.PROTECT,
        related_name="recibos_caja",
    )
    valor = _dinero("valor")
    medio = models.CharField("medio de pago", max_length=20, choices=MEDIOS)
    referencia = models.CharField("referencia", max_length=120, blank=True)
    estado = models.CharField(
        "estado", max_length=10, choices=Estado.choices, default=Estado.EMITIDO
    )
    motivo_anulacion = models.CharField("motivo de anulación", max_length=300, blank=True)
    anulado_en = models.DateTimeField("anulado en", null=True, blank=True)
    anulado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="anulado por",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="recibos_anulados",
    )
    cuadre = models.ForeignKey(
        CuadreCaja,
        verbose_name="cuadre",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="recibos",
    )
    cuadre_anulacion = models.ForeignKey(
        CuadreCaja,
        verbose_name="cuadre que descontó la anulación",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="anulaciones",
    )

    class Meta:
        verbose_name = "recibo de caja"
        verbose_name_plural = "recibos de caja"
        ordering = ["-fecha", "-consecutivo", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["sede", "consecutivo"], name="cobros_recibo_consecutivo_por_sede"
            )
        ]

    def __str__(self):
        return self.numero


class GiroAseguradora(ModeloAuditable):
    """Giro de AMER a una aseguradora de las primas que recibió (HU-035 D1, D3–D6).

    `numero` = `GA-{consecutivo:06d}` (global). `valor` = `total_primas − total_comision` (lo que
    sale del banco); `total_comision` sólo si la aseguradora gira neto (`gira_neto`, copia al
    registrar). Sólo cambian el estado y los datos de la anulación.
    """

    class Estado(models.TextChoices):
        REGISTRADO = "registrado", "Registrado"
        ANULADO = "anulado", "Anulado"

    class Medio(models.TextChoices):
        TRANSFERENCIA = "transferencia", "Transferencia"
        CONSIGNACION = "consignacion", "Consignación"
        CHEQUE = "cheque", "Cheque"
        EFECTIVO = "efectivo", "Efectivo"
        OTRO = "otro", "Otro"

    consecutivo = models.PositiveIntegerField("consecutivo", unique=True)
    numero = models.CharField("número", max_length=20, unique=True)
    aseguradora = models.ForeignKey(
        "catalogos.Aseguradora",
        verbose_name="aseguradora",
        on_delete=models.PROTECT,
        related_name="giros",
    )
    fecha = models.DateField("fecha del giro", db_index=True, validators=[validar_anio_razonable])
    medio = models.CharField("medio", max_length=20, choices=Medio.choices)
    referencia = models.CharField("referencia", max_length=120)
    observacion = models.CharField("observación", max_length=300, blank=True)
    gira_neto = models.BooleanField("neto de comisión", default=False)
    total_primas = _dinero("primas giradas")
    total_comision = _dinero("comisión descontada")
    valor = _dinero("valor del giro")
    estado = models.CharField(
        "estado", max_length=12, choices=Estado.choices, default=Estado.REGISTRADO
    )
    motivo_anulacion = models.CharField("motivo de anulación", max_length=300, blank=True)
    anulado_en = models.DateTimeField("anulado en", null=True, blank=True)
    anulado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="anulado por",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="giros_anulados",
    )

    class Meta:
        verbose_name = "giro a aseguradora"
        verbose_name_plural = "giros a aseguradoras"
        ordering = ["-fecha", "-consecutivo"]

    def __str__(self):
        return self.numero


class DetalleGiro(models.Model):
    """Parte de un giro atada a la aplicación del pago que la originó (HU-035 D1, D3).

    Negativa cuando descuenta un saldo a favor (el reverso de un recibo anulado después de girar,
    D5). `comision`: la comisión neta descontada si el giro es neto (D4); HU-036 la cuenta como
    comisión cobrada.
    """

    giro = models.ForeignKey(
        GiroAseguradora, verbose_name="giro", on_delete=models.CASCADE, related_name="detalles"
    )
    aplicacion = models.ForeignKey(
        "polizas.AplicacionPago",
        verbose_name="aplicación del pago",
        on_delete=models.PROTECT,
        related_name="detalles_giro",
    )
    valor = models.DecimalField("valor girado", max_digits=14, decimal_places=2)
    comision = _dinero("comisión descontada")

    class Meta:
        verbose_name = "detalle de giro"
        verbose_name_plural = "detalles de giro"
        ordering = ["giro", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["giro", "aplicacion"], name="cobros_detalle_giro_unico"
            ),
            models.CheckConstraint(condition=~Q(valor=0), name="cobros_detalle_giro_no_cero"),
        ]

    def __str__(self):
        return f"{self.valor} del giro {self.giro_id}"


class PagoComisionAseguradora(ModeloAuditable):
    """Pago de comisiones que una aseguradora le hace a AMER (HU-036 D1, D4–D6).

    `numero` = `PC-{consecutivo:06d}` (global). `valor` = Σ de sus aplicaciones (lo que recibió
    AMER, neto de los cobrados de más que descuenta). `retenciones`: las que informa la aseguradora,
    sólo informativas (la comisión causada ya es neta de retenciones). Sólo cambian el estado y
    los datos de la anulación.
    """

    class Estado(models.TextChoices):
        REGISTRADO = "registrado", "Registrado"
        ANULADO = "anulado", "Anulado"

    consecutivo = models.PositiveIntegerField("consecutivo", unique=True)
    numero = models.CharField("número", max_length=20, unique=True)
    aseguradora = models.ForeignKey(
        "catalogos.Aseguradora",
        verbose_name="aseguradora",
        on_delete=models.PROTECT,
        related_name="pagos_comision",
    )
    fecha = models.DateField("fecha del pago", db_index=True, validators=[validar_anio_razonable])
    medio = models.CharField("medio", max_length=20, choices=GiroAseguradora.Medio.choices)
    referencia = models.CharField("referencia", max_length=120)
    observacion = models.CharField("observación", max_length=300, blank=True)
    valor = _dinero("valor recibido")
    retenciones = _dinero("retenciones informadas")
    estado = models.CharField(
        "estado", max_length=12, choices=Estado.choices, default=Estado.REGISTRADO
    )
    motivo_anulacion = models.CharField("motivo de anulación", max_length=300, blank=True)
    anulado_en = models.DateTimeField("anulado en", null=True, blank=True)
    anulado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="anulado por",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="pagos_comision_anulados",
    )

    class Meta:
        verbose_name = "pago de comisiones"
        verbose_name_plural = "pagos de comisiones"
        ordering = ["-fecha", "-consecutivo"]

    def __str__(self):
        return self.numero


class AplicacionComision(models.Model):
    """Parte de un pago de comisiones aplicada a la comisión causada de una cuota (HU-036 D1).

    Negativa cuando descuenta un cobrado de más (recibo anulado después de cobrar, D5).
    """

    pago = models.ForeignKey(
        PagoComisionAseguradora,
        verbose_name="pago de comisiones",
        on_delete=models.CASCADE,
        related_name="aplicaciones",
    )
    cuota = models.ForeignKey(
        "polizas.Cuota",
        verbose_name="cuota",
        on_delete=models.PROTECT,
        related_name="aplicaciones_comision",
    )
    valor = models.DecimalField("valor cobrado", max_digits=14, decimal_places=2)

    class Meta:
        verbose_name = "aplicación de comisión"
        verbose_name_plural = "aplicaciones de comisión"
        ordering = ["pago", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["pago", "cuota"], name="cobros_aplicacion_comision_unica"
            ),
            models.CheckConstraint(
                condition=~Q(valor=0), name="cobros_aplicacion_comision_no_cero"
            ),
        ]

    def __str__(self):
        return f"{self.valor} del pago de comisiones {self.pago_id}"


# --- HU-060: recordatorios de pago al cliente -----------------------------------------------


class PlantillaCobro(ModeloAuditable):
    """Texto del recordatorio de pago, editable en Configuración (HU-060 CA-5).

    Lleva campos entre llaves (`{cliente}`, `{valor}`, `{link}`…) que `recordatorios.armar`
    reemplaza; una línea cuyo campo queda vacío (sin link, sin recibo, sin placa) se quita.
    """

    class Clave(models.TextChoices):
        RECORDATORIO = "recordatorio", "Recordatorio de pago"
        RIESGO_CANCELACION = "riesgo_cancelacion", "Riesgo de cancelación"
        VARIAS_POLIZAS = "varias_polizas", "Varias pólizas del cliente"

    clave = models.CharField("plantilla", max_length=24, choices=Clave.choices, unique=True)
    texto = models.TextField("texto", max_length=2000)

    class Meta:
        verbose_name = "plantilla de cobro"
        verbose_name_plural = "plantillas de cobro"
        ordering = ["id"]

    def __str__(self):
        return self.get_clave_display()


class RecordatorioCobro(ModeloAuditable):
    """Recordatorio enviado al cliente por una cuota (HU-060 CA-6, RN-2).

    Uno por envío: volver a enviar la misma plantilla de la misma cuota pide confirmación. Si la
    cuota se regenera (cambio de plan) sus recordatorios caen con ella: la cuota nueva es otra.
    """

    class Canal(models.TextChoices):
        WHATSAPP = "whatsapp", "WhatsApp"

    cuota = models.ForeignKey(
        "polizas.Cuota",
        verbose_name="cuota",
        on_delete=models.CASCADE,
        related_name="recordatorios",
    )
    plantilla = models.CharField("plantilla", max_length=24, choices=PlantillaCobro.Clave.choices)
    canal = models.CharField("canal", max_length=12, choices=Canal.choices, default=Canal.WHATSAPP)
    valor = models.DecimalField("valor recordado", max_digits=14, decimal_places=2)

    class Meta:
        verbose_name = "recordatorio de cobro"
        verbose_name_plural = "recordatorios de cobro"
        ordering = ["-creado_en", "-id"]

    def __str__(self):
        return f"{self.get_plantilla_display()} de la cuota {self.cuota_id}"
