"""Semilla de pólizas: las 12 pólizas del prototipo (`app/src/data/mockData.ts`), anonimizadas.

Datos ficticios (ver `docs/DATOS.md`). Se reparten entre los clientes, aseguradoras y ramos de
las semillas anteriores (`ORDEN_APPS`) y sus fechas son **relativas a hoy** (HU-012 design D8):
así los chips siempre muestran pólizas Vigentes, Por vencer, Vencidas y Nuevas. La liquidación
se guarda coherente (neta + IVA = prima anual; total = neta + gastos + IVA) con la comisión del
ramo para la aseguradora (`comision_aplicable`). Idempotente por (aseguradora, número).

Los prospectos de la semilla de clientes no reciben pólizas en vigor: su estado no cambia.
"""

from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.utils import timezone

from apps.catalogos.models import Aseguradora, ComisionRamo, Ramo
from apps.catalogos.services import comision_aplicable
from apps.clientes.models import Cliente
from apps.usuarios.models import Usuario

from .models import Poliza

LAURA = "laura.gomez@amerseguros.com"  # Administradora, sede Duitama
CARLOS = "carlos.rincon@amerseguros.com"  # Asesor comercial, sede Tunja

ALLIANZ, AXA, BERKLEY, HDI = "860.026.182-5", "860.002.184-6", "900.814.916-1", "860.004.875-6"
EQUIDAD, PREVISORA = "860.028.415-5", "860.002.400-2"

R = Ramo.Principal
F = Poliza.FormaPago

BANCO = ("Banco de los Andes S.A.", "890.900.150-4")
FIDUCIARIA = ("Fiduciaria del Llano S.A.", "900.410.220-1")

# Cada póliza: número, documento del tomador, NIT de la aseguradora, (ramo principal, subramo),
# riesgo, prima anual con IVA, días de inicio y de fin respecto a hoy, correo del asesor y extras.
POLIZAS = [
    {
        "numero": "994-0024-14",
        "tomador": "800.451.223-2",  # Andina Construcciones SAS
        "aseguradora": BERKLEY,
        "ramo": (R.CUMPLIMIENTO, "Cumplimiento"),
        "riesgo": "Contrato 024-2024",
        "prima": 14_880_000,
        "inicio": -10,
        "fin": 355,
        "asesor": LAURA,
        "forma_pago": F.FINANCIADO,
        "beneficiario": FIDUCIARIA,
        "valor_asegurado": 595_200_000,
    },
    {
        "numero": "100-0575-31",
        "tomador": "901.222.334-6",  # Estructuras Livianas SAS
        "aseguradora": ALLIANZ,
        "ramo": (R.CUMPLIMIENTO, "Seriedad"),
        "riesgo": "Orden de compra 118",
        "prima": 8_320_000,
        "inicio": -353,
        "fin": 12,
        "asesor": CARLOS,
        "valor_asegurado": 332_800_000,
    },
    {
        "numero": "100-0598-47",
        "tomador": "19.334.556",  # Álvaro Salgado Guzmán
        "aseguradora": ALLIANZ,
        "ramo": (R.RESPONSABILIDAD_CIVIL, "RC Contratos"),
        "riesgo": "CW-2347470",
        "prima": 5_640_000,
        "inicio": -345,
        "fin": 20,
        "asesor": CARLOS,
        "es_renovacion": True,
        "valor_asegurado": 225_600_000,
    },
    {
        "numero": "100-0162-23",
        "tomador": "41.887.220",  # Amparo Gil Rojas
        "aseguradora": PREVISORA,
        "ramo": (R.RESPONSABILIDAD_CIVIL, "Responsabilidad Civil General"),
        "riesgo": "RC familiar",
        "prima": 3_210_000,
        "inicio": -120,
        "fin": 245,
        "asesor": LAURA,
        "valor_asegurado": 128_400_000,
    },
    {
        "numero": "100-0624-92",
        "tomador": "901.900.100-9",  # AMER Consultoría de Seguros SAS
        "aseguradora": BERKLEY,
        "ramo": (R.CUMPLIMIENTO, "Cumplimiento"),
        "riesgo": "192-2024",
        "prima": 22_400_000,
        "inicio": -5,
        "fin": 360,
        "asesor": LAURA,
        "forma_pago": F.FRACCIONADO,
        "beneficiario": FIDUCIARIA,
        "valor_asegurado": 896_000_000,
    },
    {
        "numero": "994-0039-79",
        "tomador": "901.777.222-1",  # Consorcio Vía Andina
        "aseguradora": EQUIDAD,
        "ramo": (R.RESPONSABILIDAD_CIVIL, "RC Contratos"),
        "riesgo": "Consorcio Vía Andina",
        "prima": 11_750_000,
        "inicio": -300,
        "fin": 430,
        "asesor": LAURA,
        "valor_asegurado": 470_000_000,
    },
    {
        "numero": "AUT-4451-08",
        "tomador": "79.512.334",  # Alberto Guzmán Latorre
        "aseguradora": ALLIANZ,
        "ramo": (R.AUTOS, "Vehículos livianos"),
        "riesgo": "Placa KLM-482",
        "prima": 2_980_000,
        "inicio": -391,
        "fin": -26,
        "asesor": CARLOS,
        "forma_pago": F.FINANCIADO,
        "beneficiario": BANCO,
        "valor_asegurado": 119_200_000,
    },
    {
        "numero": "VID-2210-33",
        "tomador": "901.900.100-9",  # AMER Consultoría de Seguros SAS
        "asegurado": "19.334.556",  # Álvaro Salgado Guzmán
        "relacion": Poliza.Relacion.LABORAL,
        "aseguradora": PREVISORA,
        "ramo": (R.VIDA, "Vida Grupo"),
        "riesgo": "Grupo empleados",
        "prima": 18_600_000,
        "pct_iva": 0,
        "inicio": -188,
        "fin": 177,
        "asesor": LAURA,
        "es_renovacion": True,
        "valor_asegurado": 744_000_000,
    },
    {
        "numero": "PYM-0087-15",
        "tomador": "79.664.108",  # Alonso Serrano Guerra
        "aseguradora": AXA,
        "ramo": (R.TODO_RIESGO, "PYME"),
        "riesgo": "Local comercial Paipa",
        "prima": 9_420_000,
        "inicio": -340,
        "fin": 25,
        "asesor": CARLOS,
        "valor_asegurado": 376_800_000,
    },
    {
        "numero": "CUM-9932-77",
        "tomador": "901.444.888-7",  # Ingeniería Vial del Norte SAS
        "aseguradora": BERKLEY,
        "ramo": (R.CUMPLIMIENTO, "Disposiciones Legales"),
        "riesgo": "Licitación LP-08",
        "prima": 31_500_000,
        "inicio": -12,
        "fin": 718,
        "asesor": CARLOS,
        "beneficiario": FIDUCIARIA,
        "valor_asegurado": 1_260_000_000,
    },
    {
        "numero": "AUT-7788-21",
        "tomador": "800.451.223-2",  # Andina Construcciones SAS
        "aseguradora": HDI,
        "ramo": (R.AUTOS, "Pesados"),
        "riesgo": "Flota 14 vehículos",
        "prima": 42_800_000,
        "inicio": -240,
        "fin": 125,
        "asesor": LAURA,
        "forma_pago": F.FRACCIONADO,
        "beneficiario": BANCO,
        "valor_asegurado": 1_712_000_000,
    },
    {
        "numero": "VID-3320-90",
        "tomador": "1.020.777.313",  # Ana Carolina Herrera Vela (Inactiva)
        "aseguradora": ALLIANZ,
        "ramo": (R.VIDA, "Vida Grupo"),
        "riesgo": "Vida deudores",
        "prima": 1_200_000,
        "pct_iva": 0,
        "inicio": -500,
        "fin": -135,
        "asesor": LAURA,
        "renovable": False,
        "valor_asegurado": 48_000_000,
    },
]

UN_PESO = Decimal("1")


def _peso(valor: Decimal) -> Decimal:
    return valor.quantize(UN_PESO, rounding=ROUND_HALF_UP)


def liquidacion(prima: int, pct_iva: Decimal, pct_comision: Decimal, gastos: Decimal, ramo) -> dict:
    """Liquidación coherente a partir de la prima anual con IVA (como la del prototipo).

    Sólo para la semilla: el cálculo oficial (retenciones, base de la comisión) es de HU-015.
    """
    total_prima = Decimal(prima)
    neta = _peso(total_prima / (1 + pct_iva / 100))
    iva_prima = total_prima - neta
    iva_gastos = _peso(gastos * pct_iva / 100) if ramo.calcular_iva_gastos else Decimal("0")
    return {
        "prima_neta": neta,
        "gastos_expedicion": gastos,
        "pct_iva": pct_iva,
        "valor_iva": iva_prima + iva_gastos,
        "prima_total": total_prima,
        "total_pagar": neta + gastos + iva_prima + iva_gastos,
        "pct_comision": pct_comision,
        "valor_comision": _peso(neta * pct_comision / 100),
    }


def _cliente(documento: str) -> Cliente | None:
    return Cliente.objects.filter(documento=documento).first()


def _valores(datos: dict, hoy) -> dict | None:
    """Los campos de una póliza de la semilla, o `None` si falta algún catálogo o cliente."""
    aseguradora = Aseguradora.objects.filter(nit=datos["aseguradora"]).first()
    ramo = Ramo.objects.filter(ramo_principal=datos["ramo"][0], subramo=datos["ramo"][1]).first()
    tomador = _cliente(datos["tomador"])
    asesor = Usuario.objects.por_correo(datos["asesor"])
    if None in (aseguradora, ramo, tomador, asesor):
        return None
    pct_iva = Decimal(datos.get("pct_iva", aseguradora.pct_iva))
    pct_comision = comision_aplicable(ramo, aseguradora) or Decimal("0")
    gastos = (
        ComisionRamo.objects.filter(ramo=ramo, aseguradora=aseguradora)
        .values_list("gastos_defecto", flat=True)
        .first()
    ) or Decimal("0")
    nombre_benef, doc_benef = datos.get("beneficiario", ("", ""))
    inicio = hoy + timedelta(days=datos["inicio"])
    return {
        "tipo": Poliza.Tipo.COLECTIVA if datos["ramo"][0] == R.VIDA else Poliza.Tipo.INDIVIDUAL,
        "ramo": ramo,
        "cliente": tomador,
        "asegurado": _cliente(datos["asegurado"]) if "asegurado" in datos else None,
        "relacion_asegurado": datos.get("relacion", Poliza.Relacion.MISMA_PERSONA),
        "sede": asesor.sede,
        "asesor": asesor,
        "forma_pago": datos.get("forma_pago", F.CONTADO),
        "riesgo": datos["riesgo"],
        "fecha_inicio": inicio,
        "fecha_fin": hoy + timedelta(days=datos["fin"]),
        "fecha_expedicion": inicio - timedelta(days=8),
        "renovable": datos.get("renovable", True),
        "estado": Poliza.Estado.VIGENTE,
        "es_renovacion": datos.get("es_renovacion", False),
        "beneficiario_oneroso_nombre": nombre_benef,
        "beneficiario_oneroso_documento": doc_benef,
        "beneficiario_en_remision": bool(nombre_benef),
        "valor_asegurado": Decimal(datos["valor_asegurado"]),
        **liquidacion(datos["prima"], pct_iva, pct_comision, gastos, ramo),
    }


def sembrar(stdout) -> None:
    """Crea las pólizas que falten y repone las existentes (fechas incluidas). Idempotente."""
    from .services import registrar_alta

    hoy = timezone.localdate()
    creadas = actualizadas = omitidas = 0
    for datos in POLIZAS:
        valores = _valores(datos, hoy)
        if valores is None:
            omitidas += 1
            continue
        aseguradora = Aseguradora.objects.get(nit=datos["aseguradora"])
        poliza = Poliza.objects.filter(
            aseguradora=aseguradora, numero_normalizado=datos["numero"].lower()
        ).first()
        if poliza is None:
            registrar_alta(None, Poliza(numero=datos["numero"], aseguradora=aseguradora, **valores))
            creadas += 1
            continue
        for campo, valor in valores.items():
            setattr(poliza, campo, valor)
        poliza.save()
        actualizadas += 1
    stdout.write(f"polizas: creadas {creadas} · actualizadas {actualizadas} · omitidas {omitidas}")


def limpiar(stdout) -> None:
    """Borra las pólizas de demostración (por número y aseguradora)."""
    borradas = 0
    for datos in POLIZAS:
        borradas += Poliza.objects.filter(
            aseguradora__nit=datos["aseguradora"], numero_normalizado=datos["numero"].lower()
        ).delete()[0]
    stdout.write(f"polizas: registros borrados {borradas}")
