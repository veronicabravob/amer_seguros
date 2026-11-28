"""Entorno de producción.

Variables de entorno:

- `DJANGO_SECRET_KEY` (obligatoria, ≥ 32 bytes) y `DJANGO_ALLOWED_HOSTS` (separados por coma).
- Base de datos: `DJANGO_DB_ENGINE`, `DJANGO_DB_NAME`, `DJANGO_DB_USER`, `DJANGO_DB_PASSWORD`,
  `DJANGO_DB_HOST`, `DJANGO_DB_PORT`, `DJANGO_DB_CONN_MAX_AGE`. Sin `DJANGO_DB_ENGINE` se usa
  SQLite (`DJANGO_DB_NAME` o `db.sqlite3`). Para PostgreSQL
  (`django.db.backends.postgresql`) hay que instalar además el controlador `psycopg[binary]`,
  que no está en `pyproject.toml` todavía.
- `DJANGO_LOG_LEVEL` (por omisión `INFO`).
- Correo de los avisos al cliente (HU-026): `DJANGO_EMAIL_BACKEND` (por omisión SMTP,
  `django.core.mail.backends.smtp.EmailBackend`), `DJANGO_EMAIL_HOST`, `DJANGO_EMAIL_PORT`
  (587), `DJANGO_EMAIL_HOST_USER`, `DJANGO_EMAIL_HOST_PASSWORD`, `DJANGO_EMAIL_USE_TLS` (1),
  `DJANGO_EMAIL_USE_SSL` (0), `DJANGO_EMAIL_TIMEOUT` (segundos, 20) y
  `DJANGO_DEFAULT_FROM_EMAIL` (remitente). Las credenciales nunca van al repositorio.
- Avisos: `NOTIFICACIONES_VENTANAS_DIAS` (días separados por coma, por omisión `30,7`) y
  `NOTIFICACIONES_MAX_REINTENTOS` (por omisión 3). El proceso diario es
  `python manage.py enviar_avisos`, programado con cron o el Programador de tareas (ver el
  comando en `apps/notificaciones/management/commands/enviar_avisos.py`).
"""

import os

from .base import *  # noqa: F403
from .base import BASE_DIR

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
DEBUG = False
ALLOWED_HOSTS = [h for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "").split(",") if h]

# --- Base de datos -----------------------------------------------------------
_MOTOR = os.environ.get("DJANGO_DB_ENGINE", "django.db.backends.sqlite3")
if _MOTOR == "django.db.backends.sqlite3":
    DATABASES = {
        "default": {
            "ENGINE": _MOTOR,
            "NAME": os.environ.get("DJANGO_DB_NAME") or BASE_DIR / "db.sqlite3",
            # Mismo motivo que en base.py: hace atómico el bloqueo por intentos (RN-2).
            "OPTIONS": {"transaction_mode": "IMMEDIATE"},
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": _MOTOR,
            "NAME": os.environ.get("DJANGO_DB_NAME", ""),
            "USER": os.environ.get("DJANGO_DB_USER", ""),
            "PASSWORD": os.environ.get("DJANGO_DB_PASSWORD", ""),
            "HOST": os.environ.get("DJANGO_DB_HOST", ""),
            "PORT": os.environ.get("DJANGO_DB_PORT", ""),
            "CONN_MAX_AGE": int(os.environ.get("DJANGO_DB_CONN_MAX_AGE", "60")),
        }
    }

# --- Correo (HU-026) ---------------------------------------------------------
EMAIL_BACKEND = os.environ.get(
    "DJANGO_EMAIL_BACKEND", "django.core.mail.backends.smtp.EmailBackend"
)
EMAIL_HOST = os.environ.get("DJANGO_EMAIL_HOST", "localhost")
EMAIL_PORT = int(os.environ.get("DJANGO_EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.environ.get("DJANGO_EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("DJANGO_EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = os.environ.get("DJANGO_EMAIL_USE_TLS", "1") == "1"
EMAIL_USE_SSL = os.environ.get("DJANGO_EMAIL_USE_SSL", "0") == "1"
EMAIL_TIMEOUT = int(os.environ.get("DJANGO_EMAIL_TIMEOUT", "20"))
if os.environ.get("DJANGO_DEFAULT_FROM_EMAIL"):
    DEFAULT_FROM_EMAIL = os.environ["DJANGO_DEFAULT_FROM_EMAIL"]
if os.environ.get("NOTIFICACIONES_VENTANAS_DIAS"):
    NOTIFICACIONES_VENTANAS_DIAS = tuple(
        int(d) for d in os.environ["NOTIFICACIONES_VENTANAS_DIAS"].split(",") if d.strip()
    )
if os.environ.get("NOTIFICACIONES_MAX_REINTENTOS"):
    NOTIFICACIONES_MAX_REINTENTOS = int(os.environ["NOTIFICACIONES_MAX_REINTENTOS"])

# --- HTTPS y cabeceras -------------------------------------------------------
# La SPA y el API se sirven bajo el mismo dominio (design.md D2): la cookie de sesión
# viaja como cookie de primera parte y no hace falta CORS con credenciales.
SESION_COOKIE_SECURE = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True

# El TLS termina en el proxy inverso; éste avisa con X-Forwarded-Proto. Sin esto,
# SECURE_SSL_REDIRECT entraría en un bucle de redirecciones.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = True
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"

# En producción la sesión sólo viaja en la cookie HttpOnly.
SESION_ACEPTAR_BEARER = False

# `/api/docs` y `/api/openapi.json` no se publican en producción. Lo aplica `config/api.py`
# al construir la instancia de Ninja (docs_url / openapi_url).
API_DOCS_HABILITADOS = False

# --- Registro ----------------------------------------------------------------
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "simple": {"format": "{asctime} {levelname} {name}: {message}", "style": "{"},
    },
    "handlers": {
        "consola": {"class": "logging.StreamHandler", "formatter": "simple"},
    },
    "root": {"handlers": ["consola"], "level": os.environ.get("DJANGO_LOG_LEVEL", "INFO")},
    "loggers": {
        "django": {"handlers": ["consola"], "level": "INFO", "propagate": False},
    },
}

if not SECRET_KEY:
    raise RuntimeError("DJANGO_SECRET_KEY es obligatoria en producción.")

# El JWT de la sesión se firma con esta clave: HS256 pide 32 bytes como mínimo (RFC 7518).
if len(SECRET_KEY.encode()) < 32:
    raise RuntimeError("DJANGO_SECRET_KEY debe tener al menos 32 bytes.")
