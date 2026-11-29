"""`manage.py importar_cartera` (HU-039) con un listado «Por cobrar» sintético.

Nunca se usa el archivo real: cada prueba escribe su libro con los encabezados del origen y datos
inventados.
"""

from datetime import date
from decimal import Decimal
from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.core.models import Bitacora
from apps.importacion import cartera
from apps.importacion.models import RegistroImportado
from apps.importacion.tests.fabrica import _escribir, d
from apps.polizas import cobros, cuotas
from apps.polizas.models import AplicacionPago, Cuota, PagoCobro, Poliza
from apps.polizas.tests.conftest import (
    HOY,
    sede_de_caja,  # noqa: F401 (HU-034: pagos de AMER numeran recibo)
)

ENCABEZADOS = [
    "IDENTIFICADOR", "NÚMERO PÓLIZA", "NÚMERO ANEXO", "ESTADO DE LA PÓLIZA", "RIESGO",
    "ASEGURADORA", "RAMO PRINCIPAL", "SUBRAMO", "NOMBRE CLIENTE", "DOCUMENTO CLIENTE",
    "VENDEDOR", "NÚMERO REMISIÓN", "CATEGORÍAS PÓLIZA", "CATEGORÍAS CLIENTE", "FORMA DE PAGO",
    "VALOR PRIMA NETA", "VALOR NETO A PAGAR", "PRIMA TOTAL DEL PAGO", "VALOR PRIMA TOTAL",
    "NUMERO DE PAGO", "DÍAS VENCIDOS", "SALDO PENDIENTE OFICINA", "SALDO PENDIENTE ASEGURADORA",
    "COMISIÓN A RECIBIR", "COMISIÓN VENDEDOR", "FECHA LÍMITE DE PAGO",
    "FECHA COMPROMISO DE PAGO", "TIPO MONEDA", "SEDE", "FECHA INICIO VIGENCIA PÓLIZA",
    "FECHA FIN VIGENCIA PÓLIZA", "FECHA INICIO VIGENCIA ANEXO", "FECHA FIN VIGENCIA ANEXO",
    "RECAUDADO ASEGURADORA PENDIENTE POR COBRAR AL CLIENTE", "ÚLTIMA OBSERVACIÓN BITACORA",
    "OBSERVACIONES PAGO",
]  # fmt: skip

INICIO = date(2026, 1, 10)
FIN = date(2027, 1, 10)
TOTAL = Decimal("1200000")


def fila(identificador, numero, pago, saldo, vence="2026-07-05", **extra):
    datos = {
        "IDENTIFICADOR": identificador, "NÚMERO PÓLIZA": numero,
        "ESTADO DE LA PÓLIZA": "Vigente", "ASEGURADORA": "Aseguradora Uno",
        "NOMBRE CLIENTE": "Cliente inventado", "FORMA DE PAGO": "Financiado",
        "PRIMA TOTAL DEL PAGO": saldo, "VALOR PRIMA TOTAL": float(TOTAL),
        "NUMERO DE PAGO": pago, "SALDO PENDIENTE OFICINA": saldo,
        "SALDO PENDIENTE ASEGURADORA": saldo, "FECHA LÍMITE DE PAGO": d(vence) if vence else None,
        "FECHA COMPROMISO DE PAGO": d("2026-07-30"), "SEDE": "Principal",
        "FECHA INICIO VIGENCIA PÓLIZA": d(INICIO.isoformat()),
        "RECAUDADO ASEGURADORA PENDIENTE POR COBRAR AL CLIENTE": "No",
    }  # fmt: skip
    datos.update(extra)
    return datos


def libro(tmp_path, filas, hoja="Por cobrar", encabezados=ENCABEZADOS, nombre="cartera.xlsx"):
    ruta = tmp_path / nombre
    _escribir(ruta, {hoja: (encabezados, filas)})
    return ruta


@pytest.fixture
def importada(crear_poliza):
    """Una póliza importada del sistema anterior con su plan de HU-033 generado."""

    def _crear(numero, periodicidad=Poliza.Periodicidad.MENSUAL, total=TOTAL, **extra):
        datos = extra.pop("datos", {})
        valores = {"fecha_inicio": INICIO, "fecha_fin": FIN, "total_pagar": total}
        valores.update(extra)
        poliza = crear_poliza(numero=numero, periodicidad=periodicidad, **valores)
        cuotas.sincronizar(poliza)
        RegistroImportado.objects.create(
            fuente=RegistroImportado.Fuente.POLIZAS,
            identificador=f"P{poliza.pk}",
            entidad=Poliza._meta.label,
            objeto_id=poliza.pk,
            archivo="polizas.xlsx",
            hoja="Polizas",
            fila=poliza.pk + 1,
            datos=datos,
        )
        return poliza

    return _crear


def estado(poliza):
    return [
        (c.numero, c.fecha_vencimiento, c.valor, c.valor_pagado)
        for c in Cuota.objects.filter(poliza=poliza).order_by("numero")
    ]


def correr(ruta, usuario, aplicar=True):
    return cartera.importar(ruta, usuario, aplicar=aplicar)


def motivos(resumen):
    return [a.motivo for a in resumen.avisos]


@pytest.fixture
def base(importada, crear_poliza, hoy_fijo):
    """A (listada: cuotas 11 y 12), B (importada, no listada) y C (creada en la aplicación)."""
    a = importada("A-100")
    b = importada("B-200")
    c = crear_poliza(
        numero="C-300",
        periodicidad=Poliza.Periodicidad.MENSUAL,
        fecha_inicio=INICIO,
        fecha_fin=FIN,
        total_pagar=TOTAL,
    )
    cuotas.sincronizar(c)
    return a, b, c


FILAS_A = [
    fila(9011, "A-100", "11/12", 100000, "2026-12-05"),
    fila(9012, "A-100", "12/12", 100000, "2027-01-05", **{"OBSERVACIONES PAGO": "Llamar"}),
]


# --- el caso completo -------------------------------------------------------------------------


def test_simulacion_no_guarda(base, usuario, tmp_path):
    a, b, c = base
    antes = [estado(p) for p in base]
    r = correr(libro(tmp_path, FILAS_A), usuario, aplicar=False)
    assert (r.despues.polizas, r.despues.cuotas) == (2, 14)  # A con 2 y C con sus 12
    assert [estado(p) for p in base] == antes
    assert not PagoCobro.objects.exists()
    assert not RegistroImportado.objects.filter(fuente="cartera").exists()


def test_listada_debe_sus_cuotas_y_las_demas_quedan_pagadas(base, usuario, tmp_path):
    a, b, c = base
    c_antes = estado(c)
    r = correr(libro(tmp_path, FILAS_A), usuario)

    filas_a = estado(a)
    assert len(filas_a) == 12
    assert filas_a[10] == (11, date(2026, 12, 5), Decimal("100000"), Decimal("0"))
    assert filas_a[11] == (12, date(2027, 1, 5), Decimal("100000"), Decimal("0"))
    assert all(pagado == valor for _n, _f, valor, pagado in filas_a[:10])
    assert sum(valor for _n, _f, valor, _p in filas_a) == TOTAL
    pago_a = PagoCobro.objects.get(poliza=a)
    assert pago_a.recibido_por == PagoCobro.RecibidoPor.SIN_DATO
    assert pago_a.medio == PagoCobro.Medio.OTRO
    assert pago_a.valor == Decimal("1000000")
    assert cartera.es_del_sistema_anterior(pago_a)
    assert cobros.estado_de_cobro(a, HOY).saldo == Decimal("200000")

    # B, importada y no listada: pagada en el sistema anterior.
    assert cuotas.saldo(b) == 0
    pago_b = PagoCobro.objects.get(poliza=b)
    assert pago_b.valor == TOTAL and AplicacionPago.objects.filter(pago=pago_b).count() == 12
    # C, creada en la aplicación: intacta.
    assert estado(c) == c_antes and not PagoCobro.objects.filter(poliza=c).exists()

    procedencia = RegistroImportado.objects.get(fuente="cartera", identificador="9012")
    assert procedencia.entidad == "polizas.Cuota"
    assert procedencia.objeto_id == Cuota.objects.get(poliza=a, numero=12).pk
    assert procedencia.datos["OBSERVACIONES PAGO"] == "Llamar"

    evento_a = Bitacora.objects.get(entidad_id=str(a.pk))
    assert evento_a.resumen.endswith("(importado del sistema anterior)")
    assert "2 de 12 cuotas por cobrar" in evento_a.resumen and "Llamar" in evento_a.resumen
    assert evento_a.datos["identificadores"] == ["9011", "9012"]
    evento_b = Bitacora.objects.get(entidad_id=str(b.pk))
    assert evento_b.resumen.startswith("Pagado en el sistema anterior")
    assert evento_b.datos["tipo"] == "pago"
    assert r.contadores["listadas ajustadas"] == 1
    assert r.contadores["no listadas marcadas como pagadas"] == 1
    assert (r.antes.cuotas, r.despues.cuotas) == (36, 14)  # C sigue debiendo sus 12


# --- idempotencia y reconciliación -----------------------------------------------------------


def test_segunda_corrida_no_cambia_nada(base, usuario, tmp_path):
    a, b, _c = base
    ruta = libro(tmp_path, FILAS_A)
    correr(ruta, usuario)
    pagos = list(PagoCobro.objects.values_list("pk", flat=True).order_by("pk"))
    eventos = Bitacora.objects.count()
    antes = (estado(a), estado(b))
    r = correr(ruta, usuario)
    assert r.contadores["listadas sin cambios"] == 1
    assert r.contadores["no listadas ya pagadas (sin cambios)"] == 1
    assert "listadas ajustadas" not in r.contadores
    assert list(PagoCobro.objects.values_list("pk", flat=True).order_by("pk")) == pagos
    assert Bitacora.objects.count() == eventos
    assert (estado(a), estado(b)) == antes


def test_listado_mas_nuevo_reconcilia(base, usuario, tmp_path):
    a, b, _c = base
    correr(libro(tmp_path, FILAS_A), usuario)
    nuevo = [fila(9021, "B-200", "12/12", 100000, "2027-01-05")]
    r = correr(libro(tmp_path, nuevo, nombre="nuevo.xlsx"), usuario)
    # A sale del listado: queda pagada, con un solo pago del sistema anterior por todo.
    assert cuotas.saldo(a) == 0
    assert list(PagoCobro.objects.filter(poliza=a).values_list("valor", flat=True)) == [TOTAL]
    # B entra: vuelve a deber su cuota 12 y su pago del sistema anterior cubre las otras 11.
    assert cuotas.saldo(b) == Decimal("100000")
    assert list(PagoCobro.objects.filter(poliza=b).values_list("valor", flat=True)) == [
        Decimal("1100000")
    ]
    assert r.contadores["procedencias de filas que ya no están"] == 2
    assert list(
        RegistroImportado.objects.filter(fuente="cartera").values_list("identificador", flat=True)
    ) == ["9021"]
    quitado = Bitacora.objects.filter(entidad_id=str(a.pk)).order_by("-id").first()
    assert Decimal(quitado.datos["pago_anterior_quitado"]) == Decimal("1000000")


def test_no_listada_con_pago_de_la_aplicacion_conserva_ese_pago(base, usuario, tmp_path):
    _a, b, _c = base
    propio = cobros.registrar_pago(
        usuario, b.pk, {"valor": Decimal("300000"), "recibido_por": "amer", "medio": "efectivo"}
    )
    correr(libro(tmp_path, FILAS_A), usuario)
    assert PagoCobro.objects.filter(pk=propio.pk).exists()
    del_anterior = cartera.pagos_del_sistema_anterior().get(poliza=b)
    assert del_anterior.valor == TOTAL - Decimal("300000")
    assert cuotas.saldo(b) == 0


def test_listada_con_pago_de_la_aplicacion_no_se_ajusta(base, usuario, tmp_path):
    a, _b, _c = base
    cobros.registrar_pago(
        usuario, a.pk, {"valor": Decimal("100000"), "recibido_por": "amer", "medio": "efectivo"}
    )
    antes = estado(a)
    r = correr(libro(tmp_path, FILAS_A), usuario)
    assert estado(a) == antes
    assert "Tiene pagos registrados en la aplicación" in motivos(r)[0]
    assert r.contadores["listadas omitidas (pagos de la aplicación)"] == 1
    assert not cartera.pagos_del_sistema_anterior().filter(poliza=a).exists()


# --- el plan del origen (n/N) ----------------------------------------------------------------


def test_plan_de_otro_numero_de_cuotas_cambia_la_periodicidad(
    importada, usuario, tmp_path, hoy_fijo
):
    anual = importada("D-1", periodicidad=Poliza.Periodicidad.ANUAL)
    multianual = importada(
        "D-2", periodicidad=Poliza.Periodicidad.ANUAL, fecha_fin=date(2029, 1, 10)
    )
    assert Cuota.objects.filter(poliza=multianual).count() == 3
    filas = [
        fila(1, "D-1", "1/2", 600000, "2026-02-10"),
        fila(2, "D-1", "2/2", 600000, "2026-08-10"),
        fila(3, "D-2", "1/1", 1200000, "2026-02-01"),
    ]
    r = correr(libro(tmp_path, filas), usuario)
    anual.refresh_from_db()
    multianual.refresh_from_db()
    assert anual.periodicidad == Poliza.Periodicidad.SEMESTRAL
    assert anual.forma_pago == Poliza.FormaPago.FRACCIONADO
    assert [c[1] for c in estado(anual)] == [date(2026, 2, 10), date(2026, 8, 10)]
    assert multianual.periodicidad == Poliza.Periodicidad.UNICA
    assert estado(multianual) == [(1, date(2026, 2, 1), TOTAL, Decimal("0"))]
    assert r.contadores["listadas con periodicidad cambiada"] == 2
    assert not PagoCobro.objects.exists()


def test_plan_sin_periodicidad_que_lo_de_queda_con_las_cuotas_del_origen(
    importada, usuario, tmp_path, hoy_fijo
):
    poliza = importada("E-1")
    filas = [fila(10, "E-1", "10/10", 120000, "2026-11-05")]
    r = correr(libro(tmp_path, filas), usuario)
    poliza.refresh_from_db()
    assert poliza.periodicidad == Poliza.Periodicidad.MENSUAL
    plan = estado(poliza)
    assert len(plan) == 10
    assert plan[-1] == (10, date(2026, 11, 5), Decimal("120000"), Decimal("0"))
    assert plan[0][1] == date(2026, 2, 5)  # un mes entre cuotas, anclado a la listada
    assert all(valor == pagado == Decimal("120000") for _n, _f, valor, pagado in plan[:9])
    assert "Ninguna periodicidad da 10 cuotas" in motivos(r)[0]


def test_sin_fecha_limite_vence_en_la_fecha_del_plan(importada, usuario, tmp_path, hoy_fijo):
    exacta = importada("F-1")
    propia = importada("F-2")
    filas = [
        fila(1, "F-1", "12/12", 100000, None),
        fila(2, "F-2", "10/10", 120000, None, **{"FECHA LÍMITE DE PAGO": "no es fecha"}),
    ]
    r = correr(libro(tmp_path, filas), usuario)
    ideal = cuotas.fechas_de_vencimiento(Poliza.Periodicidad.MENSUAL, INICIO, FIN)
    assert [c[1] for c in estado(exacta)] == ideal
    assert estado(propia)[0][1] == date(2026, 2, 9)  # inicio + 30 días, un mes entre cuotas
    assert motivos(r).count("Sin fecha límite de pago: vence en la fecha del plan") == 2


def test_numero_de_pago_cero_en_una_sola_fila_es_cuota_unica(
    importada, usuario, tmp_path, hoy_fijo
):
    poliza = importada("G-1", periodicidad=Poliza.Periodicidad.ANUAL)
    r = correr(libro(tmp_path, [fila(1, "G-1", "/0", 50000, "2026-01-19")]), usuario)
    assert estado(poliza) == [(1, date(2026, 1, 19), TOTAL, TOTAL - Decimal("50000"))]
    assert "se toma como cuota única" in motivos(r)[0]
    assert "se toma como pagada en el sistema anterior" in motivos(r)[1]


@pytest.mark.parametrize(
    ("filas", "motivo"),
    [
        ([fila(1, "H-1", "/0", 1), fila(2, "H-1", "2/2", 1)], "Número de pago «/0» no válido"),
        ([fila(1, "H-1", "1/2", 1), fila(2, "H-1", "2/3", 1)], "no coinciden en el número"),
        ([fila(1, "H-1", "1/2", 1), fila(2, "H-1", "1/2", 1)], "número de pago repetido"),
        ([fila(1, "H-1", "1/1", None)], "Sin saldo pendiente"),
        ([fila(1, "H-1", "1/1", "abc")], "Valor no válido: No es un número"),
    ],
)
def test_datos_del_origen_que_impiden_ajustar(importada, usuario, tmp_path, filas, motivo):
    poliza = importada("H-1")
    antes = estado(poliza)
    r = correr(libro(tmp_path, filas), usuario)
    assert estado(poliza) == antes
    assert any(motivo in m for m in motivos(r))
    assert r.contadores["listadas omitidas (datos del origen)"] == 1
    assert not PagoCobro.objects.exists()  # tampoco se da por pagada


def test_saldo_cero_y_prima_menor_que_el_saldo(importada, usuario, tmp_path, hoy_fijo):
    poliza = importada("I-1", periodicidad=Poliza.Periodicidad.SEMESTRAL)
    filas = [
        fila(1, "I-1", "1/2", 0, "2026-02-10", **{"PRIMA TOTAL DEL PAGO": 600000}),
        fila(2, "I-1", "2/2", 600000, "2026-08-10", **{"PRIMA TOTAL DEL PAGO": 500000}),
    ]
    r = correr(libro(tmp_path, filas), usuario)
    assert estado(poliza) == [
        (1, date(2026, 2, 10), Decimal("600000"), Decimal("600000")),
        (2, date(2026, 8, 10), Decimal("600000"), Decimal("0")),
    ]
    assert "Saldo cero: la cuota queda pagada" in motivos(r)
    assert "La prima del pago es menor que el saldo: vale el saldo" in motivos(r)


def test_totales_distintos_se_reportan_sin_cambiar_la_prima(importada, usuario, tmp_path):
    poliza = importada("J-1", periodicidad=Poliza.Periodicidad.SEMESTRAL)
    filas = [
        fila(1, "J-1", "1/2", 700000, "2026-02-10", **{"VALOR PRIMA TOTAL": 1400000}),
        fila(2, "J-1", "2/2", 700000, "2026-08-10"),
    ]
    r = correr(libro(tmp_path, filas), usuario)
    poliza.refresh_from_db()
    assert poliza.total_pagar == TOTAL
    assert cuotas.saldo(poliza) == Decimal("1400000")
    assert any("difiere del total a pagar" in m for m in motivos(r))
    assert any("supera el total a pagar" in m for m in motivos(r))
    assert r.contadores["listadas con total distinto (reportadas)"] == 1


def test_valor_total_ilegible_no_se_compara(importada, usuario, tmp_path):
    importada("J-2", periodicidad=Poliza.Periodicidad.UNICA)
    filas = [fila(1, "J-2", "1/1", 1200000, **{"VALOR PRIMA TOTAL": "n/d"})]
    r = correr(libro(tmp_path, filas), usuario)
    assert r.avisos == []


# --- cruce con las pólizas -------------------------------------------------------------------


def test_filas_sin_poliza_que_cruzar(importada, crear_poliza, usuario, tmp_path):
    importada("K-1")
    crear_poliza(numero="K-APP")  # creada en la aplicación: no se busca ni se toca
    filas = [
        fila(1, "NO-EXISTE", "1/1", 10),
        fila(2, "K-APP", "1/1", 10),
        fila(3, "K-1", "1/1", 10, **{"NÚMERO ANEXO": 2}),
        fila(4, None, "1/1", 10),
    ]
    r = correr(libro(tmp_path, filas), usuario)
    assert motivos(r) == [
        "No hay una póliza importada con ese número",
        "No hay una póliza importada con ese número",
        "Pago de un anexo: no se importa (revísalo a mano)",
        "Fila sin número de póliza",
    ]
    # K-1 está en el listado (con un anexo): no se da por pagada.
    assert not PagoCobro.objects.exists()
    assert r.saldo_listado == Decimal("40")


def test_numero_repetido_se_desempata_por_aseguradora_e_inicio(
    importada, crear_aseguradora, usuario, tmp_path
):
    otra = crear_aseguradora(nombre="Aseguradora Dos")
    uno = importada("L-1")
    dos = importada("L-1", aseguradora=otra)
    tres = importada("L-2", aseguradora=otra, fecha_inicio=date(2026, 2, 10))
    RegistroImportado.objects.filter(objeto_id=tres.pk).update(datos={"Número en el origen": "L-1"})
    filas = [
        fila(1, "L-1", "12/12", 100000, "2027-01-05"),
        fila(2, "L-1", "12/12", 100000, "2027-01-05", **{"ASEGURADORA": "ASEGURADORA DOS"}),
    ]
    r = correr(libro(tmp_path, filas), usuario)
    assert cuotas.saldo(uno) == cuotas.saldo(dos) == Decimal("100000")
    assert cuotas.saldo(tres) == 0  # mismo número en el origen, otro inicio: no es la listada
    assert r.avisos == []


def test_numero_repetido_sin_desempate_es_error(importada, crear_aseguradora, usuario, tmp_path):
    otra = crear_aseguradora(nombre="Aseguradora Dos")
    uno = importada("M-1")
    dos = importada("M-1", aseguradora=otra)
    extra = {"ASEGURADORA": "Otra", "FECHA INICIO VIGENCIA PÓLIZA": "x"}
    r = correr(libro(tmp_path, [fila(1, "M-1", "1/1", 10, **extra)]), usuario)
    assert motivos(r) == ["Varias pólizas importadas con ese número"]
    assert not PagoCobro.objects.filter(poliza__in=[uno, dos]).exists()


def test_numero_con_sufijo_se_cruza_por_el_numero_del_origen(importada, usuario, tmp_path):
    poliza = importada("N-1 (2)", datos={"Número en el origen": "N-1"})
    correr(libro(tmp_path, [fila(1, "N-1", "12/12", 100000, "2027-01-05")]), usuario)
    assert cuotas.saldo(poliza) == Decimal("100000")


def test_canceladas(importada, usuario, tmp_path):
    listada = importada("O-1", estado=Poliza.Estado.CANCELADA)
    otra = importada("O-2", estado=Poliza.Estado.CANCELADA)
    r = correr(libro(tmp_path, [fila(1, "O-1", "12/12", 100000, "2027-01-05")]), usuario)
    assert cuotas.saldo(listada) == Decimal("100000")
    assert "cancelada" in motivos(r)[0]
    assert cuotas.saldo(otra) == TOTAL
    assert r.contadores["no listadas canceladas (sin tocar)"] == 1
    assert r.despues.cuotas == 0


def test_no_listada_sin_valor_por_cobrar(importada, usuario, tmp_path):
    importada("Q-1", total=Decimal("0"))
    r = correr(libro(tmp_path, []), usuario)
    assert r.contadores["no listadas sin valor por cobrar"] == 1
    assert not PagoCobro.objects.exists()


def test_resumen_de_bitacora_largo_se_corta_con_el_sufijo():
    texto = cartera._con_sufijo("x" * 400)
    assert len(texto) == 255 and texto.endswith("… (importado del sistema anterior)")


# --- lectura y comando -----------------------------------------------------------------------


def test_lectura_del_libro(tmp_path):
    with pytest.raises(FileNotFoundError):
        cartera.leer(tmp_path / "no.xlsx")
    ruta = tmp_path / "dos.xlsx"
    _escribir(ruta, {"Hoja A": (ENCABEZADOS, []), "Hoja B": (ENCABEZADOS, [])})
    with pytest.raises(cartera.ArchivoInvalido, match="no tiene la hoja"):
        cartera.leer(ruta)
    sin_saldo = [e for e in ENCABEZADOS if e != "SALDO PENDIENTE OFICINA"]
    with pytest.raises(cartera.ArchivoInvalido, match="SALDO PENDIENTE OFICINA"):
        cartera.leer(libro(tmp_path, [], encabezados=sin_saldo))
    # Una sola hoja con otro nombre y encabezados en minúsculas sin tildes también sirve.
    minusculas = [e.lower().replace("ú", "u").replace("ó", "o") for e in ENCABEZADOS]
    datos = fila(1, "Z-1", "1/1", 10)
    filas = cartera.leer(
        libro(tmp_path, [datos], hoja="Hoja1", encabezados=ENCABEZADOS, nombre="una.xlsx")
    )
    assert len(filas) == 1
    ruta = tmp_path / "minusculas.xlsx"
    _escribir(ruta, {"Por cobrar": (minusculas, [])})
    assert cartera.leer(ruta) == []


def test_comando(base, usuario, tmp_path):
    ruta = libro(tmp_path, FILAS_A + [fila(5, "X-9", "1/1", 10)])
    salida = StringIO()
    call_command("importar_cartera", origen=str(ruta), stdout=salida)
    texto = salida.getvalue()
    assert "SIMULACIÓN" in texto and "Vuelve a correrlo con --aplicar" in texto
    assert "Por cobrar después: 2 pólizas · 14 cuotas" in texto
    assert "[error] fila 4 · póliza X-9" in texto
    assert not PagoCobro.objects.exists()

    salida = StringIO()
    call_command(
        "importar_cartera", origen=str(ruta), aplicar=True, usuario=usuario.correo, stdout=salida
    )
    assert "APLICADA" in salida.getvalue() and PagoCobro.objects.exists()


def test_comando_con_errores_de_archivo(usuario, tmp_path):
    with pytest.raises(CommandError, match="No existe"):
        call_command("importar_cartera", origen=str(tmp_path / "no.xlsx"))
    sin_numero = [e for e in ENCABEZADOS if e != "NUMERO DE PAGO"]
    with pytest.raises(CommandError, match="Faltan columnas"):
        call_command("importar_cartera", origen=str(libro(tmp_path, [], encabezados=sin_numero)))


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("3/10", (3, 10)),
        (" 1 / 1 ", (1, 1)),
        ("/0", None),
        ("0/2", None),
        ("3/2", None),
        ("x", None),
    ],
)
def test_numero_de_pago(texto, esperado):
    assert cartera._numero_de_pago(texto) == esperado
