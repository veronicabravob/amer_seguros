"""`python manage.py importar_cartera --origen <xlsx> [--aplicar] [--usuario]` (HU-039).

Deja la cartera de la aplicación igual al listado «Por cobrar» que exportó el sistema anterior
(ver `apps/importacion/cartera.py`): las pólizas del listado deben sus cuotas listadas y las demás
pólizas importadas quedan pagadas en el sistema anterior. Sin `--aplicar` es una **simulación**
(todo corre en una transacción que se revierte). Es idempotente y reconcilia con un listado más
nuevo. Córrelo después de `importar_excel` (que vuelve a fijar la periodicidad del origen).
"""

from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.importacion.cartera import ERROR, ArchivoInvalido, importar
from apps.importacion.management.commands.importar_excel import Command as ImportarExcel


def _pesos(valor) -> str:
    return "$ " + f"{valor:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")


class Command(BaseCommand):
    help = (
        "Importa la cartera por cobrar del sistema anterior (listado «Por cobrar»). "
        "Simulación por omisión; --aplicar guarda."
    )

    def add_arguments(self, parser):
        parser.add_argument("--origen", required=True, help="El .xlsx del listado Por cobrar.")
        parser.add_argument(
            "--aplicar", action="store_true", help="Guarda los cambios (sin esto, simula)."
        )
        parser.add_argument(
            "--usuario",
            help="Correo de la cuenta que queda como autora de los ajustes "
            "(por omisión, el primer Administrador activo).",
        )

    def handle(self, *args, **op):
        usuario = ImportarExcel()._usuario(op.get("usuario"))
        try:
            r = importar(Path(op["origen"]), usuario, aplicar=op["aplicar"])
        except (FileNotFoundError, ArchivoInvalido) as error:
            raise CommandError(str(error)) from error

        modo = "APLICADA" if op["aplicar"] else "SIMULACIÓN (nada se guardó)"
        self.stdout.write(self.style.MIGRATE_HEADING(f"Cartera del sistema anterior — {modo}"))
        self.stdout.write(f"  filas del listado: {r.filas} · saldo {_pesos(r.saldo_listado)}")
        for clave, valor in r.contadores.items():
            self.stdout.write(f"  {clave}: {valor}")
        for nombre, c in (("antes", r.antes), ("después", r.despues)):
            self.stdout.write(
                f"  Por cobrar {nombre}: {c.polizas} pólizas · {c.cuotas} cuotas · "
                f"{_pesos(c.saldo)}"
            )
        if r.avisos:
            self.stdout.write("Avisos:")
        for a in r.avisos:
            donde = f"fila {a.fila} · " if a.fila else ""
            estilo = self.style.ERROR if a.nivel == ERROR else self.style.WARNING
            self.stdout.write(estilo(f"  [{a.nivel}] {donde}póliza {a.poliza}: {a.motivo}"))
        errores = sum(1 for a in r.avisos if a.nivel == ERROR)
        self.stdout.write(self.style.SUCCESS(f"Listo: {len(r.avisos)} avisos ({errores} errores)."))
        if not op["aplicar"]:
            self.stdout.write("Vuelve a correrlo con --aplicar para guardar.")
