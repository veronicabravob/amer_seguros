"""HU-025 — exportación de pólizas y clientes: columnas por rol, archivos, servicio y endpoints."""

import csv
import io
from datetime import timedelta
from decimal import Decimal

import pytest
from openpyxl import load_workbook

from apps.clientes.models import Cliente
from apps.core.excepciones import ReglaDeNegocio
from apps.core.models import Bitacora
from apps.exportaciones import archivos, services
from apps.exportaciones.columnas import CLIENTES, POLIZAS, POLIZAS_COMISION, Tipo, columnas
from apps.polizas.models import Poliza
from apps.polizas.tests.conftest import HOY
from apps.usuarios.models import Usuario

pytestmark = pytest.mark.django_db

TITULOS_POLIZAS = [c.titulo for c in POLIZAS]
TITULOS_COMISION = ["% comisión", "Comisión"]


def leer_csv(contenido: bytes) -> list[list[str]]:
    assert contenido.startswith("﻿".encode())
    return list(csv.reader(io.StringIO(contenido.decode("utf-8-sig"))))


def leer_xlsx(contenido: bytes):
    return load_workbook(io.BytesIO(contenido)).active


# --- columnas (CA-4) ----------------------------------------------------------------------


def test_hu025_ca4_el_asesor_no_recibe_columnas_de_comision(usuario_asesor):
    titulos = [c.titulo for c in columnas("polizas", usuario_asesor)]
    assert titulos == TITULOS_POLIZAS
    assert not set(TITULOS_COMISION) & set(titulos)


def test_hu025_ca4_la_administradora_recibe_las_columnas_de_comision(usuario_admin):
    titulos = [c.titulo for c in columnas("polizas", usuario_admin)]
    assert titulos == TITULOS_POLIZAS + TITULOS_COMISION


@pytest.mark.parametrize("rol", [Usuario.Rol.COBROS, Usuario.Rol.TECNICO])
def test_hu025_ca4_ningun_otro_rol_recibe_comisiones(crear_usuario, rol):
    usuario = crear_usuario(correo=f"{rol}@amerseguros.com".replace(" ", ""), rol=rol)
    assert [c.titulo for c in columnas("polizas", usuario)] == TITULOS_POLIZAS


def test_las_columnas_de_clientes_son_las_del_listado(usuario_asesor):
    assert [c.clave for c in columnas("clientes", usuario_asesor)] == [c.clave for c in CLIENTES]


def test_modulo_desconocido_es_un_error_de_programacion(usuario_admin):
    with pytest.raises(ValueError):
        columnas("vendedores", usuario_admin)


# --- nombre del archivo (CA-3) --------------------------------------------------------------


@pytest.mark.parametrize(
    ("modulo", "formato", "nombre"),
    [
        ("polizas", "xlsx", "polizas-2026-06-15.xlsx"),
        ("clientes", "csv", "clientes-2026-06-15.csv"),
    ],
)
def test_hu025_ca3_nombre_con_modulo_y_fecha(hoy_fijo, modulo, formato, nombre):
    assert services.nombre_archivo(modulo, formato) == nombre


# --- archivos (RN-1) ------------------------------------------------------------------------

POR_CLAVE = {c.clave: c for c in POLIZAS}
COLS = [POLIZAS[0], POR_CLAVE["prima_total"], POR_CLAVE["fecha_inicio"], *POLIZAS_COMISION]
FILA = {
    "numero": '=HYPERLINK("x")',
    "prima_total": Decimal("1190000.50"),
    "fecha_inicio": HOY,
    "pct_comision": Decimal("15.00"),
    "valor_comision": None,
}


def test_hu025_rn1_csv_utf8_con_bom_coma_y_crlf():
    contenido = archivos.a_csv(COLS, [FILA, {**FILA, "numero": "Ñandú-1"}])

    assert contenido.startswith(b"\xef\xbb\xbf")
    assert b"\r\n" in contenido
    filas = leer_csv(contenido)
    assert filas[0] == [
        "Nº de póliza",
        "Prima con IVA",
        "Inicio de vigencia",
        *TITULOS_COMISION,
    ]
    assert filas[1] == ['\'=HYPERLINK("x")', "1190000.50", "2026-06-15", "15.00", ""]
    assert filas[2][0] == "Ñandú-1"


@pytest.mark.parametrize("inicio", ["=", "+", "-", "@", "\t", "\r"])
def test_neutraliza_todo_inicio_de_formula(inicio):
    assert archivos.neutralizar(f"{inicio}1+1") == f"'{inicio}1+1"


def test_no_toca_textos_ni_valores_normales():
    assert archivos.neutralizar("Sura") == "Sura"
    assert archivos.neutralizar(-5) == -5
    assert archivos.neutralizar(None) is None


def test_hu025_rn1_xlsx_con_encabezado_numeros_fechas_y_textos_seguros():
    hoja = leer_xlsx(archivos.a_xlsx("Pólizas", COLS, [FILA]))

    assert hoja.title == "Pólizas"
    assert [c.value for c in hoja[1]] == [c.titulo for c in COLS]
    assert all(c.font.bold for c in hoja[1])
    assert hoja.freeze_panes == "A2"
    numero, prima, inicio, pct, comision = hoja[2]
    assert numero.value == '=HYPERLINK("x")' and numero.data_type == "s"
    assert prima.value == 1190001 and prima.number_format == "#,##0"
    assert inicio.value.date() == HOY and inicio.number_format == "dd/mm/yyyy"
    assert pct.value == 15.0
    assert comision.value is None


def test_el_ancho_de_columna_queda_entre_el_minimo_y_el_maximo():
    largo = {"numero": "x" * 200}
    hoja = leer_xlsx(archivos.a_xlsx("Pólizas", [POLIZAS[0]], [largo]))
    assert hoja.column_dimensions["A"].width == archivos.ANCHO_MAXIMO


def test_tipos_de_columna_con_formato():
    assert set(archivos.FORMATO_NUMERO) == {Tipo.DINERO, Tipo.PORCENTAJE, Tipo.ENTERO, Tipo.FECHA}


# --- servicio ---------------------------------------------------------------------------------


@pytest.fixture
def polizas_variadas(hoy_fijo, crear_poliza):
    return {
        "vigente": crear_poliza(fin=200),
        "por_vencer": crear_poliza(fin=10),
        "vencida": crear_poliza(fin=-5),
        "cancelada": crear_poliza(estado=Poliza.Estado.CANCELADA),
    }


def test_hu025_ca1_exporta_exactamente_lo_filtrado(usuario_asesor, polizas_variadas):
    archivo = services.exportar(usuario_asesor, "polizas", "csv", filtros={"estado": "por_vencer"})

    filas = leer_csv(archivo.contenido)
    assert filas[0] == TITULOS_POLIZAS
    assert [f[0] for f in filas[1:]] == [polizas_variadas["por_vencer"].numero]
    assert archivo.registros == 1
    assert archivo.tipo == "text/csv; charset=utf-8"


def test_hu025_ca1_sin_filtros_exporta_todas_las_paginas(usuario_asesor, hoy_fijo, crear_poliza):
    for _ in range(30):
        crear_poliza()
    archivo = services.exportar(usuario_asesor, "polizas", "csv", filtros={"q": "", "ramo": None})
    assert archivo.registros == 30


def test_hu025_ca1_busqueda_aseguradora_y_ramo(usuario_asesor, hoy_fijo, crear_poliza, crear_ramo):
    otro_ramo = crear_ramo(subramo="Pesados")
    buscada = crear_poliza(numero="SURA-77", ramo=otro_ramo)
    crear_poliza()
    archivo = services.exportar(
        usuario_asesor, "polizas", "csv", filtros={"q": "sura", "ramo": otro_ramo.pk}
    )
    assert [f[0] for f in leer_csv(archivo.contenido)[1:]] == [buscada.numero]


def test_hu025_ca2_exporta_solo_la_seleccion(usuario_asesor, polizas_variadas):
    elegidas = [polizas_variadas["vencida"].pk, polizas_variadas["vigente"].pk]

    archivo = services.exportar(
        usuario_asesor, "polizas", "xlsx", ids=elegidas, filtros={"estado": "por_vencer"}
    )

    hoja = leer_xlsx(archivo.contenido)
    numeros = {fila[0].value for fila in hoja.iter_rows(min_row=2)}
    assert numeros == {polizas_variadas["vencida"].numero, polizas_variadas["vigente"].numero}
    assert archivo.tipo.endswith("spreadsheetml.sheet")


def test_hu025_ca4_la_administradora_recibe_los_valores_de_comision(
    usuario_admin, polizas_variadas
):
    archivo = services.exportar(
        usuario_admin, "polizas", "csv", ids=[polizas_variadas["vigente"].pk]
    )
    encabezado, fila = leer_csv(archivo.contenido)
    assert encabezado[-2:] == TITULOS_COMISION
    assert fila[-2:] == ["15.00", "150000.00"]


def test_hu025_ca5_sin_registros_no_genera_archivo(usuario_asesor, polizas_variadas):
    with pytest.raises(ReglaDeNegocio) as error:
        services.exportar(usuario_asesor, "polizas", "xlsx", filtros={"q": "no-existe-nada"})
    assert error.value.codigo == "exportacion_vacia"
    assert not Bitacora.objects.filter(accion=Bitacora.Accion.EXPORTAR).exists()


def test_hu025_rn2_por_encima_del_limite_pide_acotar(settings, usuario_asesor, polizas_variadas):
    settings.EXPORTAR_LIMITE_SINCRONO = 3
    with pytest.raises(ReglaDeNegocio) as error:
        services.exportar(usuario_asesor, "polizas", "csv")
    assert error.value.codigo == "exportacion_grande"
    assert "4 registros" in error.value.mensaje


def test_hu025_rn2_el_limite_exacto_se_exporta(settings, usuario_asesor, polizas_variadas):
    settings.EXPORTAR_LIMITE_SINCRONO = 4
    assert services.exportar(usuario_asesor, "polizas", "csv").registros == 4


def test_hu025_rn3_cada_exportacion_queda_auditada(usuario_asesor, polizas_variadas):
    archivo = services.exportar(
        usuario_asesor, "polizas", "csv", filtros={"estado": "vencida", "q": ""}
    )

    evento = Bitacora.objects.get(accion=Bitacora.Accion.EXPORTAR)
    assert evento.usuario == usuario_asesor
    assert (evento.entidad, evento.entidad_id) == ("exportacion", "polizas")
    assert evento.resumen == "Exportó 1 póliza a CSV"
    assert evento.datos == {
        "modulo": "polizas",
        "formato": "csv",
        "filtros": {"estado": "vencida"},
        "ids": None,
        "registros": 1,
        "columnas": TITULOS_POLIZAS,
        "archivo": archivo.nombre,
    }


def test_hu025_rn3_la_seleccion_queda_en_la_auditoria(usuario_asesor, polizas_variadas):
    ids = [polizas_variadas["vencida"].pk, polizas_variadas["vencida"].pk]
    services.exportar(usuario_asesor, "polizas", "csv", ids=ids)
    evento = Bitacora.objects.get(accion=Bitacora.Accion.EXPORTAR)
    assert evento.datos["ids"] == [polizas_variadas["vencida"].pk]
    assert evento.datos["filtros"] == {}


def test_formato_o_modulo_desconocido_son_errores_de_programacion(usuario_asesor):
    with pytest.raises(ValueError):
        services.exportar(usuario_asesor, "polizas", "pdf")
    with pytest.raises(ValueError):
        services.exportar(usuario_asesor, "comisiones", "csv")


def test_clientes_filtrados_y_seleccionados(
    usuario_asesor, crear_cliente_poliza, hoy_fijo, crear_poliza
):
    activo = crear_cliente_poliza(nombre="Andina SAS", correo="contacto@andina.test")
    crear_cliente_poliza(nombre="Inactiva SAS", estado=Cliente.Estado.INACTIVO)
    crear_cliente_poliza(nombre="Borrador SAS", es_borrador=True)
    crear_poliza(cliente=activo)

    todos = leer_csv(services.exportar(usuario_asesor, "clientes", "csv").contenido)
    assert todos[0] == [c.titulo for c in CLIENTES]
    assert {f[0] for f in todos[1:]} == {"Andina SAS", "Inactiva SAS"}  # sin borradores

    filtrado = leer_csv(
        services.exportar(
            usuario_asesor, "clientes", "csv", filtros={"estado": "Cliente"}
        ).contenido
    )
    fila = dict(zip(filtrado[0], filtrado[1], strict=True))
    assert len(filtrado) == 2
    assert fila["Cliente"] == "Andina SAS"
    assert fila["Correo"] == "contacto@andina.test"
    assert fila["Pólizas"] == "1"

    borrador = Cliente.objects.get(razon_social="Borrador SAS")
    with pytest.raises(ReglaDeNegocio):
        services.exportar(usuario_asesor, "clientes", "csv", ids=[borrador.pk])


def test_el_telefono_con_mas_se_neutraliza_en_csv(usuario_asesor, crear_cliente_poliza):
    crear_cliente_poliza(nombre="Tel SAS")
    fila = leer_csv(services.exportar(usuario_asesor, "clientes", "csv").contenido)[1]
    assert fila[4] == "'+57 310 000 0000"


# --- endpoints --------------------------------------------------------------------------------


def test_endpoint_devuelve_el_archivo_con_nombre_y_total(cliente_asesor, polizas_variadas):
    r = cliente_asesor.post(
        "/api/exportar/polizas", {"formato": "xlsx", "filtros": {"estado": "vencida"}}
    )

    assert r.status_code == 200, r.content
    assert r["Content-Type"].startswith("application/vnd.openxmlformats")
    assert r["Content-Disposition"] == 'attachment; filename="polizas-2026-06-15.xlsx"'
    assert r["X-Total-Registros"] == "1"
    assert leer_xlsx(r.content).max_row == 2


def test_endpoint_csv_del_asesor_sin_comisiones(cliente_asesor, polizas_variadas):
    r = cliente_asesor.post("/api/exportar/polizas", {"formato": "csv"})
    assert r.status_code == 200
    assert leer_csv(r.content)[0] == TITULOS_POLIZAS


def test_endpoint_csv_de_la_administradora_con_comisiones(cliente_admin, polizas_variadas):
    r = cliente_admin.post("/api/exportar/polizas", {"formato": "csv"})
    assert leer_csv(r.content)[0][-2:] == TITULOS_COMISION


def test_endpoint_seleccion(cliente_asesor, polizas_variadas):
    pk = polizas_variadas["por_vencer"].pk
    r = cliente_asesor.post("/api/exportar/polizas", {"formato": "csv", "ids": [pk]})
    assert [f[0] for f in leer_csv(r.content)[1:]] == [polizas_variadas["por_vencer"].numero]


def test_endpoint_vacio_responde_409(cliente_asesor, hoy_fijo):
    r = cliente_asesor.post("/api/exportar/polizas", {})
    assert r.status_code == 409
    assert r.json() == {
        "codigo": "exportacion_vacia",
        "mensaje": services.MENSAJE_VACIA,
        "campo": None,
    }


def test_endpoint_formato_invalido_responde_422(cliente_asesor):
    r = cliente_asesor.post("/api/exportar/polizas", {"formato": "pdf"})
    assert r.status_code == 422


def test_endpoint_estado_invalido_responde_422(cliente_asesor):
    r = cliente_asesor.post("/api/exportar/clientes", {"filtros": {"estado": "Otro"}})
    assert r.status_code == 422


def test_endpoint_de_clientes(cliente_asesor, crear_cliente_poliza, hoy_fijo):
    crear_cliente_poliza(nombre="Andina SAS")
    r = cliente_asesor.post(
        "/api/exportar/clientes", {"formato": "csv", "filtros": {"q": "andina"}}
    )
    assert r.status_code == 200
    assert r["Content-Disposition"] == 'attachment; filename="clientes-2026-06-15.csv"'
    assert leer_csv(r.content)[1][0] == "Andina SAS"


@pytest.mark.parametrize("modulo", ["polizas", "clientes"])
def test_endpoint_sin_sesion_responde_401(cliente_api, modulo):
    assert cliente_api.post(f"/api/exportar/{modulo}", {}).status_code == 401


def test_fechas_relativas_a_hoy_en_el_archivo(cliente_asesor, polizas_variadas):
    r = cliente_asesor.post(
        "/api/exportar/polizas", {"formato": "csv", "filtros": {"estado": "vencida"}}
    )
    fila = dict(zip(*leer_csv(r.content)[:2], strict=True))
    assert fila["Fin de vigencia"] == (HOY - timedelta(days=5)).isoformat()
    assert fila["Estado de la póliza"] == "Vencida"
