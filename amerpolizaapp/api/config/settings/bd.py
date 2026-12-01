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

Tiempos límite de PostgreSQL (HU-046). Sin ellos, una consulta colgada, un candado que nunca se
suelta o un servidor que dejó de responder bloquean para siempre uno de los 8 hilos de waitress;
con ocho así el API deja de responder. Por omisión:

- `DJANGO_DB_CONNECT_TIMEOUT` = `5`: segundos para abrir la conexión.
- `DJANGO_DB_KEEPALIVES_IDLE` = `30`, `DJANGO_DB_KEEPALIVES_INTERVAL` = `10` y
  `DJANGO_DB_KEEPALIVES_COUNT` = `3`: TCP keepalive; una conexión muerta se detecta en ~1 minuto.
- `DJANGO_DB_STATEMENT_TIMEOUT` = `30s`: duración máxima de una sentencia.
- `DJANGO_DB_LOCK_TIMEOUT` = `10s`: espera máxima por un candado.
- `DJANGO_DB_IDLE_TX_TIMEOUT` = `60s`: transacción abierta sin actividad.

Los tres últimos aceptan las unidades de PostgreSQL (`500ms`, `30s`, `5min`) y `0` los desactiva.
Una variable vacía o ausente toma el valor por omisión. Los comandos largos (`migrate`,
`importar_excel`, …) se corren con `DJANGO_DB_STATEMENT_TIMEOUT=0` (ver `DEPLOY.md`).
Lo que traiga `DATABASE_URL` en la consulta (`?connect_timeout=10`,
`?options=-c%20statement_timeout%3D0`) manda sobre estos valores.
`CONN_HEALTH_CHECKS` queda activo: una conexión persistente caída se descarta al empezar la
petición en vez de fallar en la primera consulta.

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


# (variable, opción de libpq, valor por omisión)
_OPCIONES_CONEXION = (
    ("DJANGO_DB_CONNECT_TIMEOUT", "connect_timeout", "5"),
    ("DJANGO_DB_KEEPALIVES_IDLE", "keepalives_idle", "30"),
    ("DJANGO_DB_KEEPALIVES_INTERVAL", "keepalives_interval", "10"),
    ("DJANGO_DB_KEEPALIVES_COUNT", "keepalives_count", "3"),
)
# (variable, parámetro de la sesión de PostgreSQL, valor por omisión)
_PARAMETROS_SESION = (
    ("DJANGO_DB_STATEMENT_TIMEOUT", "statement_timeout", "30s"),
    ("DJANGO_DB_LOCK_TIMEOUT", "lock_timeout", "10s"),
    ("DJANGO_DB_IDLE_TX_TIMEOUT", "idle_in_transaction_session_timeout", "60s"),
)
VARIABLES_TIEMPOS = tuple(v for v, _o, _d in _OPCIONES_CONEXION + _PARAMETROS_SESION)


def _valor(entorno: Mapping[str, str], variable: str, omision: str) -> str:
    """El valor de la variable (sin espacios) o el de omisión si está vacía o no existe."""
    return (entorno.get(variable) or "").strip() or omision


def opciones_postgres(
    entorno: Mapping[str, str], de_la_url: Mapping[str, str] | None = None
) -> dict:
    """`OPTIONS` de PostgreSQL: tiempos límite por omisión combinados con los de la URL.

    Una opción presente en la URL gana. En `options` (parámetros de la sesión, `-c clave=valor`)
    se agregan sólo los que la URL no fija, antes de los suyos.
    """
    de_la_url = dict(de_la_url or {})
    opciones: dict = {"keepalives": 1}
    for variable, clave, omision in _OPCIONES_CONEXION:
        opciones[clave] = int(_valor(entorno, variable, omision))
    propios = de_la_url.pop("options", "")
    parametros = [
        f"-c {clave}={_valor(entorno, variable, omision)}"
        for variable, clave, omision in _PARAMETROS_SESION
        if f"{clave}=" not in propios
    ]
    if propios:
        parametros.append(propios)
    if parametros:
        opciones["options"] = " ".join(parametros)
    opciones.update(de_la_url)
    return opciones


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
        config["CONN_HEALTH_CHECKS"] = True
    if config["ENGINE"] == POSTGRESQL:
        config["OPTIONS"] = opciones_postgres(entorno, config.get("OPTIONS"))
    return config
