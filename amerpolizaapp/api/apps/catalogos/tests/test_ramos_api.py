"""HU-005 — contrato de `/api/ramos`."""

import pytest

from apps.catalogos import services
from apps.catalogos.models import Ramo

from .conftest import datos_aseguradora, nit_con_dv

URL = "/api/ramos"


@pytest.fixture
def dos_aseguradoras(cliente_admin):
    axa = cliente_admin.post(
        "/api/aseguradoras",
        datos_aseguradora(nombre="AXA Colpatria Seguros", nit=nit_con_dv("860002184")),
    ).json()
    hdi = cliente_admin.post(
        "/api/aseguradoras",
        datos_aseguradora(nombre="HDI Seguros", nit=nit_con_dv("860004875"), pct_iva="16.00"),
    ).json()
    return axa, hdi


def ramo(subramo="Livianos", comisiones=(), **extra):
    return {
        "ramo_principal": "Autos/Vehículos",
        "subramo": subramo,
        "comisiones": list(comisiones),
        **extra,
    }


def test_hu005_ca1_crea_y_responde_201(cliente_admin):
    r = cliente_admin.post(URL, ramo(calcular_iva_gastos=True))

    assert r.status_code == 201, r.content
    cuerpo = r.json()
    assert cuerpo["activo"] is True
    assert cuerpo["calcular_iva_gastos"] is True
    assert cuerpo["mostrar_mapa_oportunidad"] is True
    assert cuerpo["comisiones"] == []
    assert cuerpo["aseguradora_principal"] is None
    assert cuerpo["adicionales"] == 0
    assert "creado_en" in cuerpo


def test_hu005_ca1_ramo_principal_invalido_responde_422(cliente_admin):
    r = cliente_admin.post(URL, ramo(ramo_principal="Mascotas"))

    assert r.status_code == 422
    assert r.json()["campo"] == "ramo_principal"


def test_hu005_ca2_dos_aseguradoras_principal_y_mas_uno(cliente_admin, dos_aseguradoras):
    axa, hdi = dos_aseguradoras

    r = cliente_admin.post(
        URL,
        ramo(
            comisiones=[
                {"aseguradora_id": axa["id"], "pct": "15.00", "gastos_defecto": "45000"},
                {"aseguradora_id": hdi["id"], "pct": "20.00"},
            ]
        ),
    )

    assert r.status_code == 201, r.content
    cuerpo = r.json()
    assert cuerpo["aseguradora_principal"] == "AXA Colpatria Seguros"
    assert cuerpo["adicionales"] == 1
    assert cuerpo["comisiones"] == [
        {
            "aseguradora_id": axa["id"],
            "aseguradora_nombre": "AXA Colpatria Seguros",
            "aseguradora_pct_iva": "19.00",
            "aseguradora_activa": True,
            "pct": "15.00",
            "gastos_defecto": "45000.00",
        },
        {
            "aseguradora_id": hdi["id"],
            "aseguradora_nombre": "HDI Seguros",
            "aseguradora_pct_iva": "16.00",
            "aseguradora_activa": True,
            "pct": "20.00",
            "gastos_defecto": "0.00",
        },
    ]
    listado = cliente_admin.get("/api/aseguradoras").json()
    assert {a["nombre"]: a["ramos"] for a in listado} == {
        "AXA Colpatria Seguros": 1,
        "HDI Seguros": 1,
    }


def test_hu005_ca2_comision_fuera_de_rango_responde_422(cliente_admin, dos_aseguradoras):
    axa, _ = dos_aseguradoras

    r = cliente_admin.post(URL, ramo(comisiones=[{"aseguradora_id": axa["id"], "pct": "101"}]))

    assert r.status_code == 422
    assert r.json()["campo"] == "comisiones"
    assert r.json()["mensaje"] == "El porcentaje debe estar entre 0 y 100"


def test_hu005_ca2_aseguradora_repetida_responde_409(cliente_admin, dos_aseguradoras):
    axa, _ = dos_aseguradoras
    fila = {"aseguradora_id": axa["id"], "pct": "10"}

    r = cliente_admin.post(URL, ramo(comisiones=[fila, fila]))

    assert r.status_code == 409
    assert r.json()["codigo"] == "aseguradora_repetida"


def test_hu005_ca3_combinacion_repetida_responde_409(cliente_admin):
    cliente_admin.post(URL, ramo("Livianos"))

    r = cliente_admin.post(URL, ramo("livianos"))

    assert r.status_code == 409
    assert r.json() == {
        "codigo": "ramo_duplicado",
        "mensaje": "Ya existe un ramo con este ramo principal y subramo",
        "campo": "subramo",
    }


def test_hu005_ca5_busqueda_con_q_y_activo(cliente_admin, dos_aseguradoras):
    _, hdi = dos_aseguradoras
    cliente_admin.post(URL, ramo("Livianos"))
    pesados = cliente_admin.post(
        URL, ramo("Pesados", comisiones=[{"aseguradora_id": hdi["id"], "pct": "12"}])
    ).json()

    assert [r["subramo"] for r in cliente_admin.get(URL, {"q": "hdi"}).json()] == ["Pesados"]

    cliente_admin.patch(f"{URL}/{pesados['id']}/estado", {"activo": False})

    assert [r["subramo"] for r in cliente_admin.get(URL, {"activo": "true"}).json()] == ["Livianos"]
    assert [r["subramo"] for r in cliente_admin.get(URL, {"activo": "false"}).json()] == ["Pesados"]


def test_detalle_edicion_y_eliminacion(cliente_admin, dos_aseguradoras):
    axa, _ = dos_aseguradoras
    creado = cliente_admin.post(
        URL, ramo(comisiones=[{"aseguradora_id": axa["id"], "pct": "15"}])
    ).json()

    detalle = cliente_admin.get(f"{URL}/{creado['id']}")
    editado = cliente_admin.put(
        f"{URL}/{creado['id']}", ramo(comisiones=[{"aseguradora_id": axa["id"], "pct": "17.5"}])
    )
    eliminado = cliente_admin.delete(f"{URL}/{creado['id']}")

    assert detalle.status_code == 200
    assert editado.status_code == 200
    assert editado.json()["comisiones"][0]["pct"] == "17.50"
    assert eliminado.status_code == 204
    assert cliente_admin.get(f"{URL}/{creado['id']}").status_code == 404


def test_hu005_rn3_eliminar_con_polizas_responde_409(monkeypatch, cliente_admin):
    creado = cliente_admin.post(URL, ramo()).json()
    monkeypatch.setattr(services, "contar_polizas_del_ramo", lambda _r: 3)

    r = cliente_admin.delete(f"{URL}/{creado['id']}")

    assert r.status_code == 409
    assert r.json()["codigo"] == "ramo_con_polizas"
    assert Ramo.objects.filter(pk=creado["id"]).exists()


def test_id_inexistente_responde_404(cliente_admin):
    assert cliente_admin.get(f"{URL}/999").status_code == 404
    assert cliente_admin.put(f"{URL}/999", ramo()).status_code == 404
    assert cliente_admin.patch(f"{URL}/999/estado", {"activo": False}).status_code == 404
    assert cliente_admin.delete(f"{URL}/999").status_code == 404


def test_sin_sesion_responde_401(cliente_api, db):
    assert cliente_api.get(URL).status_code == 401


def test_el_asesor_puede_consultar(cliente_asesor):
    assert cliente_asesor.get(URL).status_code == 200


@pytest.mark.parametrize(
    ("metodo", "ruta", "cuerpo"),
    [
        ("post", URL, ramo("Nuevo")),
        ("put", f"{URL}/{{id}}", ramo("Cambiado")),
        ("patch", f"{URL}/{{id}}/estado", {"activo": False}),
        ("delete", f"{URL}/{{id}}", None),
    ],
)
def test_el_asesor_no_puede_modificar(usuario_admin, cliente_asesor, metodo, ruta, cuerpo):
    existente = services.crear_ramo(usuario_admin, ramo())
    argumentos = () if cuerpo is None else (cuerpo,)

    r = getattr(cliente_asesor, metodo)(ruta.format(id=existente.pk), *argumentos)

    assert r.status_code == 403
    assert r.json()["codigo"] == "sin_permiso"
    existente.refresh_from_db()
    assert (existente.subramo, existente.activo) == ("Livianos", True)
    assert Ramo.objects.count() == 1


# --- HU-020 RN-2: valores de comisión sólo para el Administrador ----------------------------


@pytest.fixture
def ramo_con_comision(cliente_admin, dos_aseguradoras):
    axa, _ = dos_aseguradoras
    comision = {"aseguradora_id": axa["id"], "pct": "12.50", "gastos_defecto": "8000.00"}
    r = cliente_admin.post(URL, ramo(comisiones=[comision]))
    assert r.status_code == 201, r.content
    return r.json()


def test_hu020_rn2_el_administrador_ve_porcentaje_y_gastos(cliente_admin, ramo_con_comision):
    comision = cliente_admin.get(f"{URL}/{ramo_con_comision['id']}").json()["comisiones"][0]

    assert comision["pct"] == "12.50"
    assert comision["gastos_defecto"] == "8000.00"


def test_hu020_rn2_otro_perfil_recibe_las_comisiones_sin_valores(cliente_asesor, ramo_con_comision):
    lista = cliente_asesor.get(URL).json()
    detalle = cliente_asesor.get(f"{URL}/{ramo_con_comision['id']}").json()

    for comision in (lista[0]["comisiones"][0], detalle["comisiones"][0]):
        assert comision["pct"] is None
        assert comision["gastos_defecto"] is None
        assert comision["aseguradora_nombre"] == "AXA Colpatria Seguros"
    assert detalle["aseguradora_principal"] == "AXA Colpatria Seguros"


def test_hu015_ca2_el_ramo_guarda_si_aplica_iva(cliente_admin):
    assert cliente_admin.post(URL, ramo()).json()["aplica_iva"] is True

    r = cliente_admin.post(URL, ramo(subramo="Vida exenta", aplica_iva=False))

    assert r.status_code == 201
    assert r.json()["aplica_iva"] is False
    assert Ramo.objects.get(pk=r.json()["id"]).aplica_iva is False


# --- HU-049 D5: el Técnico gestiona ramos sin ver ni cambiar las comisiones ----------------


def test_hu049_el_tecnico_edita_un_ramo_y_se_conservan_las_comisiones(
    cliente_tecnico, ramo_con_comision, dos_aseguradoras
):
    axa, hdi = dos_aseguradoras
    detalle = cliente_tecnico.get(f"{URL}/{ramo_con_comision['id']}").json()
    assert detalle["comisiones"][0]["pct"] is None

    r = cliente_tecnico.put(
        f"{URL}/{ramo_con_comision['id']}",
        ramo(
            subramo="Livianos particulares",
            # Lo que envía el formulario sin comisiones; un porcentaje recibido se ignora.
            comisiones=[{"aseguradora_id": axa["id"], "pct": "99"}, {"aseguradora_id": hdi["id"]}],
        ),
    )

    assert r.status_code == 200, r.content
    guardado = Ramo.objects.get(pk=ramo_con_comision["id"])
    assert guardado.subramo == "Livianos particulares"
    comisiones = {
        c.aseguradora_id: (str(c.pct), str(c.gastos_defecto)) for c in guardado.comisiones.all()
    }
    assert comisiones == {axa["id"]: ("12.50", "8000.00"), hdi["id"]: ("0.00", "0.00")}


def test_hu049_el_tecnico_crea_un_ramo_con_comisiones_en_cero(cliente_tecnico, dos_aseguradoras):
    axa, _ = dos_aseguradoras

    r = cliente_tecnico.post(
        URL, ramo(subramo="Pesados", comisiones=[{"aseguradora_id": axa["id"]}])
    )

    assert r.status_code == 201, r.content
    comision = Ramo.objects.get(pk=r.json()["id"]).comisiones.get()
    assert (comision.pct, comision.gastos_defecto) == (0, 0)


def test_hu049_el_administrador_sigue_obligado_a_dar_el_porcentaje(cliente_admin, dos_aseguradoras):
    axa, _ = dos_aseguradoras

    r = cliente_admin.post(URL, ramo(comisiones=[{"aseguradora_id": axa["id"]}]))

    assert r.status_code == 422
    assert r.json()["campo"] == "comisiones"
