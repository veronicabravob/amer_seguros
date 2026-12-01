"""HU-046 — estabilidad del backend: salud, registro, consecutivos y lotes fuera de transacción."""

import logging
import re

import pytest
from django.db import connection, transaction

from apps.core import consecutivos, lotes
from apps.core.models import Contador
from apps.usuarios.models import Usuario
from config import chequeo_salud

# --- CA-6 chequeo de salud ----------------------------------------------------------------


def test_hu046_salud_responde_200_sin_sesion_ni_datos(cliente_api, db):
    respuesta = cliente_api.get("/api/salud")

    assert respuesta.status_code == 200
    assert respuesta.json() == {"estado": "ok"}
    assert respuesta["Cache-Control"] == "no-store"


def test_hu046_salud_responde_503_si_la_base_no_contesta(cliente_api, db, monkeypatch):
    class BaseCaida:
        def cursor(self):
            raise OSError("sin conexión")

    monkeypatch.setattr("apps.core.salud.connection", BaseCaida())

    respuesta = cliente_api.get("/api/salud")

    assert respuesta.status_code == 503
    assert respuesta.json() == {"estado": "sin_base_de_datos"}


def test_hu046_salud_solo_admite_lectura(cliente_api, db):
    assert cliente_api.post("/api/salud", {}).status_code in (403, 405)


@pytest.mark.parametrize(
    ("valor", "host"),
    [
        ("polizas.amerseguros.com,127.0.0.1", "polizas.amerseguros.com"),
        (".amerseguros.com", "amerseguros.com"),
        ("*", "localhost"),
        ("", "localhost"),
        (None, "localhost"),
    ],
)
def test_hu046_chequeo_de_docker_usa_un_host_permitido(valor, host):
    assert chequeo_salud.host_permitido(valor) == host


def test_hu046_chequeo_de_docker_falla_si_el_api_no_responde(monkeypatch):
    monkeypatch.setattr(chequeo_salud, "URL", "http://127.0.0.1:9/api/salud")
    monkeypatch.setattr(chequeo_salud, "TIEMPO_LIMITE", 1)

    assert chequeo_salud.main() == 1


# --- CA-8 registro ------------------------------------------------------------------------


@pytest.fixture
def reloj_lento(monkeypatch):
    """Cada lectura del reloj del middleware avanza 6 s (en Windows `monotonic` va de a 15 ms)."""
    lecturas = iter(range(0, 6_000_000, 6))

    class Reloj:
        @staticmethod
        def monotonic():
            return float(next(lecturas))

    monkeypatch.setattr("apps.core.middleware.time", Reloj)


def test_hu046_peticion_lenta_queda_en_el_registro_sin_la_consulta(
    cliente_api, db, reloj_lento, caplog
):

    with caplog.at_level(logging.WARNING, logger="amer.peticiones"):
        cliente_api.get("/api/salud?documento=52111222")

    [registro] = [r for r in caplog.records if r.name == "amer.peticiones"]
    mensaje = registro.getMessage()
    assert mensaje == "Petición lenta: GET /api/salud → 200 en 6.0 s"
    assert "52111222" not in mensaje


def test_hu046_peticion_lenta_registra_la_ruta_declarada_sin_identificadores(
    cliente_admin, reloj_lento, caplog
):

    with caplog.at_level(logging.WARNING, logger="amer.peticiones"):
        cliente_admin.get("/api/clientes/987654")

    mensajes = [r.getMessage() for r in caplog.records if r.name == "amer.peticiones"]
    assert any(re.search(r"/api/clientes/<[a-z:]*cliente_id>", m) for m in mensajes), mensajes
    assert not any("987654" in m for m in mensajes)


def test_hu046_peticion_rapida_no_se_registra(cliente_api, db, caplog):
    with caplog.at_level(logging.WARNING, logger="amer.peticiones"):
        cliente_api.get("/api/salud")

    assert not [r for r in caplog.records if r.name == "amer.peticiones"]


def test_hu046_un_500_queda_en_el_registro_con_su_traza(cliente_api, db, settings, caplog):
    settings.ROOT_URLCONF = "apps.core.tests.api_de_prueba"

    with caplog.at_level(logging.ERROR):
        respuesta = cliente_api.get("/api/errores/interno")

    assert respuesta.status_code == 500
    con_traza = [r for r in caplog.records if r.exc_info and r.levelno >= logging.ERROR]
    assert con_traza
    assert "se rompió" in str(con_traza[0].exc_info[1])


# --- CA-7 consecutivos globales -----------------------------------------------------------


@pytest.mark.django_db
def test_hu046_consecutivo_avanza_y_respeta_lo_que_ya_hay_en_la_tabla(crear_usuario):
    crear_usuario(correo="uno@amerseguros.com")
    # La tabla de usuarios hace de serie de prueba: su `id` ya tiene datos.
    maximo = Usuario.objects.order_by("-id").first().pk

    with transaction.atomic():
        primero = consecutivos.siguiente("prueba.usuarios", Usuario, "id")
        segundo = consecutivos.siguiente("prueba.usuarios", Usuario, "id")

    assert (primero, segundo) == (maximo + 1, maximo + 2)
    assert Contador.objects.get(clave="prueba.usuarios").ultimo == maximo + 2


@pytest.mark.django_db
def test_hu046_consecutivo_exige_una_transaccion(monkeypatch):
    class SinTransaccion:
        in_atomic_block = False

    monkeypatch.setattr(consecutivos.transaction, "get_connection", lambda: SinTransaccion())

    with pytest.raises(RuntimeError):
        consecutivos.siguiente("prueba", Usuario, "id")


# --- CA-2 trabajo después de confirmar el registro del lote -------------------------------


@pytest.fixture
def accion_de_prueba(usuario_admin):
    eventos = []

    def ejecutar(usuario, registro, lote):
        eventos.append(("ejecutar", len(connection.atomic_blocks)))

        def despues():
            eventos.append(("despues", len(connection.atomic_blocks)))
            if registro.correo.startswith("falla"):
                from apps.core.excepciones import ReglaDeNegocio

                raise ReglaDeNegocio("no_salio", "No salió")

        return despues

    class Contexto:
        def __enter__(self):
            eventos.append(("abrir", None))

        def __exit__(self, *exc):
            eventos.append(("cerrar", None))

    lotes.registrar(
        lotes.AccionMasiva(
            modulo="usuarios_prueba",
            clave="probar",
            etiqueta="Probar",
            permiso="usuarios.gestionar",
            consulta=lambda usuario: Usuario.objects.all(),
            ejecutar=ejecutar,
            contexto=Contexto,
        )
    )
    yield eventos
    lotes.quitar("usuarios_prueba", "probar")


def test_hu046_lote_llama_el_trabajo_posterior_fuera_de_la_transaccion_del_registro(
    accion_de_prueba, usuario_admin, crear_usuario
):
    otro = crear_usuario(correo="falla@amerseguros.com")
    nivel = len(connection.atomic_blocks)

    resultado = lotes.ejecutar_lote(
        usuario_admin, "usuarios_prueba", "probar", [usuario_admin.pk, otro.pk]
    )

    assert resultado["resultados"] == [
        {"id": usuario_admin.pk, "ok": True, "motivo": None},
        {"id": otro.pk, "ok": False, "motivo": "No salió"},
    ]
    assert accion_de_prueba[0] == ("abrir", None)
    assert accion_de_prueba[-1] == ("cerrar", None)
    assert ("ejecutar", nivel + 1) in accion_de_prueba
    assert [e for e in accion_de_prueba if e[0] == "despues"] == [("despues", nivel)] * 2
