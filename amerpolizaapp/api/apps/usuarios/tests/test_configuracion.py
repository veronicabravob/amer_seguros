"""Configuración de producción (cambio hu-001-correcciones-seguridad)."""

import importlib
import sys

import pytest

CLAVE = "clave-de-produccion-con-al-menos-32-bytes-ok"


def _cargar_prod(monkeypatch, **entorno):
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
    for nombre in ("DJANGO_DB_ENGINE", "DJANGO_DB_NAME"):
        monkeypatch.delenv(nombre, raising=False)

    prod = _cargar_prod(monkeypatch)

    assert prod.DATABASES["default"]["ENGINE"] == "django.db.backends.sqlite3"
    assert prod.DATABASES["default"]["OPTIONS"] == {"transaction_mode": "IMMEDIATE"}


def test_prod_no_acepta_bearer_ni_publica_la_documentacion(monkeypatch):
    prod = _cargar_prod(monkeypatch)

    assert prod.SESION_ACEPTAR_BEARER is False
    assert prod.API_DOCS_HABILITADOS is False


def test_prod_exige_la_clave_secreta(monkeypatch):
    monkeypatch.setenv("DJANGO_SECRET_KEY", "")
    sys.modules.pop("config.settings.prod", None)

    with pytest.raises(RuntimeError):
        importlib.import_module("config.settings.prod")
