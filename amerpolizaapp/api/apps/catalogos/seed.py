"""Semilla de los catálogos: las aseguradoras del prototipo (HU-004, design.md D10).

Vienen de `app/src/data/mockData.ts`. Los nombres y NIT de las aseguradoras se conservaron a
propósito al anonimizar (son personas jurídicas públicas, ver `docs/DATOS.md`); los correos y
teléfonos son los de contacto que ya mostraba el prototipo.
"""

from decimal import Decimal

from .models import Aseguradora

ASEGURADORAS = [
    ("Allianz Seguros", "860.026.182-5", "contacto@allianz.co", "+57 601 743 7700"),
    ("AXA Colpatria Seguros", "860.002.184-6", "servicio@axacolpatria.co", "+57 601 423 5757"),
    ("Berkley International Seguros", "900.814.916-1", "info@berkley.com.co", "+57 601 650 9000"),
    ("HDI Seguros", "860.004.875-6", "contacto@hdi.com.co", "+57 601 307 7050"),
    ("La Equidad Seguros", "860.028.415-5", "servicio@laequidad.coop", "+57 601 344 2500"),
    ("La Previsora S.A.", "860.002.400-2", "contacto@previsora.gov.co", "+57 601 743 5555"),
    ("Mapfre Seguros Generales", "891.700.037-9", "servicio@mapfre.com.co", "+57 601 650 4000"),
    (
        "Mundial de Seguros SA",
        "860.037.013-6",
        "contacto@mundialseguros.com.co",
        "+57 601 307 8000",
    ),
    (
        "Nacional de Seguros",
        "860.002.527-9",
        "info@nacionaldeseguros.com.co",
        "+57 601 620 4040",
    ),
    (
        "Seguros Comerciales Bolívar",
        "860.002.503-2",
        "servicio@segurosbolivar.com",
        "+57 601 312 4700",
    ),
]

NITS = [nit for _, nit, _, _ in ASEGURADORAS]


def sembrar(stdout) -> None:
    """Crea o repone por NIT las aseguradoras del prototipo. Idempotente."""
    creadas = actualizadas = 0
    for nombre, nit, email, telefono in ASEGURADORAS:
        _, creada = Aseguradora.objects.update_or_create(
            nit=nit,
            defaults={
                "nombre": nombre,
                "email": email,
                "telefono": telefono,
                "pct_iva": Decimal("19.00"),
                "activa": True,
            },
        )
        if creada:
            creadas += 1
        else:
            actualizadas += 1
    stdout.write(f"catalogos: aseguradoras creadas {creadas} · actualizadas {actualizadas}")


def limpiar(stdout) -> None:
    """Borra las aseguradoras de demostración (sólo las del prototipo, por NIT)."""
    borradas, _ = Aseguradora.objects.filter(nit__in=NITS).delete()
    stdout.write(f"catalogos: registros borrados {borradas}")
