from django.apps import AppConfig


def contar_ramos_de_la_linea(linea) -> int:
    """Ramos que usan el ramo principal: con alguno no se elimina, se inactiva (D13)."""
    return linea.ramos.count()


class CatalogosConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.catalogos"
    verbose_name = "Catálogos maestros"

    def ready(self):
        from apps.parametros.usos import registrar_contador_de_uso

        from .models import RamoPrincipal

        registrar_contador_de_uso(RamoPrincipal, contar_ramos_de_la_linea)
