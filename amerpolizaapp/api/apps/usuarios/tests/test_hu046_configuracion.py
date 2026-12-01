"""HU-046 — tiempos límite de la base de datos, S3 y correo, registro y hasher de contraseñas."""

import importlib
import sys
from pathlib import Path

import pytest
from django.contrib.auth.hashers import Argon2PasswordHasher, identify_hasher

from apps.usuarios.hashers import Argon2Owasp
from config.settings.bd import VARIABLES_TIEMPOS, configuracion_bd, opciones_postgres

from .test_configuracion import _VARIABLES_BD, CLAVE

BASE = Path("/srv/api")
PG = {
    "DJANGO_DB_ENGINE": "django.db.backends.postgresql",
    "DJANGO_DB_NAME": "amer",
    "DJANGO_DB_USER": "amer_app",
    "DJANGO_DB_PASSWORD": "secreto",
    "DJANGO_DB_HOST": "db.interna",
}
OPCIONES_POR_OMISION = {
    "keepalives": 1,
    "connect_timeout": 5,
    "keepalives_idle": 30,
    "keepalives_interval": 10,
    "keepalives_count": 3,
    "options": "-c statement_timeout=30s -c lock_timeout=10s "
    "-c idle_in_transaction_session_timeout=60s",
}


# --- CA-1 base de datos -------------------------------------------------------------------


def test_hu046_postgres_trae_tiempos_limite_y_chequeo_de_conexion_por_omision():
    config = configuracion_bd(PG, BASE)

    assert config["OPTIONS"] == OPCIONES_POR_OMISION
    assert config["CONN_HEALTH_CHECKS"] is True
    assert config["CONN_MAX_AGE"] == 60


def test_hu046_los_tiempos_se_cambian_por_variables_y_cero_los_desactiva():
    config = configuracion_bd(
        {
            **PG,
            "DJANGO_DB_CONNECT_TIMEOUT": "10",
            "DJANGO_DB_KEEPALIVES_IDLE": "60",
            "DJANGO_DB_STATEMENT_TIMEOUT": "0",
            "DJANGO_DB_LOCK_TIMEOUT": "5s",
            "DJANGO_DB_IDLE_TX_TIMEOUT": "2min",
        },
        BASE,
    )

    assert config["OPTIONS"]["connect_timeout"] == 10
    assert config["OPTIONS"]["keepalives_idle"] == 60
    assert config["OPTIONS"]["options"] == (
        "-c statement_timeout=0 -c lock_timeout=5s -c idle_in_transaction_session_timeout=2min"
    )


def test_hu046_una_variable_vacia_toma_el_valor_por_omision():
    config = configuracion_bd({**PG, "DJANGO_DB_STATEMENT_TIMEOUT": " "}, BASE)

    assert config["OPTIONS"] == OPCIONES_POR_OMISION


def test_hu046_lo_que_trae_database_url_manda_y_se_combina():
    config = configuracion_bd(
        {
            "DATABASE_URL": "postgres://u:c@h:5432/amer?sslmode=require&connect_timeout=15"
            "&options=-c%20statement_timeout%3D0"
        },
        BASE,
    )

    opciones = config["OPTIONS"]
    assert opciones["sslmode"] == "require"
    assert opciones["connect_timeout"] == "15"
    assert opciones["keepalives_idle"] == 30
    assert opciones["options"] == (
        "-c lock_timeout=10s -c idle_in_transaction_session_timeout=60s -c statement_timeout=0"
    )


def test_hu046_opciones_postgres_sin_url():
    assert opciones_postgres({}) == OPCIONES_POR_OMISION


def test_hu046_sqlite_no_recibe_opciones_de_postgres():
    config = configuracion_bd({"DJANGO_DB_STATEMENT_TIMEOUT": "5s"}, BASE)

    assert config["OPTIONS"] == {"transaction_mode": "IMMEDIATE"}
    assert "CONN_HEALTH_CHECKS" not in config


# --- prod.py: correo, S3, registro --------------------------------------------------------


def _prod(monkeypatch, **entorno):
    for nombre in (*_VARIABLES_BD, *VARIABLES_TIEMPOS):
        monkeypatch.delenv(nombre, raising=False)
    for nombre in (
        "DJANGO_EMAIL_TIMEOUT",
        "AWS_STORAGE_BUCKET_NAME",
        "AWS_S3_CONNECT_TIMEOUT",
        "AWS_S3_READ_TIMEOUT",
        "AWS_S3_MAX_INTENTOS",
        "NOTIFICACIONES_LIMITE_POR_PETICION",
        "AMER_PETICION_LENTA_SEGUNDOS",
    ):
        monkeypatch.delenv(nombre, raising=False)
    monkeypatch.setenv("DJANGO_SECRET_KEY", CLAVE)
    for nombre, valor in entorno.items():
        monkeypatch.setenv(nombre, valor)
    sys.modules.pop("config.settings.prod", None)
    return importlib.import_module("config.settings.prod")


def test_hu046_prod_correo_con_10_segundos_y_tope_por_peticion(monkeypatch):
    prod = _prod(monkeypatch)

    assert prod.EMAIL_TIMEOUT == 10
    assert prod.NOTIFICACIONES_LIMITE_POR_PETICION == 25
    assert prod.PETICION_LENTA_SEGUNDOS == 5.0

    prod = _prod(
        monkeypatch,
        NOTIFICACIONES_LIMITE_POR_PETICION="5",
        AMER_PETICION_LENTA_SEGUNDOS="2.5",
    )
    assert prod.NOTIFICACIONES_LIMITE_POR_PETICION == 5
    assert prod.PETICION_LENTA_SEGUNDOS == 2.5


def test_hu046_prod_s3_con_tiempos_limite(monkeypatch):
    prod = _prod(monkeypatch, AWS_STORAGE_BUCKET_NAME="bucket-de-prueba")

    config = prod.AWS_S3_CLIENT_CONFIG
    assert config.connect_timeout == 5
    assert config.read_timeout == 20
    assert config.retries == {"max_attempts": 2}


def test_hu046_prod_registra_los_500_y_las_peticiones_lentas_en_consola(monkeypatch):
    prod = _prod(monkeypatch)

    loggers = prod.LOGGING["loggers"]
    assert loggers["django.request"]["handlers"] == ["consola"]
    assert loggers["django.request"]["level"] == "WARNING"
    assert loggers["amer.peticiones"]["handlers"] == ["consola"]


def test_hu046_salud_no_redirige_a_https():
    from django.conf import settings

    assert r"^api/salud$" in settings.SECURE_REDIRECT_EXEMPT


# --- CA-5 Argon2 con los parámetros de OWASP ----------------------------------------------


def test_hu046_el_hasher_por_omision_usa_19_mib_y_un_carril():
    from django.contrib.auth.hashers import get_hasher

    hasher = get_hasher()
    assert isinstance(hasher, Argon2Owasp)
    assert (hasher.memory_cost, hasher.parallelism, hasher.time_cost) == (19456, 1, 2)
    datos = hasher.decode(hasher.encode("Clave2026x", hasher.salt()))
    assert (datos["memory_cost"], datos["parallelism"]) == (19456, 1)


def test_hu046_contrasena_con_el_hash_anterior_entra_y_se_actualiza(crear_usuario, cliente_api):
    usuario = crear_usuario(correo="hash.viejo@amerseguros.com")
    viejo = Argon2PasswordHasher()
    usuario.password = viejo.encode("Amer2026*demo", viejo.salt())
    usuario.save(update_fields=["password"])
    assert viejo.decode(usuario.password)["memory_cost"] == 102400

    respuesta = cliente_api.post(
        "/api/auth/login", {"correo": usuario.correo, "password": "Amer2026*demo"}
    )

    assert respuesta.status_code == 200, respuesta.content
    usuario.refresh_from_db()
    hasher = identify_hasher(usuario.password)
    assert isinstance(hasher, Argon2Owasp)
    assert hasher.decode(usuario.password)["memory_cost"] == 19456
    assert usuario.check_password("Amer2026*demo")


@pytest.mark.django_db
def test_hu046_un_hash_pbkdf2_anterior_tambien_se_verifica():
    from django.contrib.auth.hashers import PBKDF2PasswordHasher, check_password

    pbkdf2 = PBKDF2PasswordHasher()
    assert check_password("Clave2026x", pbkdf2.encode("Clave2026x", pbkdf2.salt()))
