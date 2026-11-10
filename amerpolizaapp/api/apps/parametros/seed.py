"""Semilla de los catálogos simples: los elementos del prototipo (`app/src/data/mockData.ts`).

No contienen datos personales: son nombres de coberturas, motivos, estados y tipos.
"""

from apps.parametros.models import Cobertura, EstadoSiniestro, MotivoPoliza, TipoAfiliacion

COBERTURAS = [
    "Incendio y/o rayo",
    "Terremoto, temblor y/o erupción volcánica",
    "Responsabilidad civil",
    "Pérdida total por hurto",
    "Pérdida parcial por daños",
    "Asistencia en viaje",
    "Vehículo de reemplazo",
    "Muerte accidental",
    "Gastos médicos por accidente",
    "Rotura de maquinaria",
]

MOTIVOS = [
    {"nombre": "Cambio de asesor", "cancelacion": True, "no_renovacion": True, "anexo": False},
    {
        "nombre": "Cambio valor asegurado",
        "cancelacion": False,
        "no_renovacion": False,
        "anexo": True,
    },
    {"nombre": "Falleció asegurado", "cancelacion": True, "no_renovacion": True, "anexo": False},
    {"nombre": "Prórroga", "cancelacion": False, "no_renovacion": False, "anexo": True},
    {"nombre": "Vendió el objeto", "cancelacion": True, "no_renovacion": True, "anexo": False},
    {"nombre": "Vigencia finalizada", "cancelacion": False, "no_renovacion": True, "anexo": False},
]

ESTADOS_SINIESTRO = [
    {"nombre": "Solicitado", "color": "#1466D6"},
    {"nombre": "En proceso", "color": "#C77A05"},
    {"nombre": "Objetado", "color": "#DC2F3B"},
    {"nombre": "Pagado", "color": "#0E9F6E"},
]

TIPOS_AFILIACION = ["Titular", "Cónyuge", "Hijo(a)", "Beneficiario adicional", "Grupo familiar"]

DATOS = [
    (Cobertura, [{"nombre": n} for n in COBERTURAS]),
    (MotivoPoliza, MOTIVOS),
    (EstadoSiniestro, ESTADOS_SINIESTRO),
    (TipoAfiliacion, [{"nombre": n} for n in TIPOS_AFILIACION]),
]


def sembrar(stdout) -> None:
    """Crea los elementos que falten y repone sus datos (y los reactiva). Idempotente."""
    for modelo, filas in DATOS:
        creados = actualizados = 0
        for fila in filas:
            valores = {k: v for k, v in fila.items() if k != "nombre"} | {"activo": True}
            _, creado = modelo.objects.update_or_create(nombre=fila["nombre"], defaults=valores)
            creados += creado
            actualizados += not creado
        stdout.write(
            f"parametros · {modelo._meta.verbose_name_plural}: "
            f"creados {creados} · actualizados {actualizados}"
        )


def limpiar(stdout) -> None:
    """Borra los elementos de demostración de los cuatro catálogos."""
    total = 0
    for modelo, filas in DATOS:
        borrados, _ = modelo.objects.filter(nombre__in=[f["nombre"] for f in filas]).delete()
        total += borrados
    stdout.write(f"parametros: registros borrados {total}")
