"""`python manage.py enviar_avisos [--fecha AAAA-MM-DD] [--cliente ID] [--simular]`.

Proceso diario de avisos al cliente (HU-026 RN-2). Pensado para un programador externo, una vez
al día (y se puede correr más seguido: es idempotente y además reintenta los fallidos):

    # cron (Linux), 7:00 a. m. hora del servidor
    0 7 * * *  cd /srv/amer/api && DJANGO_SETTINGS_MODULE=config.settings.prod \\
               .venv/bin/python manage.py enviar_avisos >> /var/log/amer/avisos.log 2>&1

    # Programador de tareas (Windows)
    schtasks /Create /SC DAILY /ST 07:00 /TN "AMER avisos" ^
      /TR "cmd /c cd /d C:\\amer\\api && .venv\\Scripts\\python manage.py enviar_avisos"

No envía correo real fuera de producción: el destino lo decide `EMAIL_BACKEND`.
"""

from datetime import date

from django.core.management.base import BaseCommand, CommandError

from apps.notificaciones import services


class Command(BaseCommand):
    help = (
        "Envía los avisos automáticos del día (pólizas por vencer) respetando la autorización de "
        "datos y las preferencias de cada cliente. Idempotente: no repite avisos ya registrados."
    )

    def add_arguments(self, parser):
        parser.add_argument("--fecha", help="Procesa como si hoy fuera AAAA-MM-DD (pruebas).")
        parser.add_argument("--cliente", type=int, help="Sólo los avisos de este cliente (id).")
        parser.add_argument(
            "--simular",
            action="store_true",
            help="Muestra qué se enviaría sin enviar ni registrar.",
        )

    def handle(self, *args, **opciones):
        dia = None
        if opciones.get("fecha"):
            try:
                dia = date.fromisoformat(opciones["fecha"])
            except ValueError as error:
                raise CommandError("--fecha debe tener el formato AAAA-MM-DD") from error
        resumen = services.procesar(
            dia, cliente_id=opciones.get("cliente"), simular=opciones["simular"]
        )
        prefijo = "[simulación] " if opciones["simular"] else ""
        for linea in resumen.detalle:
            self.stdout.write(f"  {linea}")
        self.stdout.write(
            self.style.SUCCESS(
                f"{prefijo}Avisos del {resumen.fecha.isoformat()}: {resumen.enviadas} enviados, "
                f"{resumen.fallidas} fallidos, {resumen.reintentadas} reintentos, "
                f"{resumen.ya_registradas} ya registrados, {resumen.sin_autorizacion} sin "
                f"autorización de datos, {resumen.sin_preferencia} con el aviso desactivado."
            )
        )
        if resumen.pendientes:
            # HU-046: el servicio de correo dejó de responder; la próxima corrida los retoma.
            self.stdout.write(
                self.style.WARNING(
                    f"{resumen.pendientes} avisos quedaron pendientes: el servicio de correo no "
                    "responde. Se intentarán en la próxima corrida."
                )
            )
