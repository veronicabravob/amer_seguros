# ruff: noqa: F811 - fixtures importadas de test_cartera
"""HU-048: los `DataError` que sólo aparecen en PostgreSQL (SQLite no aplica `max_length` ni
`max_digits`). Se saltan en SQLite; corren con `--ds=config.settings.test_pg`."""

from decimal import Decimal

import pytest
from django.db import DataError, connection, transaction

from apps.clientes.models import Cliente
from apps.importacion import cartera
from apps.importacion.contexto import registrar_origen
from apps.importacion.lector import Fila
from apps.importacion.models import RegistroImportado
from apps.importacion.tests.test_cartera import (  # noqa: F401 (fixtures)
    FILAS_A,
    base,
    correr,
    estado,
    importada,
    libro,
)
from apps.parametros.models import MotivoPoliza
from apps.polizas.models import PagoCobro
from apps.polizas.tests.conftest import (  # noqa: F401 (fixtures)
    crear_aseguradora,
    crear_cliente_poliza,
    crear_poliza,
    crear_ramo,
    hoy_fijo,
    sede_de_caja,
)
from apps.sedes.models import Sede
from config.api import MENSAJE_FUERA_DE_RANGO

pytestmark = [
    pytest.mark.django_db,
    pytest.mark.skipif(
        connection.vendor != "postgresql", reason="SQLite no aplica longitudes ni dígitos"
    ),
]


def test_hu048_pg_el_motor_rechaza_lo_que_no_cabe():
    """Control: sin las defensas de HU-048, esto es lo que llegaba al manejador como 500."""
    with pytest.raises(DataError), transaction.atomic():
        Sede.objects.bulk_create([Sede(nombre="x" * 81, nombre_normalizado="x")])


def test_hu048_pg_ca1_un_data_error_real_responde_422(settings, cliente_api):
    settings.ROOT_URLCONF = "apps.core.tests.api_de_prueba"
    respuesta = cliente_api.post("/api/errores/dato-largo-real", {})
    assert respuesta.status_code == 422
    assert respuesta.json()["mensaje"] == MENSAJE_FUERA_DE_RANGO


def test_hu048_pg_ca5_columnas_normalizadas_que_se_alargan_caben():
    sede = Sede.objects.create(
        nombre="ß" * 80, ciudad="ß" * 80, correo="sede@ejemplo.test", telefono="1", direccion="x"
    )
    cliente = Cliente.objects.create(
        tipo=Cliente.Tipo.PERSONA, tipo_documento="Pasaporte", documento="ß" * 20,
        nombres="ß" * 80, apellidos="ß" * 80, ciudad="ß" * 80,
    )  # fmt: skip
    motivo = MotivoPoliza.objects.create(nombre="ß" * 120, anexo=True)
    assert len(sede.nombre_normalizado) == 80 and len(sede.ciudad_normalizada) == 80
    assert len(cliente.ciudad_normalizada) == 80 and len(cliente.documento_normalizado) == 20
    assert len(motivo.nombre_normalizado) == 120


def test_hu048_pg_ca3_procedencia_con_celdas_largas(crear_poliza):
    poliza = crear_poliza(numero="PG-1")
    origen = Fila(archivo="a" * 400, hoja="h" * 100, numero=2, datos={}, encabezados={})
    registrar_origen("polizas", "I" * 500, origen, poliza, {})
    assert RegistroImportado.objects.get().objeto_id == poliza.pk


@pytest.mark.parametrize("aplicar", [True, False])
def test_hu048_pg_ca2_un_desborde_real_en_una_poliza_no_revierte_las_demas(
    base, usuario, tmp_path, monkeypatch, aplicar
):
    """El pago de B no cabe en `numeric(14, 2)`: PostgreSQL lanza DataError dentro de su
    *savepoint*; A se ajusta igual y la corrida (también la simulación) termina."""
    a, b, _c = base
    original = cartera._registrar_pago

    def registrar(poliza, usuario, valor):
        if poliza.pk == b.pk:
            return PagoCobro.objects.create(
                poliza=poliza, valor=Decimal("1e15"), fecha=poliza.fecha_inicio,
                referencia=cartera.REFERENCIA, recibido_por=PagoCobro.RecibidoPor.SIN_DATO,
                medio=PagoCobro.Medio.OTRO,
            )  # fmt: skip
        return original(poliza, usuario, valor)

    monkeypatch.setattr(cartera, "_registrar_pago", registrar)
    b_antes = estado(b)
    r = correr(libro(tmp_path, FILAS_A), usuario, aplicar=aplicar)

    assert r.contadores["pólizas con error (sin cambios)"] == 1
    assert estado(b) == b_antes
    if aplicar:
        assert r.contadores["listadas ajustadas"] == 1
        assert PagoCobro.objects.filter(poliza=a).exists()
