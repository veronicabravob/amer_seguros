"""Contrato HTTP de `GET /api/clientes` (HU-008)."""

import pytest

URL = "/api/clientes"


def test_sin_sesion_responde_401(cliente_api, db):
    assert cliente_api.get(URL).status_code == 401


def test_cualquier_rol_con_sesion_consulta(cliente_asesor, crear_cliente):
    crear_cliente(nombres="Ana", estado="Cliente", correo="ana@correo.co")

    r = cliente_asesor.get(URL)

    assert r.status_code == 200
    datos = r.json()
    assert set(datos) == {
        "resultados",
        "total",
        "total_agencia",
        "pagina",
        "tam",
        "paginas",
        "conteos",
        "ciudades",
    }
    fila = datos["resultados"][0]
    assert set(fila) == {
        "id",
        "tipo",
        "nombre",
        "tipo_documento",
        "documento",
        "telefono",
        "correo",
        "ciudad",
        "estado",
        "polizas",
        "creado_en",
    }
    assert (fila["nombre"], fila["polizas"], fila["estado"]) == ("Ana Prueba", 0, "Cliente")
    assert datos["conteos"] == {"todos": 1, "Cliente": 1, "Prospecto": 0, "Inactivo": 0}
    assert datos["ciudades"] == ["Duitama"]
    assert (datos["tam"], datos["pagina"]) == (25, 1)


def test_filtros_por_query(cliente_admin, crear_cliente):
    crear_cliente(estado="Cliente", ciudad="Duitama", nombres="Uno")
    crear_cliente(estado="Cliente", ciudad="Tunja")

    r = cliente_admin.get(URL, {"estado": "Cliente", "ciudad": "Duitama", "tam": 10})

    assert [c["nombre"] for c in r.json()["resultados"]] == ["Uno Prueba"]
    assert r.json()["total"] == 1


@pytest.mark.parametrize("query", [{"estado": "Borrado"}, {"tipo": "Gobierno"}, {"pagina": "x"}])
def test_valor_desconocido_responde_422(cliente_admin, query):
    r = cliente_admin.get(URL, query)

    assert r.status_code == 422
    assert r.json()["codigo"] == "entrada_invalida"


def test_hu047_convencion_comun_de_filtros(cliente_admin, crear_cliente):
    crear_cliente(estado="Cliente", ciudad="Bogotá, D.C.")
    crear_cliente(estado="Prospecto", ciudad="Tunja")
    crear_cliente(estado="Inactivo", ciudad="Tunja")

    r = cliente_admin.get(f"{URL}?estado=Cliente&estado=Prospecto")
    assert r.status_code == 200 and r.json()["total"] == 2
    assert cliente_admin.get(f"{URL}?estado=Cliente,Inactivo").json()["total"] == 2
    # La ciudad con coma no se parte.
    assert cliente_admin.get(f"{URL}?ciudad=Bogot%C3%A1,%20D.C.").json()["total"] == 1
    assert cliente_admin.get(f"{URL}?ciudad_excluir=tunja").json()["total"] == 1
    assert cliente_admin.get(f"{URL}?tipo_excluir=Raro").status_code == 422
