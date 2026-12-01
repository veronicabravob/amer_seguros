"""`manage.py limites_frontend`: regenera `app/src/data/limites.ts` (HU-048)."""

from django.core.management.base import BaseCommand, CommandError

from apps.core import limites_frontend


class Command(BaseCommand):
    help = "Escribe app/src/data/limites.ts con los límites de los esquemas de entrada del API."

    def add_arguments(self, parser):
        parser.add_argument(
            "--revisar", action="store_true", help="Sólo revisa: falla si el archivo no coincide"
        )

    def handle(self, *args, revisar=False, **opciones):
        contenido = limites_frontend.generar()
        actual = (
            limites_frontend.ARCHIVO.read_text(encoding="utf-8")
            if limites_frontend.ARCHIVO.exists()
            else ""
        )
        if revisar:
            if actual != contenido:
                raise CommandError(
                    f"{limites_frontend.ARCHIVO} no coincide: corre manage.py limites_frontend"
                )
            self.stdout.write("Los límites del frontend coinciden con el API.")
            return
        limites_frontend.ARCHIVO.write_text(contenido, encoding="utf-8", newline="\n")
        self.stdout.write(f"Escrito {limites_frontend.ARCHIVO}")
