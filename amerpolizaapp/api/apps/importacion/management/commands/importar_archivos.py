"""`python manage.py importar_archivos --origen <.zip o carpeta> [--aplicar] [--usuario]`.

Adjunta los documentos exportados por el sistema anterior al cliente o la póliza que ya se
importó con `importar_excel` (ver `apps/importacion/archivos.py`). Sin `--aplicar` es una
simulación: valida y cruza, pero no guarda nada.
"""

from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.importacion.archivos import importar
from apps.importacion.management.commands.importar_excel import Command as ImportarExcel


class Command(BaseCommand):
    help = (
        "Adjunta los archivos del sistema anterior (clientes/id_N, polizas/id_N) a los registros "
        "importados. Simulación por omisión; --aplicar guarda."
    )

    def add_arguments(self, parser):
        parser.add_argument("--origen", required=True, help="El .zip exportado o su carpeta.")
        parser.add_argument(
            "--aplicar", action="store_true", help="Guarda los archivos (sin esto, simula)."
        )
        parser.add_argument(
            "--usuario",
            help="Correo de la cuenta que queda como autora de la carga "
            "(por omisión, el primer Administrador activo).",
        )

    def handle(self, *args, **op):
        usuario = ImportarExcel()._usuario(op.get("usuario"))
        try:
            resumen = importar(Path(op["origen"]), usuario, aplicar=op["aplicar"])
        except FileNotFoundError as error:
            raise CommandError(str(error)) from error

        modo = "APLICADA" if op["aplicar"] else "SIMULACIÓN (nada se guardó)"
        self.stdout.write(self.style.MIGRATE_HEADING(f"Archivos del sistema anterior — {modo}"))
        if resumen.prefijo_quitado:
            self.stdout.write("Se quitó la «b» inicial que el exportador antepone a los nombres.")
        for f in resumen.filas:
            destino = f"{f.destino[:-1]} {f.objeto_id}" if f.objeto_id else "—"
            linea = f"  [{f.resultado}] {f.destino}/id_{f.id_origen} → {destino}: {f.nombre}"
            self.stdout.write(f"{linea} ({f.detalle})" if f.detalle else linea)
        totales = ", ".join(f"{k}: {n}" for k, n in resumen.contar().items()) or "sin archivos"
        self.stdout.write(self.style.SUCCESS(f"Total {len(resumen.filas)} — {totales}"))
