"""Contrato HTTP del alta de clientes y de los borradores (HU-009)."""

import pytest

from apps.clientes.models import Cliente
from apps.usuarios.models import Usuario

URL = "/api/clientes"

PERSONA = {
    "tipo": "Persona",
    "tipo_documento": "C.C.",
    "documento": "1052333444",
    "nombres": "Marina",
    "apellidos": "Ficticia Prueba",
    "telefono": "+57 311 000 0001",
}


@pytest.fixture
def cliente_cobros(cliente_de, crear_usuario):
    return cliente_de(
        crear_usuario(correo="cobros@amerseguros.com", nombre="Cobros", rol=Usuario.Rol.COBROS)
    )


@pytest.fixture
def cliente_recepcion(cliente_de, crear_usuario):
    return cliente_de(
        crear_usuario(
            correo="recepcion@amerseguros.com", nombre="Recepción", rol=Usuario.Rol.RECEPCION
        )
    )


def test_crear_responde_201_con_el_cliente_prospecto(cliente_asesor):
    r = cliente_asesor.post(URL, {**PERSONA, "autoriza_datos": True})

    assert r.status_code == 201
    datos = r.json()
    assert datos["estado"] == "Prospecto"
    assert datos["documento"] == "1.052.333.444"
    assert datos["nombre"] == "Marina Ficticia Prueba"
    assert datos["autoriza_datos_por"] == "Carlos Rincón"
    assert datos["autoriza_datos_en"] is not None
    assert datos["es_borrador"] is False
    assert datos["notif_poliza_por_vencer"] is True


def test_recepcion_tambien_crea(cliente_recepcion):
    assert cliente_recepcion.post(URL, PERSONA).status_code == 201


def test_cobros_no_puede_crear(cliente_cobros):
    r = cliente_cobros.post(URL, PERSONA)

    assert r.status_code == 403
    assert r.json()["codigo"] == "sin_permiso"
    assert not Cliente.objects.exists()


def test_sin_sesion_responde_401(cliente_api, db):
    assert cliente_api.post(URL, PERSONA).status_code == 401


def test_ca3_documento_vacio_responde_422_en_el_campo(cliente_asesor):
    r = cliente_asesor.post(URL, {**PERSONA, "documento": ""})

    assert r.status_code == 422
    assert r.json()["campo"] == "documento"
    assert r.json()["mensaje"] == "Este campo es obligatorio"


def test_ca3_documento_repetido_responde_409(cliente_asesor):
    cliente_asesor.post(URL, PERSONA)

    r = cliente_asesor.post(URL, {**PERSONA, "documento": "1.052.333.444"})

    assert r.status_code == 409
    assert r.json() == {
        "codigo": "documento_duplicado",
        "mensaje": "Ya existe un cliente con este documento",
        "campo": "documento",
    }


def test_ca4_correo_invalido_responde_422(cliente_asesor):
    r = cliente_asesor.post(URL, {**PERSONA, "correo": "sin-arroba"})

    assert r.status_code == 422
    assert r.json()["campo"] == "correo"


def test_rn4_ingreso_negativo_responde_422(cliente_asesor):
    r = cliente_asesor.post(URL, {**PERSONA, "ingreso_mensual": "-5"})

    assert r.status_code == 422
    assert not Cliente.objects.exists()


def test_validar_documento(cliente_asesor):
    cliente_asesor.post(URL, PERSONA)

    ocupado = cliente_asesor.get(f"{URL}/validar-documento?tipo_documento=C.C.&doc=1052333444")
    libre = cliente_asesor.get(f"{URL}/validar-documento?tipo_documento=C.C.&doc=79000111")

    assert ocupado.status_code == 200
    assert ocupado.json()["disponible"] is False
    assert ocupado.json()["mensaje"] == "Ya existe un cliente con este documento"
    assert libre.json() == {"disponible": True, "documento": "79.000.111", "mensaje": ""}


def test_validar_documento_exige_rol_de_edicion(cliente_cobros):
    r = cliente_cobros.get(f"{URL}/validar-documento?tipo_documento=C.C.&doc=1")

    assert r.status_code == 403


def test_ciclo_del_borrador(cliente_asesor):
    creado = cliente_asesor.post(URL, {"tipo": "Persona", "nombres": "Medio", "borrador": True})
    assert creado.status_code == 201
    borrador_id = creado.json()["id"]
    assert creado.json()["es_borrador"] is True

    lista = cliente_asesor.get(f"{URL}/borradores").json()
    assert [b["id"] for b in lista] == [borrador_id]
    assert cliente_asesor.get(URL).json()["total"] == 0

    obtenido = cliente_asesor.get(f"{URL}/borradores/{borrador_id}")
    assert obtenido.json()["nombres"] == "Medio"

    datos = {k: v for k, v in PERSONA.items() if k != "tipo"}
    sin_completar = cliente_asesor.put(f"{URL}/borradores/{borrador_id}", {"nombres": "Otra"})
    assert sin_completar.status_code == 200
    assert sin_completar.json()["es_borrador"] is True

    completado = cliente_asesor.put(f"{URL}/borradores/{borrador_id}", {**datos, "borrador": False})
    assert completado.status_code == 200
    assert completado.json()["es_borrador"] is False
    assert cliente_asesor.get(URL).json()["total"] == 1
    assert cliente_asesor.get(f"{URL}/borradores/{borrador_id}").status_code == 404


def test_completar_borrador_sin_minimos_responde_422(cliente_asesor):
    borrador_id = cliente_asesor.post(URL, {"tipo": "Empresa", "borrador": True}).json()["id"]

    r = cliente_asesor.put(f"{URL}/borradores/{borrador_id}", {"borrador": False})

    assert r.status_code == 422


def test_descartar_borrador(cliente_asesor):
    borrador_id = cliente_asesor.post(URL, {"tipo": "Empresa", "borrador": True}).json()["id"]

    r = cliente_asesor.delete(f"{URL}/borradores/{borrador_id}")

    assert r.status_code == 204
    assert cliente_asesor.delete(f"{URL}/borradores/{borrador_id}").status_code == 404


def test_cobros_no_ve_borradores(cliente_cobros):
    assert cliente_cobros.get(f"{URL}/borradores").status_code == 403


def test_recepcion_retoma_y_completa_un_borrador(cliente_recepcion):
    """Retomar un borrador es terminar un alta: basta `clientes.crear` (HU-020 CA-4)."""
    borrador_id = cliente_recepcion.post(URL, {**PERSONA, "borrador": True}).json()["id"]

    assert cliente_recepcion.get(f"{URL}/borradores").status_code == 200
    assert cliente_recepcion.get(f"{URL}/borradores/{borrador_id}").status_code == 200
    r = cliente_recepcion.put(f"{URL}/borradores/{borrador_id}", {**PERSONA, "borrador": False})

    assert r.status_code == 200
    assert r.json()["estado"] == "Prospecto"
