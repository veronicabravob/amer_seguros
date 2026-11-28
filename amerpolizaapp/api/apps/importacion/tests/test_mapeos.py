"""Conversiones y reglas de mapeo de la importación (funciones puras, sin base de datos)."""

from datetime import date, datetime
from decimal import Decimal

import pytest

from apps.clientes.models import Cliente
from apps.importacion import anexos, aseguradoras, clientes, polizas, ramos, vendedores
from apps.importacion import valores as v
from apps.importacion.importador import _categoria
from apps.importacion.lector import Fila
from apps.polizas.models import Poliza

# --- valores ----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("celda", "esperado"),
    [
        (0.19, Decimal("19.00")),
        (0.125, Decimal("12.50")),
        (0, Decimal("0.00")),
        (1, Decimal("100.00")),
        (19, Decimal("19.00")),
        ("19%", Decimal("19.00")),
        (" %", None),
        (None, None),
    ],
)
def test_porcentaje_convierte_la_fraccion_del_origen_a_porcentaje(celda, esperado):
    assert v.porcentaje(celda) == esperado


def test_porcentaje_fuera_de_rango_es_invalido():
    with pytest.raises(v.ValorInvalido):
        v.porcentaje(150)


@pytest.mark.parametrize(
    ("celda", "esperado"),
    [
        (632199, Decimal("632199.00")),
        (120119.81000000001, Decimal("120119.81")),
        (0.005, Decimal("0.01")),
        ("1.234.567,89", Decimal("1234567.89")),
        ("$ 1,234,567.89", Decimal("1234567.89")),
        (None, None),
    ],
)
def test_dinero_conserva_el_valor_del_origen_con_dos_decimales(celda, esperado):
    assert v.dinero(celda) == esperado


def test_dinero_negativo_o_no_numerico_es_invalido():
    with pytest.raises(v.ValorInvalido):
        v.dinero(-1)
    with pytest.raises(v.ValorInvalido):
        v.dinero("abc")


def test_fecha_acepta_datetime_y_texto():
    assert v.fecha(datetime(2026, 1, 15, 10, 30)) == date(2026, 1, 15)
    assert v.fecha("15/01/2026") == date(2026, 1, 15)
    assert v.fecha("2026-01-15") == date(2026, 1, 15)
    with pytest.raises(v.ValorInvalido):
        v.fecha("mañana")


def test_telefono_incompleto_es_invalido_y_conserva_el_mas():
    assert v.telefono("+57 300 123 4567") == "+573001234567"
    with pytest.raises(v.ValorInvalido):
        v.telefono("0")


def test_correo_mal_escrito_es_invalido():
    assert v.correo(" Persona@Ejemplo.TEST ") == "persona@ejemplo.test"
    with pytest.raises(v.ValorInvalido):
        v.correo("persona@sin-dominio")


def test_texto_quita_el_punto_cero_de_excel():
    assert v.texto(79512334.0) == "79512334"
    assert v.texto("  dos   espacios ") == "dos espacios"


def test_un_nit_con_y_sin_dv_comparten_llave():
    con_dv = v.claves_documento("900.000.002-1", es_nit=True)
    sin_dv = v.claves_documento("900000002")
    pegado = v.claves_documento("9000000021")  # diez dígitos: el último es el DV
    assert "nit:900000002" in con_dv
    assert "nit:900000002" in sin_dv
    assert "nit:900000002" in pegado


def test_diez_digitos_sin_dv_valido_no_se_toman_por_nit():
    assert v.claves_documento("1234567890") == ["1234567890"]


def test_nit_con_dv_calcula_el_digito_de_la_dian():
    assert v.nit_con_dv("860000001") == "860.000.001-8"
    assert v.nit_con_dv("860000001-5") == "860.000.001-8"
    assert v.nit_con_dv("123") is None


# --- aseguradoras -----------------------------------------------------------------------------


def test_aseguradora_con_dv_incorrecto_se_corrige_y_se_avisa():
    nit, aviso = aseguradoras.normalizar_nit_origen("860000001-5")
    assert nit == "860.000.001-8"
    assert aviso is not None


def test_aseguradora_mapea_porcentajes_en_fraccion():
    datos = {"nombre": "ALFA", "nit": "860000001-8", "porcentaje retencion": 0.11}
    fila = Fila("a.xlsx", "Aseguradoras", 2, {**datos, "porcentaje iva": 0})
    mapeo = aseguradoras.mapear(fila)
    assert mapeo.valido
    assert mapeo.valores["pct_retencion"] == Decimal("11.00")
    assert mapeo.valores["pct_iva"] == Decimal("0.00")


# --- ramos ------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("origen", "esperado"),
    [
        ("AUTOS/VEHÍCULOS", "Autos/Vehículos"),
        ("CUMPLIMIENTO DE CONTRATO", "Cumplimiento de Contrato"),
        ("RESPONSABILIDAD CIVIL CONTRA Y EXTRA", "Responsabilidad Civil Contra y Extra"),
        ("VIAJES/TURISMO", "Viajes/Turismo"),
        ("ARL", "ARL"),
        ("PYME", "PYME"),
        ("DAÑOS  MATERIALES ", "Daños Materiales"),
        ("seguros de accidentes", "Seguros de Accidentes"),
        ("Transporte", "Transporte"),
        ("De Lujo", "De Lujo"),
    ],
)
def test_hu005_d13_el_ramo_principal_del_origen_queda_con_nombre_legible(origen, esperado):
    assert ramos.nombre_legible(origen) == esperado


@pytest.mark.parametrize(
    ("nombre", "esperado"),
    [
        ("Autos/Vehículos", True),
        ("AUTOS", True),
        ("Vehículos Pesados", True),
        ("Cumplimiento", True),
        ("Cumplimiento de Contrato", True),
        ("Hogar", False),
        ("ARL", False),
        ("Responsabilidad Civil", False),
    ],
)
def test_hu005_d13_linea_nueva_admite_oneroso_si_habla_de_autos_o_cumplimiento(nombre, esperado):
    assert ramos.admite_oneroso(nombre) is esperado


def test_hu005_d13_el_ramo_principal_se_lleva_uno_a_uno_y_el_subramo_se_conserva():
    fila = Fila(
        "r.xlsx",
        "Listado Ramos",
        2,
        {"ramo principal": "SEGUROS DE ACCIDENTES", "subramo": "MANEJO SECTOR OFICIAL"},
    )

    mapeo = ramos.mapear(fila)

    assert mapeo.valido
    assert mapeo.valores["ramo_principal"] == "Seguros de Accidentes"
    assert mapeo.valores["subramo"] == "MANEJO SECTOR OFICIAL"


def test_ramo_sin_ramo_principal_es_un_error():
    mapeo = ramos.mapear(Fila("r.xlsx", "Listado Ramos", 2, {"subramo": "PERROS"}))

    assert not mapeo.valido
    assert ramos.llave_ramo("", "PERROS") is None


def test_llave_de_ramo_ignora_mayusculas_y_acentos():
    assert ramos.llave_ramo("PYME", "Daños") == ramos.llave_ramo("pyme", "DANOS")


# --- clientes ---------------------------------------------------------------------------------


def test_nuip_se_registra_como_cedula_con_aviso():
    tipo, aviso = clientes.tipo_documento("NUIP", "1001234567")
    assert tipo == Cliente.TipoDocumento.CC
    assert aviso


def test_cedula_y_nit_se_traducen_sin_aviso():
    assert clientes.tipo_documento("Cédula", "79512334") == (Cliente.TipoDocumento.CC, None)
    assert clientes.tipo_documento("NIT", "900000002-1") == (Cliente.TipoDocumento.NIT, None)


@pytest.mark.parametrize(
    ("nombre", "esperado"),
    [
        ("CONSORCIO VIAL DEL NORTE", True),
        ("UNIÓN TEMPORAL ACUEDUCTO 2026", True),
        ("OBRAS DEL SUR UT", True),
        ("U.T. PUENTES", True),
        ("CONSTRUCTORA UTOPIA SAS", False),
    ],
)
def test_consorcios_y_uniones_temporales(nombre, esperado):
    assert clientes.es_consorcio(nombre) is esperado


def test_documento_que_no_cumple_el_formato_se_guarda_tal_cual_con_aviso():
    documento, aviso = clientes.documento_app("NIT", "900000002-9")
    assert documento == "900000002-9"
    assert "dígito de verificación" in aviso


def test_cedula_con_comas_se_normaliza():
    assert clientes.documento_app("C.C.", "79,512,334") == ("79.512.334", None)


def test_nit_sin_dv_se_completa():
    documento, aviso = clientes.documento_app("NIT", "900000002")
    assert documento == "900.000.002-1"
    assert aviso


def _datos(**campos):
    return {campo: (valor, campo.upper()) for campo, valor in campos.items()}


def test_construir_persona_lleva_lo_que_no_tiene_campo_a_observaciones():
    mapeo = clientes.construir(
        _datos(
            nombre="Ana", apellidos="Prueba", documento="79512334", tipo_documento="Cédula",
            celular="3001234567", telefono="6087001000", correo="malo@", alias="La Ana",
            ocupacion="Ingeniera", genero="FEMENINO", estado="Cliente perdido",
            fecha_nacimiento=datetime(1990, 5, 1),
        )
    )  # fmt: skip
    valores = mapeo.valores["cliente"]
    assert valores["tipo"] == Cliente.Tipo.PERSONA
    assert valores["documento"] == "79.512.334"
    assert valores["telefono"] == "3001234567"
    assert valores["correo"] == ""  # inválido: vacío y reportado
    assert valores["genero"] == Cliente.Genero.FEMENINO
    assert valores["fecha_nacimiento"] == date(1990, 5, 1)
    assert "Alias: La Ana" in valores["observaciones"]
    assert "Ocupación: Ingeniera" in valores["observaciones"]
    assert "Teléfono fijo: 6087001000" in valores["observaciones"]
    assert mapeo.valores["datos"].estado_origen == Cliente.Estado.INACTIVO
    assert any("Correo no válido" in a.motivo for a in mapeo.avisos)


def test_construir_empresa_junta_nombre_y_apellidos_en_la_razon_social():
    mapeo = clientes.construir(
        _datos(
            nombre="OBRAS DEL SUR", apellidos="UT", documento="900000002-1", tipo_documento="NIT"
        )
    )
    valores = mapeo.valores["cliente"]
    assert valores["tipo"] == Cliente.Tipo.CONSORCIO
    assert valores["razon_social"] == "OBRAS DEL SUR UT"
    assert valores["nombres"] == valores["apellidos"] == ""
    assert mapeo.valores["datos"].clave == "nit:900000002"


@pytest.mark.parametrize(
    ("origen", "en_vigor", "tuvo", "esperado"),
    [
        (Cliente.Estado.PROSPECTO, True, True, Cliente.Estado.CLIENTE),
        (Cliente.Estado.INACTIVO, True, True, Cliente.Estado.CLIENTE),
        (Cliente.Estado.CLIENTE, False, True, Cliente.Estado.CLIENTE),
        (Cliente.Estado.PROSPECTO, False, False, Cliente.Estado.PROSPECTO),
        (None, True, True, Cliente.Estado.CLIENTE),
        (None, False, True, Cliente.Estado.INACTIVO),
        (None, False, False, Cliente.Estado.PROSPECTO),
    ],
)
def test_estado_final_del_cliente_sigue_hu009_y_hu011(origen, en_vigor, tuvo, esperado):
    estado, _ = clientes.estado_final(origen, en_vigor, tuvo_polizas=tuvo)
    assert estado == esperado


# --- pólizas ----------------------------------------------------------------------------------


def test_liquidacion_con_iva_solo_sobre_la_prima():
    campos, avisos = polizas.liquidacion_origen(
        Decimal("1000000"), Decimal("10000"), Decimal("19"), Decimal("190000"),
        Decimal("1200000"), Decimal("20"), Decimal("200000"),
    )  # fmt: skip
    assert campos["prima_total"] == Decimal("1190000")
    assert campos["total_pagar"] == Decimal("1200000")
    assert campos["comision_neta"] == campos["valor_comision"] == Decimal("200000")
    assert avisos == []


def test_liquidacion_atribuye_a_los_gastos_el_iva_que_sobra():
    campos, _ = polizas.liquidacion_origen(
        Decimal("1000000"), Decimal("10000"), Decimal("19"), Decimal("191900"),
        Decimal("1201900"), Decimal("20"), Decimal("200000"),
    )  # fmt: skip
    iva_prima = campos["prima_total"] - campos["prima_neta"]
    assert iva_prima == Decimal("190000")
    assert campos["valor_iva"] - iva_prima == Decimal("1900")  # IVA de los gastos


def test_liquidacion_no_recalcula_y_reporta_un_total_que_no_cuadra():
    campos, avisos = polizas.liquidacion_origen(
        Decimal("100"), Decimal("0"), Decimal("19"), Decimal("19"), Decimal("500"),
        Decimal("10"), Decimal("3"),
    )  # fmt: skip
    assert campos["total_pagar"] == Decimal("500")  # el del origen, congelado
    assert campos["valor_comision"] == Decimal("3")
    columnas = {c for c, _ in avisos}
    assert columnas == {"TOTAL", "COMISIÓN"}


def _fila_poliza(**datos):
    base = {
        "numero poliza": "100-1", "fecha inicio": datetime(2026, 1, 1),
        "fecha fin": datetime(2027, 1, 1), "fecha expedicion": None, "estado": "Vencida",
        "tipo poliza": "colectiva", "forma de pago": "Acuerdo de pago", "prima neta": 100,
        "porcentaje de iva": 0.19, "iva": 19, "total": 119, "porcentaje de comision": 0.1,
        "comision": 10, "beneficiario oneroso": "No",
    }  # fmt: skip
    base.update(datos)
    return Fila("polizas.xlsx", "Polizas", 2, base)


def test_mapear_poliza_traduce_estado_tipo_forma_y_porcentajes():
    mapeo = polizas.mapear(_fila_poliza(), hoy=date(2026, 6, 1))
    valores = mapeo.valores
    assert mapeo.valido
    assert valores["estado"] == Poliza.Estado.VIGENTE  # «Vencida» se calcula por fechas
    assert valores["tipo"] == Poliza.Tipo.COLECTIVA
    assert valores["forma_pago"] == Poliza.FormaPago.FRACCIONADO
    assert valores["pct_iva"] == Decimal("19.00")
    assert valores["pct_comision"] == Decimal("10.00")
    # Sin expedición: la regla de HU-013 RN-1, de forma explícita (idempotente).
    assert valores["fecha_expedicion"] == date(2025, 12, 24)


def test_mapear_poliza_cancelada_y_renovada():
    cancelada = polizas.mapear(_fila_poliza(estado="Cancelada"), hoy=date(2026, 6, 1))
    renovada = polizas.mapear(_fila_poliza(**{"nueva / renovada": "Renovada"}), date(2026, 6, 1))
    assert cancelada.valores["estado"] == Poliza.Estado.CANCELADA
    assert renovada.valores["es_renovacion"] is True


def test_mapear_poliza_sin_vigencia_es_error():
    mapeo = polizas.mapear(_fila_poliza(**{"fecha fin": None}), hoy=date(2026, 6, 1))
    assert not mapeo.valido


def test_beneficiario_oneroso_prefiere_la_entidad_financiera():
    fila = _fila_poliza(
        **{"beneficiario oneroso": "Si", "banco": "FINANCIERA DEMO", "documento tomador": "1",
           "nombre del beneficiario": "Ana", "cedula del beneficiario": "1"}
    )  # fmt: skip
    mapeo = polizas.mapear(fila, hoy=date(2026, 6, 1))
    assert mapeo.valores["beneficiario_oneroso_nombre"] == "FINANCIERA DEMO"
    assert mapeo.valores["beneficiario_oneroso_documento"] == ""


def test_beneficiario_no_oneroso_no_ocupa_el_campo():
    mapeo = polizas.mapear(_fila_poliza(**{"nombre del beneficiario": "Ana"}), date(2026, 6, 1))
    assert mapeo.valores["beneficiario_oneroso_nombre"] == ""


# --- vendedores y anexos ----------------------------------------------------------------------


def test_venta_compartida_queda_con_el_asesor():
    nombre, aviso = vendedores.elegir_vendedor("AGENCIA DEMO SEGUROS, Pedro Pérez")
    assert nombre == "Pedro Pérez"
    assert aviso


def test_documento_provisional_del_vendedor_es_estable():
    assert vendedores.documento_provisional("Pedro Pérez") == vendedores.documento_provisional(
        "PEDRO PEREZ"
    )


def test_descripcion_del_anexo_no_muestra_la_comision():
    valores = {
        "prima_neta": Decimal("50000"), "gastos_expedicion": Decimal("0"),
        "valor_iva": Decimal("9500"), "total_pagar": Decimal("59500"),
        "valor_comision": Decimal("123456"),
    }  # fmt: skip
    texto = anexos.descripcion("AX-1", date(2026, 3, 1), date(2027, 1, 15), valores, "", "")
    assert "$50.000" in texto and "$59.500" in texto
    assert "123" not in texto
    assert len(anexos.descripcion("1", None, None, valores, "x" * 600, "")) <= 500


def test_pesos_con_centavos():
    assert anexos.pesos(Decimal("1234567.5")) == "$1.234.567,50"


def test_categoria_quita_la_parte_variable_del_motivo():
    assert _categoria("«NUIP» se registra como C.C. (x)") == "«…» se registra como C.C."
    assert _categoria("Correo no válido: se deja vacío") == "Correo no válido"
