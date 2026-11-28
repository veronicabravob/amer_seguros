"""`manage.py importar_excel` de punta a punta con libros sintéticos (nunca los reales)."""

import re
from decimal import Decimal
from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.catalogos.models import Aseguradora, ComisionRamo, Ramo, RamoPrincipal
from apps.catalogos.seed import LINEAS
from apps.catalogos.tests.lineas import Linea, linea
from apps.clientes.models import Cliente
from apps.comisiones.models import Vendedor
from apps.core.models import Bitacora
from apps.importacion.models import RegistroImportado
from apps.notificaciones.models import Notificacion
from apps.polizas.models import Anexo, Poliza
from apps.usuarios.models import Usuario

from . import fabrica as f

HOY = "2026-06-01"


@pytest.fixture
def admin(crear_sede, crear_usuario):
    crear_sede("Duitama")  # la primera sede creada es la principal
    return crear_usuario()


@pytest.fixture
def reportes(tmp_path):
    return tmp_path / "reportes"


def _importar(carpeta, reportes, *args):
    salida = StringIO()
    call_command(
        "importar_excel", "--carpeta", str(carpeta), "--reporte", str(reportes), "--hoy", HOY,
        *args, stdout=salida,
    )  # fmt: skip
    return salida.getvalue()


def _carpeta_basica(tmp_path, **extra):
    datos = {
        "clientes": [
            f.cliente(
                1, "Ana", "52.111.222", APELLIDOS="Prueba", **{"SOBRENOMBRE (ALIAS)": "Anita"}
            ),
            f.cliente(2, "OBRAS DEL SUR", "900.000.003-7", tipo="NIT"),
        ],
        "polizas": [
            f.poliza(100, "CU-001", "52111222"),
            f.poliza(
                101,
                "CU-002",
                "900000003-7",
                **{
                    "TIPO DOCUMENTO": "NIT",
                    "NOMBRES CLIENTE": "OBRAS DEL SUR",
                    "APELLIDOS CLIENTE": None,
                },
            ),  # fmt: skip
        ],
        "anexos": [f.anexo(500, "CU-001", "AX-1")],
        "produccion": [
            {"TIPO": "Póliza", "PRIMA NETA": 1000000, "TOTAL": 1201900, "COMISIÓN": 200000},
            {"TIPO": "Póliza", "PRIMA NETA": 1000000, "TOTAL": 1201900, "COMISIÓN": 200000},
            {"TIPO": "Anexo", "PRIMA NETA": 50000, "TOTAL": 59500, "COMISIÓN": 10000},
        ],
    }
    datos.update(extra)
    return f.escribir_carpeta(tmp_path / "origen", **datos)


# --- simulación -------------------------------------------------------------------------------


def test_sin_aplicar_es_una_simulacion_que_no_guarda_nada(admin, tmp_path, reportes):
    carpeta = _carpeta_basica(tmp_path)

    salida = _importar(carpeta, reportes)

    assert "SIMULACIÓN" in salida
    assert Poliza.objects.count() == 0
    assert Cliente.objects.count() == 0
    assert Aseguradora.objects.count() == 0
    assert RegistroImportado.objects.count() == 0
    assert not Bitacora.objects.filter(accion=Bitacora.Accion.ACCION_MASIVA).exists()
    # …pero cuenta lo que haría y deja el reporte fuera de la carpeta de origen.
    assert "polizas" in salida and "2" in salida
    archivos = list(reportes.glob("reporte-importacion-*-simulacion.xlsx"))
    assert len(archivos) == 1


def test_el_reporte_lista_las_incidencias_por_fila(admin, tmp_path, reportes):
    import openpyxl

    carpeta = _carpeta_basica(
        tmp_path, polizas=[f.poliza(100, "CU-001", "52111222", **{"FECHA FIN": None})]
    )
    _importar(carpeta, reportes)

    libro = openpyxl.load_workbook(next(reportes.glob("*.xlsx")))
    assert libro.sheetnames == ["Resumen", "Cruce de totales", "Incidencias", "Columnas sin lugar"]
    filas = list(libro["Incidencias"].iter_rows(values_only=True))
    assert filas[0] == ("Nivel", "Entidad", "Archivo", "Hoja", "Fila", "Columna", "Valor", "Motivo")
    error = next(r for r in filas if r[0] == "error" and r[1] == "polizas")
    assert error[2] == "polizas.xlsx" and error[3] == "Polizas" and error[4] == 2


# --- aplicar ----------------------------------------------------------------------------------


def test_aplicar_importa_cada_entidad(admin, tmp_path, reportes):
    _importar(_carpeta_basica(tmp_path), reportes, "--aplicar")

    assert Aseguradora.objects.count() == 2
    assert Aseguradora.objects.get(nit=f.NIT_ALFA).pct_retencion == Decimal("11.00")
    assert Ramo.objects.count() == 2
    cumplimiento = Ramo.objects.get(ramo_principal__nombre="Cumplimiento de Contrato")
    assert {c.pct for c in ComisionRamo.objects.filter(ramo=cumplimiento)} == {
        Decimal("20.00"),
        Decimal("30.00"),
    }
    assert Ramo.objects.filter(ramo_principal__nombre="PYME", subramo="PYME").exists()
    assert Vendedor.objects.get().documento.startswith("IMP-")
    assert Cliente.objects.count() == 2
    assert Poliza.objects.count() == 2
    assert Anexo.objects.count() == 1


# --- ramos principales (HU-005 D13) ------------------------------------------------------------

RAMOS_CON_AUTOS = [
    f.ramo(10, "CUMPLIMIENTO DE CONTRATO", "CUMPLIMIENTO", "ALFA SEGUROS"),
    f.ramo(11, "PYME", "PYME", "ALFA SEGUROS", comision=0.125),
    f.ramo(12, "AUTOS/VEHÍCULOS", "LIVIANOS", "ALFA SEGUROS"),
    f.ramo(13, "SEGUROS DE ACCIDENTES", "MANEJO SECTOR OFICIAL", "ALFA SEGUROS"),
]


def test_hu005_d13_cada_ramo_principal_del_origen_es_una_linea_de_la_app(admin, tmp_path, reportes):
    antes = RamoPrincipal.objects.count()

    salida = _importar(_carpeta_basica(tmp_path, ramos=RAMOS_CON_AUTOS), reportes, "--aplicar")

    nuevas = RamoPrincipal.objects.exclude(nombre__in=[n for n, _ in LINEAS])
    assert {(r.nombre, r.admite_beneficiario_oneroso) for r in nuevas} == {
        ("Cumplimiento de Contrato", True),
        ("PYME", False),
        ("Seguros de Accidentes", False),
    }
    assert RamoPrincipal.objects.count() == antes + 3
    # El subramo conserva el texto del origen aunque «hable» de otra línea.
    assert Ramo.objects.filter(
        ramo_principal__nombre="Seguros de Accidentes", subramo="MANEJO SECTOR OFICIAL"
    ).exists()
    assert "con beneficiario oneroso: Autos/Vehículos, Cumplimiento de Contrato" in salida


def test_hu005_d13_reutiliza_la_linea_existente_sin_mayusculas_ni_acentos(
    admin, tmp_path, reportes
):
    autos = linea(Linea.AUTOS)
    autos.admite_beneficiario_oneroso = False  # lo configuró el administrador: no se pisa
    autos.save()

    _importar(_carpeta_basica(tmp_path, ramos=RAMOS_CON_AUTOS), reportes, "--aplicar")

    ramo = Ramo.objects.get(subramo="LIVIANOS")
    assert ramo.ramo_principal == autos
    autos.refresh_from_db()
    assert autos.nombre == "Autos/Vehículos"
    assert autos.admite_beneficiario_oneroso is False


def test_hu005_d13_el_reporte_anota_las_lineas_creadas(admin, tmp_path, reportes):
    import openpyxl

    _importar(_carpeta_basica(tmp_path), reportes)

    libro = openpyxl.load_workbook(next(reportes.glob("*.xlsx")))
    creadas = [
        (r[6], r[7])
        for r in libro["Incidencias"].iter_rows(values_only=True)
        if r[1] == "ramos principales"
    ]
    assert (
        "Cumplimiento de Contrato",
        "Ramo principal creado (admite beneficiario oneroso: sí)",
    ) in (creadas)
    assert ("PYME", "Ramo principal creado (admite beneficiario oneroso: no)") in creadas
    resumen = {r[0]: r[1] for r in libro["Resumen"].iter_rows(values_only=True) if r}
    assert resumen["ramos principales"] == 2  # creados


def test_la_poliza_conserva_los_valores_del_origen(admin, tmp_path, reportes):
    _importar(_carpeta_basica(tmp_path), reportes, "--aplicar")

    poliza = Poliza.objects.get(numero="CU-001")
    assert poliza.prima_neta == Decimal("1000000.00")
    assert poliza.valor_iva == Decimal("191900.00")
    assert poliza.total_pagar == Decimal("1201900.00")
    assert poliza.pct_iva == Decimal("19.00")
    assert poliza.pct_comision == Decimal("20.00")
    assert poliza.valor_comision == Decimal("200000.00")
    assert poliza.asesor == admin
    assert poliza.sede.es_principal
    assert poliza.estado == Poliza.Estado.VIGENTE
    assert poliza.creado_en.date().isoformat() == "2026-01-10"
    # Lo que no tiene campo queda en la procedencia, no se pierde.
    origen = RegistroImportado.objects.get(fuente="polizas", identificador="100")
    assert origen.datos["CREADA POR"] == "USUARIA ANTERIOR"
    assert origen.datos["OBSERVACIONES INTERNAS"] == "nota interna"
    assert "BANCO" not in origen.datos  # «as» es relleno del origen


def test_el_anexo_no_recalcula_la_poliza(admin, tmp_path, reportes):
    _importar(_carpeta_basica(tmp_path), reportes, "--aplicar")

    anexo = Anexo.objects.get()
    poliza = anexo.poliza
    assert poliza.prima_neta == Decimal("1000000.00")  # intacta
    assert anexo.numero == 1
    assert anexo.motivo.nombre.lower() == "prórroga"
    assert anexo.liquidacion_nueva == {} and anexo.prima_neta is None
    assert "$59.500" in anexo.descripcion
    propios = RegistroImportado.objects.get(fuente="anexos").datos["valores_propios"]
    assert Decimal(propios["prima_neta"]) == Decimal("50000")
    assert Decimal(propios["valor_comision"]) == Decimal("10000")


def test_cruce_con_produccion_total_sin_diferencias(admin, tmp_path, reportes):
    salida = _importar(_carpeta_basica(tmp_path), reportes, "--aplicar")

    linea = next(l for l in salida.splitlines() if "Pólizas + anexos" in l and "Prima neta" in l)  # noqa: E741
    assert linea.rstrip().endswith("0.00")
    assert "2,050,000.00" in linea


def test_una_sola_entrada_de_bitacora_y_ningun_aviso(admin, tmp_path, reportes):
    _importar(_carpeta_basica(tmp_path), reportes, "--aplicar")

    eventos = Bitacora.objects.all()
    assert eventos.count() == 1
    assert eventos.get().accion == Bitacora.Accion.ACCION_MASIVA
    assert Notificacion.objects.count() == 0


# --- idempotencia -----------------------------------------------------------------------------


def test_una_segunda_corrida_no_crea_ni_cambia_nada(admin, tmp_path, reportes):
    carpeta = _carpeta_basica(tmp_path)
    _importar(carpeta, reportes, "--aplicar")
    antes = {
        "clientes": list(Cliente.objects.values("id", "actualizado_en")),
        "polizas": list(Poliza.objects.values("id", "actualizado_en")),
    }

    salida = _importar(carpeta, reportes, "--aplicar")

    for entidad in ("aseguradoras", "ramos principales", "ramos", "clientes", "polizas", "anexos"):
        fila = next(l for l in salida.splitlines() if re.match(rf"{entidad}\s+\d", l))  # noqa: E741
        creados, actualizados = fila[len(entidad) :].split()[0:2]
        assert (creados, actualizados) == ("0", "0"), fila
    assert Poliza.objects.count() == 2 and Anexo.objects.count() == 1
    assert list(Cliente.objects.values("id", "actualizado_en")) == antes["clientes"]
    assert list(Poliza.objects.values("id", "actualizado_en")) == antes["polizas"]


def test_una_segunda_corrida_actualiza_lo_que_cambio_en_el_origen(admin, tmp_path, reportes):
    _importar(_carpeta_basica(tmp_path), reportes, "--aplicar")
    carpeta = _carpeta_basica(
        tmp_path, polizas=[f.poliza(100, "CU-001", "52111222", RIESGO="Contrato 002")]
    )

    _importar(carpeta, reportes, "--aplicar")

    assert Poliza.objects.get(numero="CU-001").riesgo == "Contrato 002"
    assert Poliza.objects.filter(numero="CU-001").count() == 1


# --- reglas de clientes -----------------------------------------------------------------------


def test_el_listado_de_clientes_gana_sobre_la_poliza(admin, tmp_path, reportes):
    carpeta = _carpeta_basica(
        tmp_path,
        polizas=[f.poliza(100, "CU-001", "52111222", **{"CORREO CLIENTE": "otro@ejemplo.test"})],
    )
    salida = _importar(carpeta, reportes, "--aplicar")

    ana = Cliente.objects.get(documento="52.111.222")
    assert ana.correo == "persona@ejemplo.test"
    assert "Alias: Anita" in ana.observaciones
    assert "conflicto pólizas vs listado: correo: 1" in salida


def test_tomador_ausente_del_listado_se_crea_desde_la_poliza(admin, tmp_path, reportes):
    carpeta = _carpeta_basica(
        tmp_path,
        polizas=[
            f.poliza(
                100,
                "CU-009",
                "1098765432",
                **{"NOMBRES CLIENTE": "Luis", "APELLIDOS CLIENTE": "Nuevo"},
            ),  # fmt: skip
        ],
        anexos=[],
    )
    salida = _importar(carpeta, reportes, "--aplicar")

    luis = Cliente.objects.get(documento="1.098.765.432")
    assert (luis.nombres, luis.apellidos) == ("Luis", "Nuevo")
    assert luis.estado == Cliente.Estado.CLIENTE  # tiene una póliza en vigor
    assert "creados desde pólizas (no están en el listado): 1" in salida


def test_documento_repetido_en_el_listado_es_un_solo_cliente(admin, tmp_path, reportes):
    carpeta = _carpeta_basica(
        tmp_path,
        clientes=[
            f.cliente(1, "Ana", "52.111.222", APELLIDOS="Prueba", **{"EMAIL PRINCIPAL": None}),
            f.cliente(2, "Ana", "52111222", APELLIDOS="Prueba", CIUDAD="TUNJA"),
        ],
    )
    _importar(carpeta, reportes, "--aplicar")

    ana = Cliente.objects.get(documento="52.111.222")
    assert ana.ciudad == "TUNJA"  # la segunda fila completa lo que le falta a la primera
    assert ana.correo == "persona@ejemplo.test"
    assert RegistroImportado.objects.filter(fuente="clientes", objeto_id=ana.pk).count() == 2


def test_cliente_sin_documento_lo_toma_de_su_poliza(admin, tmp_path, reportes):
    carpeta = _carpeta_basica(
        tmp_path,
        clientes=[f.cliente(1, "Ana", None, APELLIDOS="Prueba")],
        polizas=[f.poliza(100, "CU-001", None, **{"DOCUMENTO TOMADOR": "52.111.222"})],
        anexos=[],
    )
    _importar(carpeta, reportes, "--aplicar")

    assert Cliente.objects.count() == 1
    ana = Cliente.objects.get()
    assert ana.documento == "52.111.222"
    assert Poliza.objects.get().cliente == ana


def test_prospecto_con_poliza_en_vigor_pasa_a_cliente(admin, tmp_path, reportes):
    carpeta = _carpeta_basica(
        tmp_path, clientes=[f.cliente(1, "Ana", "52111222", APELLIDOS="Prueba", ESTADO="Prospecto")]
    )
    _importar(carpeta, reportes, "--aplicar")

    assert Cliente.objects.get(documento="52.111.222").estado == Cliente.Estado.CLIENTE


# --- reglas de pólizas ------------------------------------------------------------------------


def test_numero_repetido_en_la_aseguradora_se_importa_con_sufijo(admin, tmp_path, reportes):
    carpeta = _carpeta_basica(
        tmp_path,
        polizas=[
            f.poliza(101, "CU-001", "52111222", **{"FECHA INICIO": f.d("2026-02-01")}),
            f.poliza(100, "CU-001", "52111222"),
        ],
        anexos=[f.anexo(500, "CU-001", "AX-1", **{"FECHA INICIO": f.d("2026-01-20")})],
    )
    _importar(carpeta, reportes, "--aplicar")

    numeros = sorted(Poliza.objects.values_list("numero", flat=True))
    assert numeros == ["CU-001", "CU-001 (2)"]
    # La de inicio más antiguo conserva el número; el anexo va a la que cubre su fecha.
    original = Poliza.objects.get(numero="CU-001")
    assert original.fecha_inicio.isoformat() == "2026-01-15"
    assert Anexo.objects.get().poliza == original


def test_el_mismo_numero_en_otra_aseguradora_no_es_repetido(admin, tmp_path, reportes):
    carpeta = _carpeta_basica(
        tmp_path,
        polizas=[
            f.poliza(100, "CU-001", "52111222"),
            f.poliza(101, "CU-001", "52111222", aseguradora="BETA SEGUROS"),
        ],
    )
    _importar(carpeta, reportes, "--aplicar")

    assert set(Poliza.objects.values_list("numero", flat=True)) == {"CU-001"}
    assert Poliza.objects.count() == 2


def test_nit_repetido_une_las_aseguradoras(admin, tmp_path, reportes):
    carpeta = _carpeta_basica(
        tmp_path,
        aseguradoras=[
            f.aseguradora(1, "ALFA SEGUROS", f.NIT_ALFA),
            f.aseguradora(2, "ALFA COLOMBIA", "860000001-8"),
        ],
        ramos=[f.ramo(10, "CUMPLIMIENTO DE CONTRATO", "CUMPLIMIENTO", "ALFA SEGUROS")],
        polizas=[f.poliza(100, "CU-001", "52111222", aseguradora="ALFA COLOMBIA")],
        anexos=[],
    )
    _importar(carpeta, reportes, "--aplicar")

    assert Aseguradora.objects.count() == 1
    assert Poliza.objects.get().aseguradora.nombre == "ALFA SEGUROS"


def test_anexo_sin_poliza_es_un_error_que_no_detiene_la_corrida(admin, tmp_path, reportes):
    carpeta = _carpeta_basica(tmp_path, anexos=[f.anexo(500, "NO-EXISTE", "AX-1")])
    salida = _importar(carpeta, reportes, "--aplicar")

    assert Anexo.objects.count() == 0
    assert Poliza.objects.count() == 2
    assert "La póliza del anexo no está en la hoja de pólizas" in salida


def test_sin_sede_principal_no_importa(crear_usuario, tmp_path, reportes):
    crear_usuario(sede=None)
    with pytest.raises(CommandError, match="sede principal"):
        _importar(_carpeta_basica(tmp_path), reportes, "--aplicar")


# --- limpiar ----------------------------------------------------------------------------------


@pytest.fixture
def con_datos_previos(admin, tmp_path, reportes):
    """Una importación previa con otra póliza que el nuevo origen ya no trae."""
    previa = f.escribir_carpeta(
        tmp_path / "previa",
        clientes=[f.cliente(9, "Viejo", "1012345678", APELLIDOS="Cliente")],
        polizas=[f.poliza(900, "VIEJA-1", "1012345678")],
    )
    _importar(previa, reportes, "--aplicar")
    assert Poliza.objects.filter(numero="VIEJA-1").exists()


def test_limpiar_se_niega_fuera_de_desarrollo(
    con_datos_previos, tmp_path, reportes, settings, monkeypatch
):
    settings.DEBUG = False
    monkeypatch.delenv("AMER_PERMITIR_SEED", raising=False)

    with pytest.raises(CommandError, match="fuera de desarrollo"):
        _importar(_carpeta_basica(tmp_path), reportes, "--aplicar", "--limpiar")
    assert Poliza.objects.filter(numero="VIEJA-1").exists()


def test_limpiar_borra_los_datos_de_negocio_y_conserva_las_cuentas(
    con_datos_previos, tmp_path, reportes, monkeypatch
):
    monkeypatch.setenv("AMER_PERMITIR_SEED", "1")
    cuentas = Usuario.objects.count()

    _importar(_carpeta_basica(tmp_path), reportes, "--aplicar", "--limpiar")

    assert not Poliza.objects.filter(numero="VIEJA-1").exists()
    assert not Cliente.objects.filter(documento="1.012.345.678").exists()
    assert Poliza.objects.count() == 2
    assert Usuario.objects.count() == cuentas
    # HU-005 D13: los ramos principales también se reconstruyen desde el origen.
    assert set(RamoPrincipal.objects.values_list("nombre", flat=True)) == {
        "Cumplimiento de Contrato",
        "PYME",
    }
    assert RegistroImportado.objects.filter(fuente="polizas").count() == 2


def test_limpiar_en_simulacion_no_borra_nada(con_datos_previos, tmp_path, reportes, monkeypatch):
    monkeypatch.setenv("AMER_PERMITIR_SEED", "1")

    _importar(_carpeta_basica(tmp_path), reportes, "--limpiar")

    assert Poliza.objects.filter(numero="VIEJA-1").exists()
    assert Poliza.objects.count() == 1
