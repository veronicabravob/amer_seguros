"""HU-031: archivos de la ficha del cliente (apps.clientes.archivos sobre apps.core.adjuntos)."""

import hashlib
from pathlib import Path

import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test.client import MULTIPART_CONTENT

from apps.clientes import archivos
from apps.clientes.models import ArchivoCliente, Cliente
from apps.core import adjuntos
from apps.core.excepciones import AccesoNegado
from apps.core.models import Bitacora
from apps.usuarios.models import Usuario

PDF = b"%PDF-1.4\n% ficticio de prueba\n%%EOF\n"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
JPG = b"\xff\xd8\xff\xe0" + b"\x00" * 32
ZIP = b"PK\x03\x04" + b"\x00" * 32  # contenedor de Word y Excel (Office Open XML)
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
ENTIDAD = "clientes.Cliente"


def subido(nombre="cedula.pdf", contenido=PDF, tipo="application/pdf"):
    return SimpleUploadedFile(nombre, contenido, content_type=tipo)


@pytest.fixture(autouse=True)
def medios(settings, tmp_path):
    """RN-2: cada prueba guarda en su propia carpeta temporal, nunca en el repositorio."""
    settings.MEDIA_ROOT = tmp_path / "media"
    return settings.MEDIA_ROOT


@pytest.fixture
def cliente(crear_cliente):
    return crear_cliente(estado=Cliente.Estado.CLIENTE)


@pytest.fixture
def asesor(cliente_asesor):
    """HU-049: el asesor comercial sólo consulta los archivos del cliente."""
    return cliente_asesor


def url(cliente, *resto) -> str:
    return "/".join([f"/api/clientes/{cliente.pk}/archivos", *map(str, resto)])


# --- CA-1: carga ----------------------------------------------------------------------------


def test_hu031_ca1_guarda_el_archivo_con_sus_datos(cliente, usuario_admin, medios):
    registro = archivos.subir(usuario_admin, cliente.pk, subido())

    assert registro.nombre == "cedula.pdf"
    assert registro.tamano == len(PDF)
    assert registro.tipo_contenido == "application/pdf"
    assert registro.sha256 == hashlib.sha256(PDF).hexdigest()
    assert registro.creado_por == usuario_admin
    assert registro.tipo_documento == ""
    ruta = Path(registro.archivo.path)
    assert ruta.is_relative_to(Path(medios) / "clientes")
    assert ruta.parent.name == str(cliente.pk)
    assert ruta.name != "cedula.pdf" and ruta.suffix == ".pdf"
    assert ruta.read_bytes() == PDF
    assert archivos.contar(cliente) == 1


def test_hu031_rn5_la_carga_queda_en_la_actividad_del_cliente(cliente, usuario_admin):
    registro = archivos.subir(usuario_admin, cliente.pk, subido(), "rut")

    evento = Bitacora.objects.filter(entidad=ENTIDAD, entidad_id=str(cliente.pk)).first()
    assert evento.accion == Bitacora.Accion.CREAR
    assert evento.resumen == "Cargó el archivo cedula.pdf"
    assert evento.datos == {
        "tipo": "archivo",
        "archivo_id": registro.pk,
        "nombre": "cedula.pdf",
        "tipo_documento": "rut",
    }


@pytest.mark.parametrize(
    ("nombre", "contenido", "tipo"),
    [
        ("rut.png", PNG, "image/png"),
        ("cedula.JPG", JPG, "image/jpeg"),
        ("carta.docx", ZIP, DOCX),
        ("datos.XLSX", ZIP, XLSX),
    ],
)
def test_hu031_rn1_imagenes_validas(cliente, usuario_admin, nombre, contenido, tipo):
    registro = archivos.subir(usuario_admin, cliente.pk, subido(nombre, contenido, "x/y"))
    assert registro.tipo_contenido == tipo


def test_hu031_el_tipo_de_contenido_cabe_en_la_columna():
    """SQLite no aplica `max_length`; PostgreSQL sí: el MIME más largo debe caber."""
    campo = ArchivoCliente._meta.get_field("tipo_contenido")
    assert all(len(tipo) <= campo.max_length for tipo, _ in adjuntos.FORMATOS.values())


def test_hu031_un_docx_falso_se_rechaza(cliente, usuario_admin):
    with pytest.raises(ValidationError) as error:
        archivos.subir(usuario_admin, cliente.pk, subido("falso.docx", PDF))
    assert "no corresponde a un DOCX válido" in error.value.message_dict["archivo"][0]


def test_hu031_d1_el_nombre_del_usuario_no_forma_la_ruta(cliente, usuario_admin, medios):
    registro = archivos.subir(usuario_admin, cliente.pk, subido("../../secreto\x00.pdf"))

    assert registro.nombre == "secreto.pdf"
    assert Path(registro.archivo.path).is_relative_to(Path(medios))


def test_hu031_un_borrador_no_tiene_archivos(crear_cliente, usuario_admin):
    borrador = crear_cliente(es_borrador=True)

    with pytest.raises(Cliente.DoesNotExist):
        archivos.subir(usuario_admin, borrador.pk, subido())


# --- CA-6: tipo de documento -----------------------------------------------------------------


@pytest.mark.parametrize("tipo", ["cedula", "rut", "camara_comercio", "autorizacion_datos", "otro"])
def test_hu031_ca6_tipos_de_la_lista(cliente, usuario_admin, tipo):
    assert archivos.subir(usuario_admin, cliente.pk, subido(), tipo).tipo_documento == tipo


@pytest.mark.parametrize("tipo", [None, "", "  "])
def test_hu031_ca6_el_tipo_es_opcional(cliente, usuario_admin, tipo):
    assert archivos.subir(usuario_admin, cliente.pk, subido(), tipo).tipo_documento == ""


def test_hu031_rn6_tipo_fuera_de_la_lista(cliente, usuario_admin):
    with pytest.raises(ValidationError) as error:
        archivos.subir(usuario_admin, cliente.pk, subido(), "pasaporte")

    assert error.value.message_dict == {"tipo_documento": [archivos.MENSAJE_TIPO_DOCUMENTO]}
    assert not ArchivoCliente.objects.exists()


def test_hu031_ca6_las_etiquetas_de_la_lista():
    assert [etiqueta for _, etiqueta in ArchivoCliente.TipoDocumento.choices] == [
        "Cédula",
        "RUT",
        "Cámara de comercio",
        "Autorización de datos",
        "Otro",
    ]


# --- CA-2 / CA-3: validación (la misma de HU-028) -------------------------------------------


@pytest.mark.parametrize(
    ("archivo", "mensaje"),
    [
        (subido("programa.exe", b"MZ\x90\x00"), adjuntos.MENSAJE_TIPO),
        (subido("nota.txt", b"hola"), adjuntos.MENSAJE_TIPO),
        (subido("disfrazado.pdf", b"MZ\x90\x00 no es un pdf"), "no corresponde a un PDF válido"),
        (subido("vacio.pdf", b""), adjuntos.MENSAJE_VACIO),
        (None, adjuntos.MENSAJE_SIN_ARCHIVO),
    ],
)
def test_hu031_ca2_formato_no_permitido(cliente, usuario_admin, archivo, mensaje):
    with pytest.raises(ValidationError) as error:
        archivos.subir(usuario_admin, cliente.pk, archivo)

    assert mensaje in error.value.message_dict["archivo"][0]
    assert not ArchivoCliente.objects.exists()


def test_hu031_ca3_tamano_maximo(cliente, usuario_admin):
    justo = subido(contenido=PDF + b"0" * (adjuntos.TAMANO_MAXIMO - len(PDF)))
    assert archivos.subir(usuario_admin, cliente.pk, justo).tamano == adjuntos.TAMANO_MAXIMO

    with pytest.raises(ValidationError) as error:
        archivos.subir(
            usuario_admin, cliente.pk, subido(contenido=PDF + b"0" * adjuntos.TAMANO_MAXIMO)
        )
    assert error.value.message_dict["archivo"] == ["El archivo supera el tamaño máximo de 70 MB"]


# --- CA-4: descarga --------------------------------------------------------------------------


def test_hu031_ca4_descarga_el_original_sin_alteraciones(cliente, usuario_admin, asesor):
    registro = archivos.subir(usuario_admin, cliente.pk, subido("Cédula ciudadanía.pdf"))

    r = asesor.get(url(cliente, registro.pk, "descarga"))

    assert r.status_code == 200
    assert b"".join(r.streaming_content) == PDF
    assert r["Content-Type"] == "application/pdf"
    assert "attachment" in r["Content-Disposition"]
    assert "C%C3%A9dula%20ciudadan%C3%ADa.pdf" in r["Content-Disposition"]
    assert "no-store" in r["Cache-Control"]


def test_hu031_ca4_descarga_exige_sesion_y_archivo_vigente(
    cliente, crear_cliente, usuario_admin, cliente_api, cliente_admin
):
    registro = archivos.subir(usuario_admin, cliente.pk, subido())
    otro = crear_cliente()

    assert cliente_api.get(url(cliente, registro.pk, "descarga")).status_code == 401
    # El archivo sólo se alcanza por su propio cliente.
    assert cliente_admin.get(url(otro, registro.pk, "descarga")).status_code == 404
    archivos.eliminar(usuario_admin, cliente.pk, registro.pk)
    assert cliente_admin.get(url(cliente, registro.pk, "descarga")).status_code == 404
    assert cliente_admin.get(url(cliente, 999999, "descarga")).status_code == 404


# --- CA-5 / RN-3: eliminación lógica --------------------------------------------------------


def test_hu031_rn3_eliminar_es_logico_y_queda_en_la_actividad(cliente, usuario_admin):
    registro = archivos.subir(usuario_admin, cliente.pk, subido(), "cedula")
    ruta = Path(registro.archivo.path)

    archivos.eliminar(usuario_admin, cliente.pk, registro.pk)

    registro.refresh_from_db()
    assert registro.eliminado and registro.eliminado_por == usuario_admin
    assert registro.eliminado_en is not None
    assert ruta.read_bytes() == PDF  # se conserva para auditoría
    assert archivos.listar(cliente.pk) == []
    assert archivos.contar(cliente) == 0
    evento = Bitacora.objects.filter(entidad=ENTIDAD, entidad_id=str(cliente.pk)).first()
    assert evento.accion == Bitacora.Accion.ELIMINAR
    assert evento.resumen == "Eliminó el archivo cedula.pdf"
    with pytest.raises(ArchivoCliente.DoesNotExist):
        archivos.eliminar(usuario_admin, cliente.pk, registro.pk)


def test_hu049_rn4_el_asesor_comercial_no_carga_ni_elimina(cliente, usuario_admin, crear_usuario):
    registro = archivos.subir(usuario_admin, cliente.pk, subido())
    for n, rol in enumerate((Usuario.Rol.ASESOR,)):
        sin_permiso = crear_usuario(correo=f"sin{n}@amerseguros.com", rol=rol)
        with pytest.raises(AccesoNegado):
            archivos.subir(sin_permiso, cliente.pk, subido())
        with pytest.raises(AccesoNegado):
            archivos.eliminar(sin_permiso, cliente.pk, registro.pk)
    assert archivos.contar(cliente) == 1


@pytest.mark.parametrize("rol", [Usuario.Rol.COBROS, Usuario.Rol.TECNICO])
def test_hu049_rn4_cobros_y_el_tecnico_cargan_y_eliminan(cliente, crear_usuario, rol):
    operador = crear_usuario(correo="operador@amerseguros.com", rol=rol)
    registro = archivos.subir(operador, cliente.pk, subido())
    archivos.eliminar(operador, cliente.pk, registro.pk)
    assert archivos.contar(cliente) == 0


# --- API -------------------------------------------------------------------------------------


def test_hu031_endpoints_cargar_listar_y_actividad(cliente, cliente_admin):
    r = cliente_admin.post(
        url(cliente),
        {"archivo": subido("rut.pdf"), "tipo_documento": "rut"},
        content_type=MULTIPART_CONTENT,
    )
    assert r.status_code == 201, r.content
    cuerpo = r.json()
    assert cuerpo["nombre"] == "rut.pdf"
    assert cuerpo["tamano"] == len(PDF)
    assert cuerpo["subido_por"] == "Laura Gómez"
    assert cuerpo["tipo_documento"] == "rut"
    assert cuerpo["tipo_documento_texto"] == "RUT"
    assert "sha256" not in cuerpo and "archivo" not in cuerpo

    sin_tipo = cliente_admin.post(
        url(cliente), {"archivo": subido("otro.pdf")}, content_type=MULTIPART_CONTENT
    ).json()
    assert sin_tipo["tipo_documento"] is None and sin_tipo["tipo_documento_texto"] is None

    lista = cliente_admin.get(url(cliente)).json()
    assert [a["id"] for a in lista] == [sin_tipo["id"], cuerpo["id"]]
    actividad = cliente_admin.get(f"/api/clientes/{cliente.pk}/actividad").json()
    assert actividad[0]["resumen"] == "Cargó el archivo otro.pdf"

    assert cliente_admin.delete(url(cliente, cuerpo["id"])).status_code == 204
    assert [a["id"] for a in cliente_admin.get(url(cliente)).json()] == [sin_tipo["id"]]
    actividad = cliente_admin.get(f"/api/clientes/{cliente.pk}/actividad").json()
    assert actividad[0]["resumen"] == "Eliminó el archivo rut.pdf"


def test_hu031_endpoint_rechaza_tipo_tamano_y_tipo_documento(cliente, cliente_admin):
    r = cliente_admin.post(
        url(cliente), {"archivo": subido("virus.exe", b"MZ")}, content_type=MULTIPART_CONTENT
    )
    assert r.status_code == 422
    assert r.json()["mensaje"] == adjuntos.MENSAJE_TIPO
    assert r.json()["campo"] == "archivo"

    grande = subido(contenido=PDF + b"0" * adjuntos.TAMANO_MAXIMO)
    r = cliente_admin.post(url(cliente), {"archivo": grande}, content_type=MULTIPART_CONTENT)
    assert r.status_code == 422
    assert r.json()["mensaje"] == adjuntos.MENSAJE_TAMANO

    r = cliente_admin.post(
        url(cliente),
        {"archivo": subido(), "tipo_documento": "licencia"},
        content_type=MULTIPART_CONTENT,
    )
    assert r.status_code == 422 and r.json()["campo"] == "tipo_documento"
    assert cliente_admin.post(url(cliente), {}, content_type=MULTIPART_CONTENT).status_code == 422
    assert not ArchivoCliente.objects.exists()


def test_hu049_endpoint_permisos_el_asesor_solo_consulta(
    cliente, usuario_admin, asesor, cliente_api
):
    registro = archivos.subir(usuario_admin, cliente.pk, subido())

    assert asesor.get(url(cliente)).status_code == 200
    r = asesor.post(url(cliente), {"archivo": subido()}, content_type=MULTIPART_CONTENT)
    assert r.status_code == 403 and r.json()["codigo"] == "sin_permiso"
    r = asesor.delete(url(cliente, registro.pk))
    assert r.status_code == 403 and r.json()["codigo"] == "sin_permiso"
    assert cliente_api.get(url(cliente)).status_code == 401
    assert ArchivoCliente.objects.filter(eliminado=False).count() == 1


def test_hu031_endpoint_cliente_inexistente(cliente_admin):
    r = cliente_admin.post(
        "/api/clientes/999999/archivos", {"archivo": subido()}, content_type=MULTIPART_CONTENT
    )
    assert r.status_code == 404
    assert cliente_admin.get("/api/clientes/999999/archivos").status_code == 404


# --- CSRF (HU-028 D7 extendido) -------------------------------------------------------------


def test_hu031_multipart_sin_encabezado_anti_csrf_se_rechaza(cliente, cliente_admin):
    from django.test import Client

    otro = Client()
    otro.cookies = cliente_admin.cookies
    r = otro.post(url(cliente), {"archivo": subido()})
    assert r.status_code == 403
    assert r.json()["codigo"] == "csrf"


@pytest.mark.parametrize(
    "ruta",
    ["/api/clientes", "/api/clientes/{id}/archivos/1", "/api/clientes/{id}/notificaciones"],
)
def test_hu031_multipart_solo_en_la_ruta_de_carga(cliente, cliente_admin, ruta):
    r = cliente_admin.post(
        ruta.format(id=cliente.pk), {"archivo": subido()}, content_type=MULTIPART_CONTENT
    )
    assert r.status_code == 403
    assert r.json()["codigo"] == "csrf"


def test_hu031_multipart_con_otro_metodo_se_rechaza(cliente, cliente_admin):
    from django.test.client import encode_multipart

    cuerpo = encode_multipart("LIMITE", {"archivo": subido()})
    r = cliente_admin.put(url(cliente), cuerpo, content_type="multipart/form-data; boundary=LIMITE")
    assert r.status_code == 403
    assert r.json()["codigo"] == "csrf"
