"""HU-040 — aviso de posibles duplicados al crear un cliente (datos inventados)."""

from apps.clientes.models import Cliente
from apps.clientes.services import posibles_duplicados

URL = "/api/clientes/posibles-duplicados"


def _ids(resultado):
    return [r["id"] for r in resultado]


def test_por_nombre_limpio_y_con_documento_casi_igual(crear_cliente):
    ana = crear_cliente(nombres="Ana María", apellidos="Prueba", documento="52.111.222")
    crear_cliente(nombres="Ana", apellidos="Otra")

    r = posibles_duplicados(nombres="- ANA MARIA", apellidos="prueba", documento="52111223")

    assert _ids(r) == [ana.pk]
    assert r[0]["motivos"] == [
        "Mismo nombre",
        "Documento casi igual (un dígito distinto o dos intercambiados)",
    ]


def test_un_nombre_de_una_palabra_no_basta(crear_cliente):
    crear_cliente(nombres="Ana", apellidos="")

    assert posibles_duplicados(nombres="Ana") == []
    assert posibles_duplicados() == []


def test_por_telefono_y_correo_salvo_los_compartidos(crear_cliente):
    ana = crear_cliente(telefono="+57 311 000 0001", correo="ana@ejemplo.test")
    for _ in range(4):
        crear_cliente(telefono="+57 320 999 0000", correo="agencia@ejemplo.test")

    r = posibles_duplicados(telefono="3110000001", correo="ANA@ejemplo.test ")
    assert _ids(r) == [ana.pk]
    assert r[0]["motivos"] == ["Mismo teléfono", "Mismo correo"]
    assert posibles_duplicados(telefono="3209990000", correo="agencia@ejemplo.test") == []


def test_mismo_documento_con_otro_tipo_y_excluir(crear_cliente):
    ce = crear_cliente(tipo_documento="C.E.", documento="123456789")
    cc = crear_cliente(documento="123.456.789")

    r = posibles_duplicados(tipo_documento="C.C.", documento="123456789")

    assert {x["id"]: x["motivos"] for x in r} == {
        ce.pk: ["Mismo número de documento con otro tipo (C.E.)"],
        cc.pk: ["Mismo número de documento"],
    }
    assert _ids(posibles_duplicados(tipo_documento="C.C.", documento="123456789", excluir_id=cc.pk))
    assert cc.pk not in _ids(
        posibles_duplicados(tipo_documento="C.C.", documento="123456789", excluir_id=cc.pk)
    )


def test_no_lista_borradores_y_respeta_el_limite(crear_cliente):
    crear_cliente(nombres="Ana", apellidos="Prueba", es_borrador=True)
    for _ in range(3):
        crear_cliente(nombres="Luis", apellidos="Prueba")

    assert posibles_duplicados(nombres="Ana", apellidos="Prueba") == []
    assert len(posibles_duplicados(nombres="Luis", apellidos="Prueba", limite=2)) == 2


def test_endpoint(cliente_tecnico, crear_cliente):
    ana = crear_cliente(
        tipo=Cliente.Tipo.EMPRESA, tipo_documento="NIT", documento="900.123.456-7",
        razon_social="ACME S.A.S.",
    )  # fmt: skip

    r = cliente_tecnico.get(f"{URL}?razon_social=Acme%20SAS&tipo_documento=NIT")

    assert r.status_code == 200
    assert r.json() == [
        {
            "id": ana.pk,
            "nombre": "ACME S.A.S.",
            "tipo": "Empresa",
            "tipo_documento": "NIT",
            "documento": "900.123.456-7",
            "telefono": ana.telefono,
            "correo": "",
            "estado": "Prospecto",
            "motivos": ["Mismo nombre"],
        }
    ]


def test_endpoint_exige_permiso_de_crear(cliente_api):
    assert cliente_api.get(URL).status_code == 401
