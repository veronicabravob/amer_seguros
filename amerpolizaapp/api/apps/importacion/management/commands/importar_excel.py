"""`python manage.py importar_excel --carpeta <dir> [--aplicar] [--limpiar]`.

Importa los Excel exportados por el sistema anterior (aseguradoras, ramos, listado de clientes,
pólizas con su hoja de anexos y, sólo para cruzar totales, producción total). Ver
`apps/importacion/importador.py` para el orden y las reglas.

- Sin `--aplicar` es una **simulación**: hace todo dentro de una transacción que se revierte.
- `--limpiar` borra antes los datos de negocio (`apps/importacion/limpieza.py`); conserva las
  cuentas de usuario. Como `seed`, sólo corre con DEBUG o `AMER_PERMITIR_SEED=1`.
- Siempre escribe un reporte XLSX con las incidencias fila por fila **fuera del repositorio**
  (por omisión `~/amer-importacion/`; otra carpeta o archivo con `--reporte`).
"""

from datetime import date
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.core.management.commands.seed import seed_permitido
from apps.importacion import reporte
from apps.importacion.importador import SinSedePrincipal, ejecutar
from apps.importacion.lector import ArchivoNoEncontrado
from apps.usuarios.models import Usuario


class Command(BaseCommand):
    help = (
        "Importa los Excel del sistema anterior. Simulación por omisión; --aplicar guarda; "
        "--limpiar borra antes los datos de negocio (sólo con DEBUG o AMER_PERMITIR_SEED=1)."
    )

    def add_arguments(self, parser):
        parser.add_argument("--carpeta", required=True, help="Carpeta con los .xlsx de origen.")
        parser.add_argument(
            "--aplicar", action="store_true", help="Guarda los cambios (sin esto, simula)."
        )
        parser.add_argument(
            "--limpiar",
            action="store_true",
            help="Borra clientes, pólizas, vendedores, ramos y aseguradoras antes de importar.",
        )
        parser.add_argument(
            "--usuario",
            help="Correo de la cuenta que importa y queda como dueña de las pólizas "
            "(por omisión, el primer Administrador activo).",
        )
        parser.add_argument(
            "--reporte",
            help="Carpeta o archivo .xlsx del reporte (por omisión ~/amer-importacion/).",
        )
        parser.add_argument(
            "--hoy",
            help="Fecha de referencia AAAA-MM-DD para decidir qué está en vigor (pruebas).",
        )

    def handle(self, *args, **op):
        if op["limpiar"] and not seed_permitido():
            raise CommandError(
                "--limpiar no se ejecuta fuera de desarrollo: usa la configuración de desarrollo "
                "(DEBUG) o define AMER_PERMITIR_SEED=1."
            )
        usuario = self._usuario(op.get("usuario"))
        hoy = date.fromisoformat(op["hoy"]) if op.get("hoy") else None
        try:
            resultado = ejecutar(
                Path(op["carpeta"]),
                usuario,
                aplicar=op["aplicar"],
                limpiar=op["limpiar"],
                hoy=hoy,
            )
        except (ArchivoNoEncontrado, SinSedePrincipal) as error:
            raise CommandError(str(error)) from error

        ctx = resultado.ctx
        modo = "APLICADA" if op["aplicar"] else "SIMULACIÓN (nada se guardó)"
        self.stdout.write(self.style.MIGRATE_HEADING(f"Importación — {modo}"))
        for fuente, ruta in resultado.archivos.items():
            self.stdout.write(f"  {fuente}: {ruta.name}")
        if resultado.limpieza is not None:
            borrados = ", ".join(f"{k} {n}" for k, n in resultado.limpieza.items())
            self.stdout.write(f"Limpieza previa: {borrados}")
        self.stdout.write(
            f"{'entidad':<14}{'creados':>9}{'actualiz.':>11}{'sin camb.':>11}"
            f"{'omitidos':>10}{'errores':>9}"
        )
        for entidad, c in ctx.contadores.items():
            self.stdout.write(
                f"{entidad:<14}{c.creados:>9}{c.actualizados:>11}{c.sin_cambios:>11}"
                f"{c.omitidos:>10}{c.errores:>9}"
            )
        self.stdout.write("Cruce con producción total (importado − producción):")
        for f in resultado.verificacion:
            self.stdout.write(
                f"  {f['grupo']:<17}{f['concepto']:<11}{f['produccion_total']:>20,.2f}"
                f"{f['importado']:>20,.2f}{f['diferencia']:>16,.2f}"
            )
        self.stdout.write("Resumen:")
        for clave, valor in resultado.resumen.items():
            self.stdout.write(f"  {clave}: {valor}")
        ruta = reporte.ruta_reporte(op.get("reporte"), op["aplicar"], timezone.localtime())
        reporte.escribir(ruta, ctx, resultado.verificacion, resultado.resumen)
        self.stdout.write(self.style.SUCCESS(f"Reporte detallado: {ruta}"))

    def _usuario(self, correo: str | None) -> Usuario:
        if correo:
            usuario = Usuario.objects.por_correo(correo)
            if usuario is None:
                raise CommandError(f"No existe la cuenta {correo}.")
            return usuario
        usuario = (
            Usuario.objects.filter(rol=Usuario.Rol.ADMINISTRADOR, estado=Usuario.Estado.ACTIVO)
            .order_by("id")
            .first()
        )
        if usuario is None:
            raise CommandError(
                "No hay un Administrador activo: crea las cuentas antes de importar."
            )
        return usuario
