"""Configuración común a todos los entornos."""

import os
from datetime import timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")

DEBUG = False
ALLOWED_HOSTS: list[str] = []

INSTALLED_APPS = [
    "storages",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "apps.core",
    "apps.usuarios",
    "apps.catalogos",
    "apps.sedes",
    "apps.parametros",
    "apps.clientes",
    "apps.polizas",
    "apps.tablero",
    "apps.exportaciones",
    "apps.notificaciones",
    "apps.comisiones",
    "apps.importacion",
    "apps.cobros",
]

MIDDLEWARE = [
    # HU-046: el primero, para medir la petición completa.
    "apps.core.middleware.PeticionesLentasMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "apps.core.middleware.SinCacheApiMiddleware",
    # Después de SinCache para que el 403 de CSRF también salga con `no-store`.
    "apps.usuarios.middleware.ProteccionCsrfMiddleware",
    "apps.usuarios.middleware.ReemisionSesionMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
        # La transacción toma el candado de escritura al empezar: es lo que hace atómico el
        # bloqueo por intentos (RN-2) en SQLite, que no tiene `SELECT ... FOR UPDATE`.
        "OPTIONS": {"transaction_mode": "IMMEDIATE"},
    }
}

# El modelo de usuario se declara desde la primera migración: cambiarlo después es caro.
AUTH_USER_MODEL = "usuarios.Usuario"

# Argon2 primero (RN-1): es el hasher recomendado por Django. HU-046: con los parámetros de
# Django 5.2 (102 400 KiB y 8 carriles) cada inicio de sesión reservaba ~100 MiB; con 8 hilos,
# ~800 MiB. `Argon2Owasp` usa el mínimo recomendado por OWASP (19 MiB, t=2, p=1). Comparte el
# nombre de algoritmo `argon2`, así que verifica los hashes viejos (Argon2 lee los parámetros del
# propio hash) y, al entrar, los reescribe con los nuevos (`must_update`). Por eso no se lista
# también el `Argon2PasswordHasher` de Django: con el mismo algoritmo, el último de la lista
# ganaría la verificación. PBKDF2 se conserva para hashes anteriores.
PASSWORD_HASHERS = [
    "apps.usuarios.hashers.Argon2Owasp",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    # HU-019 RN-2: letras y números.
    {"NAME": "apps.usuarios.validadores.LetrasYNumerosValidator"},
]

LANGUAGE_CODE = "es-co"
TIME_ZONE = "America/Bogota"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- Sesión (HU-001) ---------------------------------------------------------
# RN-3: el token caduca a las 8 horas de inactividad.
SESION_INACTIVIDAD = timedelta(hours=8)
# Margen para reemitir la cookie antes de que el JWT expire (design.md D1).
SESION_MARGEN_REEMISION = timedelta(hours=1)
# Amortiguación de la escritura de `ultimo_uso`: como máximo un UPDATE por minuto.
SESION_AMORTIGUACION_USO = timedelta(seconds=60)
SESION_COOKIE_NOMBRE = "sesion"
# En desarrollo la SPA llega por el proxy de Vite, mismo origen: no hace falta Secure.
SESION_COOKIE_SECURE = True
SESION_COOKIE_SAMESITE = "Lax"
# `Authorization: Bearer` sólo se acepta con DEBUG o si esto es True (configuración de pruebas).
# En producción la única vía de la sesión es la cookie HttpOnly.
SESION_ACEPTAR_BEARER = False

# Nadie puede enmarcar la aplicación (clickjacking).
X_FRAME_OPTIONS = "DENY"

# Publicar `/api/docs` y `/api/openapi.json`. Producción lo apaga (prod.py); lo lee
# `config/api.py` al construir la instancia de Ninja.
API_DOCS_HABILITADOS = True
# Días que se conservan las sesiones revocadas o caducadas antes de purgarlas.
SESION_RETENCION_DIAS = 30

# RN-2: 5 intentos fallidos del mismo correo en 15 minutos bloquean 15 minutos, contados
# desde el 5.º fallo.
INGRESO_MAX_INTENTOS = 5
INGRESO_VENTANA_BLOQUEO = timedelta(minutes=15)
INGRESO_DURACION_BLOQUEO = timedelta(minutes=15)

# RN-1: longitud mínima de la contraseña.
PASSWORD_LONGITUD_MINIMA = 8

# --- Navegación (HU-002) -----------------------------------------------------
# Nombre de la agencia que muestra la barra superior (llega en `GET /api/auth/me`).
# Un solo valor mientras no haya multi-agencia (design.md D3 de hu-002-navegacion).
AGENCIA_NOMBRE = "AMER Seguros"

# --- Exportaciones (HU-025) --------------------------------------------------------------------
# RN-2 (design D6): por encima de este número de filas no se genera el archivo en la petición.
EXPORTAR_LIMITE_SINCRONO = 5000

# --- Notificaciones al cliente (HU-026) --------------------------------------------------------
# Correo: cada entorno fija su backend (dev: consola, test: memoria, prod: SMTP por variables).
DEFAULT_FROM_EMAIL = "AMER Seguros <no-responder@amerseguros.example>"
# Días antes del fin de la póliza en que sale el aviso (design D4).
NOTIFICACIONES_VENTANAS_DIAS = (30, 7)
# CA-4: reintentos tras el primer fallo (4 intentos en total).
NOTIFICACIONES_MAX_REINTENTOS = 3
# HU-046: `POST /api/notificaciones/procesar` intenta como mucho estos envíos; lo demás queda para
# el comando programado `enviar_avisos`, que no tiene tope.
NOTIFICACIONES_LIMITE_POR_PETICION = 25

# --- Estabilidad (HU-046) ----------------------------------------------------------------------
# Peticiones que tardan más quedan en el registro (`amer.peticiones`) con la ruta y la duración.
PETICION_LENTA_SEGUNDOS = 5.0
# El chequeo de salud de Docker llama por HTTP directo al contenedor, sin el proxy TLS.
SECURE_REDIRECT_EXEMPT = [r"^api/salud$"]
# HU-033: días antes del vencimiento de una cuota en que sale el aviso "cobro por vencer".
# Vacío por omisión (sin avisos de cobro) hasta que AMER apruebe el texto y la ventana; se
# activa con la variable `NOTIFICACIONES_VENTANAS_COBRO_DIAS` (p. ej. `5` o `7,2`).
NOTIFICACIONES_VENTANAS_COBRO_DIAS = tuple(
    int(d) for d in os.environ.get("NOTIFICACIONES_VENTANAS_COBRO_DIAS", "").split(",") if d.strip()
)

# --- Liquidación (HU-015 D7) ---------------------------------------------------
# ¿La agencia es responsable de IVA? Si lo es, la aseguradora le practica ReteIVA sobre el IVA de
# la comisión (comisión × %IVA × %ReteIVA). Si no lo es, la ReteIVA es 0. Por defecto, sí.
# AMER_AGENCIA_RESPONSABLE_IVA=0 la apaga.
AGENCIA_RESPONSABLE_IVA = os.environ.get("AMER_AGENCIA_RESPONSABLE_IVA", "1").strip() != "0"

# --- Archivos del expediente (HU-028 D1) ---------------------------------------------------
# RN-2: fuera del repositorio. Por defecto `api/media/` (ignorada por Git); en despliegue,
# AMER_MEDIA_ROOT apunta al volumen de datos. No hay MEDIA_URL pública: la única forma de leer un
# archivo es `GET /api/archivos/{id}/descarga`, que exige sesión.
MEDIA_ROOT = Path(os.environ.get("AMER_MEDIA_ROOT") or BASE_DIR / "media")
