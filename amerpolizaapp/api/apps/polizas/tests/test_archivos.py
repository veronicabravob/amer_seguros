"""HU-028: archivos adjuntos de la póliza (apps.polizas.archivos, design D1–D8)."""

import hashlib
from pathlib import Path

import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test.client import MULTIPART_CONTENT

from apps.core.excepciones import AccesoNegado
from apps.core.models import Bitacora
from apps.polizas import archivos, services
from apps.polizas.models import ArchivoPoliza
from apps.usuarios.models import Usuario

pytestmark = pytest.mark.usefixtures("hoy_fijo")

PDF = b"%PDF-1.4\n% ficticio de prueba\n%%EOF\n"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
JPG = b"\xff\xd8\xff\xe0" + b"\x00" * 32
ZIP = b"PK\x03\x04" + b"\x00" * 32  # contenedor de Word y Excel (Office Open XML)
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def subido(nombre="poliza-firmada.pdf", contenido=PDF, tipo="application/pdf"):
    return SimpleUploadedFile(nombre, contenido, content_type=tipo)


@pytest.fixture(autouse=True)
def medios(settings, tmp_path):
    """RN-2: cada prueba guarda en su propia carpeta temporal, nunca en el repositorio."""
    settings.MEDIA_ROOT = tmp_path / "media"
    return settings.MEDIA_ROOT


@pytest.fixture
def poliza(crear_poliza, usuario_admin):
    return crear_poliza(asesor=usuario_admin)


# --- CA-1: carga ----------------------------------------------------------------------------


def test_hu028_ca1_guarda_el_archivo_con_sus_datos(poliza, usuario_admin, medios):
    registro = archivos.subir(usuario_admin, poliza.pk, subido())

    assert registro.nombre == "poliza-firmada.pdf"
    assert registro.tamano == len(PDF)
    assert registro.tipo_contenido == "application/pdf"
    assert registro.sha256 == hashlib.sha256(PDF).hexdigest()
    assert registro.creado_por == usuario_admin
    ruta = Path(registro.archivo.path)
    assert ruta.is_relative_to(Path(medios))
    assert ruta.parent.name == str(poliza.pk)
    assert ruta.name != "poliza-firmada.pdf" and ruta.suffix == ".pdf"
    assert ruta.read_bytes() == PDF
    assert services.contadores(poliza)["archivos"] == 1


def test_hu028_ca1_deja_el_evento_en_la_actividad(poliza, usuario_admin):
    registro = archivos.subir(usuario_admin, poliza.pk, subido())

    evento = Bitacora.objects.filter(entidad="polizas.Poliza", entidad_id=str(poliza.pk)).first()
    assert evento.resumen == "Cargó el archivo poliza-firmada.pdf"
    assert evento.datos == {
        "tipo": "archivo",
        "archivo_id": registro.pk,
        "nombre": "poliza-firmada.pdf",
    }


@pytest.mark.parametrize(
    ("nombre", "contenido", "tipo"),
    [
        ("foto.png", PNG, "image/png"),
        ("cedula.JPG", JPG, "image/jpeg"),
        ("cedula.jpeg", JPG, "image/jpeg"),
        ("contrato.DOCX", ZIP, DOCX),
        ("presupuesto.xlsx", ZIP, XLSX),
    ],
)
def test_hu028_rn1_imagenes_validas(poliza, usuario_admin, nombre, contenido, tipo):
    registro = archivos.subir(usuario_admin, poliza.pk, subido(nombre, contenido, "x/y"))
    assert registro.tipo_contenido == tipo


def test_hu028_d1_el_nombre_del_usuario_no_forma_la_ruta(poliza, usuario_admin, medios):
    registro = archivos.subir(usuario_admin, poliza.pk, subido("../../secreto\x00.pdf"))

    assert registro.nombre == "secreto.pdf"
    assert Path(registro.archivo.path).is_relative_to(Path(medios))


def test_hu028_nombre_largo_se_recorta_conservando_la_extension():
    assert archivos.nombre_limpio("a" * 300 + ".pdf") == "a" * 251 + ".pdf"
    assert archivos.nombre_limpio("C:\\Users\\x\\poliza.pdf") == "poliza.pdf"


# --- CA-2 / CA-3: validación ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("archivo", "mensaje"),
    [
        (subido("programa.exe", b"MZ\x90\x00"), archivos.MENSAJE_TIPO),
        (subido("sin-extension", PDF), archivos.MENSAJE_TIPO),
        (subido("nota.txt", b"hola"), archivos.MENSAJE_TIPO),
        (subido("disfrazado.pdf", b"MZ\x90\x00 no es un pdf"), "no corresponde a un PDF válido"),
        (subido("imagen.jpeg", PNG), "no corresponde a un JPG válido"),
        (subido("falso.docx", PDF), "no corresponde a un DOCX válido"),
        (subido("falso.xlsx", PNG), "no corresponde a un XLSX válido"),
        (subido("antiguo.doc", ZIP), archivos.MENSAJE_TIPO),
        (subido("vacio.pdf", b""), archivos.MENSAJE_VACIO),
        (None, archivos.MENSAJE_SIN_ARCHIVO),
    ],
)
def test_hu028_ca2_formato_no_permitido(poliza, usuario_admin, archivo, mensaje):
    with pytest.raises(ValidationError) as error:
        archivos.subir(usuario_admin, poliza.pk, archivo)

    assert mensaje in error.value.message_dict["archivo"][0]
    assert not ArchivoPoliza.objects.exists()


def test_hu028_el_tipo_de_contenido_cabe_en_la_columna():
    """SQLite no aplica `max_length`; PostgreSQL sí: el MIME más largo debe caber."""
    campo = ArchivoPoliza._meta.get_field("tipo_contenido")
    assert all(len(tipo) <= campo.max_length for tipo, _ in archivos.FORMATOS.values())


def test_hu028_ca2_el_mensaje_indica_los_formatos_validos():
    assert "PDF, JPG, PNG, DOCX o XLSX" in archivos.MENSAJE_TIPO


def test_hu028_ca3_tamano_maximo(poliza, usuario_admin):
    justo = subido(contenido=PDF + b"0" * (archivos.TAMANO_MAXIMO - len(PDF)))
    assert archivos.subir(usuario_admin, poliza.pk, justo).tamano == archivos.TAMANO_MAXIMO

    with pytest.raises(ValidationError) as error:
        archivos.subir(
            usuario_admin, poliza.pk, subido(contenido=PDF + b"0" * archivos.TAMANO_MAXIMO)
        )
    assert error.value.message_dict["archivo"] == ["El archivo supera el tamaño máximo de 70 MB"]


# --- CA-4: descarga --------------------------------------------------------------------------


def test_hu028_ca4_descarga_el_original_sin_alteraciones(
    poliza, cliente_de, crear_usuario, usuario_admin
):
    registro = archivos.subir(usuario_admin, poliza.pk, subido("Póliza firmada.pdf"))
    cobros = cliente_de(crear_usuario(correo="cobros@amerseguros.com", rol=Usuario.Rol.COBROS))

    r = cobros.get(f"/api/archivos/{registro.pk}/descarga")

    assert r.status_code == 200
    assert b"".join(r.streaming_content) == PDF
    assert r["Content-Type"] == "application/pdf"
    assert "attachment" in r["Content-Disposition"]
    assert "P%C3%B3liza%20firmada.pdf" in r["Content-Disposition"]
    assert r["Cache-Control"].startswith("no-store") or "no-store" in r["Cache-Control"]


def test_hu028_ca4_descarga_exige_sesion_y_archivo_vigente(
    poliza, usuario_admin, cliente_api, cliente_admin
):
    registro = archivos.subir(usuario_admin, poliza.pk, subido())

    assert cliente_api.get(f"/api/archivos/{registro.pk}/descarga").status_code == 401
    archivos.eliminar(usuario_admin, registro.pk)
    assert cliente_admin.get(f"/api/archivos/{registro.pk}/descarga").status_code == 404
    assert cliente_admin.get("/api/archivos/999999/descarga").status_code == 404


def test_hu028_d5_sin_poliza_visible_no_se_descarga(poliza, usuario_admin, monkeypatch):
    registro = archivos.subir(usuario_admin, poliza.pk, subido())
    monkeypatch.setattr(
        services, "polizas_visibles", lambda usuario: services.Poliza.objects.none()
    )

    with pytest.raises(ArchivoPoliza.DoesNotExist):
        archivos.para_descargar(usuario_admin, registro.pk)


# --- CA-5 / RN-3: eliminación lógica --------------------------------------------------------


def test_hu028_rn3_eliminar_es_logico(poliza, usuario_admin):
    registro = archivos.subir(usuario_admin, poliza.pk, subido())
    ruta = Path(registro.archivo.path)

    archivos.eliminar(usuario_admin, registro.pk)

    registro.refresh_from_db()
    assert registro.eliminado and registro.eliminado_por == usuario_admin
    assert registro.eliminado_en is not None
    assert ruta.read_bytes() == PDF  # se conserva para auditoría
    assert archivos.listar(usuario_admin, poliza.pk) == []
    assert services.contadores(poliza)["archivos"] == 0
    evento = Bitacora.objects.filter(entidad_id=str(poliza.pk)).first()
    assert evento.accion == Bitacora.Accion.ELIMINAR
    assert evento.resumen == "Eliminó el archivo poliza-firmada.pdf"


def test_hu028_rn3_no_se_elimina_dos_veces(poliza, usuario_admin):
    registro = archivos.subir(usuario_admin, poliza.pk, subido())
    archivos.eliminar(usuario_admin, registro.pk)

    with pytest.raises(ArchivoPoliza.DoesNotExist):
        archivos.eliminar(usuario_admin, registro.pk)


def test_hu028_ca5_el_asesor_solo_en_sus_polizas(
    crear_poliza, usuario_asesor, usuario, asesor_con_propias
):
    """Alcance «Propias», con la matriz previa a HU-049 (hoy el asesor no carga archivos)."""
    ajena = crear_poliza(asesor=usuario)
    propia = crear_poliza(asesor=usuario_asesor)
    de_otro = archivos.subir(usuario, ajena.pk, subido())

    with pytest.raises(AccesoNegado):
        archivos.subir(usuario_asesor, ajena.pk, subido())
    with pytest.raises(AccesoNegado):
        archivos.eliminar(usuario_asesor, de_otro.pk)
    propio = archivos.subir(usuario_asesor, propia.pk, subido())
    archivos.eliminar(usuario_asesor, propio.pk)


# --- API (D8) --------------------------------------------------------------------------------


def test_hu028_endpoints_cargar_listar_y_contador(poliza, cliente_admin):
    url = f"/api/polizas/{poliza.pk}/archivos"

    r = cliente_admin.post(url, {"archivo": subido()}, content_type=MULTIPART_CONTENT)
    assert r.status_code == 201, r.content
    cuerpo = r.json()
    assert cuerpo["nombre"] == "poliza-firmada.pdf"
    assert cuerpo["tamano"] == len(PDF)
    assert cuerpo["subido_por"] == "Laura Gómez"
    assert cuerpo["tipo_contenido"] == "application/pdf"
    assert "sha256" not in cuerpo and "archivo" not in cuerpo

    lista = cliente_admin.get(url).json()
    assert [a["id"] for a in lista] == [cuerpo["id"]]
    assert cliente_admin.get(f"/api/polizas/{poliza.pk}").json()["contadores"]["archivos"] == 1

    assert cliente_admin.delete(f"/api/archivos/{cuerpo['id']}").status_code == 204
    assert cliente_admin.get(url).json() == []


def test_hu028_endpoint_rechaza_tipo_y_tamano(poliza, cliente_admin):
    url = f"/api/polizas/{poliza.pk}/archivos"

    r = cliente_admin.post(
        url, {"archivo": subido("virus.exe", b"MZ")}, content_type=MULTIPART_CONTENT
    )
    assert r.status_code == 422
    assert r.json() | {"detalle": None} == {
        "codigo": "entrada_invalida",
        "mensaje": archivos.MENSAJE_TIPO,
        "campo": "archivo",
        "detalle": None,
    }
    grande = subido(contenido=PDF + b"0" * archivos.TAMANO_MAXIMO)
    r = cliente_admin.post(url, {"archivo": grande}, content_type=MULTIPART_CONTENT)
    assert r.status_code == 422
    assert r.json()["mensaje"] == archivos.MENSAJE_TAMANO
    r = cliente_admin.post(url, {}, content_type=MULTIPART_CONTENT)
    assert r.status_code == 422


def test_hu028_endpoint_permisos(poliza, usuario_admin, cliente_de, crear_usuario, cliente_api):
    registro = archivos.subir(usuario_admin, poliza.pk, subido())
    # HU-049: el asesor comercial consulta, pero no carga ni elimina.
    asesor = cliente_de(crear_usuario(correo="asesor@amerseguros.com", rol=Usuario.Rol.ASESOR))
    url = f"/api/polizas/{poliza.pk}/archivos"

    assert asesor.get(url).status_code == 200
    assert (
        asesor.post(url, {"archivo": subido()}, content_type=MULTIPART_CONTENT).status_code == 403
    )
    r = asesor.delete(f"/api/archivos/{registro.pk}")
    assert r.status_code == 403 and r.json()["codigo"] == "sin_permiso"
    assert cliente_api.get(url).status_code == 401
    assert ArchivoPoliza.objects.filter(eliminado=False).count() == 1


def test_hu028_d7_multipart_sin_encabezado_anti_csrf_se_rechaza(poliza, cliente_admin):
    from django.test import Client

    cliente = Client()
    cliente.cookies = cliente_admin.cookies
    r = cliente.post(f"/api/polizas/{poliza.pk}/archivos", {"archivo": subido()})
    assert r.status_code == 403
    assert r.json()["codigo"] == "csrf"


def test_hu028_d7_multipart_solo_en_la_ruta_de_carga(poliza, cliente_admin):
    r = cliente_admin.post("/api/clientes", {"archivo": subido()}, content_type=MULTIPART_CONTENT)
    assert r.status_code == 403
    assert r.json()["codigo"] == "csrf"
