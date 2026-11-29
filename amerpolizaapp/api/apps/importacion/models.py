"""Procedencia de los datos importados del sistema anterior (`manage.py importar_excel`).

Cada fila del Excel de origen que llega a la base deja un `RegistroImportado`: de qué hoja y fila
salió, a qué registro de la aplicación fue a parar y las columnas que **no tienen lugar** en los
modelos del dominio (quién la creó en el sistema anterior, observaciones internas, estado de
cartera, los valores propios de un anexo…). Así no se pierde información ni se ensucian los
modelos con campos que la aplicación no usa.

La pareja (`fuente`, `identificador`) identifica la fila en el origen y hace idempotente la
importación de lo que no tiene llave natural (clientes sin documento, anexos).
"""

from django.core.serializers.json import DjangoJSONEncoder
from django.db import models


class RegistroImportado(models.Model):
    class Fuente(models.TextChoices):
        ASEGURADORAS = "aseguradoras", "Aseguradoras"
        RAMOS = "ramos", "Ramos"
        CLIENTES = "clientes", "Clientes"
        POLIZAS = "polizas", "Pólizas"
        ANEXOS = "anexos", "Anexos"
        # HU-039: una fila del listado «Por cobrar» (el IDENTIFICADOR del pago en el origen).
        CARTERA = "cartera", "Cartera por cobrar"

    fuente = models.CharField("fuente", max_length=20, choices=Fuente.choices)
    identificador = models.CharField("identificador en el origen", max_length=120)
    entidad = models.CharField("entidad", max_length=100)
    objeto_id = models.PositiveBigIntegerField("id del registro")
    archivo = models.CharField("archivo", max_length=255)
    hoja = models.CharField("hoja", max_length=60)
    fila = models.PositiveIntegerField("fila")
    datos = models.JSONField(
        "datos sin lugar en el modelo", default=dict, encoder=DjangoJSONEncoder
    )
    importado_en = models.DateTimeField("importado en", auto_now_add=True)
    actualizado_en = models.DateTimeField("actualizado en", auto_now=True)

    class Meta:
        verbose_name = "registro importado"
        verbose_name_plural = "registros importados"
        ordering = ["fuente", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["fuente", "identificador"], name="importacion_fila_de_origen_unica"
            )
        ]
        indexes = [models.Index(fields=["entidad", "objeto_id"])]

    def __str__(self):
        return f"{self.fuente} {self.identificador} → {self.entidad}#{self.objeto_id}"
