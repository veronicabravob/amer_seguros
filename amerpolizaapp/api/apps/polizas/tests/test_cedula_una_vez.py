"""HU-057: la cédula del tomador se pide una sola vez (apps.polizas.documentos, design D1–D3).

Datos ficticios. Reutiliza los fixtures de HU-032 (`test_documentos_obligatorios`): se importan
y se piden por nombre, de ahí el `noqa: F811` del archivo.
"""

# ruff: noqa: F811

from io import StringIO

import pytest
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.clientes.models import ArchivoCliente
from apps.core import adjuntos
from apps.core.models import Bitacora
from apps.polizas import archivos, documentos, emision, services

from .test_documentos_obligatorios import (  # noqa: F401 — fixtures de HU-032
    TRES,
    adjuntar,
    admin,
    archivos_en_disco,
    autos,
    cedula_en_ficha,
    config,
    datos,
    medios,
    pdf,
    todos,
    tomador,
)

pytestmark = pytest.mark.usefixtures("hoy_fijo")

CEDULA_FICHA = ArchivoCliente.TipoDocumento.CEDULA


def cedulas_en_ficha(cliente):
    return cliente.archivos.filter(eliminado=False, tipo_documento=CEDULA_FICHA)


@pytest.fixture
def con_cedula_en_poliza(autos, config, crear_poliza, tomador, admin):
    """Una póliza anterior del tomador con su cédula cargada sólo en la póliza (antes de HU-057)."""
    ramo, aseguradora = config
    poliza = crear_poliza(ramo=ramo, aseguradora=aseguradora, cliente=tomador, asesor=admin)
    adjuntar(poliza, "cedula", "cedula-anterior.pdf")
    return poliza


# --- D1: requeridos y verificación --------------------------------------------------------------


def test_hu057_ca1_la_cedula_de_otra_poliza_cumple_el_requisito(con_cedula_en_poliza, config):
    ramo, _ = config
    requeridos = documentos.requeridos(ramo, con_cedula_en_poliza.cliente)
    assert [(r["tipo"], r["origen"]) for r in requeridos] == [
        ("poliza", "cargar"),
        ("tarjeta_propiedad", "cargar"),
        ("cedula", "otra_poliza"),
    ]


def test_hu057_ca1_emitir_sin_cedula_para_el_mismo_cliente(con_cedula_en_poliza, admin, datos):
    sin_cedula = {t: pdf(f"{t}.pdf") for t in ("poliza", "tarjeta_propiedad")}
    nueva = emision.crear_poliza(admin, datos(numero="AUT-NUEVA-57"), documentos=sin_cedula)
    assert documentos.pendientes(nueva) == []
    assert not nueva.archivos.filter(tipo_documento="cedula").exists()


def test_hu057_ca1_la_ficha_tiene_prioridad(con_cedula_en_poliza, config, tomador):
    ramo, _ = config
    cedula_en_ficha(tomador)
    assert documentos.requeridos(ramo, tomador)[2]["origen"] == "cliente"


def test_hu057_rn1_una_cedula_eliminada_de_la_poliza_no_cuenta(con_cedula_en_poliza, admin, datos):
    adjuntos.marcar_eliminado(con_cedula_en_poliza.archivos.get(), admin)
    sin_cedula = {t: pdf(f"{t}.pdf") for t in ("poliza", "tarjeta_propiedad")}
    with pytest.raises(ValidationError) as error:
        emision.crear_poliza(admin, datos(numero="AUT-NUEVA-57"), documentos=sin_cedula)
    assert list(error.value.message_dict) == ["documento_cedula"]


def test_hu057_rn1_la_cedula_de_otro_cliente_no_cuenta(
    con_cedula_en_poliza, config, crear_cliente_poliza
):
    ramo, _ = config
    otro = crear_cliente_poliza(nombre="Otro Ficticio SAS")
    assert documentos.requeridos(ramo, otro)[2]["origen"] == "cargar"


def test_hu057_endpoint_documentos_requeridos_con_otra_poliza(
    con_cedula_en_poliza, cliente_admin, config, tomador
):
    ramo, _ = config
    r = cliente_admin.get(f"/api/polizas/documentos-requeridos?ramo={ramo.pk}&cliente={tomador.pk}")
    assert r.status_code == 200
    assert r.json()[2] == {"tipo": "cedula", "etiqueta": "Cédula", "origen": "otra_poliza"}


# --- D1: pendientes --------------------------------------------------------------------------


def test_hu057_ca3_pendientes_de_otra_poliza_del_cliente(
    con_cedula_en_poliza, crear_poliza, config, tomador, admin, usuario_admin
):
    ramo, aseguradora = config
    otra = crear_poliza(ramo=ramo, aseguradora=aseguradora, cliente=tomador, asesor=admin)
    assert documentos.pendientes(otra) == ["poliza", "tarjeta_propiedad"]
    assert documentos.pendientes(con_cedula_en_poliza) == ["poliza", "tarjeta_propiedad"]
    detalle = services.detalle(usuario_admin, otra.pk)
    assert [d["tipo"] for d in detalle["documentos"]["pendientes"]] == [
        "poliza",
        "tarjeta_propiedad",
    ]


def test_hu057_ca3_listado_y_filtro(
    con_cedula_en_poliza, crear_poliza, crear_cliente_poliza, config, tomador, admin, cliente_admin
):
    ramo, aseguradora = config
    misma = crear_poliza(
        ramo=ramo, aseguradora=aseguradora, cliente=tomador, asesor=admin, numero="AUT-MISMO"
    )
    adjuntar(misma, "poliza")
    adjuntar(misma, "tarjeta_propiedad")
    ajena = crear_poliza(
        ramo=ramo,
        aseguradora=aseguradora,
        cliente=crear_cliente_poliza(nombre="Sin Cedula Ficticio"),
        asesor=admin,
        numero="AUT-AJENA",
    )
    adjuntar(ajena, "poliza")
    adjuntar(ajena, "tarjeta_propiedad")

    listado = cliente_admin.get("/api/polizas").json()
    por_numero = {f["numero"]: f["documentos_pendientes"] for f in listado["resultados"]}
    assert por_numero["AUT-MISMO"] == []
    assert [d["tipo"] for d in por_numero["AUT-AJENA"]] == ["cedula"]

    filtrado = cliente_admin.get("/api/polizas?documentos=pendientes").json()
    numeros = {f["numero"] for f in filtrado["resultados"]}
    assert "AUT-MISMO" not in numeros
    assert "AUT-AJENA" in numeros
    # La anterior sólo tiene la cédula: le faltan la póliza y la tarjeta.
    assert con_cedula_en_poliza.numero in numeros


def test_hu057_pendientes_por_poliza_sin_n_mas_1(
    con_cedula_en_poliza, crear_poliza, crear_cliente_poliza, config, admin
):
    ramo, aseguradora = config
    for n in range(6):
        crear_poliza(
            ramo=ramo,
            aseguradora=aseguradora,
            cliente=crear_cliente_poliza(nombre=f"Cliente Ficticio {n}"),
            asesor=admin,
        )
    polizas = list(
        services._con_relaciones(services.polizas_visibles(admin)).order_by("id")  # noqa: SLF001
    )
    with CaptureQueriesContext(connection) as consultas:
        resultado = documentos.pendientes_por_poliza(polizas)
    assert len(consultas) <= 3
    assert resultado[con_cedula_en_poliza.pk] == ["poliza", "tarjeta_propiedad"]


# --- D2: copia a la ficha ----------------------------------------------------------------------


def test_hu057_ca2_la_cedula_cargada_en_la_emision_queda_en_la_ficha(
    autos, admin, datos, tomador, medios
):
    poliza = emision.crear_poliza(admin, datos(), documentos=todos())
    copia = cedulas_en_ficha(tomador).get()
    original = poliza.archivos.get(tipo_documento="cedula")
    assert copia.sha256 == original.sha256
    assert copia.archivo.name != original.archivo.name
    assert len(archivos_en_disco(medios)) == 4
    evento = Bitacora.objects.get(entidad="clientes.Cliente", entidad_id=str(tomador.pk))
    assert evento.resumen == f"Tomó la cédula {copia.nombre} de la póliza {poliza.numero}"
    assert evento.datos["tipo_documento"] == "cedula"


def test_hu057_ca2_no_copia_si_la_ficha_ya_tiene_cedula(autos, admin, datos, tomador):
    cedula_en_ficha(tomador)
    emision.crear_poliza(admin, datos(), documentos=todos())
    assert cedulas_en_ficha(tomador).count() == 1


def test_hu057_ca2_la_cedula_cargada_en_archivos_queda_en_la_ficha(
    autos, crear_poliza, tomador, admin
):
    poliza = crear_poliza(cliente=tomador, asesor=admin)
    archivos.subir(admin, poliza.pk, pdf("cedula.pdf"), tipo_documento="cedula")
    assert cedulas_en_ficha(tomador).count() == 1
    archivos.subir(admin, poliza.pk, pdf("otro.pdf"), tipo_documento="poliza")
    assert cedulas_en_ficha(tomador).count() == 1


def test_hu057_ca2_si_la_emision_falla_no_queda_la_copia(
    autos, admin, datos, tomador, medios, monkeypatch
):
    def falla(*args, **kwargs):
        raise RuntimeError("falla ficticia después de copiar")

    monkeypatch.setattr(emision.BorradorPoliza.objects, "filter", falla)
    with pytest.raises(RuntimeError):
        emision.crear_poliza(admin, datos(), documentos=todos())
    assert not cedulas_en_ficha(tomador).exists()
    assert archivos_en_disco(medios) == []


def test_hu057_rn2_eliminar_la_copia_no_elimina_la_de_la_poliza(autos, admin, datos, tomador):
    poliza = emision.crear_poliza(admin, datos(), documentos=todos())
    adjuntos.marcar_eliminado(cedulas_en_ficha(tomador).get(), admin)
    assert poliza.archivos.filter(tipo_documento="cedula", eliminado=False).exists()
    # Sigue contando: está en la póliza.
    assert documentos.cedula_del_tomador(tomador)


# --- D3: comando ---------------------------------------------------------------------------------


def _correr(*args) -> str:
    salida = StringIO()
    call_command("copiar_cedulas_a_ficha", *args, stdout=salida)
    return salida.getvalue()


def test_hu057_ca4_el_comando_simula_por_omision(con_cedula_en_poliza, tomador, medios):
    antes = len(archivos_en_disco(medios))
    salida = _correr()
    assert "Simulación" in salida
    assert "con cédula en una póliza: 1" in salida
    assert not cedulas_en_ficha(tomador).exists()
    assert len(archivos_en_disco(medios)) == antes


def test_hu057_ca4_el_comando_aplica_y_es_idempotente(
    con_cedula_en_poliza, crear_poliza, crear_cliente_poliza, config, admin
):
    ramo, aseguradora = config
    ya_tiene = crear_cliente_poliza(nombre="Ya Tiene Ficticio")
    cedula_en_ficha(ya_tiene)
    con_ficha = crear_poliza(ramo=ramo, aseguradora=aseguradora, cliente=ya_tiene, asesor=admin)
    adjuntar(con_ficha, "cedula")

    salida = _correr("--aplicar")
    assert "cédulas copiadas a la ficha: 1" in salida
    copia = cedulas_en_ficha(con_cedula_en_poliza.cliente).get()
    assert copia.nombre == "cedula-anterior.pdf"
    assert cedulas_en_ficha(ya_tiene).count() == 1

    assert "cédulas copiadas a la ficha: 0" in _correr("--aplicar")
    assert TRES  # el fixture de líneas sigue siendo el de HU-032
