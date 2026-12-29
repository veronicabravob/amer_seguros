"""HU-064: estado «No renovable» para las vencidas marcadas como no renovables, y el comando que
marca las vencidas hace más de 30 días (opción A de AMER)."""

from io import StringIO

import pytest
from django.core.management import call_command

from apps.core.models import Bitacora
from apps.polizas import services, vigencia
from apps.polizas.models import Poliza

from .conftest import HOY

pytestmark = pytest.mark.usefixtures("hoy_fijo")


def estado(poliza):
    poliza.refresh_from_db()
    return vigencia.calcular(poliza, HOY).estado


def test_hu064_no_renovable_sigue_vigente_hasta_que_termina(crear_poliza):
    poliza = crear_poliza(inicio=-30, fin=200, renovable=False)
    assert estado(poliza) == vigencia.VIGENTE
    por_vencer = crear_poliza(inicio=-300, fin=10, renovable=False)
    assert estado(por_vencer) == vigencia.POR_VENCER


def test_hu064_al_terminar_pasa_a_no_renovable_y_no_a_vencida(crear_poliza):
    assert estado(crear_poliza(inicio=-400, fin=-5, renovable=False)) == vigencia.NO_RENOVABLE
    assert estado(crear_poliza(inicio=-400, fin=-5)) == vigencia.VENCIDA


def test_hu064_cancelada_o_renovada_muestran_su_estado(crear_poliza):
    cancelada = crear_poliza(inicio=-400, fin=-5, renovable=False, estado=Poliza.Estado.CANCELADA)
    assert estado(cancelada) == "Cancelada"


def test_hu064_filtros_y_conteos_separan_vencidas_de_no_renovables(crear_poliza):
    vencida = crear_poliza(numero="VEN-1", inicio=-400, fin=-5)
    no_renovable = crear_poliza(numero="NOR-1", inicio=-400, fin=-5, renovable=False)
    crear_poliza(numero="VIG-1", inicio=-10, fin=200, renovable=False)
    todas = Poliza.objects.all()

    conteos = services.contar_por_estado(todas, HOY)
    assert (conteos["vencida"], conteos["no_renovable"]) == (1, 1)
    vencidas = todas.filter(services._condicion_estado("vencida", HOY))
    no_renovables = todas.filter(services._condicion_estado("no_renovable", HOY))
    assert list(vencidas) == [vencida]
    assert list(no_renovables) == [no_renovable]
    assert services.fila(no_renovable, HOY)["estado_vigencia"] == "No renovable"


def test_hu064_el_tablero_no_cuenta_las_no_renovables_como_vencidas(crear_poliza, crear_usuario):
    from apps.tablero import services as tablero

    crear_poliza(inicio=-400, fin=-5)
    crear_poliza(inicio=-400, fin=-5, renovable=False)
    datos = tablero.para_hoy(crear_usuario(), Poliza.objects.all(), HOY)
    assert datos["vencidas"] == 1


def correr(*args):
    salida = StringIO()
    call_command("marcar_no_renovables", *args, stdout=salida)
    return salida.getvalue()


@pytest.fixture
def vencidas(crear_poliza):
    return {
        "hace_60": crear_poliza(numero="V-60", inicio=-425, fin=-60),
        "hace_31": crear_poliza(numero="V-31", inicio=-396, fin=-31),
        "hace_30": crear_poliza(numero="V-30", inicio=-395, fin=-30),
        "hace_5": crear_poliza(numero="V-5", inicio=-370, fin=-5),
        "vigente": crear_poliza(numero="VIG", inicio=-10, fin=200),
        "renovada": crear_poliza(
            numero="REN", inicio=-425, fin=-60, estado=Poliza.Estado.RENOVADA
        ),
        "cancelada": crear_poliza(
            numero="CAN", inicio=-425, fin=-60, estado=Poliza.Estado.CANCELADA
        ),
    }


def no_renovables():
    return set(Poliza.objects.filter(renovable=False).values_list("numero", flat=True))


def test_hu064_comando_simula_por_omision(vencidas):
    salida = correr()
    assert "SIMULACIÓN" in salida
    assert "pólizas marcadas como no renovables: 2" in salida
    assert "para revisar a mano: 2" in salida
    assert no_renovables() == set()


def test_hu064_comando_marca_solo_las_vencidas_hace_mas_de_30_dias(vencidas):
    correr("--aplicar")

    assert no_renovables() == {"V-60", "V-31"}
    assert estado(vencidas["hace_60"]) == vigencia.NO_RENOVABLE
    assert estado(vencidas["hace_5"]) == vigencia.VENCIDA
    evento = Bitacora.objects.filter(entidad_id=str(vencidas["hace_60"].pk)).first()
    assert evento.datos["cambios"] == {"renovable": {"antes": True, "despues": False}}
    assert "Nada que marcar" in correr("--aplicar")  # idempotente


def test_hu064_comando_con_otros_dias(vencidas):
    correr("--aplicar", "--dias", "0")
    assert no_renovables() == {"V-60", "V-31", "V-30", "V-5"}
