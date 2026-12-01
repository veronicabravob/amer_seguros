# ruff: noqa: F811 - fixtures importadas de test_cartera y test_comando
"""HU-048: la importación no se cae (ni revierte todo) por una celda fuera de rango.

Libros sintéticos con datos inventados, como el resto de las pruebas de la importación.
"""

import re
from decimal import Decimal

import openpyxl
import pytest
from django.core.exceptions import ValidationError
from django.db import DataError

from apps.core.limites import MAXIMO_CUOTAS_POLIZA
from apps.importacion import cartera
from apps.importacion import valores as v
from apps.importacion.contexto import clave_de_origen, objeto_de_origen, registrar_origen
from apps.importacion.lector import Fila
from apps.importacion.models import RegistroImportado
from apps.importacion.tests.test_cartera import (  # noqa: F401 (fixtures)
    FILAS_A,
    base,
    correr,
    estado,
    fila,
    importada,
    libro,
    motivos,
)
from apps.importacion.tests.test_comando import (  # noqa: F401
    _carpeta_basica,
    _importar,
    admin,
    reportes,
)
from apps.parametros.models import MotivoPoliza
from apps.polizas.models import PagoCobro, Poliza
from apps.polizas.tests.conftest import sede_de_caja  # noqa: F401

from . import fabrica as f

# --- CA-2: valores de dinero ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("celda", "esperado"),
    [
        ("999999999999.99", Decimal("999999999999.99")),
        (999999999999.99, Decimal("999999999999.99")),
        ("1.234.567,891", Decimal("1234567.89")),
        (None, None),
    ],
)
def test_hu048_ca2_dinero_dentro_del_rango(celda, esperado):
    assert v.dinero(celda) == esperado


@pytest.mark.parametrize(
    ("celda", "motivo"),
    [
        ("1000000000000", v.MENSAJE_DINERO_MAXIMO),  # 13 dígitos enteros: no cabe en (14, 2)
        (1e20, v.MENSAJE_DINERO_MAXIMO),
        (1e40, v.MENSAJE_DINERO_MAXIMO),  # el `quantize` desborda: antes, InvalidOperation
        (Decimal("1E+40"), v.MENSAJE_DINERO_MAXIMO),
        (float("nan"), "No es un número"),
        (float("inf"), "No es un número"),
        ("-5", "El valor no puede ser negativo"),
    ],
)
def test_hu048_ca2_dinero_fuera_de_rango_es_valor_invalido(celda, motivo):
    with pytest.raises(v.ValorInvalido, match=re.escape(motivo)):
        v.dinero(celda)


@pytest.mark.parametrize("celda", [float("nan"), float("inf")])
def test_hu048_ca2_porcentaje_no_numerico(celda):
    with pytest.raises(v.ValorInvalido):
        v.porcentaje(celda)


# --- CA-2: cartera ----------------------------------------------------------------------------


def test_hu048_ca2_numero_de_pago_con_demasiados_digitos_no_es_valido():
    assert cartera._numero_de_pago("1/9999999999") is None
    assert cartera._numero_de_pago("1/999999999") == (1, 999999999)


def test_hu048_ca2_mas_cuotas_que_el_maximo_es_error(importada, usuario, tmp_path, hoy_fijo):
    poliza = importada("N-1")
    antes = estado(poliza)
    texto = f"1/{MAXIMO_CUOTAS_POLIZA + 1}"
    r = correr(libro(tmp_path, [fila(1, "N-1", texto, 1000)]), usuario)
    assert estado(poliza) == antes
    assert any(f"supera el máximo ({MAXIMO_CUOTAS_POLIZA})" in m for m in motivos(r))
    assert not PagoCobro.objects.exists()


def test_hu048_ca2_saldo_de_mas_de_14_digitos_se_reporta_y_el_resto_sigue(base, usuario, tmp_path):
    a, _b, _c = base
    malas = [fila(1, "B-200", "1/1", "1000000000000")]
    r = correr(libro(tmp_path, [*FILAS_A, *malas]), usuario)
    assert any(v.MENSAJE_DINERO_MAXIMO in m for m in motivos(r))
    assert r.contadores["listadas ajustadas"] == 1  # A se ajusta igual
    assert PagoCobro.objects.filter(poliza=a).exists()


@pytest.mark.parametrize("aplicar", [True, False])
@pytest.mark.parametrize(
    "error",
    [DataError("numeric field overflow"), ValidationError({"valor": ["Valor no válido"]})],
)
def test_hu048_ca2_una_poliza_que_no_se_puede_guardar_no_revierte_las_demas(
    base, usuario, tmp_path, monkeypatch, error, aplicar
):
    """Cada póliza va en su *savepoint*: la que falla queda reportada y sin cambios; las demás se
    ajustan (también en la simulación, que antes se caía entera en PostgreSQL)."""
    a, b, _c = base
    original = cartera._registrar_pago
    b_antes = estado(b)

    def registrar(poliza, usuario, valor):
        if poliza.pk == b.pk:
            raise error
        return original(poliza, usuario, valor)

    monkeypatch.setattr(cartera, "_registrar_pago", registrar)
    r = correr(libro(tmp_path, FILAS_A), usuario, aplicar=aplicar)

    assert r.contadores["pólizas con error (sin cambios)"] == 1
    assert "no listadas marcadas como pagadas" not in r.contadores
    assert any(m.startswith("No se pudo ajustar su cartera") for m in motivos(r))
    assert "numeric field overflow" not in " ".join(motivos(r))  # sin detalle del motor
    assert estado(b) == b_antes
    if aplicar:
        assert r.contadores["listadas ajustadas"] == 1
        assert PagoCobro.objects.filter(poliza=a).exists()
        assert not PagoCobro.objects.filter(poliza=b).exists()


# --- CA-3: procedencia --------------------------------------------------------------------------


def test_hu048_ca3_clave_de_origen():
    corto = "ID-123"
    assert clave_de_origen(corto) == corto
    assert clave_de_origen(None) == ""
    largo_1 = "X" * 130 + "uno"
    largo_2 = "X" * 130 + "dos"
    assert len(clave_de_origen(largo_1)) == 120
    assert clave_de_origen(largo_1) == clave_de_origen(largo_1)  # estable entre corridas
    assert clave_de_origen(largo_1) != clave_de_origen(largo_2)  # no junta filas distintas


@pytest.mark.django_db
def test_hu048_ca3_procedencia_con_celdas_largas_se_guarda_y_se_encuentra(crear_poliza):
    poliza = crear_poliza(numero="PR-1")
    identificador = "Ñ" * 300
    origen = Fila(archivo="a" * 400 + ".xlsx", hoja="h" * 100, numero=2, datos={}, encabezados={})
    registrar_origen("polizas", identificador, origen, poliza, {"x": 1})
    registro = RegistroImportado.objects.get()
    assert len(registro.identificador) == 120
    assert (len(registro.archivo), len(registro.hoja)) == (255, 60)
    assert objeto_de_origen("polizas", identificador, Poliza) == poliza
    registrar_origen("polizas", identificador, origen, poliza, {"x": 1})  # idempotente
    assert RegistroImportado.objects.count() == 1


# --- CA-4 y CA-6: anexos y pólizas --------------------------------------------------------------


def _motivos_del_reporte(reportes) -> list[str]:
    libro = openpyxl.load_workbook(next(reportes.glob("*.xlsx")))
    return [str(fila[7]) for fila in libro["Incidencias"].iter_rows(min_row=2, values_only=True)]


def test_hu048_ca4_motivo_de_anexo_largo_se_recorta_al_catalogo(admin, tmp_path, reportes):
    motivo = "PRÓRROGA POR SOLICITUD DEL ASEGURADO ß " * 8  # ~300 caracteres
    carpeta = _carpeta_basica(
        tmp_path, anexos=[f.anexo(500, "CU-001", "AX-1", **{"MOTIVO ANEXO": motivo})]
    )
    _importar(carpeta, reportes, "--aplicar")

    creado = MotivoPoliza.objects.get(anexo=True, nombre__startswith="PRÓRROGA POR SOLICITUD")
    assert len(creado.nombre) <= 120
    assert len(creado.nombre_normalizado) <= 120
    assert creado.creado_por == admin


def test_hu048_ca6_numero_repetido_sin_espacio_para_el_sufijo_se_reporta(admin, tmp_path, reportes):
    numero = "N" * 38  # « (2)» lo llevaría a 42 > 40
    carpeta = _carpeta_basica(
        tmp_path,
        polizas=[
            f.poliza(101, numero, "52111222", **{"FECHA INICIO": f.d("2026-02-01")}),
            f.poliza(100, numero, "52111222"),
        ],
        anexos=[],
    )
    _importar(carpeta, reportes, "--aplicar")

    assert list(Poliza.objects.values_list("numero", flat=True)) == [numero]
    assert any("supera los 40 caracteres" in m for m in _motivos_del_reporte(reportes))


def test_hu048_ca6_numero_de_mas_de_40_caracteres_se_reporta(admin, tmp_path, reportes):
    carpeta = _carpeta_basica(tmp_path, polizas=[f.poliza(100, "M" * 41, "52111222")], anexos=[])
    _importar(carpeta, reportes, "--aplicar")

    assert not Poliza.objects.exists()
    assert any("supera los 40 caracteres" in m for m in _motivos_del_reporte(reportes))
