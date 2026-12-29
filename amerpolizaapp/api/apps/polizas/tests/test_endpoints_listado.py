"""Contrato de `GET /api/polizas` y `GET /api/polizas/resumen` (HU-012 design D5)."""

import pytest

from apps.usuarios.models import Usuario

URL = "/api/polizas"

pytestmark = pytest.mark.usefixtures("hoy_fijo")


def test_listado_200_con_su_contrato(cliente_admin, crear_poliza):
    poliza = crear_poliza(numero="994-0024-14", inicio=-353, fin=12, riesgo="Contrato 024")
    r = cliente_admin.get(URL)
    assert r.status_code == 200
    cuerpo = r.json()
    assert set(cuerpo) == {
        "resultados",
        "total",
        "total_agencia",
        "pagina",
        "tam",
        "paginas",
        "conteos",
        "aseguradoras",
        "ramos",
    }
    fila = cuerpo["resultados"][0]
    assert fila["id"] == poliza.pk
    assert fila["numero"] == "994-0024-14"
    assert fila["estado_vigencia"] == "Por vencer"
    assert fila["etiqueta_dias"] == "Vence en 12 días"
    assert fila["prima_total"] == "1190000.00"
    assert fila["cliente"] == poliza.cliente.nombre
    assert "valor_comision" not in fila and "pct_comision" not in fila
    assert cuerpo["conteos"]["por_vencer"] == 1


def test_listado_filtra_por_query(cliente_admin, crear_poliza):
    crear_poliza(fin=10)
    crear_poliza(fin=200)
    r = cliente_admin.get(URL, {"estado": "por_vencer", "pagina": 1, "tam": 10})
    assert r.status_code == 200
    assert r.json()["total"] == 1
    assert r.json()["tam"] == 10


def test_listado_estado_invalido_422(cliente_admin):
    r = cliente_admin.get(URL, {"estado": "otro"})
    assert r.status_code == 422
    assert r.json()["codigo"] == "entrada_invalida"


def test_listado_sin_sesion_401(cliente_api):
    assert cliente_api.get(URL).status_code == 401
    assert cliente_api.get(f"{URL}/resumen").status_code == 401


@pytest.mark.parametrize("rol", [r.value for r in Usuario.Rol])
def test_hu020_todos_los_perfiles_consultan_polizas(crear_usuario, cliente_de, rol):
    usuario = crear_usuario(correo="perfil@amerseguros.com", rol=rol)
    assert cliente_de(usuario).get(URL).status_code == 200


def test_resumen_200(cliente_asesor, crear_poliza):
    crear_poliza(fin=-3)
    r = cliente_asesor.get(f"{URL}/resumen", {"estado": "vigente"})
    assert r.status_code == 200
    assert r.json() == {
        "todas": 1,
        "vigente": 0,
        "por_vencer": 0,
        "vencida": 1,
        "no_renovable": 0,
        "nueva": 0,
        "cancelada": 0,
    }
