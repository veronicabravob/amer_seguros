"""Conexión a la base de datos a partir de variables de entorno (producción y pruebas en PG).

Dos formas, en este orden de prioridad:

1. `DATABASE_URL`, una sola cadena: `postgres://usuario:clave@host:5432/nombre` (también
   `postgresql://`). La clave y el usuario pueden ir codificados con `%xx`. Los parámetros de la
   consulta (`?sslmode=require`, …) pasan a `OPTIONS` tal cual. `sqlite:///ruta/a/db.sqlite3`
   también se acepta.
2. `DJANGO_DB_ENGINE`, `DJANGO_DB_NAME`, `DJANGO_DB_USER`, `DJANGO_DB_PASSWORD`,
   `DJANGO_DB_HOST`, `DJANGO_DB_PORT`.

En ambos casos `DJANGO_DB_CONN_MAX_AGE` (segundos, por omisión 60) fija las conexiones
persistentes de PostgreSQL. Sin ninguna variable se usa SQLite en `<api>/db.sqlite3`.

No se usa `dj-database-url` para no sumar una dependencia por veinte líneas.
"""

from collections.abc import Mapping
from pathlib import Path
from urllib.parse import parse_qsl, unquote, urlsplit

SQLITE = "django.db.backends.sqlite3"
POSTGRESQL = "django.db.backends.postgresql"

_ESQUEMAS = {
    "postgres": POSTGRESQL,
    "postgresql": POSTGRESQL,
    "pgsql": POSTGRESQL,
    "sqlite": SQLITE,
}


def _sqlite(nombre) -> dict:
    return {
        "ENGINE": SQLITE,
        "NAME": nombre,
        # La transacción toma el candado de escritura al empezar: es lo que hace atómico el
        # bloqueo por intentos (RN-2) en SQLite, que no tiene `SELECT ... FOR UPDATE`.
        "OPTIONS": {"transaction_mode": "IMMEDIATE"},
    }


def desde_url(url: str) -> dict:
    """Traduce una `DATABASE_URL` al diccionario `DATABASES['default']` de Django."""
    partes = urlsplit(url)
    motor = _ESQUEMAS.get(partes.scheme.lower())
    if motor is None:
        raise ValueError(f"DATABASE_URL: esquema no soportado «{partes.scheme}».")
    if motor == SQLITE:
        # sqlite:///relativa.sqlite3 o sqlite:////absoluta/db.sqlite3 (o sqlite:///C:/...).
        # Se quita sólo la primera barra: `///rel` → `rel`, `////abs` → `/abs`, `///C:/x` → `C:/x`.
        ruta = unquote(partes.path)
        return _sqlite(ruta[1:] if ruta.startswith("/") else ruta or ":memory:")
    config = {
        "ENGINE": motor,
        "NAME": unquote(partes.path.lstrip("/")),
        "USER": unquote(partes.username or ""),
        "PASSWORD": unquote(partes.password or ""),
        "HOST": partes.hostname or "",
        "PORT": str(partes.port or ""),
    }
    opciones = dict(parse_qsl(partes.query))
    if opciones:
        config["OPTIONS"] = opciones
    return config


def configuracion_bd(entorno: Mapping[str, str], base_dir: Path) -> dict:
    """`DATABASES['default']` según el entorno (ver el docstring del módulo)."""
    url = entorno.get("DATABASE_URL", "").strip()
    if url:
        config = desde_url(url)
    else:
        motor = entorno.get("DJANGO_DB_ENGINE") or SQLITE
        if motor == SQLITE:
            return _sqlite(entorno.get("DJANGO_DB_NAME") or base_dir / "db.sqlite3")
        config = {
            "ENGINE": motor,
            "NAME": entorno.get("DJANGO_DB_NAME", ""),
            "USER": entorno.get("DJANGO_DB_USER", ""),
            "PASSWORD": entorno.get("DJANGO_DB_PASSWORD", ""),
            "HOST": entorno.get("DJANGO_DB_HOST", ""),
            "PORT": entorno.get("DJANGO_DB_PORT", ""),
        }
    if config["ENGINE"] != SQLITE:
        config["CONN_MAX_AGE"] = int(entorno.get("DJANGO_DB_CONN_MAX_AGE", "60"))
    return config
