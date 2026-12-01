"""HU-046 — límites de la vigencia y del plan de cuotas (fechas absurdas, datos inventados)."""

from datetime import date

import pytest
from django.core.exceptions import ValidationError
from django.db import transaction
from pydantic import ValidationError as ErrorDeEsquema

from apps.polizas import cuotas, vigencia
from apps.polizas.models import Poliza
from apps.polizas.schemas import PolizaIn

P = Poliza.Periodicidad


ANIO = vigencia.MENSAJE_ANIO_FUERA_DE_RANGO


@pytest.mark.parametrize(
    ("inicio", "fin", "errores"),
    [
        (date(2026, 1, 1), date(2027, 1, 1), {}),
        (date(2026, 1, 1), date(2036, 1, 1), {}),  # justo 10 años
        (
            date(2026, 1, 1),
            date(2036, 1, 2),
            {"fecha_fin": vigencia.MENSAJE_VIGENCIA_DEMASIADO_LARGA},
        ),
        (date(2026, 1, 1), date(9999, 1, 1), {"fecha_fin": ANIO}),
        (date(226, 1, 1), date(2027, 1, 1), {"fecha_inicio": ANIO}),
        (date(1999, 12, 31), date(2000, 6, 1), {"fecha_inicio": ANIO}),
        (date(2100, 1, 1), date(2100, 12, 31), {}),
        (date(2027, 1, 1), date(2026, 1, 1), {}),  # fin antes del inicio: lo decide `clean()`
    ],
)
def test_hu046_errores_de_fechas(inicio, fin, errores):
    assert vigencia.errores_de_fechas(inicio, fin) == errores


def test_hu046_la_expedicion_tambien_tiene_rango():
    assert vigencia.errores_de_fechas(date(2026, 1, 1), date(2027, 1, 1), date(1900, 1, 1)) == {
        "fecha_expedicion": vigencia.MENSAJE_ANIO_FUERA_DE_RANGO
    }


def test_hu046_clean_rechaza_una_vigencia_de_decadas(crear_poliza):
    poliza = crear_poliza()
    poliza.fecha_fin = date(2226, 1, 1)

    with pytest.raises(ValidationError) as error:
        poliza.clean()

    assert error.value.message_dict == {"fecha_fin": [vigencia.MENSAJE_ANIO_FUERA_DE_RANGO]}


def test_hu046_clean_rechaza_mas_de_diez_anios(crear_poliza):
    poliza = crear_poliza()
    poliza.fecha_inicio, poliza.fecha_fin = date(2026, 1, 1), date(2040, 1, 1)
    poliza.fecha_expedicion = date(2025, 12, 20)

    with pytest.raises(ValidationError) as error:
        poliza.clean()

    assert error.value.message_dict == {"fecha_fin": [vigencia.MENSAJE_VIGENCIA_DEMASIADO_LARGA]}


def test_hu046_el_fin_antes_del_inicio_conserva_su_mensaje(crear_poliza):
    poliza = crear_poliza()
    poliza.fecha_inicio, poliza.fecha_fin = date(2026, 6, 1), date(2026, 1, 1)

    with pytest.raises(ValidationError) as error:
        poliza.clean()

    assert "posterior al inicio" in error.value.message_dict["fecha_fin"][0]


def test_hu046_el_esquema_de_entrada_rechaza_un_anio_absurdo():
    with pytest.raises(ErrorDeEsquema) as error:
        PolizaIn(fecha_inicio="2026-01-01", fecha_fin="2226-01-01")

    assert vigencia.MENSAJE_ANIO_FUERA_DE_RANGO in str(error.value)
    assert PolizaIn(fecha_inicio="2026-01-01", fecha_fin="2027-01-01").fecha_fin == date(2027, 1, 1)


def test_hu046_crear_poliza_por_api_con_anio_absurdo_responde_422(cliente_admin):
    r = cliente_admin.post(
        "/api/polizas", {"fecha_inicio": "2026-01-01", "fecha_fin": "9999-12-31"}
    )

    assert r.status_code == 422


@pytest.mark.parametrize(
    ("periodicidad", "inicio", "fin", "esperado"),
    [
        (P.MENSUAL, date(2026, 1, 1), date(2027, 1, 1), 12),
        (P.MENSUAL, date(2026, 1, 1), date(2036, 1, 1), 120),
        (P.MENSUAL, date(2026, 1, 1), date(9999, 1, 1), cuotas.MAX_CUOTAS),
        (P.ANUAL, date(2026, 1, 1), date(9999, 1, 1), cuotas.MAX_CUOTAS),
        (P.UNICA, date(2026, 1, 1), date(9999, 1, 1), 1),
    ],
)
def test_hu046_el_plan_nunca_pasa_del_tope(periodicidad, inicio, fin, esperado):
    assert cuotas.numero_de_cuotas(periodicidad, inicio, fin) == esperado
    assert len(cuotas.fechas_de_vencimiento(periodicidad, inicio, fin)) == esperado


def test_hu046_asegurar_dentro_y_fuera_de_una_transaccion(crear_poliza):
    poliza = crear_poliza(periodicidad=P.MENSUAL)

    cuotas.asegurar(poliza)
    creadas = poliza.cuotas.count()
    with transaction.atomic():
        segundo = cuotas.asegurar(poliza)

    assert creadas > 1
    assert poliza.cuotas.count() == creadas
    assert segundo.pagos_aplicados == 0
