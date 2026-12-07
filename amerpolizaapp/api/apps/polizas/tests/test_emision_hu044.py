"""HU-044: contrato como documento, número único en toda la agencia y observaciones.

Datos ficticios. Complementa `test_emision*.py` y `test_documentos_obligatorios.py`.
"""

import json
from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test.client import MULTIPART_CONTENT

from apps.catalogos.models import ComisionRamo, RamoPrincipal
from apps.catalogos.tests.lineas import Linea, linea
from apps.core import adjuntos
from apps.core.excepciones import ReglaDeNegocio
from apps.polizas import documentos, emision, renovacion
from apps.polizas.models import ArchivoPoliza, Poliza

from .conftest import HOY

pytestmark = pytest.mark.usefixtures("hoy_fijo")

D = Decimal
PDF = b"%PDF-1.4\n% ficticio de prueba\n%%EOF\n"


def pdf(nombre="documento.pdf"):
    return SimpleUploadedFile(nombre, PDF, content_type="application/pdf")


@pytest.fixture(autouse=True)
def medios(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / "media"


@pytest.fixture
def admin(usuario_admin, crear_vendedor, crear_sede):
    crear_vendedor(usuario=usuario_admin, sede=crear_sede("Duitama"))
    return usuario_admin


@pytest.fixture
def config(crear_ramo, crear_aseguradora):
    ramo = crear_ramo()  # Autos/Vehículos · Livianos
    aseguradora = crear_aseguradora(pct_iva=D("19"))
    ComisionRamo.objects.create(ramo=ramo, aseguradora=aseguradora, pct=D("15"))
    return ramo, aseguradora


@pytest.fixture
def tomador(crear_cliente_poliza):
    return crear_cliente_poliza(nombre="Tomador Ficticio Contratos SAS")


@pytest.fixture
def datos(config, tomador):
    ramo, aseguradora = config

    def _datos(**extra):
        datos = {
            "tipo": "Individual",
            "numero": "CUM-4401-26",
            "cliente_id": tomador.pk,
            "aseguradora_id": aseguradora.pk,
            "ramo_id": ramo.pk,
            "fecha_inicio": HOY,
            "fecha_fin": HOY + timedelta(days=365),
            "riesgo": "Contrato de obra ficticio 44",
            "prima_neta": D("1000000"),
            **extra,
        }
        # HU-051: obligatoria; por omisión, hoy o el inicio si es anterior.
        datos.setdefault("fecha_expedicion", min(HOY, datos.get("fecha_inicio") or HOY))
        return datos

    return _datos


# --- D1: contrato ----------------------------------------------------------------------------


def test_hu044_d1_una_linea_puede_exigir_el_contrato(admin, datos):
    autos = linea(Linea.AUTOS)
    autos.documentos_obligatorios = ["contrato"]
    autos.save()

    with pytest.raises(ValidationError) as error:
        emision.crear_poliza(admin, datos())

    assert error.value.message_dict == {
        "documento_contrato": [f"Carga el contrato: es obligatorio en el ramo {autos.nombre}"]
    }
    poliza = emision.crear_poliza(admin, datos(), documentos={"contrato": pdf("contrato.pdf")})
    assert list(poliza.archivos.values_list("tipo_documento", flat=True)) == ["contrato"]


def test_hu044_d1_el_contrato_opcional_se_guarda_aunque_la_linea_no_lo_exija(admin, datos):
    poliza = emision.crear_poliza(admin, datos(), documentos={"contrato": pdf("obra.pdf")})

    archivo = poliza.archivos.get()
    assert (archivo.tipo_documento, archivo.nombre) == ("contrato", "obra.pdf")
    assert archivo.get_tipo_documento_display() == "Contrato"


def test_hu044_d1_contrato_por_el_multipart(admin, cliente_admin, datos):
    r = cliente_admin.post(
        "/api/polizas/con-documentos",
        {"datos": json.dumps(datos(), default=str), "documento_contrato": pdf("contrato.pdf")},
        content_type=MULTIPART_CONTENT,
    )

    assert r.status_code == 201, r.content
    archivos = cliente_admin.get(f"/api/polizas/{r.json()['id']}/archivos").json()
    assert [a["tipo_documento_texto"] for a in archivos] == ["Contrato"]


def test_hu044_d1_la_linea_acepta_el_contrato_por_el_api(cliente_admin, db):
    nueva = cliente_admin.post(
        "/api/parametros/ramos-principales",
        {"nombre": "Cumplimiento Ficticio", "documentos_obligatorios": ["contrato", "poliza"]},
    )

    assert nueva.status_code == 201, nueva.content
    assert nueva.json()["documentos_obligatorios"] == ["poliza", "contrato"]
    assert RamoPrincipal.objects.get(pk=nueva.json()["id"]).documentos_obligatorios == [
        "poliza",
        "contrato",
    ]


def test_hu044_d1_el_contrato_en_la_pestana_archivos(admin, cliente_admin, datos):
    poliza = emision.crear_poliza(admin, datos())

    r = cliente_admin.post(
        f"/api/polizas/{poliza.pk}/archivos",
        {"archivo": pdf("contrato-firmado.pdf"), "tipo_documento": "contrato"},
        content_type=MULTIPART_CONTENT,
    )

    assert r.status_code == 201, r.content
    assert r.json()["tipo_documento_texto"] == "Contrato"


# --- D2: renovación y número único ----------------------------------------------------------


@pytest.fixture
def origen(admin, config, crear_poliza):
    ramo, aseguradora = config
    poliza = crear_poliza(
        numero="CUM-4400-25",
        inicio=-355,
        fin=10,
        ramo=ramo,
        aseguradora=aseguradora,
        asesor=admin,
        vendedor=admin.vendedor,
        riesgo="Contrato de obra ficticio 44",
        observaciones="Nota de la vigencia anterior",
    )
    registro = adjuntos.preparar(
        ArchivoPoliza(poliza=poliza, tipo_documento="contrato"), pdf("contrato.pdf")
    )
    registro.save()
    return poliza


def _datos_renovacion(admin, origen, **extra):
    propuesta = renovacion.propuesta(admin, origen.pk)
    datos = {k: v for k, v in propuesta["datos"].items() if k != "cliente_nombre"}
    expedicion = min(HOY, datos["fecha_inicio"])  # HU-051: obligatoria
    return {**datos, "numero": "CUM-4400-26", "fecha_expedicion": expedicion, **extra}


def test_hu044_d2_la_renovacion_no_reutiliza_el_numero_de_la_anterior(admin, origen):
    with pytest.raises(ReglaDeNegocio) as error:
        renovacion.renovar(admin, origen.pk, _datos_renovacion(admin, origen, numero="cum-4400-25"))

    assert error.value.codigo == "numero_duplicado"
    origen.refresh_from_db()
    assert origen.estado == Poliza.Estado.VIGENTE


def test_hu044_d2_la_renovacion_puede_usar_un_numero_de_otra_aseguradora(
    admin, origen, config, crear_poliza, crear_aseguradora
):
    ramo, _ = config
    crear_poliza(numero="OTRA-1", ramo=ramo, aseguradora=crear_aseguradora(nombre="Otra Ficticia"))

    nueva = renovacion.renovar(admin, origen.pk, _datos_renovacion(admin, origen, numero="OTRA-1"))

    assert nueva.numero == "OTRA-1"


def test_hu044_la_renovacion_copia_el_contrato_pero_no_las_observaciones(admin, origen):
    nueva = renovacion.renovar(admin, origen.pk, _datos_renovacion(admin, origen))

    assert nueva.observaciones == ""
    copia = nueva.archivos.get()
    assert (copia.tipo_documento, copia.nombre) == ("contrato", "contrato.pdf")
    assert copia.archivo.name != origen.archivos.get().archivo.name
    assert "observaciones" not in renovacion.propuesta(admin, origen.pk)["datos"]


def test_hu044_el_contrato_de_la_anterior_cumple_el_exigido(admin, origen):
    linea = origen.ramo.ramo_principal
    linea.documentos_obligatorios = ["contrato"]
    linea.save()
    requeridos = documentos.requeridos(origen.ramo, origen.cliente, origen)
    assert requeridos == [{"tipo": "contrato", "etiqueta": "Contrato", "origen": "poliza_anterior"}]

    nueva = renovacion.renovar(admin, origen.pk, _datos_renovacion(admin, origen))

    assert list(nueva.archivos.values_list("tipo_documento", flat=True)) == ["contrato"]
    assert documentos.pendientes(nueva) == []


def test_hu044_un_contrato_nuevo_reemplaza_al_de_la_anterior(admin, origen):
    nueva = renovacion.renovar(
        admin,
        origen.pk,
        _datos_renovacion(admin, origen),
        documentos={"contrato": pdf("contrato-2027.pdf")},
    )

    assert list(nueva.archivos.values_list("nombre", flat=True)) == ["contrato-2027.pdf"]
