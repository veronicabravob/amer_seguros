"""Módulo Cobros de la agencia (épica HU-033 a HU-037, design D10 y D12 de HU-033).

Los datos por póliza (`Cuota`, `PagoCobro`, `AplicacionPago`) viven en `apps.polizas` junto a la
bitácora de HU-029. Aquí van los modelos de agencia:

- HU-034 (design D1): `ReciboCaja` (un recibo por pago recibido por AMER, consecutivo por sede) y
  `CuadreCaja` (cierre diario de la caja de una sede). El vínculo del pago con su recibo es
  `PagoCobro.recibo`; la anulación revierte los pagos con un pago de reverso (D5).
- Siguen: `GiroAseguradora` y `DetalleGiro` (HU-035), `PagoComisionAseguradora` y
  `AplicacionComision` (HU-036), `LiquidacionVendedor` y `DetalleLiquidacion` (HU-037).
"""

from decimal import Decimal

from django.conf import settings
from django.core.serializers.json import DjangoJSONEncoder
from django.db import models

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
    fecha = models.DateField("fecha de emisión", db_index=True)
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
