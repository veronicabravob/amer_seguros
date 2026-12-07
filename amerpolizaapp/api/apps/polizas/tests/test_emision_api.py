"""HU-014: contrato de los endpoints de emisión y borrador."""

import json
from datetime import timedelta
from decimal import Decimal

import pytest

from apps.catalogos.models import ComisionRamo
from apps.clientes.models import Cliente
from apps.core.models import Bitacora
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
        datos = {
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
        # HU-051: obligatoria; por omisión, hoy o el inicio si es anterior.
        datos.setdefault(
            "fecha_expedicion", min(HOY.isoformat(), datos.get("fecha_inicio") or HOY.isoformat())
        )
        return datos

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


def test_hu049_el_tecnico_emite_sin_ver_la_comision(cliente_tecnico, usuario_asesor, cuerpo):
    """HU-049: el Técnico emite (eligiendo cualquier vendedor) sin ver la comisión."""
    r = cliente_tecnico.post(URL, cuerpo(vendedor_id=usuario_asesor.vendedor.pk))

    assert r.status_code == 201, r.content
    assert r.json()["liquidacion"]["valor_comision"] is None
    assert r.json()["puede_editar"] is True
    assert r.json()["vendedor"] == "Carlos Rincón"


def test_hu014_ca5_duplicado_409(cliente_admin, cuerpo, config):
    assert cliente_admin.post(URL, cuerpo()).status_code == 201
    _, aseguradora = config
    cliente = Poliza.objects.get().cliente

    r = cliente_admin.post(URL, cuerpo(numero="aut-0002-26"))

    assert r.status_code == 409
    assert r.json() == {
        "codigo": "numero_duplicado",
        "mensaje": f"Ya existe la póliza Nº AUT-0002-26 ({aseguradora.nombre}, {cliente.nombre})",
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


def test_hu051_ca2_emitir_sin_expedicion_422(cliente_admin, cuerpo):
    r = cliente_admin.post(URL, cuerpo(fecha_expedicion=None))

    assert r.status_code == 422
    assert r.json()["campo"] == "fecha_expedicion"
    assert r.json()["mensaje"] == "La fecha de expedición es obligatoria"
    assert not Poliza.objects.exists()


def test_hu051_ca2_emitir_con_documentos_sin_expedicion_422(cliente_admin, cuerpo):
    from django.test.client import MULTIPART_CONTENT

    r = cliente_admin.post(
        f"{URL}/con-documentos",
        {"datos": json.dumps(cuerpo(fecha_expedicion=None))},
        content_type=MULTIPART_CONTENT,
    )

    assert r.status_code == 422
    assert r.json()["campo"] == "fecha_expedicion"
    assert not Poliza.objects.exists()


def test_hu014_permisos_de_emision(cliente_api, cliente_de, crear_usuario, cuerpo):
    assert cliente_api.post(URL, cuerpo()).status_code == 401
    # HU-049: el asesor comercial ya no emite.
    asesor = crear_usuario(correo="otro.asesor@amerseguros.com", rol=Usuario.Rol.ASESOR)

    assert cliente_de(asesor).post(URL, cuerpo()).status_code == 403
    assert not Poliza.objects.exists()


def test_hu017_el_asesor_no_asigna_otro_vendedor_422(
    cliente_asesor, usuario_admin, cuerpo, asesor_con_propias
):
    """Alcance «Propias» (matriz previa a HU-049): sólo el vendedor enlazado a su cuenta."""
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
    assert cliente_admin.get(url).json() == {
        "disponible": True,
        "mensaje": "",
        "poliza": None,
        "misma_aseguradora": False,
    }
    cliente_admin.post(URL, cuerpo())

    assert cliente_admin.get(url).json()["disponible"] is False


# --- HU-044 ---------------------------------------------------------------------------------


def test_hu044_validar_numero_trae_la_poliza_existente(cliente_admin, cuerpo, config):
    _, aseguradora = config
    poliza_id = cliente_admin.post(URL, cuerpo()).json()["id"]
    poliza = Poliza.objects.select_related("aseguradora", "cliente").get(pk=poliza_id)
    ref = {
        "id": poliza_id,
        "numero": "AUT-0002-26",
        "aseguradora": poliza.aseguradora.nombre,
        "cliente": poliza.cliente.nombre,
    }

    misma = cliente_admin.get(f"{URL}/validar-numero?num=aut-0002-26&aseguradora={aseguradora.pk}")
    sin = cliente_admin.get(f"{URL}/validar-numero?num=aut-0002-26")

    assert misma.json() == {
        "disponible": False,
        "mensaje": (
            f"Ya existe la póliza Nº AUT-0002-26 ({poliza.aseguradora.nombre}, "
            f"{poliza.cliente.nombre})"
        ),
        "poliza": ref,
        "misma_aseguradora": True,
    }
    assert sin.json()["disponible"] is True
    assert sin.json()["poliza"] == ref


def test_hu044_numero_de_otra_aseguradora_se_permite(
    cliente_admin, cuerpo, config, crear_aseguradora
):
    ramo, _ = config
    otra = crear_aseguradora(nombre="Otra Aseguradora")
    ComisionRamo.objects.create(ramo=ramo, aseguradora=otra, pct=D("10"))
    assert cliente_admin.post(URL, cuerpo()).status_code == 201

    r = cliente_admin.post(URL, cuerpo(aseguradora_id=otra.pk))

    assert r.status_code == 201, r.content
    assert Poliza.objects.count() == 2
    assert cliente_admin.post(URL, cuerpo(aseguradora_id=otra.pk)).status_code == 409


def test_hu044_observaciones_al_emitir_y_editarlas(cliente_admin, cuerpo):
    r = cliente_admin.post(URL, cuerpo(observaciones="  Factura a nombre de la empresa "))
    assert r.status_code == 201, r.content
    poliza_id = r.json()["id"]
    assert r.json()["observaciones"] == "Factura a nombre de la empresa"

    r = cliente_admin.patch(
        f"{URL}/{poliza_id}/observaciones", {"observaciones": "Renovar con el mismo valor"}
    )

    assert r.status_code == 200, r.content
    assert r.json()["observaciones"] == "Renovar con el mismo valor"
    edicion = cliente_admin.get(f"{URL}/{poliza_id}/historial").json()[0]
    assert edicion["tipo"] == "edicion"
    assert edicion["resumen"] == "Editó las observaciones"
    assert edicion["cambios"] == [
        {
            "campo": "observaciones",
            "antes": "Factura a nombre de la empresa",
            "despues": "Renovar con el mismo valor",
        }
    ]


def test_hu044_observaciones_sin_cambio_no_escriben(cliente_admin, cuerpo):
    poliza_id = cliente_admin.post(URL, cuerpo(observaciones="Nota")).json()["id"]
    eventos = Bitacora.objects.count()

    r = cliente_admin.patch(f"{URL}/{poliza_id}/observaciones", {"observaciones": " Nota "})

    assert r.status_code == 200
    assert Bitacora.objects.count() == eventos


def test_hu044_observaciones_largas_422(cliente_admin, cuerpo):
    assert cliente_admin.post(URL, cuerpo(observaciones="x" * 2001)).status_code == 422
    poliza_id = cliente_admin.post(URL, cuerpo()).json()["id"]

    r = cliente_admin.patch(f"{URL}/{poliza_id}/observaciones", {"observaciones": "x" * 2001})

    assert r.status_code == 422


def test_hu044_observaciones_sin_permiso_403(
    cliente_admin, cliente_asesor, cliente_de, crear_usuario, cuerpo
):
    poliza_id = cliente_admin.post(URL, cuerpo()).json()["id"]
    cobros = crear_usuario(correo="cobros@amerseguros.com", rol=Usuario.Rol.COBROS)
    nota = {"observaciones": "Ajena"}

    # HU-049: el asesor comercial no edita pólizas; Cobros edita cualquiera.
    assert cliente_asesor.patch(f"{URL}/{poliza_id}/observaciones", nota).status_code == 403
    assert Poliza.objects.get(pk=poliza_id).observaciones == ""
    assert cliente_de(cobros).patch(f"{URL}/{poliza_id}/observaciones", nota).status_code == 200


def test_hu017_vendedores_endpoint(cliente_admin, cliente_asesor, cliente_tecnico):
    nombres = [a["nombre"] for a in cliente_admin.get(f"{URL}/vendedores").json()]
    assert nombres == ["Laura Gómez", "Carlos Rincón"]  # la propia primero

    # HU-049 D6: el Técnico asigna cualquiera; el asesor comercial ya no emite.
    nombres = [a["nombre"] for a in cliente_tecnico.get(f"{URL}/vendedores").json()]
    assert nombres == ["Carlos Rincón", "Laura Gómez"]
    assert cliente_asesor.get(f"{URL}/vendedores").status_code == 403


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


def test_hu014_ca8_el_borrador_es_privado(cliente_admin, cliente_tecnico):
    cliente_admin.post(f"{URL}/borrador", {"datos": {"numero": "AUT-9"}, "paso": 2})

    assert cliente_tecnico.get(f"{URL}/borrador").status_code == 404


def test_paso_del_borrador_fuera_de_rango(cliente_admin):
    r = cliente_admin.post(f"{URL}/borrador", {"datos": {}, "paso": 7})

    assert r.status_code == 422
