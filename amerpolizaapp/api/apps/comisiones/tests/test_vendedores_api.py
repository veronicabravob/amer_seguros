"""HU-017: contrato de `/api/vendedores` (design D7)."""

import pytest

from apps.comisiones.models import Vendedor
from apps.usuarios.models import Usuario

URL = "/api/vendedores"


@pytest.fixture
def cuerpo(crear_sede):
    sede = crear_sede("Tunja")

    def _cuerpo(**extra):
        return {
            "nombre": "Álvaro Rueda Tovar",
            "tipo_persona": "Natural",
            "tipo_documento": "C.C.",
            "documento": "1.098.100.201",
            "sede_id": sede.pk,
            "pct_comision": "10.00",
            "base_comision": "prima_neta",
            **extra,
        }

    return _cuerpo


def test_hu017_ca1_post_201_y_aparece_en_el_listado(cliente_admin, cuerpo):
    r = cliente_admin.post(URL, cuerpo(pct_retencion="10"))

    assert r.status_code == 201, r.content
    c = r.json()
    assert (c["nombre"], c["sede"], c["base_comision_texto"]) == (
        "Álvaro Rueda Tovar",
        "Tunja",
        "Prima neta",
    )
    assert c["pct_comision"] == "10.00"
    assert c["usuario"] is None
    listado = cliente_admin.get(URL).json()
    assert [v["nombre"] for v in listado["resultados"]] == ["Álvaro Rueda Tovar"]
    assert listado["conteos"] == {"activos": 1, "inactivos": 0}


def test_hu017_ca2_documento_repetido_409(cliente_admin, cuerpo):
    cliente_admin.post(URL, cuerpo())

    r = cliente_admin.post(URL, cuerpo(nombre="Otro"))

    assert r.status_code == 409
    assert r.json() == {
        "codigo": "documento_duplicado",
        "mensaje": "Ya existe un vendedor con este documento",
        "campo": "documento",
    }


def test_hu017_ca3_nit_errado_422(cliente_admin, cuerpo):
    r = cliente_admin.post(
        URL, cuerpo(tipo_persona="Jurídica", tipo_documento="NIT", documento="901900100-1")
    )

    assert r.status_code == 422
    assert r.json()["campo"] == "documento"


def test_hu017_porcentaje_fuera_de_rango_422(cliente_admin, cuerpo):
    assert cliente_admin.post(URL, cuerpo(pct_comision="100.01")).status_code == 422


def test_hu017_ca5_detalle_y_edicion_con_anios(cliente_admin, cuerpo):
    creado = cliente_admin.post(URL, cuerpo()).json()
    url = f"{URL}/{creado['id']}"

    r = cliente_admin.put(
        url,
        cuerpo(
            comisiones_por_anio=True,
            comisiones_anuales=[{"anio": 1, "pct": "12"}, {"anio": 2, "pct": "8"}],
        ),
    )

    assert r.status_code == 200, r.content
    assert cliente_admin.get(url).json()["comisiones_anuales"] == [
        {"anio": 1, "pct": "12.00"},
        {"anio": 2, "pct": "8.00"},
    ]


def test_hu017_ca6_busqueda_y_pestanas(cliente_admin, crear_vendedor):
    crear_vendedor("John Gaitán", documento="79.100.206")
    crear_vendedor("Ana Rivera", documento="52.300.400", activo=False)

    assert [v["nombre"] for v in cliente_admin.get(f"{URL}?q=79100").json()["resultados"]] == [
        "John Gaitán"
    ]
    inactivos = cliente_admin.get(f"{URL}?activo=false").json()
    assert [v["nombre"] for v in inactivos["resultados"]] == ["Ana Rivera"]
    assert inactivos["conteos"] == {"activos": 1, "inactivos": 1}


def test_hu017_d6_patch_estado(cliente_admin, crear_vendedor):
    vendedor = crear_vendedor("V")

    r = cliente_admin.patch(f"{URL}/{vendedor.pk}/estado", {"activo": False})

    assert r.status_code == 200
    assert r.json()["activo"] is False
    vendedor.refresh_from_db()
    assert vendedor.activo is False


def test_hu017_d7_usuario_enlazado_en_la_respuesta(cliente_admin, usuario_asesor, crear_vendedor):
    vendedor = crear_vendedor(usuario=usuario_asesor)

    c = cliente_admin.get(f"{URL}/{vendedor.pk}").json()

    assert (c["usuario_id"], c["usuario"]) == (usuario_asesor.pk, "Carlos Rincón")


def test_hu017_d7_404(cliente_admin, cuerpo):
    assert cliente_admin.get(f"{URL}/999999").status_code == 404
    assert cliente_admin.put(f"{URL}/999999", cuerpo()).status_code == 404


@pytest.mark.parametrize("rol", [Usuario.Rol.ASESOR, Usuario.Rol.COBROS, Usuario.Rol.RECEPCION])
def test_hu017_d7_solo_el_administrador(rol, cliente_de, crear_usuario, crear_vendedor, cuerpo):
    otro = cliente_de(crear_usuario(correo="otro@amerseguros.com", rol=rol))
    vendedor = crear_vendedor("V")

    assert otro.get(URL).status_code == 403
    assert otro.get(f"{URL}/{vendedor.pk}").status_code == 403
    assert otro.post(URL, cuerpo()).status_code == 403
    assert otro.patch(f"{URL}/{vendedor.pk}/estado", {"activo": False}).status_code == 403
    assert Vendedor.objects.count() == 1


def test_hu017_sin_sesion_401(cliente_api):
    assert cliente_api.get(URL).status_code == 401


def test_hu041_filtro_sin_cuenta(cliente_admin, crear_vendedor, crear_usuario):
    cuenta = crear_usuario(
        correo="enlazada@amerseguros.com", nombre="Cuenta Enlazada", rol=Usuario.Rol.ASESOR
    )
    crear_vendedor("Con Cuenta", usuario=cuenta)
    crear_vendedor("Sin Cuenta")

    sin = cliente_admin.get(URL, {"sin_cuenta": "true"}).json()["resultados"]
    con = cliente_admin.get(URL, {"sin_cuenta": "false"}).json()["resultados"]

    assert [v["nombre"] for v in sin] == ["Sin Cuenta"]
    assert [(v["nombre"], v["usuario"]) for v in con] == [("Con Cuenta", "Cuenta Enlazada")]
