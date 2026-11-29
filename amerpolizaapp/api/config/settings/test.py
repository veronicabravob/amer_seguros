"""Entorno de pruebas."""

import tempfile
from pathlib import Path

from .base import *  # noqa: F403

DEBUG = False
ALLOWED_HOSTS = ["testserver", "localhost", "127.0.0.1"]

# HS256 pide al menos 32 bytes de clave (RFC 7518).
SECRET_KEY = "clave-de-pruebas-con-al-menos-32-bytes"  # noqa: S105

SESION_COOKIE_SECURE = False

# HU-026: el correo de las pruebas queda en memoria (`django.core.mail.outbox`).
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
# HU-033: sin avisos de cobro salvo en las pruebas que los activan (`settings` de pytest-django).
NOTIFICACIONES_VENTANAS_COBRO_DIAS = ()
# Las pruebas de integración se autentican también con `Authorization: Bearer`.
SESION_ACEPTAR_BEARER = True

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
        "OPTIONS": {"transaction_mode": "IMMEDIATE"},
    }
}

# HU-028: las pruebas nunca escriben archivos en el repositorio (cada prueba de archivos usa
# además su propia carpeta temporal).
MEDIA_ROOT = Path(tempfile.mkdtemp(prefix="amer-media-pruebas-"))
