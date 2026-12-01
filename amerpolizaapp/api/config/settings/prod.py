"""Entorno de producción.

Variables de entorno:

- `DJANGO_SECRET_KEY` (obligatoria, ≥ 32 bytes) y `DJANGO_ALLOWED_HOSTS` (separados por coma).
- Base de datos: `DATABASE_URL` (`postgres://usuario:clave@host:5432/nombre`) o, si no está,
  `DJANGO_DB_ENGINE`, `DJANGO_DB_NAME`, `DJANGO_DB_USER`, `DJANGO_DB_PASSWORD`,
  `DJANGO_DB_HOST`, `DJANGO_DB_PORT`; además `DJANGO_DB_CONN_MAX_AGE` y los tiempos límite de
  HU-046 (`DJANGO_DB_CONNECT_TIMEOUT`, `DJANGO_DB_STATEMENT_TIMEOUT`, …). Sin ninguna se usa
  SQLite (`DJANGO_DB_NAME` o `db.sqlite3`). El controlador de PostgreSQL (`psycopg[binary]`)
  ya es dependencia del proyecto. Detalle en `config/settings/bd.py` y `docs/despliegue.md`.
- `DJANGO_LOG_LEVEL` (por omisión `INFO`).
- Correo de los avisos al cliente (HU-026): `DJANGO_EMAIL_BACKEND` (por omisión SMTP,
  `django.core.mail.backends.smtp.EmailBackend`), `DJANGO_EMAIL_HOST`, `DJANGO_EMAIL_PORT`
  (587), `DJANGO_EMAIL_HOST_USER`, `DJANGO_EMAIL_HOST_PASSWORD`, `DJANGO_EMAIL_USE_TLS` (1),
  `DJANGO_EMAIL_USE_SSL` (0), `DJANGO_EMAIL_TIMEOUT` (segundos, 10) y
  `DJANGO_DEFAULT_FROM_EMAIL` (remitente). Las credenciales nunca van al repositorio.
- Avisos: `NOTIFICACIONES_VENTANAS_DIAS` (días separados por coma, por omisión `30,7`),
  `NOTIFICACIONES_VENTANAS_COBRO_DIAS` (HU-033, días antes del vencimiento de una cuota; vacío
  por omisión = sin avisos de cobro) y `NOTIFICACIONES_MAX_REINTENTOS` (por omisión 3). El
  proceso diario es `python manage.py enviar_avisos`, programado con cron o el Programador de
  tareas (ver el comando en `apps/notificaciones/management/commands/enviar_avisos.py`).
  `NOTIFICACIONES_LIMITE_POR_PETICION` (por omisión 25): envíos como máximo por cada
  `POST /api/notificaciones/procesar`; el resto queda para el comando.
- S3 (HU-046): `AWS_S3_CONNECT_TIMEOUT` (5 s), `AWS_S3_READ_TIMEOUT` (20 s) y
  `AWS_S3_MAX_INTENTOS` (2, contando el primero).
- `AMER_PETICION_LENTA_SEGUNDOS` (por omisión 5): peticiones más lentas quedan en el registro.
"""

import os

from .base import *  # noqa: F403
from .base import BASE_DIR
from .bd import configuracion_bd

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
DEBUG = False
ALLOWED_HOSTS = [h for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "").split(",") if h]

# --- Base de datos -----------------------------------------------------------
# `DATABASE_URL` o `DJANGO_DB_*` (ver config/settings/bd.py). Sin ninguna, SQLite.
DATABASES = {"default": configuracion_bd(os.environ, BASE_DIR)}

# --- Archivos del expediente en S3 (HU-028, HU-031, HU-032) -------------------
# Con AWS_STORAGE_BUCKET_NAME definido, los adjuntos van a un bucket privado de S3. Sin él se
# conserva el disco local (AMER_MEDIA_ROOT). Las credenciales NUNCA van al repositorio:
# AWS_ACCESS_KEY_ID y AWS_SECRET_ACCESS_KEY (o, mejor, el rol IAM del servidor: si no se
# definen, boto3 usa su cadena de credenciales). Región y endpoint opcionales.
AWS_STORAGE_BUCKET_NAME = os.environ.get("AWS_STORAGE_BUCKET_NAME", "")
if AWS_STORAGE_BUCKET_NAME:
    AWS_ACCESS_KEY_ID = os.environ.get("AWS_ACCESS_KEY_ID") or None
    AWS_SECRET_ACCESS_KEY = os.environ.get("AWS_SECRET_ACCESS_KEY") or None
    AWS_S3_REGION_NAME = os.environ.get("AWS_S3_REGION_NAME") or None
    # Sólo para S3 compatibles (MinIO, etc.); vacío = AWS.
    AWS_S3_ENDPOINT_URL = os.environ.get("AWS_S3_ENDPOINT_URL") or None
    AWS_S3_SIGNATURE_VERSION = "s3v4"
    # Privado: sin ACL pública ni URLs firmadas; la descarga la sirve el API con sesión.
    AWS_DEFAULT_ACL = None
    AWS_QUERYSTRING_AUTH = False
    AWS_S3_FILE_OVERWRITE = False
    AWS_LOCATION = os.environ.get("AWS_S3_PREFIJO", "").strip("/")
    # HU-046: sin tiempos límite, un S3 que no responde deja colgado el hilo de la petición
    # (botocore espera 60 s por lectura y reintenta). Con estos, falla rápido con 500.
    from botocore.config import Config as _ConfigS3

    AWS_S3_CLIENT_CONFIG = _ConfigS3(
        connect_timeout=int(os.environ.get("AWS_S3_CONNECT_TIMEOUT", "5")),
        read_timeout=int(os.environ.get("AWS_S3_READ_TIMEOUT", "20")),
        retries={"max_attempts": int(os.environ.get("AWS_S3_MAX_INTENTOS", "2"))},
    )
    STORAGES = {
        "default": {"BACKEND": "storages.backends.s3.S3Storage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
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
# HU-046: 10 s por operación SMTP. El correo nunca se envía dentro de una transacción y cada
# petición envía como mucho NOTIFICACIONES_LIMITE_POR_PETICION avisos.
EMAIL_TIMEOUT = int(os.environ.get("DJANGO_EMAIL_TIMEOUT", "10"))
if os.environ.get("DJANGO_DEFAULT_FROM_EMAIL"):
    DEFAULT_FROM_EMAIL = os.environ["DJANGO_DEFAULT_FROM_EMAIL"]
if os.environ.get("NOTIFICACIONES_VENTANAS_DIAS"):
    NOTIFICACIONES_VENTANAS_DIAS = tuple(
        int(d) for d in os.environ["NOTIFICACIONES_VENTANAS_DIAS"].split(",") if d.strip()
    )
if os.environ.get("NOTIFICACIONES_MAX_REINTENTOS"):
    NOTIFICACIONES_MAX_REINTENTOS = int(os.environ["NOTIFICACIONES_MAX_REINTENTOS"])
if os.environ.get("NOTIFICACIONES_LIMITE_POR_PETICION"):
    NOTIFICACIONES_LIMITE_POR_PETICION = int(os.environ["NOTIFICACIONES_LIMITE_POR_PETICION"])

# --- HTTPS y cabeceras -------------------------------------------------------
# La SPA y el API se sirven bajo el mismo dominio (design.md D2): la cookie de sesión
# viaja como cookie de primera parte y no hace falta CORS con credenciales.
# Seguras por omisión. DJANGO_COOKIES_SEGURAS=0 es TRANSITORIO: sólo para probar por HTTP
# (IP sin dominio ni TLS), porque el navegador descarta una cookie `Secure` sobre HTTP y el
# inicio de sesión no persiste. Con HTTPS real debe quitarse: sin ella la sesión viaja sin cifrar.
_COOKIES_SEGURAS = os.environ.get("DJANGO_COOKIES_SEGURAS", "1") != "0"
SESION_COOKIE_SECURE = _COOKIES_SEGURAS
SESSION_COOKIE_SECURE = _COOKIES_SEGURAS
CSRF_COOKIE_SECURE = _COOKIES_SEGURAS

# El TLS termina en el proxy inverso; éste avisa con X-Forwarded-Proto. Sin esto,
# SECURE_SSL_REDIRECT entraría en un bucle de redirecciones.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = True
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
# Directiva `preload` (check --deploy W021). Por sí sola no inscribe el dominio en la lista de
# precarga de los navegadores: eso se pide a mano en hstspreload.org y es difícil de revertir.
# DJANGO_HSTS_PRELOAD=0 la quita si algún subdominio todavía no sirve HTTPS.
SECURE_HSTS_PRELOAD = os.environ.get("DJANGO_HSTS_PRELOAD", "1") != "0"
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"

# En producción la sesión sólo viaja en la cookie HttpOnly.
SESION_ACEPTAR_BEARER = False

# `/api/docs` y `/api/openapi.json` no se publican en producción. Lo aplica `config/api.py`
# al construir la instancia de Ninja (docs_url / openapi_url).
API_DOCS_HABILITADOS = False

# --- Registro ----------------------------------------------------------------
# HU-046: todo a la consola (lo recoge `docker compose logs`). Los 500 llegan con su traza por
# `django.request` (errores fuera de Ninja) y por `config.api` (manejador `error_interno`); las
# peticiones lentas, por `amer.peticiones` (`apps.core.middleware.PeticionesLentasMiddleware`).
if os.environ.get("AMER_PETICION_LENTA_SEGUNDOS"):
    PETICION_LENTA_SEGUNDOS = float(os.environ["AMER_PETICION_LENTA_SEGUNDOS"])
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
        "django.request": {"handlers": ["consola"], "level": "WARNING", "propagate": False},
        "amer.peticiones": {"handlers": ["consola"], "level": "INFO", "propagate": False},
    },
}

if not SECRET_KEY:
    raise RuntimeError("DJANGO_SECRET_KEY es obligatoria en producción.")

# El JWT de la sesión se firma con esta clave: HS256 pide 32 bytes como mínimo (RFC 7518).
if len(SECRET_KEY.encode()) < 32:
    raise RuntimeError("DJANGO_SECRET_KEY debe tener al menos 32 bytes.")
