"""`manage.py importar_archivos` con un lote sintético (nunca los documentos reales)."""

import zipfile
from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.clientes.models import ArchivoCliente
from apps.core.models import Bitacora
from apps.importacion.archivos import (
    ResultadoArchivo,
    importar,
    tipo_documento_cliente,
    tipo_documento_poliza,
)
from apps.importacion.models import RegistroImportado
from apps.polizas.models import ArchivoPoliza
from apps.polizas.tests.conftest import (  # noqa: F401 — fixtures reutilizadas
    crear_aseguradora,
    crear_cliente_poliza,
    crear_poliza,
    crear_ramo,
)

PDF = b"%PDF-1.4 contenido de prueba"
PDF_2 = b"%PDF-1.4 otro contenido"


def _registro(fuente, identificador, objeto):
    return RegistroImportado.objects.create(
        fuente=fuente,
        identificador=identificador,
        entidad=objeto._meta.label,
        objeto_id=objeto.pk,
        archivo="origen.xlsx",
        hoja="Hoja1",
        fila=2,
    )


@pytest.fixture
def destinos(request):
    poliza = request.getfixturevalue("crear_poliza")()
    cliente = poliza.cliente
    _registro(RegistroImportado.Fuente.POLIZAS, "700", poliza)
    _registro(RegistroImportado.Fuente.CLIENTES, "400", cliente)
    return cliente, poliza


def _zip(tmp_path, archivos: dict[str, bytes]):
    ruta = tmp_path / "lote.zip"
    with zipfile.ZipFile(ruta, "w") as zf:
        for nombre, contenido in archivos.items():
            zf.writestr(nombre, contenido)
    return ruta


LOTE = {
    "marca_1/clientes/id_400/bRUT_1.pdf": PDF,
    "marca_1/clientes/id_400/bcedula_representante.pdf": PDF_2,
    "marca_1/polizas/id_700/bcaratula.pdf": PDF,
    "marca_1/polizas/id_999/bhuerfano.pdf": PDF,
    "marca_1/polizas/id_700/bnota.txt": b"texto",
    "marca_1/leeme.txt": b"no sigue la forma",
}


def test_adjunta_al_cliente_y_a_la_poliza(tmp_path, destinos, usuario_admin):
    cliente, poliza = destinos
    resumen = importar(_zip(tmp_path, LOTE), usuario_admin, aplicar=True)

    assert resumen.prefijo_quitado is True
    assert resumen.contar() == {
        ResultadoArchivo.ADJUNTADO: 3,
        ResultadoArchivo.SIN_DESTINO: 1,
        ResultadoArchivo.INVALIDO: 1,
    }
    del_cliente = {
        a.nombre: a.tipo_documento for a in ArchivoCliente.objects.filter(cliente=cliente)
    }
    assert del_cliente == {"RUT_1.pdf": "rut", "cedula_representante.pdf": "cedula"}
    archivo = ArchivoPoliza.objects.get(poliza=poliza)
    assert archivo.nombre == "caratula.pdf"
    assert archivo.tipo_documento == "otro"
    assert archivo.creado_por == usuario_admin
    assert archivo.archivo.read() == PDF
    eventos = Bitacora.objects.filter(entidad__in=["clientes.Cliente", "polizas.Poliza"])
    assert eventos.count() == 3
    assert all("sistema anterior" in e.resumen for e in eventos)


def test_es_idempotente(tmp_path, destinos, usuario_admin):
    origen = _zip(tmp_path, LOTE)
    importar(origen, usuario_admin, aplicar=True)
    segunda = importar(origen, usuario_admin, aplicar=True)
    assert segunda.contar()[ResultadoArchivo.YA_EXISTE] == 3
    assert ArchivoCliente.objects.count() + ArchivoPoliza.objects.count() == 3


def test_simulacion_no_guarda(tmp_path, destinos, usuario_admin):
    resumen = importar(_zip(tmp_path, LOTE), usuario_admin)
    assert resumen.contar()[ResultadoArchivo.VALIDO] == 3
    assert not ArchivoCliente.objects.exists()
    assert not ArchivoPoliza.objects.exists()


def test_desde_carpeta_y_sin_prefijo_comun(tmp_path, destinos, usuario_admin):
    carpeta = tmp_path / "lote" / "polizas" / "id_700"
    carpeta.mkdir(parents=True)
    (carpeta / "bcaratula.pdf").write_bytes(PDF)
    (carpeta / "anexo.pdf").write_bytes(PDF_2)
    resumen = importar(tmp_path / "lote", usuario_admin, aplicar=True)
    assert resumen.prefijo_quitado is False
    assert sorted(ArchivoPoliza.objects.values_list("nombre", flat=True)) == [
        "anexo.pdf",
        "bcaratula.pdf",
    ]


# --- Nombres con tildes o ñ -------------------------------------------------------------------
# El exportador escribe esos nombres como la representación de los bytes (`b'p\xc3\xb3liza.pdf`,
# espacios como %20). Al extraer el .zip en Windows cada barra invertida se vuelve una carpeta.

ACENTUADOS = {
    r"b'p\xc3\xb3liza_No._101.pdf": "póliza_No._101.pdf",
    r"b'CEDULA%20CAMILO%20PE\xc3\x91A_3_1.pdf": "CEDULA CAMILO PEÑA_3_1.pdf",
    r"b'Ce\xcc\x81dula_2.pdf": "Cédula_2.pdf",  # tilde combinada → se normaliza
    r"b'CONTRATO%20No.%20003\xe2\x80\x93%202026.pdf": "CONTRATO No. 003– 2026.pdf",
}


def _lote_acentuado(separador: str) -> dict[str, bytes]:
    lote = {"marca_1/polizas/id_700/bplano.pdf": PDF}
    for n, crudo in enumerate(ACENTUADOS):
        contenido = PDF + str(n).encode()
        lote[f"marca_1/polizas/id_700/{crudo.replace(chr(92), separador)}"] = contenido
    return lote


@pytest.mark.parametrize("separador", ["/", chr(92)], ids=["carpetas", "barra_invertida"])
def test_nombres_con_tildes_se_decodifican(tmp_path, destinos, usuario_admin, separador):
    _, poliza = destinos
    resumen = importar(_zip(tmp_path, _lote_acentuado(separador)), usuario_admin, aplicar=True)

    assert resumen.contar() == {ResultadoArchivo.ADJUNTADO: 5}
    assert sorted(ArchivoPoliza.objects.filter(poliza=poliza).values_list("nombre", flat=True)) == (
        sorted([*ACENTUADOS.values(), "plano.pdf"])
    )


def test_nombres_con_tildes_desde_carpeta(tmp_path, destinos, usuario_admin):
    carpeta = tmp_path / "lote" / "clientes" / "id_400"
    hoja = carpeta / "b'Ce" / "xcc" / "x81dula_2.pdf"  # como queda al extraer en Windows
    hoja.parent.mkdir(parents=True)
    hoja.write_bytes(PDF)

    resumen = importar(tmp_path / "lote", usuario_admin, aplicar=True)

    assert resumen.contar() == {ResultadoArchivo.ADJUNTADO: 1}
    registro = ArchivoCliente.objects.get()
    assert (registro.nombre, registro.tipo_documento) == ("Cédula_2.pdf", "cedula")


def test_una_subcarpeta_normal_sigue_ignorandose(tmp_path, destinos, usuario_admin):
    lote = {"marca_1/polizas/id_700/borrador/bnota.pdf": PDF}
    assert importar(_zip(tmp_path, lote), usuario_admin, aplicar=True).filas == []


@pytest.mark.parametrize(
    ("nombre", "tipo"),
    [
        ("Cámara_y_Comercio_1.pdf", "camara_comercio"),
        ("RUT_1.pdf", "rut"),
        ("rut_juan.pdf", "rut"),
        ("cedula_representante_legal.pdf", "cedula"),
        ("Autorización datos.pdf", "autorizacion_datos"),
        ("RENTA_2025_1.pdf", "otro"),
        ("instrumento.pdf", "otro"),
    ],
)
def test_tipo_documento_por_nombre(nombre, tipo):
    assert tipo_documento_cliente(nombre) == tipo


def test_comando(tmp_path, destinos, usuario_admin):
    salida = StringIO()
    call_command(
        "importar_archivos", "--origen", str(_zip(tmp_path, LOTE)), "--aplicar", stdout=salida
    )
    texto = salida.getvalue()
    assert "APLICADA" in texto
    assert "Se quitó la «b» inicial" in texto
    assert "Total 5" in texto
    assert ArchivoPoliza.objects.count() == 1


def test_comando_origen_inexistente(tmp_path, usuario_admin):
    with pytest.raises(CommandError, match="No existe"):
        call_command("importar_archivos", "--origen", str(tmp_path / "no.zip"), stdout=StringIO())


# --- HU-032 D8: tipo de documento de los archivos de la póliza --------------------------------


@pytest.mark.parametrize(
    ("nombre", "numero", "tipo"),
    [
        ("AUT-4451-08.pdf", "AUT-4451-08", "poliza"),
        ("aut 445108.PDF", "AUT-4451-08", "poliza"),
        ("AUT-4451-08_anexo.pdf", "AUT-4451-08", "otro"),
        ("Tarjeta_Propiedad_1.pdf", "AUT-4451-08", "tarjeta_propiedad"),
        ("propiedad vehiculo.jpg", "AUT-4451-08", "tarjeta_propiedad"),
        ("Cédula tomador.pdf", "AUT-4451-08", "cedula"),
        ("caratula.pdf", "AUT-4451-08", "otro"),
        ("caratula.pdf", "", "otro"),
        # HU-044 D1: el contrato.
        ("Contrato de obra.pdf", "AUT-4451-08", "contrato"),
        ("CONTRATO_ARRENDAMIENTO.PDF", "", "contrato"),
    ],
)
def test_hu032_tipo_documento_poliza_por_nombre(nombre, numero, tipo):
    assert tipo_documento_poliza(nombre, numero) == tipo


def _lote_poliza(poliza):
    return {
        f"marca_1/polizas/id_700/b{poliza.numero}.pdf": b"%PDF-1.4 poliza",
        "marca_1/polizas/id_700/btarjeta_propiedad.pdf": b"%PDF-1.4 tarjeta",
        "marca_1/polizas/id_700/bcedula.pdf": b"%PDF-1.4 cedula",
        "marca_1/polizas/id_700/bfactura.pdf": b"%PDF-1.4 otro",
    }


def test_hu032_d8_adjunta_los_archivos_de_la_poliza_con_su_tipo(tmp_path, destinos, usuario_admin):
    _, poliza = destinos
    importar(_zip(tmp_path, _lote_poliza(poliza)), usuario_admin, aplicar=True)

    tipos = dict(
        ArchivoPoliza.objects.filter(poliza=poliza).values_list("nombre", "tipo_documento")
    )
    assert tipos == {
        f"{poliza.numero}.pdf": "poliza",
        "tarjeta_propiedad.pdf": "tarjeta_propiedad",
        "cedula.pdf": "cedula",
        "factura.pdf": "otro",
    }
    evento = Bitacora.objects.filter(entidad="polizas.Poliza", resumen__contains="cedula.pdf").get()
    assert evento.datos["tipo_documento"] == "cedula"


def test_hu032_d8_reimportar_completa_los_tipos_vacios(tmp_path, destinos, usuario_admin):
    _, poliza = destinos
    origen = _zip(tmp_path, _lote_poliza(poliza))
    importar(origen, usuario_admin, aplicar=True)
    # Como los adjuntó la versión anterior de la importación: sin tipo.
    ArchivoPoliza.objects.update(tipo_documento="")

    simulacion = importar(origen, usuario_admin)
    assert simulacion.contar() == {ResultadoArchivo.YA_EXISTE: 4}
    assert all("se completa como" in f.detalle for f in simulacion.filas)
    assert not ArchivoPoliza.objects.exclude(tipo_documento="").exists()

    segunda = importar(origen, usuario_admin, aplicar=True)
    assert segunda.contar() == {ResultadoArchivo.TIPO_COMPLETADO: 4}
    assert ArchivoPoliza.objects.count() == 4
    assert sorted(ArchivoPoliza.objects.values_list("tipo_documento", flat=True)) == [
        "cedula",
        "otro",
        "poliza",
        "tarjeta_propiedad",
    ]

    tercera = importar(origen, usuario_admin, aplicar=True)
    assert tercera.contar() == {ResultadoArchivo.YA_EXISTE: 4}
    assert all(f.detalle == "" for f in tercera.filas)
