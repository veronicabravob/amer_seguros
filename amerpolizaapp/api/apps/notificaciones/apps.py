from django.apps import AppConfig


class NotificacionesConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.notificaciones"
    verbose_name = "Notificaciones"

    def ready(self):
        # HU-024: "Enviar aviso" en la barra de acciones masivas de pólizas.
        from apps.core.lotes import AccionMasiva, registrar
        from apps.polizas.services import polizas_visibles

        from .services import enviar_aviso_manual

        registrar(
            AccionMasiva(
                modulo="polizas",
                clave="enviar_aviso",
                etiqueta="Enviar aviso de vencimiento",
                permiso="notificaciones.enviar",
                consulta=polizas_visibles,
                ejecutar=enviar_aviso_manual,
            )
        )
