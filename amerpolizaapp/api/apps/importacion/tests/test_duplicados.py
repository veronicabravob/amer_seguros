"""HU-040 — la importación no crea clientes duplicados (libros sintéticos, datos inventados)."""

from io import StringIO

import pytest
from django.core.management import call_command

from apps.clientes.models import Cliente
from apps.clientes.unificacion import unificar
from apps.importacion.models import RegistroImportado
from apps.polizas.models import Poliza

from . import fabrica as f

HOY = "2026-06-01"


@pytest.fixture
def admin(crear_sede, crear_usuario):
    crear_sede("Duitama")
    return crear_usuario()


def _importar(tmp_path, clientes, polizas, carpeta="origen"):
    origen = f.escribir_carpeta(tmp_path / carpeta, clientes=clientes, polizas=polizas)
    salida = StringIO()
    call_command(
        "importar_excel", "--carpeta", str(origen), "--reporte", str(tmp_path / "rep"),
        "--hoy", HOY, "--aplicar", stdout=salida,
    )  # fmt: skip
    return salida.getvalue()


def _poliza(identificador, numero, tomador_doc, tomador_nombre, cedula=None, **extra):
    """Póliza cuyo tomador es `tomador_nombre`/`tomador_doc`; el asegurado es el mismo."""
    return f.poliza(
        identificador, numero, cedula,
        **{
            "DOCUMENTO TOMADOR": tomador_doc, "NOMBRE TOMADOR": tomador_nombre,
            "DOCUMENTO ASEGURADO": tomador_doc, "NOMBRE ASEGURADO": tomador_nombre,
            **extra,
        },
    )  # fmt: skip


def _persona(identificador, nombre, apellidos, documento, **extra):
    return f.cliente(identificador, nombre, documento, APELLIDOS=apellidos, **extra)


# --- regla a: el cliente del listado no tiene documento ---------------------------------------


def test_tomador_sin_documento_en_el_listado_con_polizas_que_no_coinciden(admin, tmp_path):
    """El caso que originó la HU: el cliente sin documento y dos pólizas con el nombre del
    tomador precedido de «- » y documentos con dos dígitos intercambiados."""
    clientes = [
        _persona(1, "MARTA", "PRUEBA", None, **{"CELULAR PRINCIPAL": "3059990022"}),
    ]
    polizas = [
        _poliza(100, "P-1", "41235765", "- MARTA PRUEBA", **{
            "NOMBRES CLIENTE": "MARTA", "APELLIDOS CLIENTE": "PRUEBA",
            "TELÉFONO CLIENTE": "3059990022",
        }),
        _poliza(101, "P-2", "41235675", "- MARTA PRUEBA", **{
            "NOMBRES CLIENTE": "MARTA", "APELLIDOS CLIENTE": "PRUEBA",
        }),
    ]  # fmt: skip

    salida = _importar(tmp_path, clientes, polizas)

    marta = Cliente.objects.get()
    assert marta.nombre == "MARTA PRUEBA" and marta.documento == ""
    assert set(Poliza.objects.values_list("cliente_id", flat=True)) == {marta.pk}
    assert Poliza.objects.filter(asegurado__isnull=False).count() == 0
    assert "reconocidos por nombre (regla a): 4" in salida
    assert "sin documento y pólizas con varios: no se completa: 4" in salida

    # Una segunda corrida no crea a nadie y conserva el documento que se fije después.
    unificar(marta.pk, [], admin, documento="41235765", aplicar=True)
    salida = _importar(tmp_path, clientes, polizas, carpeta="otra")
    assert Cliente.objects.count() == 1
    assert Cliente.objects.get().documento == "41.235.765"
    assert "reconocidos por nombre (regla c)" in salida


def test_regla_a_completa_el_documento_si_todas_las_polizas_dan_el_mismo(admin, tmp_path):
    clientes = [_persona(1, "LUIS", "PRUEBA", None)]
    polizas = [
        _poliza(100, "P-1", "52111222", "LUIS PRUEBA", cedula="52111222", **{
            "NOMBRES CLIENTE": "LUIS", "APELLIDOS CLIENTE": "PRUEBA",
        }),
    ]  # fmt: skip

    salida = _importar(tmp_path, clientes, polizas)

    luis = Cliente.objects.get()
    assert luis.documento == "52.111.222"
    assert Poliza.objects.get().cliente == luis
    assert "documento completado desde pólizas: 1" in salida


# --- reglas b y c, y los casos que NO se unen ------------------------------------------------


def test_regla_b_el_documento_de_la_poliza_es_el_telefono(admin, tmp_path):
    clientes = [_persona(1, "SOFIA", "PRUEBA", "52.111.222", **{"CELULAR PRINCIPAL": "3119990011"})]
    polizas = [_poliza(100, "P-1", "3119990011", "SOFIA PRUEBA")]

    salida = _importar(tmp_path, clientes, polizas)

    assert Cliente.objects.count() == 1
    assert Poliza.objects.get().cliente.documento == "52.111.222"
    assert "reconocidos por nombre (regla b)" in salida


def test_regla_c_documentos_con_un_error_de_digitacion(admin, tmp_path):
    clientes = [_persona(1, "ANA", "PRUEBA", "41.235.765")]
    polizas = [_poliza(100, "P-1", "41235675", "ANA PRUEBA")]

    salida = _importar(tmp_path, clientes, polizas)

    assert Cliente.objects.count() == 1
    assert Poliza.objects.get().cliente.documento == "41.235.765"
    assert "reconocidos por nombre (regla c)" in salida


def test_homonimos_con_documentos_validos_distintos_no_se_unen(admin, tmp_path):
    clientes = [_persona(1, "LUIS", "PRUEBA", "80.111.222")]
    polizas = [_poliza(100, "P-1", "79333444", "LUIS PRUEBA")]

    salida = _importar(tmp_path, clientes, polizas)

    assert Cliente.objects.count() == 2
    assert Poliza.objects.get().cliente.documento == "79.333.444"
    assert "mismo nombre y otro documento válido: no se une: 1" in salida


def test_un_nombre_de_varios_clientes_no_se_reconoce(admin, tmp_path):
    clientes = [
        _persona(1, "LUIS", "PRUEBA", "80.111.222"),
        _persona(2, "LUIS", "PRUEBA", "80.111.333"),
    ]
    polizas = [_poliza(100, "P-1", "3001112233", "LUIS PRUEBA")]

    salida = _importar(tmp_path, clientes, polizas)

    assert Cliente.objects.count() == 3
    assert "nombre de varios clientes: no se reconoce" in salida


def test_las_empresas_nunca_se_reconocen_por_nombre(admin, tmp_path):
    clientes = [f.cliente(1, "OBRAS DEL SUR", "900.000.003-7", tipo="NIT")]
    polizas = [
        _poliza(100, "P-1", "901.000.002-0", "OBRAS DEL SUR"),
        _poliza(101, "P-2", None, "OBRAS DEL SUR", cedula="830.000.001-9", **{
            "TIPO DOCUMENTO": "NIT", "NOMBRES CLIENTE": "OBRAS DEL SUR",
            "APELLIDOS CLIENTE": None, "DOCUMENTO ASEGURADO": None,
        }),
    ]  # fmt: skip

    salida = _importar(tmp_path, clientes, polizas)

    assert Cliente.objects.count() == 3
    assert "reconocidos por nombre" not in salida


# --- el listado de clientes -------------------------------------------------------------------


def test_el_listado_une_al_mismo_cliente_y_limpia_los_nombres(admin, tmp_path):
    clientes = [
        # El «documento» de la segunda fila es su celular.
        _persona(1, "SOFIA", "PRUEBA", "52.111.222", **{"CELULAR PRINCIPAL": "3119990011"}),
        _persona(2, "SOFIA", "PRUEBA", "3119990011", **{"CELULAR PRINCIPAL": "3119990011"}),
        # Una empresa registrada como persona, sin documento y con el NIT en el nombre.
        f.cliente(3, "ACME SAS", "900.000.003-7", tipo="NIT"),
        f.cliente(4, "ACME SAS 900.000.003-7", None, tipo="Cédula", ESTADO="Prospecto"),
        # El mismo NIT escrito con un dígito de más.
        f.cliente(5, "OBRAS S.A.S.", "830.000.001-9", tipo="NIT"),
        f.cliente(6, "OBRAS S A S", "8300000019-1", tipo="NIT"),
        # La misma persona sin documento y con puntuación sobrante en el nombre.
        _persona(7, "- PEDRO", "PRUEBA", "79.000.111"),
        _persona(8, "PEDRO", "PRUEBA.", None),
    ]

    salida = _importar(tmp_path, clientes, [])

    nombres = sorted(Cliente.objects.values_list("nombre", flat=True))
    assert nombres == ["ACME SAS", "OBRAS S.A.S.", "PEDRO PRUEBA", "SOFIA PRUEBA"]
    acme = Cliente.objects.get(nombre="ACME SAS")
    assert acme.tipo == Cliente.Tipo.EMPRESA and acme.nombres == ""
    assert Cliente.objects.get(nombre="SOFIA PRUEBA").documento == "52.111.222"
    assert (
        RegistroImportado.objects.filter(entidad="clientes.Cliente", objeto_id=acme.pk).count() == 2
    )
    assert "filas del listado unidas por nombre: 4" in salida


def test_una_fila_ya_unificada_no_vuelve_a_crear_ni_cambia_al_cliente(admin, tmp_path):
    clientes = [
        _persona(1, "ANA", "PRUEBA", "41.235.765"),
        _persona(2, "ANA", "PRUEBA", "41235675"),
    ]
    _importar(tmp_path, clientes, [])
    assert Cliente.objects.count() == 2  # un error de digitación en el listado no se une solo
    conservar = Cliente.objects.get(documento="41.235.765")
    otro = Cliente.objects.get(documento="41.235.675")
    unificar(conservar.pk, [otro.pk], admin, aplicar=True)

    salida = _importar(tmp_path, clientes, [], carpeta="otra")

    assert list(Cliente.objects.values_list("documento", flat=True)) == ["41.235.765"]
    assert "filas de clientes ya unificados: 1" in salida


def test_un_tomador_unificado_no_se_sobrescribe_desde_la_poliza(admin, tmp_path):
    polizas = [_poliza(100, "P-1", "52111222", "PEDRO PRUEBA")]
    _importar(tmp_path, [], polizas)
    desde_poliza = Cliente.objects.get()
    manual = Cliente.objects.create(
        tipo="Persona", tipo_documento="C.C.", documento="52.111.223", nombres="PEDRO",
        apellidos="PRUEBA", telefono="3001234567",
    )  # fmt: skip
    unificar(manual.pk, [desde_poliza.pk], admin, aplicar=True)
    # Un homónimo hace que el nombre ya no sea de un único cliente.
    Cliente.objects.create(
        tipo="Persona", tipo_documento="C.C.", documento="80.000.001", nombres="PEDRO",
        apellidos="PRUEBA",
    )  # fmt: skip

    salida = _importar(tmp_path, [], polizas, carpeta="otra")

    manual.refresh_from_db()
    assert manual.documento == "52.111.223"
    assert Cliente.objects.count() == 2
    assert Poliza.objects.get().cliente == manual
    assert "filas de clientes ya unificados" in salida
