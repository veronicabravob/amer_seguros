"""`python manage.py copiar_cedulas_a_ficha [--aplicar]` (HU-057 design D3).

Completa la ficha de los clientes que entregaron la cédula con una póliza antes de HU-057: por cada
cliente sin cédula en su ficha que tiene una (no eliminada) en alguna póliza en la que es tomador,
copia la más reciente a su ficha (`ArchivoCliente` de tipo cédula, archivo independiente).

No es necesario para que la cédula deje de pedirse (la regla es dinámica, D1): sólo completa las
fichas. Sin `--aplicar` es una **simulación**: informa cuántas copiaría y no escribe nada (ni en la
base ni en disco). Es idempotente: una segunda corrida no copia nada más.
"""

from django.core.management.base import BaseCommand

from apps.clientes.models import ArchivoCliente
from apps.core import adjuntos
from apps.polizas import documentos
from apps.polizas.models import ArchivoPoliza


def cedulas_a_copiar() -> list[ArchivoPoliza]:
    """La cédula más reciente de cada cliente sin cédula en su ficha (una por cliente)."""
    con_ficha = ArchivoCliente.objects.filter(
        eliminado=False, tipo_documento=documentos.CEDULA_CLIENTE
    ).values("cliente_id")
    candidatas = (
        ArchivoPoliza.objects.filter(eliminado=False, tipo_documento=documentos.CEDULA)
        .exclude(poliza__cliente_id__in=con_ficha)
        .select_related("poliza__cliente")
        .order_by("poliza__cliente_id", "-creado_en", "-id")
    )
    elegidas, vistos = [], set()
    for archivo in candidatas:
        if archivo.poliza.cliente_id in vistos:
            continue
        vistos.add(archivo.poliza.cliente_id)
        elegidas.append(archivo)
    return elegidas


class Command(BaseCommand):
    help = (
        "Copia a la ficha del cliente la cédula que entregó con una póliza (HU-057). "
        "Simulación por omisión; --aplicar guarda."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--aplicar", action="store_true", help="Guarda las copias (sin esto, simula)."
        )

    def handle(self, *args, **opciones):
        aplicar = opciones["aplicar"]
        elegidas = cedulas_a_copiar()
        copiadas = 0
        if aplicar:
            for archivo in elegidas:
                with adjuntos.atomico():
                    documentos.copiar_a_ficha(None, archivo.poliza.cliente, archivo)
                copiadas += 1
        modo = "Aplicado" if aplicar else "Simulación (usa --aplicar para guardar)"
        self.stdout.write(f"{modo}.")
        self.stdout.write(
            f"  clientes sin cédula en la ficha con cédula en una póliza: {len(elegidas)}"
        )
        self.stdout.write(f"  cédulas copiadas a la ficha: {copiadas}")
