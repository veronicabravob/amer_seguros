"""HU-033 D8 — `manage.py generar_cuotas`: completa la cartera de bases existentes."""

from decimal import Decimal
from io import StringIO

import pytest
from django.core.management import call_command

from apps.importacion.models import RegistroImportado
from apps.polizas.models import Cuota, PagoCobro, Poliza

pytestmark = pytest.mark.usefixtures("hoy_fijo")

D = Decimal
P = Poliza.Periodicidad


def _correr(*args) -> str:
    salida = StringIO()
    call_command("generar_cuotas", *args, stdout=salida)
    return salida.getvalue()


@pytest.fixture
def base_anterior(crear_poliza):
    """Pólizas anteriores a HU-033: sin periodicidad ni cuotas; una importada (Trimestral en su
    fila de origen), una de contado con un pago de HU-029 y una sin valor por cobrar."""
    importada = crear_poliza(inicio=0, fin=365, forma_pago=Poliza.FormaPago.FINANCIADO)
    RegistroImportado.objects.create(
        fuente="polizas",
        identificador="100",
        entidad="polizas.Poliza",
        objeto_id=importada.pk,
        archivo="polizas.xlsx",
        hoja="Polizas",
        fila=2,
        datos={"PERIODICIDAD DEL PAGO": "Trimestral", "ESTADO CARTERA": "Sin pagos Asignados"},
    )
    con_pago = crear_poliza()
    pago = PagoCobro.objects.create(
        poliza=con_pago,
        valor=D("190000"),
        fecha=con_pago.fecha_inicio,
        recibido_por=PagoCobro.RecibidoPor.SIN_DATO,
    )
    sin_valor = crear_poliza(total_pagar=D("0"))
    return {"importada": importada, "con_pago": con_pago, "pago": pago, "sin_valor": sin_valor}


def test_hu033_d8_sin_aplicar_es_una_simulacion(base_anterior):
    salida = _correr()

    assert "SIMULACIÓN" in salida and "--aplicar" in salida
    assert "cuotas creadas: 5" in salida  # 4 trimestrales + 1 de contado
    assert not Cuota.objects.exists()
    assert set(Poliza.objects.values_list("periodicidad", flat=True)) == {""}


def test_hu033_d8_aplicar_completa_periodicidad_cuotas_y_pagos(base_anterior):
    salida = _correr("--aplicar")

    importada = Poliza.objects.get(pk=base_anterior["importada"].pk)
    con_pago = Poliza.objects.get(pk=base_anterior["con_pago"].pk)
    sin_valor = Poliza.objects.get(pk=base_anterior["sin_valor"].pk)
    assert (importada.periodicidad, importada.cuotas.count()) == (P.TRIMESTRAL, 4)
    assert (con_pago.periodicidad, con_pago.cuotas.get().valor_pagado) == (P.UNICA, D("190000"))
    assert base_anterior["pago"].aplicaciones.get().valor == D("190000")
    assert (sin_valor.periodicidad, sin_valor.cuotas.count()) == (P.UNICA, 0)
    assert "APLICADA" in salida
    assert "periodicidad tomada de origen: 1" in salida
    assert "periodicidad tomada de forma de pago: 2" in salida
    assert "pagos aplicados a cuotas: 1" in salida
    assert "pólizas sin valor por cobrar (sin cuotas): 1" in salida
    assert "periodicidad Trimestral: 1" in salida


def test_hu033_d8_una_segunda_corrida_no_cambia_nada(base_anterior):
    _correr("--aplicar")
    antes = list(Cuota.objects.values_list("id", "valor", "valor_pagado"))

    salida = _correr("--aplicar")

    assert "Nada que hacer" in salida
    assert list(Cuota.objects.values_list("id", "valor", "valor_pagado")) == antes
