"""Configuración de producción (cambio hu-001-correcciones-seguridad)."""

import importlib
import sys

import pytest

CLAVE = "clave-de-produccion-con-al-menos-32-bytes-ok"


_VARIABLES_BD = (
    "DATABASE_URL",
    "DJANGO_DB_ENGINE",
    "DJANGO_DB_NAME",
    "DJANGO_DB_USER",
    "DJANGO_DB_PASSWORD",
    "DJANGO_DB_HOST",
    "DJANGO_DB_PORT",
    "DJANGO_DB_CONN_MAX_AGE",
    # HU-046: tiempos límite de PostgreSQL.
    "DJANGO_DB_CONNECT_TIMEOUT",
    "DJANGO_DB_KEEPALIVES_IDLE",
    "DJANGO_DB_KEEPALIVES_INTERVAL",
    "DJANGO_DB_KEEPALIVES_COUNT",
    "DJANGO_DB_STATEMENT_TIMEOUT",
    "DJANGO_DB_LOCK_TIMEOUT",
    "DJANGO_DB_IDLE_TX_TIMEOUT",
)


def _cargar_prod(monkeypatch, **entorno):
    # Las variables de BD del proceso (p. ej. al correr la suite contra PostgreSQL) no se
    # filtran a estas pruebas: cada una fija sólo las suyas.
    for nombre in _VARIABLES_BD:
        monkeypatch.delenv(nombre, raising=False)
    monkeypatch.delenv("DJANGO_COOKIES_SEGURAS", raising=False)
    monkeypatch.setenv("DJANGO_SECRET_KEY", CLAVE)
    monkeypatch.setenv("DJANGO_ALLOWED_HOSTS", "polizas.amerseguros.com")
    for nombre, valor in entorno.items():
        monkeypatch.setenv(nombre, valor)
    sys.modules.pop("config.settings.prod", None)
    return importlib.import_module("config.settings.prod")


def test_prod_confia_en_el_https_del_proxy(monkeypatch):
    prod = _cargar_prod(monkeypatch)

    assert prod.SECURE_PROXY_SSL_HEADER == ("HTTP_X_FORWARDED_PROTO", "https")
    assert prod.SECURE_SSL_REDIRECT is True
    assert prod.SECURE_HSTS_PRELOAD is True


def test_prod_marca_las_cookies_como_seguras_por_omision(monkeypatch):
    prod = _cargar_prod(monkeypatch)

    assert prod.SESION_COOKIE_SECURE is True
    assert prod.SESSION_COOKIE_SECURE is True
    assert prod.CSRF_COOKIE_SECURE is True


def test_prod_permite_cookies_sin_secure_solo_si_se_pide_explicitamente(monkeypatch):
    # Transitorio: acceso por HTTP (sin dominio ni TLS) hasta tener HTTPS.
    prod = _cargar_prod(monkeypatch, DJANGO_COOKIES_SEGURAS="0")

    assert prod.SESION_COOKIE_SECURE is False
    assert prod.SESSION_COOKIE_SECURE is False
    assert prod.CSRF_COOKIE_SECURE is False


def test_prod_prohibe_enmarcar_la_aplicacion(monkeypatch):
    prod = _cargar_prod(monkeypatch)

    assert prod.X_FRAME_OPTIONS == "DENY"
    assert "django.middleware.clickjacking.XFrameOptionsMiddleware" in prod.MIDDLEWARE


def test_prod_registra_en_consola(monkeypatch):
    prod = _cargar_prod(monkeypatch)

    assert "consola" in prod.LOGGING["handlers"]
    assert prod.LOGGING["root"]["handlers"] == ["consola"]


def test_prod_lee_la_base_de_datos_del_entorno(monkeypatch):
    prod = _cargar_prod(
        monkeypatch,
        DJANGO_DB_ENGINE="django.db.backends.postgresql",
        DJANGO_DB_NAME="amer",
        DJANGO_DB_USER="amer_app",
        DJANGO_DB_PASSWORD="secreto",
        DJANGO_DB_HOST="db.interna",
        DJANGO_DB_PORT="5432",
    )

    base = prod.DATABASES["default"]
    assert base["ENGINE"] == "django.db.backends.postgresql"
    assert (base["NAME"], base["USER"], base["HOST"], base["PORT"]) == (
        "amer",
        "amer_app",
        "db.interna",
        "5432",
    )


def test_prod_sin_variables_de_bd_usa_sqlite(monkeypatch):
    prod = _cargar_prod(monkeypatch)

    assert prod.DATABASES["default"]["ENGINE"] == "django.db.backends.sqlite3"
    assert prod.DATABASES["default"]["OPTIONS"] == {"transaction_mode": "IMMEDIATE"}


def test_prod_lee_database_url(monkeypatch):
    prod = _cargar_prod(
        monkeypatch,
        DATABASE_URL="postgres://amer_app:cl%40ve@db.interna:5433/amer?sslmode=require",
        DJANGO_DB_ENGINE="django.db.backends.sqlite3",  # DATABASE_URL tiene prioridad
        DJANGO_DB_CONN_MAX_AGE="0",
    )

    base = prod.DATABASES["default"]
    assert base == {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": "amer",
        "USER": "amer_app",
        "PASSWORD": "cl@ve",
        "HOST": "db.interna",
        "PORT": "5433",
        # HU-046: los tiempos límite por omisión, más lo que trae la URL.
        "OPTIONS": {
            "keepalives": 1,
            "connect_timeout": 5,
            "keepalives_idle": 30,
            "keepalives_interval": 10,
            "keepalives_count": 3,
            "options": "-c statement_timeout=30s -c lock_timeout=10s "
            "-c idle_in_transaction_session_timeout=60s",
            "sslmode": "require",
        },
        "CONN_MAX_AGE": 0,
        "CONN_HEALTH_CHECKS": True,
    }


def test_database_url_de_sqlite_conserva_el_modo_immediate():
    from config.settings.bd import desde_url

    assert desde_url("sqlite:///db.prod.sqlite3") == {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": "db.prod.sqlite3",
        "OPTIONS": {"transaction_mode": "IMMEDIATE"},
    }
    assert desde_url("sqlite:////srv/amer/db.sqlite3")["NAME"] == "/srv/amer/db.sqlite3"


def test_database_url_con_esquema_desconocido_falla():
    from config.settings.bd import desde_url

    with pytest.raises(ValueError):
        desde_url("mysql://u:c@h/amer")


def test_prod_no_acepta_bearer_ni_publica_la_documentacion(monkeypatch):
    prod = _cargar_prod(monkeypatch)

    assert prod.SESION_ACEPTAR_BEARER is False
    assert prod.API_DOCS_HABILITADOS is False


def test_prod_exige_la_clave_secreta(monkeypatch):
    monkeypatch.setenv("DJANGO_SECRET_KEY", "")
    sys.modules.pop("config.settings.prod", None)

    with pytest.raises(RuntimeError):
        importlib.import_module("config.settings.prod")
