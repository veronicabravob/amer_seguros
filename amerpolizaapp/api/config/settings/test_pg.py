"""Pruebas contra PostgreSQL (la suite por defecto sigue en SQLite en memoria).

Uso, con un servidor PostgreSQL 16 accesible y un usuario que pueda crear bases::

    export DATABASE_URL=postgres://amer:clave@127.0.0.1:5432/amer
    uv run pytest --ds=config.settings.test_pg

o con `DJANGO_DB_ENGINE=django.db.backends.postgresql` y el resto de `DJANGO_DB_*`. Django crea
y destruye la base `test_<nombre>`; la base `<nombre>` no se toca.
"""

import os

from .base import BASE_DIR
from .bd import SQLITE, configuracion_bd
from .test import *  # noqa: F403

_bd = configuracion_bd(os.environ, BASE_DIR)
if _bd["ENGINE"] == SQLITE:
    raise RuntimeError(
        "config.settings.test_pg necesita DATABASE_URL o DJANGO_DB_ENGINE de PostgreSQL."
    )
# Sin conexiones persistentes: cada prueba abre y cierra la suya.
_bd["CONN_MAX_AGE"] = 0
# Opcional: plantilla de la base de pruebas, p. ej. una creada con la intercalación (locale) de
# producción para probar orden y mayúsculas como allá (`template1` suele ser `C`).
if os.environ.get("AMER_TEST_PG_PLANTILLA"):
    _bd["TEST"] = {"TEMPLATE": os.environ["AMER_TEST_PG_PLANTILLA"]}
DATABASES = {"default": _bd}
