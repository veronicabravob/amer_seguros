"""HU-042 — exportar pólizas por rango de fechas, con cifras sin IVA y ramo principal."""

import csv
import io
from datetime import date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest
from django.core.exceptions import ValidationError

from apps.catalogos.tests.lineas import Linea
from apps.clientes.models import Cliente
from apps.core.models import Bitacora
from apps.exportaciones import services
from apps.exportaciones.columnas import columnas
from apps.polizas.tests.conftest import HOY

pytestmark = pytest.mark.django_db

CIFRAS = [
    "Ramo principal",
    "Fecha de expedición",
    "Prima neta (antes de IVA)",
    "Gastos de expedición",
    "IVA",
    "Prima con IVA",
    "Total a pagar",
]


def leer_csv(contenido: bytes) -> list[dict]:
    filas = list(csv.reader(io.StringIO(contenido.decode("utf-8-sig"))))
    return [dict(zip(filas[0], fila, strict=True)) for fila in filas[1:]]


def numeros(archivo) -> list[str]:
    return sorted(f["Nº de póliza"] for f in leer_csv(archivo.contenido))


@pytest.fixture
def noviembre(hoy_fijo, crear_poliza):
    """Pólizas expedidas antes, en los bordes, dentro y después de noviembre de 2026."""

    def expedida(numero, dia: date, inicio: date | None = None):
        inicio = inicio or dia + timedelta(days=2)
        return crear_poliza(
            numero=numero,
            fecha_expedicion=dia,
            fecha_inicio=inicio,
            fecha_fin=inicio + timedelta(days=365),
        )

    return {
        "octubre": expedida("OCT-31", date(2026, 10, 31)),
        "primero": expedida("NOV-01", date(2026, 11, 1)),
        "mitad": expedida("NOV-15", date(2026, 11, 15), inicio=date(2026, 12, 5)),
        "ultimo": expedida("NOV-30", date(2026, 11, 30)),
        "diciembre": expedida("DIC-01", date(2026, 12, 1)),
    }


NOVIEMBRE = {"desde": "2026-11-01", "hasta": "2026-11-30"}


# --- rango (CA-1, CA-2) -------------------------------------------------------------------


def test_hu042_ca1_por_omision_filtra_por_expedicion_con_ambos_extremos(usuario_asesor, noviembre):
    archivo = services.exportar(usuario_asesor, "polizas", "csv", filtros=NOVIEMBRE)
    assert numeros(archivo) == ["NOV-01", "NOV-15", "NOV-30"]


def test_hu042_ca2_por_inicio_de_vigencia(usuario_asesor, noviembre):
    archivo = services.exportar(
        usuario_asesor, "polizas", "csv", filtros={**NOVIEMBRE, "fecha": "inicio"}
    )
    # Inician dos días después de expedidas; la del 15 inicia el 5 de diciembre.
    assert numeros(archivo) == ["NOV-01", "OCT-31"]


@pytest.mark.parametrize(
    ("filtros", "esperadas"),
    [
        ({"desde": "2026-11-30"}, ["DIC-01", "NOV-30"]),
        ({"hasta": "2026-11-01"}, ["NOV-01", "OCT-31"]),
        ({"desde": "2026-11-15", "hasta": "2026-11-15"}, ["NOV-15"]),
    ],
)
def test_hu042_ca1_rango_abierto_o_de_un_dia(usuario_asesor, noviembre, filtros, esperadas):
    assert numeros(services.exportar(usuario_asesor, "polizas", "csv", filtros=filtros)) == (
        esperadas
    )


def test_hu042_ca2_el_rango_se_combina_con_los_filtros_del_listado(
    usuario_asesor, noviembre, crear_poliza, crear_aseguradora
):
    otra = crear_aseguradora(nombre="Otra Aseguradora")
    crear_poliza(
        numero="OTRA-NOV",
        aseguradora=otra,
        fecha_expedicion=date(2026, 11, 10),
        fecha_inicio=date(2026, 11, 12),
        fecha_fin=date(2027, 11, 12),
    )
    archivo = services.exportar(
        usuario_asesor, "polizas", "csv", filtros={**NOVIEMBRE, "aseguradora": otra.pk}
    )
    assert numeros(archivo) == ["OTRA-NOV"]


def test_hu042_ca3_desde_posterior_al_hasta_es_entrada_invalida(usuario_asesor, noviembre):
    with pytest.raises(ValidationError) as error:
        services.exportar(
            usuario_asesor, "polizas", "csv", filtros={"desde": "2026-11-30", "hasta": "2026-11-01"}
        )
    assert error.value.message_dict == {"desde": [services.MENSAJE_RANGO]}
    assert not Bitacora.objects.filter(accion=Bitacora.Accion.EXPORTAR).exists()


def test_hu042_ca4_ninguna_poliza_en_el_rango(usuario_asesor, noviembre):
    with pytest.raises(services.ReglaDeNegocio) as error:
        services.exportar(usuario_asesor, "polizas", "csv", filtros={"desde": "2030-01-01"})
    assert error.value.codigo == "exportacion_vacia"


def test_hu042_la_seleccion_ignora_el_rango(usuario_asesor, noviembre):
    ids = [noviembre["octubre"].pk]
    archivo = services.exportar(usuario_asesor, "polizas", "csv", ids=ids, filtros=NOVIEMBRE)
    assert numeros(archivo) == ["OCT-31"]
    assert archivo.nombre == "polizas-2026-06-15.csv"


# --- clientes por fecha de alta (CA-8, design D9) --------------------------------------------


@pytest.fixture
def clientes_de_noviembre(crear_cliente_poliza):
    """Clientes dados de alta en los bordes de noviembre, en la hora de Colombia."""
    bogota = ZoneInfo("America/Bogota")

    def dado_de_alta(nombre, momento: datetime, **extra):
        cliente = crear_cliente_poliza(nombre=nombre, **extra)
        Cliente.objects.filter(pk=cliente.pk).update(creado_en=momento.replace(tzinfo=bogota))
        return cliente

    return {
        "octubre": dado_de_alta("Octubre SAS", datetime(2026, 10, 31, 23, 59)),
        # 00:30 en Colombia es 05:30 UTC: cuenta el día local, no el de UTC.
        "primero": dado_de_alta("Primero SAS", datetime(2026, 11, 1, 0, 30)),
        "ultimo": dado_de_alta(
            "Ultimo SAS", datetime(2026, 11, 30, 21, 0), estado=Cliente.Estado.INACTIVO
        ),
        "diciembre": dado_de_alta("Diciembre SAS", datetime(2026, 12, 1, 8, 0)),
    }


def nombres(archivo) -> list[str]:
    return sorted(f["Cliente"] for f in leer_csv(archivo.contenido))


def test_hu042_ca8_clientes_por_fecha_de_alta_en_hora_de_colombia(
    usuario_asesor, clientes_de_noviembre
):
    archivo = services.exportar(usuario_asesor, "clientes", "csv", filtros=NOVIEMBRE)

    assert nombres(archivo) == ["Primero SAS", "Ultimo SAS"]
    assert archivo.nombre == "clientes-alta-2026-11-01-a-2026-11-30.csv"
    fechas = {f["Cliente"]: f["Fecha de alta"] for f in leer_csv(archivo.contenido)}
    assert fechas == {"Primero SAS": "2026-11-01", "Ultimo SAS": "2026-11-30"}


def test_hu042_ca8_el_rango_de_clientes_se_combina_con_los_filtros(
    usuario_asesor, clientes_de_noviembre
):
    archivo = services.exportar(
        usuario_asesor, "clientes", "csv", filtros={**NOVIEMBRE, "estado": "Cliente"}
    )
    assert nombres(archivo) == ["Primero SAS"]


def test_hu042_ca8_clientes_rango_abierto_y_auditoria(usuario_asesor, clientes_de_noviembre):
    archivo = services.exportar(
        usuario_asesor, "clientes", "xlsx", filtros={"desde": "2026-11-30", "q": ""}
    )
    assert archivo.nombre == "clientes-alta-desde-2026-11-30.xlsx"
    evento = Bitacora.objects.get(accion=Bitacora.Accion.EXPORTAR)
    assert evento.datos["filtros"] == {"desde": "2026-11-30", "fecha": "alta"}
    assert evento.datos["registros"] == 2
    assert evento.datos["columnas"][-1] == "Fecha de alta"


def test_hu042_ca8_clientes_desde_posterior_y_fecha_de_polizas_son_invalidos(
    usuario_asesor, clientes_de_noviembre
):
    with pytest.raises(ValidationError) as error:
        services.exportar(
            usuario_asesor,
            "clientes",
            "csv",
            filtros={"desde": "2026-11-30", "hasta": "2026-11-01"},
        )
    assert error.value.message_dict == {"desde": [services.MENSAJE_RANGO]}
    with pytest.raises(ValidationError):
        services.Rango.de_filtros({"desde": "2026-11-01", "fecha": "expedicion"}, "clientes")
    with pytest.raises(ValidationError):
        services.Rango.de_filtros({"desde": "2026-11-01", "fecha": "alta"}, "polizas")


def test_hu042_ca8_clientes_sin_nadie_en_el_rango(usuario_asesor, clientes_de_noviembre):
    with pytest.raises(services.ReglaDeNegocio) as error:
        services.exportar(usuario_asesor, "clientes", "csv", filtros={"hasta": "2026-01-01"})
    assert error.value.codigo == "exportacion_vacia"


def test_hu042_ca8_la_seleccion_de_clientes_ignora_el_rango(
    usuario_asesor, hoy_fijo, clientes_de_noviembre
):
    ids = [clientes_de_noviembre["diciembre"].pk]
    archivo = services.exportar(usuario_asesor, "clientes", "csv", ids=ids, filtros=NOVIEMBRE)
    assert nombres(archivo) == ["Diciembre SAS"]
    assert archivo.nombre == "clientes-2026-06-15.csv"


def test_hu042_ca8_endpoint_de_clientes_con_rango(cliente_asesor, clientes_de_noviembre):
    r = cliente_asesor.post(
        "/api/exportar/clientes", {"formato": "csv", "filtros": {**NOVIEMBRE, "fecha": "alta"}}
    )
    assert r.status_code == 200, r.content
    assert r["Content-Disposition"] == (
        'attachment; filename="clientes-alta-2026-11-01-a-2026-11-30.csv"'
    )
    assert r["X-Total-Registros"] == "2"


@pytest.mark.parametrize(
    "filtros",
    [
        {"desde": "2026-11-30", "hasta": "2026-11-01"},
        {"desde": "2026-11-01", "fecha": "inicio"},
    ],
)
def test_hu042_ca8_endpoint_de_clientes_responde_422(cliente_asesor, filtros):
    r = cliente_asesor.post("/api/exportar/clientes", {"formato": "csv", "filtros": filtros})
    assert r.status_code == 422


def test_hu042_una_fecha_mal_escrita_es_entrada_invalida(usuario_asesor):
    with pytest.raises(ValidationError) as error:
        services.Rango.de_filtros({"hasta": "30/11/2026"})
    assert "hasta" in error.value.message_dict
    with pytest.raises(ValidationError):
        services.Rango.de_filtros({"desde": "2026-11-01", "fecha": "vencimiento"})


# --- nombre del archivo (CA-5) --------------------------------------------------------------


@pytest.mark.parametrize(
    ("rango", "nombre"),
    [
        (
            services.Rango(date(2026, 11, 1), date(2026, 11, 30)),
            "polizas-expedidas-2026-11-01-a-2026-11-30.xlsx",
        ),
        (
            services.Rango(date(2026, 11, 1), None, "inicio"),
            "polizas-inicio-desde-2026-11-01.xlsx",
        ),
        (
            services.Rango(None, date(2026, 11, 30)),
            "polizas-expedidas-hasta-2026-11-30.xlsx",
        ),
        (services.Rango(), "polizas-2026-06-15.xlsx"),
    ],
)
def test_hu042_ca5_el_nombre_indica_el_rango(hoy_fijo, rango, nombre):
    assert services.nombre_archivo("polizas", "xlsx", rango) == nombre


# --- columnas de cifras (CA-6, CA-7) --------------------------------------------------------


def test_hu042_ca6_las_columnas_de_cifras_van_despues_del_ramo(usuario_asesor):
    titulos = [c.titulo for c in columnas("polizas", usuario_asesor)]
    # HU-054: «Tipo de registro» va después del número; HU-055: «Subramo» en lugar de «Ramo».
    assert titulos[:2] == ["Nº de póliza", "Tipo de registro"]
    assert titulos[6 : 6 + len(CIFRAS) + 1] == [
        "Ramo principal",
        "Subramo",
        *CIFRAS[1:],
    ]
    assert "Ramo" not in titulos
    assert "Prima anual (IVA incluido)" not in titulos


def test_hu042_ca7_las_de_comision_siguen_al_final_y_solo_con_permiso(
    usuario_asesor, usuario_admin
):
    asesor = [c.titulo for c in columnas("polizas", usuario_asesor)]
    admin = [c.titulo for c in columnas("polizas", usuario_admin)]
    assert admin == [*asesor, "% comisión", "Comisión"]
    assert set(CIFRAS) <= set(asesor)


def test_hu042_ca6_cifras_de_la_liquidacion_guardada(
    usuario_asesor, hoy_fijo, crear_poliza, crear_ramo
):
    ramo = crear_ramo(principal=Linea.AUTOS, subramo="Pesados")
    crear_poliza(
        numero="CIFRAS-1",
        ramo=ramo,
        fecha_expedicion=date(2026, 11, 3),
        fecha_inicio=date(2026, 11, 5),
        fecha_fin=date(2027, 11, 5),
        prima_neta=Decimal("1000000"),
        gastos_expedicion=Decimal("20000"),
        valor_iva=Decimal("193800"),
        prima_total=Decimal("1190000"),
        total_pagar=Decimal("1213800"),
    )

    (fila,) = leer_csv(services.exportar(usuario_asesor, "polizas", "csv").contenido)

    assert fila["Ramo principal"] == ramo.ramo_principal.nombre
    assert fila["Subramo"] == "Pesados"
    assert fila["Tipo de registro"] == "Póliza"
    assert fila["Motivo del anexo"] == ""
    assert fila["Fecha de expedición"] == "2026-11-03"
    assert fila["Prima neta (antes de IVA)"] == "1000000.00"
    assert fila["Gastos de expedición"] == "20000.00"
    assert fila["IVA"] == "190000.00"
    assert fila["Prima con IVA"] == "1190000.00"
    assert fila["Total a pagar"] == "1213800.00"
    neta, iva = Decimal(fila["Prima neta (antes de IVA)"]), Decimal(fila["IVA"])
    assert neta + iva == Decimal(fila["Prima con IVA"])


def test_hu042_ca6_ramo_sin_iva_deja_el_iva_en_cero(usuario_asesor, hoy_fijo, crear_poliza):
    crear_poliza(
        valor_iva=Decimal("0"),
        prima_total=Decimal("1000000"),
        total_pagar=Decimal("1000000"),
        pct_iva=Decimal("0"),
    )
    (fila,) = leer_csv(services.exportar(usuario_asesor, "polizas", "csv").contenido)
    assert fila["IVA"] == "0.00"
    assert fila["Prima neta (antes de IVA)"] == fila["Prima con IVA"] == "1000000.00"


def test_hu042_xlsx_con_cifras_al_peso_y_fecha(usuario_asesor, hoy_fijo, crear_poliza):
    from openpyxl import load_workbook

    crear_poliza(prima_neta=Decimal("1000000.40"), prima_total=Decimal("1190000.40"))
    hoja = load_workbook(
        io.BytesIO(services.exportar(usuario_asesor, "polizas", "xlsx").contenido)
    ).active
    encabezado = [c.value for c in hoja[1]]
    fila = dict(zip(encabezado, hoja[2], strict=True))
    assert fila["Prima neta (antes de IVA)"].value == 1000000
    assert fila["Prima neta (antes de IVA)"].number_format == "#,##0"
    assert fila["IVA"].value == 190000
    assert fila["Fecha de expedición"].number_format == "dd/mm/yyyy"
    assert fila["Ramo principal"].value == "Autos/Vehículos"


# --- auditoría ------------------------------------------------------------------------------


def test_hu042_el_rango_queda_en_la_auditoria(usuario_asesor, noviembre):
    services.exportar(
        usuario_asesor,
        "polizas",
        "csv",
        filtros={**NOVIEMBRE, "fecha": "inicio", "q": "", "estado": None},
    )
    evento = Bitacora.objects.get(accion=Bitacora.Accion.EXPORTAR)
    assert evento.datos["filtros"] == {**NOVIEMBRE, "fecha": "inicio"}
    assert evento.datos["archivo"] == "polizas-inicio-2026-11-01-a-2026-11-30.csv"
    assert evento.datos["columnas"][6] == "Ramo principal"


def test_hu042_la_fecha_sola_no_es_un_rango(usuario_asesor, noviembre):
    archivo = services.exportar(usuario_asesor, "polizas", "csv", filtros={"fecha": "inicio"})
    assert archivo.registros == len(noviembre)
    assert archivo.nombre == f"polizas-{HOY.isoformat()}.csv"
    assert Bitacora.objects.get(accion=Bitacora.Accion.EXPORTAR).datos["filtros"] == {}


# --- endpoint -------------------------------------------------------------------------------


def test_hu042_endpoint_con_rango(cliente_asesor, noviembre):
    r = cliente_asesor.post("/api/exportar/polizas", {"formato": "xlsx", "filtros": {**NOVIEMBRE}})
    assert r.status_code == 200, r.content
    assert (
        r["Content-Disposition"]
        == 'attachment; filename="polizas-expedidas-2026-11-01-a-2026-11-30.xlsx"'
    )
    assert r["X-Total-Registros"] == "3"


def test_hu042_endpoint_desde_posterior_responde_422_en_desde(cliente_asesor, noviembre):
    r = cliente_asesor.post(
        "/api/exportar/polizas",
        {"formato": "csv", "filtros": {"desde": "2026-11-30", "hasta": "2026-11-01"}},
    )
    assert r.status_code == 422
    assert r.json()["campo"] == "desde"
    assert r.json()["mensaje"] == services.MENSAJE_RANGO


@pytest.mark.parametrize(
    "filtros", [{"desde": "30/11/2026"}, {"desde": "2026-11-01", "fecha": "vencimiento"}]
)
def test_hu042_endpoint_fecha_o_campo_invalido_responde_422(cliente_asesor, filtros):
    r = cliente_asesor.post("/api/exportar/polizas", {"formato": "csv", "filtros": filtros})
    assert r.status_code == 422
