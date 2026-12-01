"""`python manage.py enlazar_vendedores` (HU-041): enlaza los comerciales sin vendedor.

    enlazar_vendedores [--aplicar] [--usuario <correo>]

Sin `--aplicar` es una **simulación**: sólo lista qué cuenta se enlazaría a qué vendedor y cuáles
quedan pendientes. Las reglas están en `apps/comisiones/enlace_cuentas.py`.
"""

from django.core.management.base import BaseCommand

from apps.comisiones.enlace_cuentas import aplicar, proponer
from apps.importacion.management.commands.importar_excel import Command as ImportarExcel


class Command(BaseCommand):
    help = (
        "Enlaza cada cuenta «Asesor comercial» sin vendedor al vendedor sin cuenta que coincide "
        "por correo o nombre (simulación por omisión; --aplicar guarda)."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--aplicar", action="store_true", help="Guarda los enlaces (sin esto, simula)."
        )
        parser.add_argument(
            "--usuario",
            help="Correo de la cuenta que queda como autora (por omisión, el primer "
            "Administrador activo).",
        )

    def handle(self, *args, **op):
        propuestas = proponer()
        modo = "APLICADO" if op["aplicar"] else "SIMULACIÓN (nada se guardó)"
        self.stdout.write(self.style.MIGRATE_HEADING(f"Enlazar vendedores — {modo}"))
        enlazables = [p for p in propuestas if p.vendedor is not None]
        pendientes = [p for p in propuestas if p.vendedor is None]
        for p in enlazables:
            self.stdout.write(
                f"  enlaza: {p.cuenta.nombre} <{p.cuenta.correo}> → vendedor #{p.vendedor.pk} "
                f"{p.vendedor.nombre} (por {p.criterio})"
            )
        for p in pendientes:
            self.stdout.write(
                self.style.WARNING(
                    f"  pendiente: {p.cuenta.nombre} <{p.cuenta.correo}>: {p.motivo}"
                )
            )
        if op["aplicar"] and enlazables:
            actor = ImportarExcel()._usuario(op.get("usuario"))
            enlazadas = aplicar(actor, enlazables)
        else:
            enlazadas = 0
        self.stdout.write(
            f"Resumen: {len(enlazables)} con coincidencia única, {len(pendientes)} pendientes"
            + (f", {enlazadas} enlazadas." if op["aplicar"] else ".")
        )
        if pendientes:
            self.stdout.write(
                "Las pendientes se completan en Configuración › Usuarios (etiqueta «Sin vendedor»)."
            )
