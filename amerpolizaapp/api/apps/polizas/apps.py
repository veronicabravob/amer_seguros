from django.apps import AppConfig


class PolizasConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.polizas"
    verbose_name = "Pólizas"

    def ready(self):
        # HU-006 RN-3: un elemento de catálogo usado por el expediente no se elimina, se inactiva.
        from apps.parametros.models import EstadoSiniestro, MotivoPoliza
        from apps.parametros.usos import registrar_contador_de_uso

        registrar_contador_de_uso(MotivoPoliza, contar_anexos_del_motivo)
        registrar_contador_de_uso(MotivoPoliza, contar_cancelaciones_del_motivo)
        registrar_contador_de_uso(EstadoSiniestro, contar_siniestros_del_estado)


def contar_anexos_del_motivo(motivo) -> int:
    """HU-027: anexos registrados con el motivo."""
    return motivo.anexos.count()


def contar_cancelaciones_del_motivo(motivo) -> int:
    """HU-045: pólizas canceladas con el motivo."""
    return motivo.cancelaciones_de_poliza.count()


def contar_siniestros_del_estado(estado) -> int:
    """HU-030: siniestros que están o estuvieron en ese estado."""
    from apps.polizas.models import Siniestro

    return Siniestro.objects.filter(cambios__estado_nuevo=estado).distinct().count()
