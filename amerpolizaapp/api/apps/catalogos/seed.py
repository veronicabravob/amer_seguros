"""Semilla de los catálogos: aseguradoras (HU-004 D10), ramos principales y ramos (HU-005 D12 y
D13) del prototipo.

Vienen de `app/src/data/mockData.ts`. Los nombres y NIT de las aseguradoras se conservaron a
propósito al anonimizar (son personas jurídicas públicas, ver `docs/DATOS.md`); los correos y
teléfonos son los de contacto que ya mostraba el prototipo.
"""

from decimal import Decimal

from apps.core.busqueda import normalizar

from .models import Aseguradora, ComisionRamo, Ramo, RamoPrincipal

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

# HU-015 CA-5: retenciones de ejemplo (% retención, % retención de IVA, % ICA) para la demo de
# la comisión neta. Las demás aseguradoras quedan sin retenciones.
RETENCIONES = {"900.814.916-1": ("11.00", "15.00", "0.97")}  # Berkley (ReteIVA sobre el IVA)
SIN_RETENCIONES = ("0.00", "0.00", "0.00")


class Linea:
    """Nombres de las ocho líneas de negocio del prototipo (las siembra la migración 0005)."""

    AUTOS = "Autos/Vehículos"
    CUMPLIMIENTO = "Cumplimiento"
    RESPONSABILIDAD_CIVIL = "Responsabilidad Civil"
    VIDA = "Vida"
    SALUD = "Salud"
    TRANSPORTE = "Transporte"
    TODO_RIESGO = "Todo Riesgo"
    MANEJO = "Manejo"


# (nombre, admite beneficiario oneroso): igual que la migración 0005 (HU-013 CA-4).
LINEAS = [
    (Linea.AUTOS, True),
    (Linea.CUMPLIMIENTO, True),
    (Linea.RESPONSABILIDAD_CIVIL, False),
    (Linea.VIDA, False),
    (Linea.SALUD, False),
    (Linea.TRANSPORTE, False),
    (Linea.TODO_RIESGO, False),
    (Linea.MANEJO, False),
]

# HU-032 D2: documentos obligatorios de la demostración (los mismos que deja la migración 0008).
DOCUMENTOS_POR_LINEA = {Linea.AUTOS: ["poliza", "tarjeta_propiedad", "cedula"]}

P = Linea
AXA, BERKLEY, HDI, PREVISORA = "860.002.184-6", "900.814.916-1", "860.004.875-6", "860.002.400-2"

# (ramo principal, subramo, NIT de la aseguradora principal, "+N" del prototipo, IVA en gastos)
RAMOS = [
    (P.AUTOS, "Vehículos livianos", AXA, 10, True),
    (P.CUMPLIMIENTO, "Cumplimiento", BERKLEY, 4, True),
    (P.RESPONSABILIDAD_CIVIL, "RC Contratos", BERKLEY, 4, True),
    (P.RESPONSABILIDAD_CIVIL, "Responsabilidad Civil General", PREVISORA, 3, False),
    (P.VIDA, "Vida Grupo", PREVISORA, 1, False),
    (P.TODO_RIESGO, "Todo Riesgo Daño Material", PREVISORA, 1, False),
    (P.CUMPLIMIENTO, "Seriedad", BERKLEY, 4, False),
    (P.TODO_RIESGO, "PYME", AXA, 4, True),
    (P.CUMPLIMIENTO, "Disposiciones Legales", BERKLEY, 2, False),
    (P.AUTOS, "Pesados", HDI, 4, False),
]

# Porcentajes y gastos de ejemplo, en el orden en que se asocian las aseguradoras.
PCTS = ["15.00", "20.00", "12.00", "10.00", "18.00", "14.00", "16.00", "11.00", "13.00", "17.00"]
GASTOS = ["45000", "38000", "50000", "42000", "35000", "40000", "47000", "39000", "44000", "41000"]


def sembrar(stdout) -> None:
    """Crea o repone por NIT las aseguradoras del prototipo. Idempotente."""
    creadas = actualizadas = 0
    for nombre, nit, email, telefono in ASEGURADORAS:
        retencion, retencion_iva, ica = RETENCIONES.get(nit, SIN_RETENCIONES)
        _, creada = Aseguradora.objects.update_or_create(
            nit=nit,
            defaults={
                "nombre": nombre,
                "email": email,
                "telefono": telefono,
                "pct_iva": Decimal("19.00"),
                "pct_retencion": Decimal(retencion),
                "pct_retencion_iva": Decimal(retencion_iva),
                "pct_retencion_ica": Decimal(ica),
                "activa": True,
            },
        )
        if creada:
            creadas += 1
        else:
            actualizadas += 1
    stdout.write(f"catalogos: aseguradoras creadas {creadas} · actualizadas {actualizadas}")
    _sembrar_ramos(stdout)


LINEAS_CON_AVISO_DE_COBRO = (P.CUMPLIMIENTO, P.RESPONSABILIDAD_CIVIL)


def sembrar_lineas(stdout=None) -> dict[str, RamoPrincipal]:
    """Crea o repone (y reactiva) las ocho líneas del prototipo. Idempotente.

    Devuelve las líneas por nombre normalizado. La migración 0005 ya las crea en toda base; esto
    las repone si alguien las editó o las inactivó en la demostración.
    """
    lineas, creadas = {}, 0
    for nombre, oneroso in LINEAS:
        elemento, creada = RamoPrincipal.objects.update_or_create(
            nombre_normalizado=normalizar(nombre),
            defaults={
                "nombre": nombre,
                "admite_beneficiario_oneroso": oneroso,
                "documentos_obligatorios": DOCUMENTOS_POR_LINEA.get(nombre, []),
                # HU-060 CA-7: correo automático de cobro en Cumplimiento y RC.
                "aviso_cobro_por_correo": nombre in LINEAS_CON_AVISO_DE_COBRO,
                "activo": True,
            },
        )
        lineas[elemento.nombre_normalizado] = elemento
        creadas += int(creada)
    if stdout is not None:
        stdout.write(
            f"catalogos: ramos principales creados {creadas} · actualizados {len(LINEAS) - creadas}"
        )
    return lineas


def _sembrar_ramos(stdout) -> None:
    """Ramos del prototipo con su aseguradora principal y tantas adicionales como su "+N"."""
    por_nit = {a.nit: a for a in Aseguradora.objects.filter(nit__in=NITS)}
    lineas = sembrar_lineas(stdout)
    creados = 0
    for principal, subramo, nit_principal, adicionales, iva in RAMOS:
        ramo, creado = Ramo.objects.update_or_create(
            ramo_principal=lineas[normalizar(principal)],
            subramo=subramo,
            defaults={
                "calcular_iva_gastos": iva,
                # HU-015 CA-2: los seguros de vida están exentos de IVA.
                "aplica_iva": principal != P.VIDA,
                "mostrar_mapa_oportunidad": True,
                "activo": True,
            },
        )
        creados += int(creado)
        otras = [nit for nit in NITS if nit != nit_principal][:adicionales]
        ramo.comisiones.all().delete()
        ComisionRamo.objects.bulk_create(
            ComisionRamo(
                ramo=ramo,
                aseguradora=por_nit[nit],
                pct=Decimal(PCTS[orden]),
                gastos_defecto=Decimal(GASTOS[orden]),
                orden=orden,
            )
            for orden, nit in enumerate([nit_principal, *otras])
        )
    stdout.write(f"catalogos: ramos creados {creados} · actualizados {len(RAMOS) - creados}")


def limpiar(stdout) -> None:
    """Borra los ramos y las aseguradoras de demostración (sólo los del prototipo)."""
    for principal, subramo, *_ in RAMOS:
        Ramo.objects.filter(
            ramo_principal__nombre_normalizado=normalizar(principal), subramo=subramo
        ).delete()
    # Una aseguradora con ramos creados a mano no se borra (`PROTECT`): se deja.
    borradas, _ = (
        Aseguradora.objects.filter(nit__in=NITS).exclude(comisiones_ramo__isnull=False).delete()
    )
    stdout.write(f"catalogos: registros borrados {borradas}")
