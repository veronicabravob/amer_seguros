"""HU-054 CA-6 (filas de anexos con cifras iniciales en la póliza) y HU-055 (ramo principal y
subramo en columnas separadas) en la exportación de pólizas. `HOY` = 2026-06-15."""

import csv
import io
from datetime import date
from decimal import Decimal

import pytest

from apps.catalogos.tests.lineas import Linea
from apps.core.excepciones import ReglaDeNegocio
from apps.exportaciones import services
from apps.parametros.models import MotivoPoliza
from apps.polizas import anexos

pytestmark = pytest.mark.usefixtures("hoy_fijo")

D = Decimal
JUNIO = {"desde": "2026-06-01", "hasta": "2026-06-30"}


def leer_csv(contenido: bytes) -> list[dict]:
    filas = list(csv.reader(io.StringIO(contenido.decode("utf-8-sig"))))
    return [dict(zip(filas[0], fila, strict=True)) for fila in filas[1:]]


@pytest.fixture
def motivo(db):
    return MotivoPoliza.objects.create(nombre="Inclusión de riesgo", anexo=True)


@pytest.fixture
def con_anexo(crear_poliza, crear_ramo, motivo, usuario_admin):
    """Póliza expedida en marzo con un anexo de 380.000 expedido el 10 y vigente el 12 de junio."""
    poliza = crear_poliza(
        numero="MAR-1",
        ramo=crear_ramo(principal=Linea.AUTOS, subramo="Livianos"),
        fecha_expedicion=date(2026, 3, 1),
        fecha_inicio=date(2026, 3, 3),
        fecha_fin=date(2027, 3, 3),
    )
    anexos.registrar(
        usuario_admin,
        poliza.pk,
        {
            "motivo_id": motivo.pk,
            "fecha_expedicion": date(2026, 6, 10),
            "fecha_inicio": date(2026, 6, 12),
            "descripcion": "Incluye un vehículo",
            "prima_neta": D("380000"),
        },
    )
    poliza.refresh_from_db()
    return poliza


def exportar(usuario, **kwargs) -> list[dict]:
    return leer_csv(services.exportar(usuario, "polizas", "csv", **kwargs).contenido)


def test_hu054_ca6_el_anexo_del_mes_sale_aunque_la_poliza_no(usuario_asesor, con_anexo):
    (fila,) = exportar(usuario_asesor, filtros=JUNIO)

    assert fila["Nº de póliza"] == "MAR-1"
    assert fila["Tipo de registro"] == "Anexo 1"
    assert fila["Motivo del anexo"] == "Inclusión de riesgo"
    assert fila["Fecha de expedición"] == "2026-06-10"
    assert fila["Inicio de vigencia"] == "2026-06-12"
    assert fila["Fin de vigencia"] == "2027-03-03"
    assert fila["Prima neta (antes de IVA)"] == "380000.00"
    assert fila["IVA"] == "72200.00"
    assert fila["Prima con IVA"] == "452200.00"
    assert fila["Gastos de expedición"] == "0.00"
    assert fila["Total a pagar"] == "452200.00"
    assert (fila["Ramo principal"], fila["Subramo"]) == ("Autos/Vehículos", "Livianos")


def test_hu054_ca6_la_poliza_sale_con_su_prima_inicial(usuario_asesor, con_anexo):
    (fila,) = exportar(usuario_asesor, filtros={"desde": "2026-03-01", "hasta": "2026-03-31"})

    assert fila["Tipo de registro"] == "Póliza"
    assert fila["Prima neta (antes de IVA)"] == "1000000.00"
    assert fila["Prima con IVA"] == "1190000.00"
    assert fila["Total a pagar"] == "1190000.00"
    assert con_anexo.prima_neta == D("1380000")


def test_hu054_ca6_por_inicio_filtra_por_el_inicio_del_anexo(usuario_asesor, con_anexo):
    (fila,) = exportar(
        usuario_asesor, filtros={"desde": "2026-06-12", "hasta": "2026-06-30", "fecha": "inicio"}
    )
    assert fila["Tipo de registro"] == "Anexo 1"


def test_hu054_ca6_sin_rango_por_expedicion_y_las_filas_suman_el_total(usuario_asesor, con_anexo):
    filas = exportar(usuario_asesor)

    assert [f["Tipo de registro"] for f in filas] == ["Anexo 1", "Póliza"]
    total = sum(D(f["Prima con IVA"]) for f in filas)
    assert total == con_anexo.prima_total == D("1642200")


def test_hu054_ca6_la_seleccion_trae_los_anexos(usuario_asesor, con_anexo):
    filas = exportar(usuario_asesor, ids=[con_anexo.pk])
    assert sorted(f["Tipo de registro"] for f in filas) == ["Anexo 1", "Póliza"]


def test_hu054_ca6_comision_del_anexo_con_permiso(usuario_admin, con_anexo):
    filas = {f["Tipo de registro"]: f for f in exportar(usuario_admin)}
    assert filas["Póliza"]["Comisión"] == "150000.00"
    assert filas["Anexo 1"]["Comisión"] == "57000.00"
    assert filas["Anexo 1"]["% comisión"] == "15.00"


def test_hu054_ca6_devolucion_con_signo(usuario_asesor, crear_poliza, motivo, usuario_admin):
    poliza = crear_poliza(numero="DEV-1")
    anexos.registrar(
        usuario_admin,
        poliza.pk,
        {
            "motivo_id": motivo.pk,
            "fecha_expedicion": date(2026, 6, 15),
            "fecha_inicio": date(2026, 6, 15),
            "descripcion": "Retiro de un riesgo",
            "tipo_movimiento": "devolucion",
            "prima_neta": D("100000"),
        },
    )
    filas = {f["Tipo de registro"]: f for f in exportar(usuario_asesor)}
    assert filas["Anexo 1"]["Prima neta (antes de IVA)"] == "-100000.00"
    assert filas["Anexo 1"]["Prima con IVA"] == "-119000.00"
    assert filas["Póliza"]["Prima neta (antes de IVA)"] == "1000000.00"


def test_hu054_ca6_anexo_fuera_del_rango_no_sale(usuario_asesor, con_anexo):
    with pytest.raises(ReglaDeNegocio):
        exportar(usuario_asesor, filtros={"desde": "2026-06-11", "hasta": "2026-06-30"})


# --- HU-055 ---------------------------------------------------------------------------------


def test_hu055_ca1_subramo_sin_el_principal(usuario_asesor, crear_poliza, crear_ramo):
    crear_poliza(numero="AUT-1", ramo=crear_ramo(principal=Linea.AUTOS, subramo="Pesados"))
    (fila,) = exportar(usuario_asesor)
    assert fila["Ramo principal"] == "Autos/Vehículos"
    assert fila["Subramo"] == "Pesados"
    assert "Ramo" not in fila


def test_hu055_ca2_subramo_que_repite_el_principal(usuario_asesor, crear_poliza, crear_ramo):
    crear_poliza(numero="SAL-1", ramo=crear_ramo(principal="Salud", subramo="Salud"))
    (fila,) = exportar(usuario_asesor)
    assert (fila["Ramo principal"], fila["Subramo"]) == ("Salud", "Salud")
