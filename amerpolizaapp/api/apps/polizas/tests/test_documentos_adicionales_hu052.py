"""HU-052: documentos adicionales con nombre al emitir y nombre del documento en los archivos."""

import json
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test.client import MULTIPART_CONTENT

from apps.catalogos.models import ComisionRamo
from apps.core.models import Bitacora
from apps.polizas import archivos, documentos, emision, renovacion
from apps.polizas.models import ArchivoPoliza, Poliza
from apps.usuarios.models import Usuario

from .conftest import HOY

pytestmark = pytest.mark.usefixtures("hoy_fijo")

D = Decimal
PDF = b"%PDF-1.4\n% ficticio de prueba\n%%EOF\n"
URL = "/api/polizas/con-documentos"


def pdf(nombre="soporte.pdf", contenido=PDF):
    return SimpleUploadedFile(nombre, contenido, content_type="application/pdf")


@pytest.fixture(autouse=True)
def medios(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / "media"
    return Path(settings.MEDIA_ROOT)


def en_disco(medios: Path) -> list[Path]:
    return [p for p in medios.rglob("*") if p.is_file()] if medios.exists() else []


@pytest.fixture
def admin(usuario_admin, crear_vendedor, crear_sede):
    crear_vendedor(usuario=usuario_admin, sede=crear_sede("Duitama"))
    return usuario_admin


@pytest.fixture
def datos(crear_ramo, crear_aseguradora, crear_cliente_poliza):
    """Una línea sin documentos obligatorios: sólo viajan los adicionales."""
    ramo, aseguradora = crear_ramo(), crear_aseguradora(pct_iva=D("19"))
    ComisionRamo.objects.create(ramo=ramo, aseguradora=aseguradora, pct=D("15"))
    tomador = crear_cliente_poliza(nombre="Tomador Ficticio SAS")

    def _datos(**extra):
        return {
            "tipo": "Individual",
            "numero": "CUM-5201-26",
            "cliente_id": tomador.pk,
            "aseguradora_id": aseguradora.pk,
            "ramo_id": ramo.pk,
            "fecha_inicio": HOY,
            "fecha_fin": HOY + timedelta(days=365),
            "fecha_expedicion": HOY,
            "riesgo": "Contrato ficticio 52",
            "prima_neta": D("1000000"),
            **extra,
        }

    return _datos


@pytest.fixture
def poliza(crear_poliza, usuario_admin):
    return crear_poliza(asesor=usuario_admin)


# --- CA-1 / CA-2: emitir con otros documentos ------------------------------------------------


def test_hu052_ca1_emite_con_varios_documentos_adicionales_con_nombre(admin, datos):
    poliza = emision.crear_poliza(
        admin,
        datos(),
        otros=[
            (pdf("scan001.pdf"), "  Cámara de   comercio "),
            (pdf("scan002.pdf"), "Pagaré"),
            (pdf("factura.pdf"), "Factura de venta"),
        ],
    )

    guardados = ArchivoPoliza.objects.filter(poliza=poliza).order_by("id")
    assert [(a.descripcion, a.nombre, a.tipo_documento) for a in guardados] == [
        ("Cámara de comercio", "scan001.pdf", "otro"),
        ("Pagaré", "scan002.pdf", "otro"),
        ("Factura de venta", "factura.pdf", "otro"),
    ]
    resumenes = Bitacora.objects.filter(
        entidad="polizas.Poliza", entidad_id=str(poliza.pk), datos__tipo="archivo"
    ).values_list("resumen", flat=True)
    assert "Cargó el archivo Pagaré (scan002.pdf)" in resumenes


def test_hu052_ca2_sin_nombre_no_emite_ni_deja_archivos(admin, datos, medios):
    with pytest.raises(ValidationError) as error:
        emision.crear_poliza(
            admin, datos(), otros=[(pdf("a.pdf"), "Pagaré"), (pdf("b.pdf"), "   ")]
        )

    assert error.value.message_dict == {
        "otro_documento_1": [documentos.MENSAJE_DESCRIPCION_OBLIGATORIA]
    }
    assert not Poliza.objects.exists()
    assert en_disco(medios) == []


def test_hu052_ca2_archivo_no_valido_o_faltante_se_marca_en_su_fila(admin, datos):
    exe = SimpleUploadedFile("programa.exe", b"MZ" + b"\x00" * 30)

    with pytest.raises(ValidationError) as error:
        emision.crear_poliza(admin, datos(), otros=[(exe, "Instalador"), (None, "Factura")])

    assert set(error.value.message_dict) == {"otro_documento_0", "otro_documento_1"}
    assert "Formato no permitido" in error.value.message_dict["otro_documento_0"][0]
    assert not Poliza.objects.exists()


def test_hu052_ca2_nombre_de_mas_de_120_caracteres(admin, datos):
    with pytest.raises(ValidationError) as error:
        emision.crear_poliza(admin, datos(), otros=[(pdf(), "x" * 121)])

    assert error.value.message_dict == {"otro_documento_0": [documentos.MENSAJE_DESCRIPCION_LARGA]}


def test_hu052_tope_de_documentos_adicionales(admin, datos):
    otros = [(pdf(f"d{i}.pdf"), f"Documento {i}") for i in range(documentos.MAXIMO_OTROS + 1)]

    with pytest.raises(ValidationError) as error:
        emision.crear_poliza(admin, datos(), otros=otros)

    assert list(error.value.message_dict) == ["otros_documentos"]


def test_hu052_la_renovacion_tambien_recibe_otros_documentos(admin, datos):
    origen = emision.crear_poliza(
        admin,
        datos(
            fecha_inicio=HOY - timedelta(days=355),
            fecha_fin=HOY + timedelta(days=10),
            fecha_expedicion=HOY - timedelta(days=355),
        ),
    )
    propuesta = renovacion.propuesta(admin, origen.pk)
    nuevos = {k: v for k, v in propuesta["datos"].items() if k != "cliente_nombre"}

    nueva = renovacion.renovar(
        admin,
        origen.pk,
        {**nuevos, "numero": "CUM-5201-27", "fecha_expedicion": HOY},
        otros=[(pdf("pagare.pdf"), "Pagaré renovado")],
    )

    assert list(nueva.archivos.values_list("descripcion", flat=True)) == ["Pagaré renovado"]


def test_hu052_endpoint_multipart_con_otros_documentos(admin, datos, cliente_admin):
    r = cliente_admin.post(
        URL,
        {
            "datos": json.dumps(datos(), default=str),
            "otros_documentos": [pdf("camara.pdf"), pdf("pagare.pdf")],
            "otros_nombres": json.dumps(["Cámara de comercio", "Pagaré"]),
        },
        content_type=MULTIPART_CONTENT,
    )

    assert r.status_code == 201, r.content
    poliza_id = r.json()["id"]
    lista = cliente_admin.get(f"/api/polizas/{poliza_id}/archivos").json()
    assert sorted(a["descripcion"] for a in lista) == ["Cámara de comercio", "Pagaré"]
    assert {a["tipo_documento"] for a in lista} == {"otro"}


def test_hu052_endpoint_sin_nombre_responde_422_en_la_fila(admin, datos, cliente_admin):
    r = cliente_admin.post(
        URL,
        {
            "datos": json.dumps(datos(), default=str),
            "otros_documentos": [pdf("camara.pdf"), pdf("pagare.pdf")],
            "otros_nombres": json.dumps(["Cámara de comercio"]),
        },
        content_type=MULTIPART_CONTENT,
    )

    assert r.status_code == 422
    assert r.json()["campo"] == "otro_documento_1"
    assert not Poliza.objects.exists()


@pytest.mark.parametrize("nombres", ["no es json", json.dumps({"a": 1}), json.dumps([1])])
def test_hu052_endpoint_nombres_mal_formados_422(admin, datos, cliente_admin, nombres):
    r = cliente_admin.post(
        URL,
        {
            "datos": json.dumps(datos(), default=str),
            "otros_documentos": [pdf()],
            "otros_nombres": nombres,
        },
        content_type=MULTIPART_CONTENT,
    )

    assert r.status_code == 422
    assert r.json()["campo"] == "otros_nombres"


# --- CA-3: pestaña Archivos -----------------------------------------------------------------


def test_hu052_ca3_cargar_con_nombre_del_documento(poliza, usuario_admin):
    registro = archivos.subir(
        usuario_admin, poliza.pk, pdf("IMG_2041.pdf"), tipo_documento="otro", descripcion="Pagaré"
    )

    assert (registro.descripcion, registro.nombre) == ("Pagaré", "IMG_2041.pdf")
    evento = Bitacora.objects.filter(entidad_id=str(poliza.pk)).first()
    assert evento.resumen == "Cargó el archivo Pagaré (IMG_2041.pdf)"
    assert evento.datos["descripcion"] == "Pagaré"


def test_hu052_ca3_tipo_otro_exige_nombre_y_los_demas_no(poliza, usuario_admin):
    with pytest.raises(ValidationError) as error:
        archivos.subir(usuario_admin, poliza.pk, pdf(), tipo_documento="otro")
    assert error.value.message_dict == {"descripcion": [documentos.MENSAJE_DESCRIPCION_OBLIGATORIA]}

    sin_tipo = archivos.subir(usuario_admin, poliza.pk, pdf())
    poliza_doc = archivos.subir(usuario_admin, poliza.pk, pdf(), tipo_documento="poliza")
    assert sin_tipo.descripcion == poliza_doc.descripcion == ""


def test_hu052_ca3_endpoint_carga_con_descripcion(poliza, cliente_admin):
    url = f"/api/polizas/{poliza.pk}/archivos"

    r = cliente_admin.post(
        url,
        {"archivo": pdf("scan.pdf"), "tipo_documento": "otro", "descripcion": "Cámara de comercio"},
        content_type=MULTIPART_CONTENT,
    )
    assert r.status_code == 201, r.content
    assert r.json()["descripcion"] == "Cámara de comercio"

    r = cliente_admin.post(
        url, {"archivo": pdf(), "tipo_documento": "otro"}, content_type=MULTIPART_CONTENT
    )
    assert r.status_code == 422
    assert r.json()["campo"] == "descripcion"


# --- CA-4: renombrar -------------------------------------------------------------------------


def test_hu052_ca4_renombrar_deja_el_cambio_en_la_actividad(poliza, usuario_admin):
    registro = archivos.subir(usuario_admin, poliza.pk, pdf("scan.pdf"))

    archivos.renombrar(usuario_admin, registro.pk, " Factura  de venta ")

    registro.refresh_from_db()
    assert registro.descripcion == "Factura de venta"
    evento = Bitacora.objects.filter(accion=Bitacora.Accion.EDITAR).get()
    assert evento.datos["cambios"] == {
        "nombre del documento": {"antes": "", "despues": "Factura de venta"}
    }
    # Sin cambios no se escribe otro evento.
    archivos.renombrar(usuario_admin, registro.pk, "Factura de venta")
    assert Bitacora.objects.filter(accion=Bitacora.Accion.EDITAR).count() == 1


def test_hu052_ca4_un_otro_no_se_queda_sin_nombre(poliza, usuario_admin):
    registro = archivos.subir(
        usuario_admin, poliza.pk, pdf(), tipo_documento="otro", descripcion="Pagaré"
    )

    with pytest.raises(ValidationError):
        archivos.renombrar(usuario_admin, registro.pk, "  ")

    registro.refresh_from_db()
    assert registro.descripcion == "Pagaré"


def test_hu052_ca4_endpoint_renombrar_y_permisos(
    poliza, usuario_admin, cliente_admin, cliente_de, crear_usuario
):
    registro = archivos.subir(usuario_admin, poliza.pk, pdf("scan.pdf"))
    url = f"/api/archivos/{registro.pk}"

    r = cliente_admin.patch(url, {"descripcion": "Pagaré"}, content_type="application/json")
    assert r.status_code == 200, r.content
    assert r.json()["descripcion"] == "Pagaré"

    asesor = cliente_de(crear_usuario(correo="comercial@amerseguros.com", rol=Usuario.Rol.ASESOR))
    r = asesor.patch(url, {"descripcion": "Otro"}, content_type="application/json")
    assert r.status_code == 403
    registro.refresh_from_db()
    assert registro.descripcion == "Pagaré"


# --- CA-5: descarga con el nombre del documento ---------------------------------------------


def test_hu052_ca5_la_descarga_usa_el_nombre_del_documento(poliza, usuario_admin, cliente_admin):
    con_nombre = archivos.subir(
        usuario_admin, poliza.pk, pdf("IMG_2041.pdf"), tipo_documento="otro", descripcion="Pagaré"
    )
    sin_nombre = archivos.subir(usuario_admin, poliza.pk, pdf("caratula.pdf"))

    r = cliente_admin.get(f"/api/archivos/{con_nombre.pk}/descarga")
    assert "Pagar%C3%A9.pdf" in r["Content-Disposition"]
    r = cliente_admin.get(f"/api/archivos/{sin_nombre.pk}/descarga")
    assert "caratula.pdf" in r["Content-Disposition"]


def test_hu052_nombre_descarga_sin_barras_ni_extension_doble():
    registro = ArchivoPoliza(nombre="scan.PDF", descripcion="Factura 1/2")

    assert archivos.nombre_descarga(registro) == "Factura 1-2.PDF"
