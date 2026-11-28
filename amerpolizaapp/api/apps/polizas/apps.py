from django.apps import AppConfig


class PolizasConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.polizas"
    verbose_name = "Pólizas"

    def ready(self):
        # HU-006 RN-3: un elemento de catálogo usado por el expediente no se elimina, se inactiva.
        from apps.parametros.models import MotivoPoliza
        from apps.parametros.usos import registrar_contador_de_uso

        registrar_contador_de_uso(MotivoPoliza, contar_anexos_del_motivo)


def contar_anexos_del_motivo(motivo) -> int:
    """HU-027: anexos registrados con el motivo."""
    return motivo.anexos.count()
