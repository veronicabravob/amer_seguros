"""HU-033 D9 — periodicidad y cuotas de las pólizas importadas (libros sintéticos)."""

from datetime import date

import pytest

from apps.importacion.importador import ejecutar
from apps.importacion.models import RegistroImportado
from apps.polizas.models import Cuota, PagoCobro, Poliza

from . import fabrica as f

HOY = date(2026, 6, 1)
P = Poliza.Periodicidad


@pytest.fixture
def admin(crear_sede, crear_usuario):
    crear_sede("Duitama")
    return crear_usuario()


def _carpeta(tmp_path, *polizas):
    return f.escribir_carpeta(tmp_path / "origen", polizas=list(polizas))


def _importar(carpeta, admin):
    return ejecutar(carpeta, admin, aplicar=True, hoy=HOY)


def _avisos(resultado, columna):
    return [i.motivo for i in resultado.ctx.incidencias if i.columna == columna]


def test_hu033_d9_periodicidad_del_origen_y_cuotas_sin_pagos(admin, tmp_path):
    carpeta = _carpeta(
        tmp_path,
        f.poliza(100, "CU-001", "52111222"),  # Anual, "Sin pagos Asignados"
        f.poliza(
            101,
            "CU-002",
            "52111222",
            **{"PERIODICIDAD DEL PAGO": "Mensual", "ESTADO CARTERA": "Pendiente por pagar"},
        ),
    )

    _importar(carpeta, admin)

    anual, mensual = Poliza.objects.get(numero="CU-001"), Poliza.objects.get(numero="CU-002")
    assert (anual.periodicidad, anual.cuotas.count()) == (P.ANUAL, 1)
    assert (mensual.periodicidad, mensual.cuotas.count()) == (P.MENSUAL, 12)
    assert sum(c.valor for c in mensual.cuotas.all()) == mensual.total_pagar
    # Nunca se inventan pagos.
    assert not PagoCobro.objects.exists()
    assert not Cuota.objects.filter(valor_pagado__gt=0).exists()
    origen = RegistroImportado.objects.get(fuente="polizas", identificador="101")
    assert "PERIODICIDAD DEL PAGO" not in origen.datos  # ya tiene lugar en la póliza
    assert origen.datos["ESTADO CARTERA"] == "Pendiente por pagar"  # procedencia


def test_hu033_d9_periodicidad_desconocida_o_vacia_usa_la_forma_de_pago(admin, tmp_path):
    carpeta = _carpeta(
        tmp_path,
        f.poliza(
            100,
            "CU-001",
            "52111222",
            **{"PERIODICIDAD DEL PAGO": "Quincenal", "FORMA DE PAGO": "Fraccionado"},
        ),
        f.poliza(101, "CU-002", "52111222", **{"PERIODICIDAD DEL PAGO": None}),
    )

    resultado = _importar(carpeta, admin)

    assert Poliza.objects.get(numero="CU-001").periodicidad == P.MENSUAL
    assert Poliza.objects.get(numero="CU-002").periodicidad == P.UNICA
    assert _avisos(resultado, "PERIODICIDAD DEL PAGO") == [
        "Periodicidad desconocida: se usa la de la forma de pago (Mensual)",
        "Sin periodicidad: se usa la de la forma de pago (Única (contado))",
    ]


def test_hu033_d9_estado_de_cartera_desconocido_no_crea_pagos(admin, tmp_path):
    carpeta = _carpeta(
        tmp_path, f.poliza(100, "CU-001", "52111222", **{"ESTADO CARTERA": "Pagada"})
    )

    resultado = _importar(carpeta, admin)

    assert Poliza.objects.get().cuotas.get().valor_pagado == 0
    assert len(_avisos(resultado, "ESTADO CARTERA")) == 1
    assert "las cuotas quedan pendientes" in _avisos(resultado, "ESTADO CARTERA")[0]


def test_hu033_d9_reimportar_no_rehace_las_cuotas(admin, tmp_path):
    carpeta = _carpeta(
        tmp_path, f.poliza(100, "CU-001", "52111222", **{"PERIODICIDAD DEL PAGO": "Trimestral"})
    )
    _importar(carpeta, admin)
    antes = list(Cuota.objects.values_list("id", "numero", "valor"))

    resultado = _importar(carpeta, admin)

    assert list(Cuota.objects.values_list("id", "numero", "valor")) == antes
    assert "con cuotas generadas o regeneradas" not in resultado.ctx.resumen_extra["polizas"]
