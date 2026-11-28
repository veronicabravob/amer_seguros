"""Registro de los avisos al cliente (HU-026, design D2).

Cada intento de aviso deja una fila: fecha, canal, destinatario y resultado (RN-3). Los avisos
automáticos llevan la `clave` del hecho notificable, única, que impide enviar dos veces el mismo
aviso aunque el proceso corra varias veces o en paralelo (CA-3, design D3).
"""

from django.db import models

from apps.core.models import ModeloAuditable


class Notificacion(ModeloAuditable):
    class Tipo(models.TextChoices):
        POLIZA_POR_VENCER = "poliza_por_vencer", "Póliza por vencer"
        COBRO_POR_VENCER = "cobro_por_vencer", "Cobro por vencer"

    class Canal(models.TextChoices):
        CORREO = "correo", "Correo electrónico"

    class Origen(models.TextChoices):
        AUTOMATICA = "automatica", "Automática"
        MANUAL = "manual", "Manual"

    class Estado(models.TextChoices):
        PENDIENTE = "pendiente", "Pendiente"
        ENVIADA = "enviada", "Enviada"
        FALLIDA = "fallida", "Fallida (se reintentará)"
        AGOTADA = "agotada", "Fallida sin más reintentos"

    tipo = models.CharField("tipo", max_length=24, choices=Tipo.choices)
    canal = models.CharField("canal", max_length=12, choices=Canal.choices, default=Canal.CORREO)
    origen = models.CharField(
        "origen", max_length=12, choices=Origen.choices, default=Origen.AUTOMATICA
    )
    estado = models.CharField(
        "estado", max_length=12, choices=Estado.choices, default=Estado.PENDIENTE, db_index=True
    )
    cliente = models.ForeignKey(
        "clientes.Cliente",
        verbose_name="cliente",
        on_delete=models.PROTECT,
        related_name="notificaciones",
    )
    poliza = models.ForeignKey(
        "polizas.Poliza",
        verbose_name="póliza",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="notificaciones",
    )
    destinatario = models.CharField("destinatario", max_length=254, blank=True)
    asunto = models.CharField("asunto", max_length=200)
    cuerpo = models.TextField("cuerpo")
    # Hecho notificable de los avisos automáticos (design D3); vacío en los manuales.
    clave = models.CharField(
        "hecho notificable", max_length=120, null=True, blank=True, unique=True
    )
    ventana = models.PositiveSmallIntegerField("ventana (días)", null=True, blank=True)
    intentos = models.PositiveSmallIntegerField("intentos", default=0)
    ultimo_error = models.CharField("último error", max_length=255, blank=True)
    enviada_en = models.DateTimeField("enviada en", null=True, blank=True)
    reportada_en = models.DateTimeField("reportada al asesor en", null=True, blank=True)
    lote = models.CharField("lote", max_length=32, blank=True)

    class Meta:
        verbose_name = "notificación"
        verbose_name_plural = "notificaciones"
        ordering = ["-creado_en", "-id"]

    def __str__(self):
        return f"{self.get_tipo_display()} a {self.destinatario or self.cliente}"
