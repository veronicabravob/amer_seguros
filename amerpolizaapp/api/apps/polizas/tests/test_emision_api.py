"""HU-014: contrato de los endpoints de emisión y borrador."""

from datetime import timedelta
from decimal import Decimal

import pytest

from apps.catalogos.models import ComisionRamo
from apps.clientes.models import Cliente
from apps.polizas.models import BorradorPoliza, Poliza
from apps.usuarios.models import Usuario

from .conftest import HOY

pytestmark = pytest.mark.usefixtures("hoy_fijo")

URL = "/api/polizas"
D = Decimal


@pytest.fixture(autouse=True)
def vendedores_de_cuentas(usuario_admin, usuario_asesor, crear_vendedor, crear_sede):
    """Laura y Carlos con su vendedor enlazado (HU-017 D1)."""
    crear_vendedor(usuario=usuario_admin, sede=crear_sede("Duitama"))
    crear_vendedor(usuario=usuario_asesor, sede=crear_sede("Tunja"))


@pytest.fixture
def config(crear_ramo, crear_aseguradora):
    ramo = crear_ramo()
    aseguradora = crear_aseguradora(pct_iva=D("19"))
    ComisionRamo.objects.create(ramo=ramo, aseguradora=aseguradora, pct=D("15"))
    return ramo, aseguradora


@pytest.fixture
def cuerpo(config, crear_cliente_poliza):
    ramo, aseguradora = config
    cliente = crear_cliente_poliza(estado=Cliente.Estado.PROSPECTO)

    def _cuerpo(**extra):
        return {
            "tipo": "Individual",
            "numero": "AUT-0002-26",
            "cliente_id": cliente.pk,
            "aseguradora_id": aseguradora.pk,
            "ramo_id": ramo.pk,
            "fecha_inicio": HOY.isoformat(),
            "fecha_fin": (HOY + timedelta(days=365)).isoformat(),
            "riesgo": "Placa XYZ-987",
            "prima_neta": "1000000",
            **extra,
        }

    return _cuerpo


def test_hu014_ca7_post_responde_201_con_el_detalle(cliente_admin, cuerpo):
    r = cliente_admin.post(URL, cuerpo())

    assert r.status_code == 201, r.content
    c = r.json()
    assert c["numero"] == "AUT-0002-26"
    assert c["estado"] == "Vigente"
    assert c["nueva"] is True
    assert D(c["liquidacion"]["prima_total"]) == D("1190000")
    assert D(c["liquidacion"]["valor_comision"]) == D("150000")
    listado = cliente_admin.get(URL).json()
    assert listado["resultados"][0]["numero"] == "AUT-0002-26"
    assert listado["resultados"][0]["nueva"] is True


def test_hu014_el_asesor_emite_sin_ver_la_comision(cliente_asesor, cuerpo):
    r = cliente_asesor.post(URL, cuerpo())

    assert r.status_code == 201
    assert r.json()["liquidacion"]["valor_comision"] is None
    assert r.json()["puede_editar"] is True


def test_hu014_ca5_duplicado_409(cliente_admin, cuerpo):
    assert cliente_admin.post(URL, cuerpo()).status_code == 201

    r = cliente_admin.post(URL, cuerpo(numero="aut-0002-26"))

    assert r.status_code == 409
    assert r.json() == {
        "codigo": "numero_duplicado",
        "mensaje": "Ya existe una póliza con este número en la aseguradora",
        "campo": "numero",
    }


def test_hu014_ca4_vigencia_422(cliente_admin, cuerpo):
    r = cliente_admin.post(URL, cuerpo(fecha_fin=HOY.isoformat()))

    assert r.status_code == 422
    assert r.json()["campo"] == "fecha_fin"
    assert r.json()["mensaje"] == "La fecha de fin debe ser posterior al inicio"


def test_hu014_ca2_obligatorios_422(cliente_admin, cuerpo):
    r = cliente_admin.post(URL, cuerpo(numero=" ", riesgo=""))

    assert r.status_code == 422
    assert set(r.json()["detalle"]) == {"numero", "riesgo"}


def test_hu014_permisos_de_emision(cliente_api, cliente_de, crear_usuario, cuerpo):
    assert cliente_api.post(URL, cuerpo()).status_code == 401
    cobros = crear_usuario(correo="cobros@amerseguros.com", rol=Usuario.Rol.COBROS)

    assert cliente_de(cobros).post(URL, cuerpo()).status_code == 403
    assert not Poliza.objects.exists()


def test_hu017_el_asesor_no_asigna_otro_vendedor_422(cliente_asesor, usuario_admin, cuerpo):
    r = cliente_asesor.post(URL, cuerpo(vendedor_id=usuario_admin.vendedor.pk))

    assert r.status_code == 422
    assert r.json()["campo"] == "vendedor_id"
    assert not Poliza.objects.exists()


def test_hu017_el_detalle_trae_el_vendedor(cliente_admin, usuario_asesor, cuerpo):
    r = cliente_admin.post(URL, cuerpo(vendedor_id=usuario_asesor.vendedor.pk))

    assert r.status_code == 201, r.content
    assert r.json()["vendedor"] == "Carlos Rincón"
    assert r.json()["vendedor_id"] == usuario_asesor.vendedor.pk


def test_validar_numero_endpoint(cliente_admin, cuerpo, config):
    _, aseguradora = config
    url = f"{URL}/validar-numero?num=AUT-0002-26&aseguradora={aseguradora.pk}"
    assert cliente_admin.get(url).json() == {"disponible": True, "mensaje": ""}
    cliente_admin.post(URL, cuerpo())

    assert cliente_admin.get(url).json()["disponible"] is False


def test_hu017_vendedores_endpoint(cliente_admin, cliente_asesor, usuario_asesor):
    nombres = [a["nombre"] for a in cliente_admin.get(f"{URL}/vendedores").json()]
    assert nombres == ["Laura Gómez", "Carlos Rincón"]  # la propia primero

    solo = cliente_asesor.get(f"{URL}/vendedores").json()
    assert solo == [{"id": usuario_asesor.vendedor.pk, "nombre": "Carlos Rincón", "sede": "Tunja"}]


def test_hu014_ca8_borrador_guardar_obtener_y_descartar(cliente_admin, usuario_admin):
    assert cliente_admin.get(f"{URL}/borrador").status_code == 404

    r = cliente_admin.post(f"{URL}/borrador", {"datos": {"numero": "AUT-9"}, "paso": 2})
    assert r.status_code == 200
    assert r.json()["paso"] == 2

    r = cliente_admin.get(f"{URL}/borrador")
    assert r.status_code == 200
    assert r.json()["datos"] == {"numero": "AUT-9"}

    assert cliente_admin.delete(f"{URL}/borrador").status_code == 204
    assert not BorradorPoliza.objects.filter(usuario=usuario_admin).exists()


def test_hu014_ca8_el_borrador_es_privado(cliente_admin, cliente_asesor):
    cliente_admin.post(f"{URL}/borrador", {"datos": {"numero": "AUT-9"}, "paso": 2})

    assert cliente_asesor.get(f"{URL}/borrador").status_code == 404


def test_paso_del_borrador_fuera_de_rango(cliente_admin):
    r = cliente_admin.post(f"{URL}/borrador", {"datos": {}, "paso": 7})

    assert r.status_code == 422
