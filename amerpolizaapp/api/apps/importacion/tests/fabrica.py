"""Libros de Excel sintéticos con los encabezados del sistema anterior (datos inventados).

Nunca se usan los archivos reales: cada prueba escribe aquí sus propios .xlsx en `tmp_path`.
"""

from datetime import datetime
from pathlib import Path

import openpyxl

ENC_ASEGURADORAS = [
    "IDENTIFICADOR", "NOMBRE", "NIT", "EMAIL", "DIRECCIÓN", "TELÉFONO", "CUENTA BANCARIA",
    "LINK DE PAGO", "CÓDIGO INTERMEDIARIO", "PORCENTAJE RETENCIÓN", "PORCENTAJE IVA",
    "PORCENTAJE RETENCIÓN IVA", "PORCENTAJE RETENCIÓN ICA",
]  # fmt: skip
ENC_RAMOS = ["IDENTIFICADOR", "RAMO PRINCIPAL", "SUBRAMO", "ASEGURADORA", "% COMISIÓN", "% IVA"]
ENC_CLIENTES = [
    "IDENTIFICADOR", "NOMBRE", "APELLIDOS", "SOBRENOMBRE (ALIAS)", "NÚMERO DE DOCUMENTO",
    "TIPO DOCUMENTO", "DIRECCIÓN PRINCIPAL", "DIRECCIONES SECUNDARIAS", "CELULAR PRINCIPAL",
    "CELULARES SECUNDARIOS", "TELÉFONO PRINCIPAL", "TELÉFONOS SECUNDARIOS", "EMAIL PRINCIPAL",
    "EMAILS SECUNDARIOS", "FECHA NACIMIENTO", "GÉNERO", "OCUPACIÓN", "CIUDAD",
    "FECHA EXPEDICIÓN CÉDULA", "NÚMERO CUENTA BANCARIA", "OBSERVACIONES", "SEDE", "CATEGORÍAS",
    "ESTADO", "FECHA CREACIÓN", "NOMBRE DE CONTACTO",
]  # fmt: skip
ENC_POLIZAS = [
    "IDENTIFICADOR", "NÚMERO PÓLIZA", "RIESGO", "VALOR RIESGO ASEGURADO", "ASEGURADORA",
    "RAMO PRINCIPAL", "SUBRAMO", "NUEVA / RENOVADA", "NOMBRES CLIENTE", "APELLIDOS CLIENTE",
    "CÉDULA CLIENTE", "TIPO DOCUMENTO", "TELÉFONO CLIENTE", "CELULAR CLIENTE",
    "FECHA DE NACIMIENTO", "DIRECCIÓN", "CORREO CLIENTE", "OBSERVACIONES CLIENTE", "CREADA POR",
    "PRIMA NETA", "PORCENTAJE DE IVA", "GASTOS DE EXPEDICIÓN", "IVA", "TOTAL",
    "PORCENTAJE DE COMISIÓN", "PARTICIPACIÓN", "COMISIÓN", "FORMA DE PAGO",
    "PERIODICIDAD DEL PAGO", "VENDEDOR", "OBSERVACIONES INTERNAS", "FECHA EXPEDICIÓN",
    "FECHA INICIO", "FECHA FIN", "FECHA CREACIÓN", "FECHA CANCELADA", "ESTADO",
    "MOTIVO DE CANCELACIÓN", "SEDE", "ESTADO CARTERA", "NOMBRE DEL BENEFICIARIO",
    "CÉDULA DEL BENEFICIARIO", "BENEFICIARIO ONEROSO", "BANCO", "TIENE SINIESTRO", "TIPO PÓLIZA",
    "NOMBRE ASEGURADO", "DOCUMENTO ASEGURADO", "NOMBRE TOMADOR", "DOCUMENTO TOMADOR",
]  # fmt: skip
ENC_ANEXOS = [
    "IDENTIFICADOR", "NÚMERO PÓLIZA", "NÚMERO ANEXO", "RIESGO", "ASEGURADORA", "RAMO PRINCIPAL",
    "SUBRAMO", "PRIMA NETA", "PORCENTAJE DE IVA", "GASTOS DE EXPEDICIÓN", "IVA", "MOTIVO ANEXO",
    "TOTAL", "PORCENTAJE DE COMISIÓN", "COMISIÓN", "VENDEDOR", "OBSERVACIONES",
    "FECHA EXPEDICIÓN", "FECHA INICIO", "FECHA FIN", "FECHA CREACIÓN", "ESTADO", "SEDE",
    "CREADO POR",
]  # fmt: skip
ENC_PRODUCCION = ["IDENTIFICADOR", "NÚMERO PÓLIZA", "TIPO", "PRIMA NETA", "TOTAL", "COMISIÓN"]

NIT_ALFA = "860.000.001-8"  # inventados, con DV de la DIAN válido
NIT_BETA = "900.000.002-1"


def d(texto: str) -> datetime:
    return datetime.strptime(texto, "%Y-%m-%d")


def aseguradora(identificador, nombre, nit, retencion=0.11, iva=0.19):
    return {
        "IDENTIFICADOR": identificador, "NOMBRE": nombre, "NIT": nit,
        "PORCENTAJE RETENCIÓN": retencion, "PORCENTAJE IVA": iva,
        "PORCENTAJE RETENCIÓN IVA": 0.15, "PORCENTAJE RETENCIÓN ICA": 0.01,
    }  # fmt: skip


def ramo(identificador, principal, subramo, aseguradora, comision=0.2, iva=0.19):
    return {
        "IDENTIFICADOR": identificador, "RAMO PRINCIPAL": principal, "SUBRAMO": subramo,
        "ASEGURADORA": aseguradora, "% COMISIÓN": comision, "% IVA": iva,
    }  # fmt: skip


def cliente(identificador, nombre, documento, tipo="Cédula", **extra):
    fila = {
        "IDENTIFICADOR": identificador, "NOMBRE": nombre, "NÚMERO DE DOCUMENTO": documento,
        "TIPO DOCUMENTO": tipo, "CELULAR PRINCIPAL": "3001234567",
        "TELÉFONO PRINCIPAL": "3001234567", "EMAIL PRINCIPAL": "persona@ejemplo.test",
        "SEDE": "Principal", "ESTADO": "Cliente", "FECHA CREACIÓN": d("2025-03-01"),
    }  # fmt: skip
    fila.update(extra)
    return fila


def poliza(identificador, numero, documento, aseguradora="ALFA SEGUROS", **extra):
    """Póliza en vigor de 1.000.000 de prima neta, IVA 19 % sobre prima + 10.000 de gastos."""
    fila = {
        "IDENTIFICADOR": identificador, "NÚMERO PÓLIZA": numero, "RIESGO": "Contrato 001",
        "VALOR RIESGO ASEGURADO": 0, "ASEGURADORA": aseguradora,
        "RAMO PRINCIPAL": "CUMPLIMIENTO DE CONTRATO", "SUBRAMO": "CUMPLIMIENTO",
        "NUEVA / RENOVADA": "Nueva", "NOMBRES CLIENTE": "Ana", "APELLIDOS CLIENTE": "Prueba",
        "CÉDULA CLIENTE": documento, "TIPO DOCUMENTO": "Cédula",
        "TELÉFONO CLIENTE": "3001234567", "CELULAR CLIENTE": "3001234567",
        "CORREO CLIENTE": "persona@ejemplo.test", "CREADA POR": "USUARIA ANTERIOR",
        "PRIMA NETA": 1000000, "PORCENTAJE DE IVA": 0.19, "GASTOS DE EXPEDICIÓN": 10000,
        "IVA": 191900, "TOTAL": 1201900, "PORCENTAJE DE COMISIÓN": 0.2, "PARTICIPACIÓN": 1,
        "COMISIÓN": 200000, "FORMA DE PAGO": "Contado", "PERIODICIDAD DEL PAGO": "Anual",
        "VENDEDOR": "AGENCIA DEMO SEGUROS", "OBSERVACIONES INTERNAS": "nota interna",
        "FECHA EXPEDICIÓN": d("2026-01-10"), "FECHA INICIO": d("2026-01-15"),
        "FECHA FIN": d("2027-01-15"), "FECHA CREACIÓN": d("2026-01-10"), "ESTADO": "Vigente",
        "SEDE": "Principal", "ESTADO CARTERA": "Sin pagos Asignados",
        "BENEFICIARIO ONEROSO": "No", "BANCO": "as", "TIENE SINIESTRO": "No",
        "TIPO PÓLIZA": "individual", "NOMBRE ASEGURADO": "Ana Prueba",
        "DOCUMENTO ASEGURADO": documento, "NOMBRE TOMADOR": "Ana Prueba",
        "DOCUMENTO TOMADOR": documento,
    }  # fmt: skip
    fila.update(extra)
    return fila


def anexo(identificador, numero_poliza, numero_anexo, aseguradora="ALFA SEGUROS", **extra):
    fila = {
        "IDENTIFICADOR": identificador, "NÚMERO PÓLIZA": numero_poliza,
        "NÚMERO ANEXO": numero_anexo, "RIESGO": "Contrato 001", "ASEGURADORA": aseguradora,
        "RAMO PRINCIPAL": "CUMPLIMIENTO DE CONTRATO", "SUBRAMO": "CUMPLIMIENTO",
        "PRIMA NETA": 50000, "PORCENTAJE DE IVA": 0.19, "GASTOS DE EXPEDICIÓN": None,
        "IVA": 9500, "MOTIVO ANEXO": "PRÓRROGA", "TOTAL": 59500, "PORCENTAJE DE COMISIÓN": 0.2,
        "COMISIÓN": 10000, "VENDEDOR": "AGENCIA DEMO SEGUROS", "FECHA EXPEDICIÓN": d("2026-03-01"),
        "FECHA INICIO": d("2026-03-01"), "FECHA FIN": d("2027-01-15"),
        "FECHA CREACIÓN": d("2026-03-01"), "ESTADO": "Vigente", "SEDE": "Principal",
        "CREADO POR": "USUARIA ANTERIOR",
    }  # fmt: skip
    fila.update(extra)
    return fila


def _escribir(ruta: Path, hojas: dict[str, tuple[list[str], list[dict]]]) -> None:
    libro = openpyxl.Workbook()
    libro.remove(libro.active)
    for nombre, (encabezados, filas) in hojas.items():
        hoja = libro.create_sheet(nombre)
        hoja.append(encabezados)
        for fila in filas:
            hoja.append([fila.get(e) for e in encabezados])
    libro.save(ruta)


def escribir_carpeta(
    carpeta: Path,
    *,
    aseguradoras=None,
    ramos=None,
    clientes=None,
    polizas=None,
    anexos=None,
    produccion=None,
) -> Path:
    """Escribe los cinco libros con los nombres que exporta el sistema anterior."""
    carpeta.mkdir(parents=True, exist_ok=True)
    aseguradoras = aseguradoras if aseguradoras is not None else [
        aseguradora(1, "ALFA SEGUROS", NIT_ALFA),
        aseguradora(2, "BETA SEGUROS", NIT_BETA, retencion=0, iva=0),
    ]  # fmt: skip
    ramos = ramos if ramos is not None else [
        ramo(10, "CUMPLIMIENTO DE CONTRATO", "CUMPLIMIENTO", "ALFA SEGUROS"),
        ramo(10, "CUMPLIMIENTO DE CONTRATO", "CUMPLIMIENTO", "BETA SEGUROS", comision=0.3),
        ramo(11, "PYME", "PYME", "ALFA SEGUROS", comision=0.125),
    ]  # fmt: skip
    _escribir(carpeta / "Aseguradoras 2026-01-01 10.00.00.xlsx",
              {"Aseguradoras": (ENC_ASEGURADORAS, aseguradoras)})  # fmt: skip
    _escribir(carpeta / "Listado_de_Ramos_Activos.xlsx", {"Listado Ramos": (ENC_RAMOS, ramos)})
    _escribir(
        carpeta / "listado_de_clientes_contactos_vehiculos.xlsx",
        {
            "Clientes": (ENC_CLIENTES, clientes or []),
            "Contactos": (["IDENTIFICADOR", "NOMBRE"], []),
            "Vehículos": (["IDENTIFICADOR", "PLACA"], []),
        },
    )
    _escribir(
        carpeta / "polizas.xlsx",
        {"Polizas": (ENC_POLIZAS, polizas or []), "Anexos": (ENC_ANEXOS, anexos or [])},
    )
    if produccion is not None:
        _escribir(
            carpeta / "produccion_total.xlsx", {"Producción total": (ENC_PRODUCCION, produccion)}
        )
    return carpeta
