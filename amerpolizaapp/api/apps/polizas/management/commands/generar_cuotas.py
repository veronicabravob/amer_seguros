"""`python manage.py generar_cuotas [--aplicar]` (HU-033 design D8).

Completa la cartera de las pólizas creadas o importadas antes de HU-033, sin reimportar:

1. Fija la periodicidad vacía: la de su fila de origen (`PERIODICIDAD DEL PAGO` en
   `RegistroImportado.datos`) o, si no hay, la que corresponde a la forma de pago.
2. Genera las cuotas que le faltan (`cuotas.sincronizar`).
3. Aplica a las cuotas los pagos de HU-029 que aún no estén aplicados (por fecha de pago, de las
   cuotas más antiguas a las más nuevas).

Nunca inventa pagos: el estado de cartera del origen no crea ninguno. Sin `--aplicar` es una
**simulación** (todo corre en una transacción que se revierte). Es idempotente: una segunda
corrida no cambia nada.
"""

from collections import Counter

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.polizas import cuotas
from apps.polizas.models import Cuota, Poliza


class Command(BaseCommand):
    help = (
        "Genera las cuotas de las pólizas que no las tienen y aplica sus pagos (HU-033). "
        "Simulación por omisión; --aplicar guarda."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--aplicar", action="store_true", help="Guarda los cambios (sin esto, simula)."
        )

    def handle(self, *args, **opciones):
        aplicar = opciones["aplicar"]
        resumen = Counter()
        periodicidades = Counter()
        with transaction.atomic():
            sin_cuotas = Poliza.objects.exclude(pk__in=Cuota.objects.values("poliza_id"))
            pendientes = (
                Poliza.objects.filter(periodicidad="")
                | sin_cuotas.filter(total_pagar__gt=0)
                | Poliza.objects.filter(pk__in=cuotas.polizas_con_pagos_sin_aplicar())
            )
            for poliza in pendientes.distinct().order_by("id"):
                resultado = cuotas.asegurar(poliza)
                cambio = resultado.cambio
                resumen["pólizas revisadas"] += 1
                if cambio.periodicidad_fijada:
                    resumen[f"periodicidad tomada de {cambio.periodicidad_fijada}"] += 1
                if cambio.creadas:
                    resumen["pólizas con cuotas generadas"] += 1
                    resumen["cuotas creadas"] += cambio.creadas
                    periodicidades[poliza.get_periodicidad_display()] += 1
                elif poliza.total_pagar <= 0:
                    resumen["pólizas sin valor por cobrar (sin cuotas)"] += 1
                if resultado.pagos_aplicados:
                    resumen["pagos aplicados a cuotas"] += resultado.pagos_aplicados
                if cambio.saldo_a_favor:
                    resumen["pólizas con saldo a favor del cliente"] += 1
            if not aplicar:
                transaction.set_rollback(True)

        modo = "APLICADA" if aplicar else "SIMULACIÓN (nada se guardó)"
        self.stdout.write(self.style.MIGRATE_HEADING(f"Generación de cuotas — {modo}"))
        if not resumen:
            self.stdout.write("  Nada que hacer: todas las pólizas tienen periodicidad y cuotas.")
        for clave, valor in resumen.items():
            self.stdout.write(f"  {clave}: {valor}")
        for nombre, valor in sorted(periodicidades.items()):
            self.stdout.write(f"  periodicidad {nombre}: {valor}")
        if not aplicar and resumen:
            self.stdout.write("Vuelve a correrlo con --aplicar para guardar.")
