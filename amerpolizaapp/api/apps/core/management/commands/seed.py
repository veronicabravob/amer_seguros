"""Orquestador de los datos semilla: `python manage.py seed [--limpiar]`.

Cada app que tenga datos de demostración expone en `apps/<app>/seed.py`:

- `sembrar(stdout)` — **obligatoria**. Crea o repone sus datos; debe ser idempotente.
- `limpiar(stdout)` — opcional. Borra sus datos de demostración (para `--limpiar`).

`stdout` es el `OutputWrapper` del comando: escribe con `stdout.write("…")`.

El orden de `ORDEN_APPS` respeta las dependencias (catálogos antes que clientes, clientes
antes que pólizas). Las apps con `seed.py` que no estén en la lista se ejecutan al final,
en orden alfabético. `--limpiar` llama a los `limpiar` en orden inverso y luego siembra.

Sólo corre con `settings.DEBUG = True` (desarrollo) o con `AMER_PERMITIR_SEED=1`.
"""

import importlib
import os
from importlib.util import find_spec

from django.apps import apps as registro_apps
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

# Agrega aquí la app de cada épica nueva, en orden de dependencia.
# Los vendedores (comisiones) van antes que las pólizas: la semilla de pólizas los asigna.
ORDEN_APPS = ["sedes", "usuarios", "catalogos", "parametros", "clientes", "comisiones", "polizas"]


def _tiene_semilla(app: str) -> bool:
    try:
        return find_spec(f"apps.{app}.seed") is not None
    except ModuleNotFoundError:
        return False


def apps_con_semilla() -> list[str]:
    """Apps del proyecto (`apps.<nombre>`) instaladas y con módulo `seed`, en orden."""
    instaladas = [
        config.name.split(".", 1)[1]
        for config in registro_apps.get_app_configs()
        if config.name.startswith("apps.")
    ]
    con_semilla = [app for app in instaladas if _tiene_semilla(app)]
    ordenadas = [app for app in ORDEN_APPS if app in con_semilla]
    return ordenadas + sorted(app for app in con_semilla if app not in ORDEN_APPS)


def seed_permitido() -> bool:
    return settings.DEBUG or os.environ.get("AMER_PERMITIR_SEED") == "1"


class Command(BaseCommand):
    help = (
        "Carga los datos de demostración de cada app (apps/<app>/seed.py). Idempotente. "
        "Sólo con DEBUG o AMER_PERMITIR_SEED=1."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--limpiar",
            action="store_true",
            help="Borra los datos de demostración antes de volver a sembrarlos.",
        )

    def handle(self, *args, **opciones):
        if not seed_permitido():
            raise CommandError(
                "La semilla no se ejecuta fuera de desarrollo: usa la configuración de "
                "desarrollo (DEBUG) o define AMER_PERMITIR_SEED=1."
            )

        modulos = [(app, importlib.import_module(f"apps.{app}.seed")) for app in apps_con_semilla()]
        for app, modulo in modulos:
            if not callable(getattr(modulo, "sembrar", None)):
                raise CommandError(f"apps/{app}/seed.py no define sembrar(stdout).")

        with transaction.atomic():
            if opciones["limpiar"]:
                for _app, modulo in reversed(modulos):
                    if callable(getattr(modulo, "limpiar", None)):
                        modulo.limpiar(self.stdout)
            for _app, modulo in modulos:
                modulo.sembrar(self.stdout)

        nombres = ", ".join(app for app, _ in modulos) or "ninguna"
        self.stdout.write(self.style.SUCCESS(f"Semilla aplicada ({nombres})."))
