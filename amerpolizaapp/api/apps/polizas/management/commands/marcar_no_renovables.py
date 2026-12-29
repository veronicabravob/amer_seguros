"""`python manage.py marcar_no_renovables [--aplicar] [--dias N]` (HU-064, opción A de AMER).

Marca como **no renovables** las pólizas Vigentes (sin renovar ni cancelar) que vencieron hace más
de `--dias` días (30 por omisión, la ventana en que todavía se pueden renovar, HU-016 RN-3). Así
dejan de verse como «Vencida» (rojo) y pasan a «No renovable» (gris). Las que vencieron dentro de
la ventana se revisan a mano (Editar póliza → Renovable).

Cada póliza queda con su evento en la actividad. Sin `--aplicar` es una **simulación** (todo corre
en una transacción que se revierte). Es idempotente.
"""

from collections import Counter
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.core.models import Bitacora
from apps.core.services import registrar_evento
from apps.polizas import services
from apps.polizas.models import Poliza
from apps.polizas.renovacion import DIAS_VENCIDA_RENOVABLE

RESUMEN_EVENTO = "Marcada como no renovable: venció hace más de {dias} días sin renovarse"


class Command(BaseCommand):
    help = (
        "Marca como no renovables las pólizas vencidas hace más de N días (HU-064). "
        "Simulación por omisión; --aplicar guarda."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--aplicar", action="store_true", help="Guarda los cambios (sin esto, simula)."
        )
        parser.add_argument(
            "--dias",
            type=int,
            default=DIAS_VENCIDA_RENOVABLE,
            help=f"Días desde el vencimiento (por omisión {DIAS_VENCIDA_RENOVABLE}).",
        )

    def handle(self, *args, **opciones):
        aplicar, dias = opciones["aplicar"], opciones["dias"]
        hoy = services.hoy()
        limite = hoy - timedelta(days=dias)
        resumen = Counter()
        with transaction.atomic():
            candidatas = Poliza.objects.filter(
                estado=Poliza.Estado.VIGENTE, renovable=True, fecha_fin__lt=limite
            ).select_related("aseguradora")
            for poliza in candidatas.order_by("fecha_fin", "id"):
                Poliza.objects.filter(pk=poliza.pk).update(renovable=False)
                registrar_evento(
                    None,
                    Bitacora.Accion.EDITAR,
                    poliza,
                    resumen=RESUMEN_EVENTO.format(dias=dias),
                    datos={
                        "origen": "marcar_no_renovables",
                        "cambios": {"renovable": {"antes": True, "despues": False}},
                    },
                )
                resumen["pólizas marcadas como no renovables"] += 1
                resumen[f"  de {poliza.aseguradora.nombre}"] += 1
            pendientes = Poliza.objects.filter(
                estado=Poliza.Estado.VIGENTE,
                renovable=True,
                fecha_fin__lt=hoy,
                fecha_fin__gte=limite,
            ).count()
            if not aplicar:
                transaction.set_rollback(True)

        modo = "APLICADA" if aplicar else "SIMULACIÓN (nada se guardó)"
        self.stdout.write(self.style.MIGRATE_HEADING(f"Pólizas no renovables — {modo}"))
        self.stdout.write(f"  Vencidas antes del {limite.isoformat()} (más de {dias} días).")
        if not resumen:
            self.stdout.write("  Nada que marcar.")
        for clave, valor in resumen.items():
            self.stdout.write(f"  {clave}: {valor}")
        self.stdout.write(
            f"  Vencidas en los últimos {dias} días, para revisar a mano: {pendientes}"
        )
        if not aplicar and resumen:
            self.stdout.write("Vuelve a correrlo con --aplicar para guardar.")
