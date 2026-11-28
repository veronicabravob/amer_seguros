"""Semilla de vendedores (HU-017 design D8): los del prototipo (`app/src/data/mockData.ts`).

Datos ficticios y anonimizados (ver `docs/DATOS.md`): los documentos no corresponden a personas
reales; los NIT tienen dígito de verificación válido. "Laura Gómez" y "Carlos Rincón" quedan
enlazados a sus cuentas (semilla de usuarios) para que la semilla de pólizas les asigne su
vendedor. Idempotente por documento.
"""

from decimal import Decimal

from apps.clientes.models import documento_para_buscar
from apps.sedes.models import Sede
from apps.usuarios.models import Usuario

from .models import ComisionAnualVendedor, Vendedor

N, J = Vendedor.TipoPersona.NATURAL, Vendedor.TipoPersona.JURIDICA
CC, NIT = Vendedor.TipoDocumento.CC, Vendedor.TipoDocumento.NIT
B = Vendedor.BaseComision

VENDEDORES = [
    {
        "nombre": "Laura Gómez",
        "documento": "1.052.330.101",
        "sede": "Duitama",
        "usuario": "laura.gomez@amerseguros.com",
        "pct_comision": "10.00",
        "base_comision": B.AGENCIA_CON_DEDUCCIONES,
    },
    {
        "nombre": "Carlos Rincón",
        "documento": "1.057.220.118",
        "sede": "Tunja",
        "usuario": "carlos.rincon@amerseguros.com",
        "pct_comision": "30.00",
        "base_comision": B.AGENCIA_SIN_DEDUCCIONES,
        "pct_retencion": "10.00",
        "pct_retencion_ica": "0.97",
    },
    {
        "nombre": "Álvaro Rueda Tovar",
        "documento": "1.098.100.201",
        "sede": "Duitama",
        "pct_comision": "3.00",
        "base_comision": B.PRIMA_NETA,
    },
    {
        "nombre": "AMER Consultoría de Seguros",
        "tipo_persona": J,
        "tipo_documento": NIT,
        "documento": "901.900.100-9",
        "sede": "Duitama",
        "pct_comision": "100.00",
        "base_comision": B.AGENCIA_SIN_DEDUCCIONES,
        "es_agencia": True,
    },
    {
        "nombre": "Jair Alexis Suescún Rojas",
        "documento": "1.192.100.205",
        "sede": "Sogamoso",
        "pct_comision": "10.00",
        "base_comision": B.AGENCIA_SIN_DEDUCCIONES,
        "anios": {1: "12.00", 2: "8.00"},
    },
    {
        "nombre": "John Fredy Gaitán Silva",
        "documento": "79.100.206",
        "sede": "Duitama",
        "pct_comision": "5.00",
        "base_comision": B.PRIMA_NETA,
    },
    {
        "nombre": "Luis Eduardo Pineda Torres",
        "documento": "1.002.100.208",
        "sede": "Tunja",
        "pct_comision": "0.00",
        "base_comision": B.AGENCIA_SIN_DEDUCCIONES,
        "activo": False,
    },
]


def _valores(datos: dict, sede: Sede) -> dict:
    usuario = Usuario.objects.por_correo(datos["usuario"]) if "usuario" in datos else None
    return {
        "nombre": datos["nombre"],
        "tipo_persona": datos.get("tipo_persona", N),
        "tipo_documento": datos.get("tipo_documento", CC),
        "documento": datos["documento"],
        "sede": sede,
        "usuario": usuario,
        "pct_comision": Decimal(datos["pct_comision"]),
        "base_comision": datos["base_comision"],
        "pct_retencion": Decimal(datos.get("pct_retencion", "0")),
        "pct_retencion_ica": Decimal(datos.get("pct_retencion_ica", "0")),
        "es_agencia": datos.get("es_agencia", False),
        "comisiones_por_anio": "anios" in datos,
        "activo": datos.get("activo", True),
    }


def sembrar(stdout) -> None:
    """Crea los vendedores que falten y repone los existentes. Idempotente."""
    creados = actualizados = omitidos = 0
    for datos in VENDEDORES:
        sede = Sede.objects.filter(nombre=datos["sede"]).first()
        if sede is None:
            omitidos += 1
            continue
        valores = _valores(datos, sede)
        if valores["usuario"] is not None:
            # La cuenta es de un solo vendedor: se suelta de cualquier otro antes de enlazarla.
            Vendedor.objects.filter(usuario=valores["usuario"]).exclude(
                documento_normalizado=documento_para_buscar(datos["documento"])
            ).update(usuario=None)
        vendedor, creado = Vendedor.objects.update_or_create(
            documento_normalizado=documento_para_buscar(datos["documento"]), defaults=valores
        )
        vendedor.comisiones_anuales.all().delete()
        for anio, pct in datos.get("anios", {}).items():
            ComisionAnualVendedor.objects.create(vendedor=vendedor, anio=anio, pct=Decimal(pct))
        creados += creado
        actualizados += not creado
    stdout.write(
        f"comisiones: vendedores creados {creados} · actualizados {actualizados}"
        f" · omitidos {omitidos}"
    )


def limpiar(stdout) -> None:
    """Borra los vendedores de demostración (las pólizas de la semilla ya se borraron)."""
    documentos = [documento_para_buscar(v["documento"]) for v in VENDEDORES]
    _, por_modelo = Vendedor.objects.filter(documento_normalizado__in=documentos).delete()
    borrados = por_modelo.get(Vendedor._meta.label, 0)
    stdout.write(f"comisiones: registros borrados {borrados}")
