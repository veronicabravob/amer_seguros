"""HU-046 — `posibles_duplicados` filtra en SQL en lugar de cargar todos los clientes."""

from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.clientes.services import posibles_duplicados


def _ids(resultado):
    return [r["id"] for r in resultado]


def test_hu046_telefono_con_separadores_sigue_coincidiendo(crear_cliente):
    ana = crear_cliente(telefono="(311) 000-0001")
    crear_cliente(telefono="311 999 0001")

    assert _ids(posibles_duplicados(telefono="+57 311 000 0001")) == [ana.pk]


def test_hu046_nombre_con_sigla_y_puntuacion_sigue_coincidiendo(crear_cliente):
    acme = crear_cliente(tipo="Empresa", razon_social="Acme Demo S.A.S.", documento="900123456")

    r = posibles_duplicados(razon_social="- ACME DEMO SAS")

    assert _ids(r) == [acme.pk]
    assert r[0]["motivos"] == ["Mismo nombre"]


def test_hu046_la_consulta_filtra_en_la_base(crear_cliente):
    crear_cliente(nombres="Ana María", apellidos="Prueba", correo="ana@ejemplo.test")
    for n in range(5):
        crear_cliente(nombres=f"Otra{n} Persona", apellidos="Distinta")

    with CaptureQueriesContext(connection) as consultas:
        r = posibles_duplicados(nombres="Ana Maria", apellidos="Prueba")

    assert len(r) == 1
    sql = " ".join(c["sql"] for c in consultas.captured_queries).lower()
    assert "nombre_normalizado" in sql and "like" in sql
