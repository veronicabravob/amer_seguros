"""HU-004 — contrato de `/api/aseguradoras`."""

import pytest

from apps.catalogos import services
from apps.catalogos.models import Aseguradora

from .conftest import datos_aseguradora, nit_con_dv

URL = "/api/aseguradoras"


def test_hu004_ca1_crea_y_responde_201(cliente_admin):
    r = cliente_admin.post(URL, datos_aseguradora(nit="9001234568"))

    assert r.status_code == 201, r.content
    cuerpo = r.json()
    assert cuerpo["nit"] == "900.123.456-8"
    assert cuerpo["activa"] is True
    assert cuerpo["ramos"] == 0
    assert cuerpo["pct_iva"] == "19.00"
    assert {"id", "creado_en", "pct_retencion_ica", "link_pago"} <= set(cuerpo)


def test_hu004_ca1_aparece_en_el_listado(cliente_admin):
    cliente_admin.post(URL, datos_aseguradora(nombre="Seguros Nuevos"))

    r = cliente_admin.get(URL)

    assert r.status_code == 200
    assert [a["nombre"] for a in r.json()] == ["Seguros Nuevos"]


def test_hu004_ca2_nit_duplicado_responde_409_con_campo(cliente_admin):
    cliente_admin.post(URL, datos_aseguradora())

    r = cliente_admin.post(URL, datos_aseguradora(nombre="Otra"))

    assert r.status_code == 409
    assert r.json() == {
        "codigo": "nit_duplicado",
        "mensaje": "Ya existe una aseguradora con este NIT",
        "campo": "nit",
    }


def test_hu004_ca3_sin_nombre_responde_422(cliente_admin):
    r = cliente_admin.post(URL, {"nit": nit_con_dv("900111222")})

    assert r.status_code == 422
    assert r.json()["codigo"] == "entrada_invalida"


def test_hu004_ca3_nombre_vacio_responde_422_con_campo(cliente_admin):
    r = cliente_admin.post(URL, datos_aseguradora(nombre=""))

    assert r.status_code == 422
    assert r.json()["campo"] == "nombre"


def test_hu004_ca4_porcentaje_fuera_de_rango_responde_422_con_campo(cliente_admin):
    r = cliente_admin.post(URL, datos_aseguradora(pct_retencion="150"))

    assert r.status_code == 422
    assert r.json()["campo"] == "pct_retencion"
    assert r.json()["mensaje"] == "El porcentaje debe estar entre 0 y 100"


def test_hu004_rn1_dv_invalido_responde_422_en_nit(cliente_admin):
    r = cliente_admin.post(URL, datos_aseguradora(nit="900.123.456-7"))

    assert r.status_code == 422
    assert r.json()["campo"] == "nit"
    assert r.json()["mensaje"] == "El dígito de verificación del NIT no es válido"


def test_hu004_ca5_busca_con_q(cliente_admin):
    cliente_admin.post(URL, datos_aseguradora(nombre="Allianz Seguros", nit="860.026.182-5"))
    cliente_admin.post(URL, datos_aseguradora(nombre="HDI Seguros", nit="860.004.875-6"))

    r = cliente_admin.get(URL, {"q": "860026"})

    assert [a["nombre"] for a in r.json()] == ["Allianz Seguros"]


def test_hu004_rn3_filtra_por_activa(cliente_admin):
    creada = cliente_admin.post(URL, datos_aseguradora()).json()
    cliente_admin.patch(f"{URL}/{creada['id']}/estado", {"activa": False})

    assert cliente_admin.get(URL, {"activa": "true"}).json() == []
    assert len(cliente_admin.get(URL, {"activa": "false"}).json()) == 1


def test_detalle_y_edicion(cliente_admin):
    creada = cliente_admin.post(URL, datos_aseguradora()).json()

    detalle = cliente_admin.get(f"{URL}/{creada['id']}")
    editada = cliente_admin.put(
        f"{URL}/{creada['id']}", datos_aseguradora(telefono="+57 601 999 9999")
    )

    assert detalle.status_code == 200
    assert detalle.json()["nombre"] == "Aseguradora de Prueba"
    assert editada.status_code == 200
    assert editada.json()["telefono"] == "+57 601 999 9999"


def test_id_inexistente_responde_404(cliente_admin):
    assert cliente_admin.get(f"{URL}/999").status_code == 404
    assert cliente_admin.put(f"{URL}/999", datos_aseguradora()).status_code == 404
    assert cliente_admin.patch(f"{URL}/999/estado", {"activa": False}).status_code == 404


def test_hu004_ca6_inactivar_con_polizas_vigentes_responde_409(monkeypatch, cliente_admin):
    creada = cliente_admin.post(URL, datos_aseguradora()).json()
    monkeypatch.setattr(services, "contar_polizas_vigentes", lambda _a: 2)

    r = cliente_admin.patch(f"{URL}/{creada['id']}/estado", {"activa": False})

    assert r.status_code == 409
    assert r.json()["codigo"] == "aseguradora_con_polizas_vigentes"
    assert "2 pólizas vigentes" in r.json()["mensaje"]


def test_hu004_ca6_inactivar_sin_polizas_responde_200(cliente_admin):
    creada = cliente_admin.post(URL, datos_aseguradora()).json()

    r = cliente_admin.patch(f"{URL}/{creada['id']}/estado", {"activa": False})

    assert r.status_code == 200
    assert r.json()["activa"] is False


def test_sin_sesion_responde_401(cliente_api, db):
    assert cliente_api.get(URL).status_code == 401
    assert cliente_api.post(URL, datos_aseguradora()).status_code == 401


def test_el_asesor_puede_consultar(cliente_asesor):
    assert cliente_asesor.get(URL).status_code == 200


@pytest.mark.parametrize(
    ("metodo", "ruta", "cuerpo"),
    [
        ("post", URL, datos_aseguradora()),
        ("put", f"{URL}/{{id}}", datos_aseguradora(telefono="1")),
        ("patch", f"{URL}/{{id}}/estado", {"activa": False}),
    ],
)
def test_el_asesor_no_puede_modificar(cliente_asesor, crear_aseguradora, metodo, ruta, cuerpo):
    existente = crear_aseguradora(nit=nit_con_dv("700000001"))

    r = getattr(cliente_asesor, metodo)(ruta.format(id=existente.pk), cuerpo)

    assert r.status_code == 403
    assert r.json()["codigo"] == "sin_permiso"
    assert Aseguradora.objects.count() == 1
    existente.refresh_from_db()
    assert existente.activa is True
    assert existente.telefono != "1"
