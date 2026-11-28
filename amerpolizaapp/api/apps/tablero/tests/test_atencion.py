"""HU-022 — bandeja "Requiere tu atención", con `HOY` = 2026-06-15."""

from datetime import timedelta
from decimal import Decimal

import pytest

from apps.polizas import cobros
from apps.polizas.models import Poliza
from apps.tablero import services
from apps.usuarios.models import Usuario

from .conftest import HOY

pytestmark = pytest.mark.usefixtures("hoy_fijo")

URL = "/api/dashboard/atencion"


@pytest.fixture
def admin(crear_usuario):
    return crear_usuario()


@pytest.fixture
def sede(crear_sede):
    return crear_sede("Duitama")


@pytest.fixture
def asesor(crear_usuario, sede):
    return crear_usuario(
        correo="carlos.rincon@amerseguros.com",
        nombre="Carlos Rincón",
        rol=Usuario.Rol.ASESOR,
        sede=sede,
    )


def numeros(datos: dict) -> list[str]:
    return [e["numero"] for e in datos["elementos"]]


# --- composición y orden (CA-1, RN-1) -------------------------------------------------------


def test_hu022_ca1_lista_vencidas_y_por_vencer_y_omite_el_resto(admin, crear_poliza):
    crear_poliza(numero="VEN-1", inicio=-400, fin=-26)
    crear_poliza(numero="PV-1", inicio=-300, fin=12)
    crear_poliza(numero="VIG-1", fin=31)  # fuera de los 30 días
    crear_poliza(numero="CAN-1", inicio=-300, fin=5, estado=Poliza.Estado.CANCELADA)
    crear_poliza(numero="REN-1", inicio=-300, fin=-2, estado=Poliza.Estado.RENOVADA)
    datos = services.atencion(admin)
    assert numeros(datos) == ["VEN-1", "PV-1"]
    assert datos["total"] == 2
    assert datos["por_tipo"] == {"vencida": 1, "por_vencer": 1, "renovacion": 0, "cobro": 0}


def test_hu022_rn1_vencidas_mas_antiguas_arriba_y_luego_por_vencer_con_menos_dias(
    admin, crear_poliza
):
    crear_poliza(numero="PV-20", inicio=-300, fin=20)
    crear_poliza(numero="VEN-3", inicio=-300, fin=-3)
    crear_poliza(numero="PV-0", inicio=-300, fin=0)
    crear_poliza(numero="VEN-135", inicio=-500, fin=-135)
    crear_poliza(numero="PV-12", inicio=-300, fin=12)
    assert numeros(services.atencion(admin)) == ["VEN-135", "VEN-3", "PV-0", "PV-12", "PV-20"]


def test_hu022_ca1_cada_elemento_trae_cliente_detalle_tipo_y_accion(admin, crear_poliza):
    poliza = crear_poliza(numero="AUT-4451-08", inicio=-391, fin=-26)
    elemento = services.atencion(admin)["elementos"][0]
    assert elemento == {
        "poliza_id": poliza.pk,
        "numero": "AUT-4451-08",
        "cliente_id": poliza.cliente_id,
        "cliente": poliza.cliente.nombre,
        "ramo": "Autos/Vehículos · Livianos",
        "tipo": "vencida",
        "etiqueta_tipo": "Vencida",
        "color": "red",
        "dias_restantes": -26,
        "detalle": "AUT-4451-08 · Autos/Vehículos · vencida hace 26 días",
        "accion": "renovar",
        "etiqueta_accion": "Renovar",
    }


def test_hu022_ca2_por_vencer_en_ambar_con_sus_dias(admin, crear_poliza):
    crear_poliza(numero="PV-1", inicio=-300, fin=1)
    crear_poliza(numero="PV-HOY", inicio=-300, fin=0)
    elementos = services.atencion(admin)["elementos"]
    assert [e["color"] for e in elementos] == ["amb", "amb"]
    assert elementos[0]["detalle"].endswith("vence hoy")
    assert elementos[1]["detalle"].endswith("vence en 1 día")


def test_hu022_ca2_colores_del_semaforo_por_tipo():
    assert services.COLORES == {
        "vencida": "red",
        "por_vencer": "amb",
        "renovacion": "teal",
        "cobro": "amb",
    }


# --- límite (RN-2) y "Ver todo" (CA-6) ------------------------------------------------------


def test_hu022_rn2_maximo_diez_elementos(admin, crear_poliza):
    for i in range(4):
        crear_poliza(numero=f"VEN-{i}", inicio=-300, fin=-1 - i)
    for i in range(9):
        crear_poliza(numero=f"PV-{i}", inicio=-300, fin=i)
    datos = services.atencion(admin)
    assert len(datos["elementos"]) == 10
    assert datos["total"] == 13
    assert numeros(datos)[:4] == ["VEN-3", "VEN-2", "VEN-1", "VEN-0"]
    assert numeros(datos)[-1] == "PV-5"
    assert datos["ver_todo"] == "por_vencer"


def test_hu022_ca6_ver_todo_lleva_a_las_vencidas_si_no_caben(admin, crear_poliza):
    for i in range(11):
        crear_poliza(numero=f"VEN-{i}", inicio=-300, fin=-1 - i)
    crear_poliza(numero="PV-1", inicio=-300, fin=3)
    datos = services.atencion(admin)
    assert all(e["tipo"] == "vencida" for e in datos["elementos"])
    assert datos["ver_todo"] == "vencida"


@pytest.mark.parametrize(
    ("por_tipo", "esperado"),
    [
        ({"vencida": 2, "por_vencer": 3, "renovacion": 0, "cobro": 0}, "vencida"),
        ({"vencida": 0, "por_vencer": 3, "renovacion": 0, "cobro": 0}, "por_vencer"),
        ({"vencida": 0, "por_vencer": 0, "renovacion": 0, "cobro": 0}, None),
        ({"vencida": 0, "por_vencer": 0, "renovacion": 12, "cobro": 0}, None),
        ({"vencida": 4, "por_vencer": 7, "renovacion": 0, "cobro": 0}, "por_vencer"),
        ({"vencida": 10, "por_vencer": 1, "renovacion": 0, "cobro": 0}, "por_vencer"),
    ],
)
def test_hu022_ca6_chip_de_ver_todo(por_tipo, esperado):
    assert services.ver_todo(por_tipo, 10) == esperado


# --- vacía (CA-4) ---------------------------------------------------------------------------


def test_hu022_ca4_sin_pendientes_la_bandeja_esta_vacia(admin, crear_poliza):
    crear_poliza(fin=200)
    datos = services.atencion(admin)
    assert datos["elementos"] == []
    assert datos["total"] == 0
    assert datos["ver_todo"] is None


# --- acción (CA-3, RN-3) --------------------------------------------------------------------


def test_hu022_ca3_renovar_solo_si_es_renovable_y_puede_editarla(admin, asesor, sede, crear_poliza):
    crear_poliza(numero="PROPIA", inicio=-300, fin=10, asesor=asesor, sede=sede)
    crear_poliza(numero="NO-RENOV", inicio=-300, fin=11, asesor=asesor, sede=sede, renovable=False)
    crear_poliza(
        numero="NO-RENOV-V", inicio=-300, fin=-4, asesor=asesor, sede=sede, renovable=False
    )
    acciones = {e["numero"]: e["accion"] for e in services.atencion(asesor)["elementos"]}
    assert acciones == {"PROPIA": "renovar", "NO-RENOV": "contactar", "NO-RENOV-V": "gestionar"}


@pytest.mark.parametrize("rol", [Usuario.Rol.COBROS, Usuario.Rol.RECEPCION])
def test_hu022_ca3_quien_no_edita_polizas_no_ve_renovar(crear_usuario, crear_poliza, rol):
    usuario = crear_usuario(correo="otro@amerseguros.com", rol=rol)
    crear_poliza(numero="PV", inicio=-300, fin=10)
    crear_poliza(numero="VEN", inicio=-300, fin=-10)
    acciones = {e["numero"]: e["etiqueta_accion"] for e in services.atencion(usuario)["elementos"]}
    assert acciones == {"VEN": "Gestionar", "PV": "Contactar"}


def test_hu022_rn3_una_poliza_renovada_sale_de_la_bandeja(admin, crear_poliza):
    poliza = crear_poliza(numero="PV", inicio=-300, fin=10)
    assert numeros(services.atencion(admin)) == ["PV"]
    Poliza.objects.filter(pk=poliza.pk).update(estado=Poliza.Estado.RENOVADA)
    assert numeros(services.atencion(admin)) == []


def test_hu022_punto_de_extension_de_renovaciones_devuelve_vacio(crear_poliza):
    crear_poliza(fin=10)
    assert not services.renovaciones_en_curso(Poliza.objects.all()).exists()


# --- filas de cobro (HU-029 CA-5) -----------------------------------------------------------


@pytest.fixture
def cobrador(crear_usuario):
    return crear_usuario(
        correo="julian.castro@amerseguros.com", nombre="Julián Castro", rol=Usuario.Rol.COBROS
    )


def gestionar(cobrador, poliza, proximo):
    datos = {
        "canal": "whatsapp",
        "resultado": "volver_a_llamar",
        "observacion": "Habló con el tomador",
        "proximo_contacto": proximo,
    }
    return cobros.registrar_gestion(cobrador, poliza.pk, datos)


def test_hu029_ca5_cobros_pendientes_conecta_la_bitacora_de_cobro(cobrador, crear_poliza):
    hoy_toca = crear_poliza(numero="COB-HOY", fin=200)
    despues = crear_poliza(numero="COB-LUEGO", fin=200)
    crear_poliza(numero="SIN-GESTION", fin=200)
    gestionar(cobrador, hoy_toca, HOY)
    gestionar(cobrador, despues, HOY + timedelta(days=3))
    assert list(services.cobros_pendientes(Poliza.objects.all())) == [hoy_toca]


def test_hu029_ca5_la_bandeja_muestra_la_fila_de_cobro_con_recordar(admin, cobrador, crear_poliza):
    poliza = crear_poliza(numero="COB-1", fin=200)
    gestionar(cobrador, poliza, HOY)
    cobros.registrar_pago(cobrador, poliza.pk, {"valor": Decimal("190000"), "fecha": HOY})

    datos = services.atencion(admin)
    assert datos["por_tipo"]["cobro"] == 1
    assert datos["total"] == 1
    fila = datos["elementos"][0]
    assert fila["tipo"] == "cobro"
    assert fila["etiqueta_tipo"] == "Cobro"
    assert fila["color"] == "amb"
    assert fila["accion"] == "recordar"
    assert fila["etiqueta_accion"] == "Recordar"
    assert fila["detalle"].startswith("COB-1 · ")
    assert fila["detalle"].endswith("saldo $ 1.000.000")


def test_hu029_ca5_cobros_despues_de_vencidas_y_por_vencer(
    admin, cobrador, crear_poliza, monkeypatch
):
    crear_poliza(numero="VEN", inicio=-400, fin=-5)
    crear_poliza(numero="PV", inicio=-300, fin=8)
    tarde = crear_poliza(numero="COB-B", fin=200)
    temprano = crear_poliza(numero="COB-A", fin=250)
    gestionar(cobrador, temprano, HOY)
    gestionar(cobrador, tarde, HOY + timedelta(days=1))
    assert numeros(services.atencion(admin)) == ["VEN", "PV", "COB-A"]

    # Al día siguiente también toca la otra: se ordenan por próximo contacto, no por vigencia.
    monkeypatch.setattr(services, "hoy", lambda: HOY + timedelta(days=1))
    assert numeros(services.atencion(admin))[-2:] == ["COB-A", "COB-B"]


@pytest.mark.parametrize(
    ("rol", "ve_cobro"),
    [
        (Usuario.Rol.ADMINISTRADOR, True),
        (Usuario.Rol.COBROS, True),
        (Usuario.Rol.RECEPCION, False),
    ],
)
def test_hu029_ca4_las_filas_de_cobro_solo_con_cobros_ver(
    crear_usuario, cobrador, crear_poliza, rol, ve_cobro
):
    usuario = crear_usuario(correo=f"{rol}@amerseguros.com", rol=rol)
    poliza = crear_poliza(numero="COB-1", fin=200)
    gestionar(cobrador, poliza, HOY)
    datos = services.atencion(usuario)
    assert (datos["por_tipo"]["cobro"] == 1) is ve_cobro
    assert ("COB-1" in numeros(datos)) is ve_cobro


def test_hu029_ca5_el_asesor_ve_los_cobros_de_su_cartera(
    asesor, sede, admin, cobrador, crear_poliza
):
    suya = crear_poliza(numero="COB-CARLOS", fin=200, asesor=asesor, sede=sede)
    ajena = crear_poliza(numero="COB-LAURA", fin=200, asesor=admin, sede=sede)
    gestionar(cobrador, suya, HOY)
    gestionar(cobrador, ajena, HOY)
    assert numeros(services.atencion(asesor)) == ["COB-CARLOS"]


# --- alcance (CA-5) -------------------------------------------------------------------------


def test_hu022_ca5_el_asesor_ve_sus_polizas_y_el_admin_la_agencia(
    admin, asesor, sede, crear_poliza
):
    crear_poliza(numero="DE-CARLOS", inicio=-300, fin=10, asesor=asesor, sede=sede)
    crear_poliza(numero="DE-LAURA", inicio=-300, fin=11, asesor=admin, sede=sede)
    assert numeros(services.atencion(asesor)) == ["DE-CARLOS"]
    assert numeros(services.atencion(admin)) == ["DE-CARLOS", "DE-LAURA"]


# --- endpoint -------------------------------------------------------------------------------


def test_atencion_200_con_su_contrato(cliente_admin, crear_poliza):
    crear_poliza(numero="PV", inicio=-300, fin=12)
    r = cliente_admin.get(URL)
    assert r.status_code == 200
    cuerpo = r.json()
    assert set(cuerpo) == {"total", "por_tipo", "elementos", "ver_todo"}
    assert cuerpo["ver_todo"] == "por_vencer"
    assert cuerpo["elementos"][0]["etiqueta_tipo"] == "Por vencer"
    assert cuerpo["elementos"][0]["dias_restantes"] == 12


def test_atencion_sin_sesion_401(cliente_api):
    assert cliente_api.get(URL).status_code == 401
