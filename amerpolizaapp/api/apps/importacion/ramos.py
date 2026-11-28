"""Ramos (HU-005) y su comisión por aseguradora desde la hoja «Listado Ramos».

Cada fila es una pareja ramo × aseguradora: el IDENTIFICADOR se repite por aseguradora. La
aplicación tiene ocho ramos principales fijos (`Ramo.Principal`, design D1 de HU-005) y el
sistema anterior usa más líneas («PYME», «HOGAR», «VIDA GRUPO»…): `ramo_principal_app` las
lleva a la línea de la aplicación y el subramo conserva el texto del origen. Llave natural:
(ramo principal de la app, subramo sin distinguir mayúsculas).
"""

from collections import defaultdict

from apps.catalogos.models import ComisionRamo, Ramo
from apps.core.busqueda import normalizar

from . import valores as v
from .contexto import ERROR, Aviso, Contexto, Mapeo, asignar, persistir, registrar_origen
from .lector import Fila

ENTIDAD = "ramos"
P = Ramo.Principal

C_ID = ("identificador",)
C_PRINCIPAL = ("ramo principal",)
C_SUBRAMO = ("subramo",)
C_ASEGURADORA = ("aseguradora",)
C_COMISION = ("% comision", "porcentaje de comision", "porcentaje comision")
C_IVA = ("% iva", "porcentaje de iva", "porcentaje iva")
USADAS = {c for g in (C_ID, C_PRINCIPAL, C_SUBRAMO, C_ASEGURADORA, C_COMISION, C_IVA) for c in g}

# Línea del sistema anterior → ramo principal de la aplicación.
PRINCIPALES = {
    "autos/vehiculos": P.AUTOS,
    "autos": P.AUTOS,
    "vehiculos": P.AUTOS,
    "cumplimiento": P.CUMPLIMIENTO,
    "cumplimiento de contrato": P.CUMPLIMIENTO,
    "arrendamiento": P.CUMPLIMIENTO,
    "juridica": P.CUMPLIMIENTO,  # cauciones judiciales
    "responsabilidad civil": P.RESPONSABILIDAD_CIVIL,
    "responsabilidad civil contra y extra": P.RESPONSABILIDAD_CIVIL,
    "generales": P.RESPONSABILIDAD_CIVIL,  # su único subramo es RC médica
    "vida": P.VIDA,
    "vida grupo": P.VIDA,
    "vida deudores": P.VIDA,
    "accidentes personales": P.VIDA,
    "seguros de accidentes": P.VIDA,
    "salud": P.SALUD,
    "arl": P.SALUD,
    "viajes/turismo": P.SALUD,  # asistencia en viaje
    "transporte": P.TRANSPORTE,
    "todo riesgo": P.TODO_RIESGO,
    "todo riesgo contratista": P.TODO_RIESGO,
    "pyme": P.TODO_RIESGO,
    "hogar": P.TODO_RIESGO,
    "copropiedades": P.TODO_RIESGO,
    "danos materiales": P.TODO_RIESGO,
    "manejo": P.MANEJO,
}
# El subramo manda cuando contradice la línea (p. ej. «SEGUROS DE ACCIDENTES · MANEJO SECTOR
# OFICIAL» es un manejo).
PREFIJOS_SUBRAMO = (
    ("manejo", P.MANEJO),
    ("responsabilidad civil", P.RESPONSABILIDAD_CIVIL),
    ("rc ", P.RESPONSABILIDAD_CIVIL),
)


def ramo_principal_app(principal: str, subramo: str) -> str | None:
    """La línea de la aplicación para (ramo principal, subramo) del origen, o None."""
    sub = normalizar(subramo)
    for prefijo, linea in PREFIJOS_SUBRAMO:
        if sub.startswith(prefijo):
            return linea
    clave = normalizar(principal)
    if clave in PRINCIPALES:
        return PRINCIPALES[clave]
    for linea in P.values:
        if normalizar(linea) == clave:
            return linea
    return None


def llave_ramo(principal: str, subramo: str) -> tuple[str, str] | None:
    """(principal de la app, subramo normalizado): la llave natural del ramo."""
    linea = ramo_principal_app(principal, subramo)
    if linea is None:
        return None
    return linea, normalizar(subramo or principal)


def mapear(fila: Fila) -> Mapeo:
    principal = v.texto(fila.get(*C_PRINCIPAL))
    subramo = v.texto(fila.get(*C_SUBRAMO)) or principal
    if not principal:
        return Mapeo(
            {}, [Aviso(fila.columna(*C_PRINCIPAL), "", "Falta el ramo principal", ERROR)], False
        )
    linea = ramo_principal_app(principal, subramo)
    if linea is None:
        motivo = "Ramo principal sin equivalente en la aplicación"
        return Mapeo({}, [Aviso(fila.columna(*C_PRINCIPAL), principal, motivo, ERROR)], False)
    avisos = []
    try:
        pct_comision = v.porcentaje(fila.get(*C_COMISION))
    except v.ValorInvalido as error:
        avisos.append(Aviso(fila.columna(*C_COMISION), fila.get(*C_COMISION), str(error), ERROR))
        return Mapeo({}, avisos, False)
    try:
        pct_iva = v.porcentaje(fila.get(*C_IVA))
    except v.ValorInvalido as error:
        avisos.append(Aviso(fila.columna(*C_IVA), fila.get(*C_IVA), str(error)))
        pct_iva = None
    return Mapeo(
        {
            "ramo_principal": linea,
            "subramo": subramo[:120],
            "aseguradora": normalizar(v.texto(fila.get(*C_ASEGURADORA))),
            "pct_comision": pct_comision if pct_comision is not None else v.CERO,
            "pct_iva": pct_iva,
            "principal_origen": principal,
        },
        avisos,
    )


def importar(ctx: Contexto, filas: list[Fila]) -> None:
    # Se agrupan las filas por ramo: el ramo se guarda una vez y luego sus comisiones.
    grupos: dict[tuple, list[tuple[Fila, dict]]] = defaultdict(list)
    for fila in filas:
        mapeo = mapear(fila)
        ctx.anotar_todos(ENTIDAD, fila, mapeo.avisos)
        if not mapeo.valido:
            ctx.contadores[ENTIDAD].errores += 1
            continue
        llave = (mapeo.valores["ramo_principal"], normalizar(mapeo.valores["subramo"]))
        grupos[llave].append((fila, mapeo.valores))

    for llave, miembros in grupos.items():
        primera, datos = miembros[0]
        # IVA del ramo (HU-015 CA-2): exento sólo si ninguna aseguradora lo cobra.
        ivas = [d["pct_iva"] for _, d in miembros if d["pct_iva"] is not None]
        valores = {
            "ramo_principal": datos["ramo_principal"],
            "subramo": datos["subramo"],
            "aplica_iva": not ivas or any(i > 0 for i in ivas),
            # El sistema anterior liquida el IVA sobre prima + gastos (ver el reporte).
            "calcular_iva_gastos": True,
            "activo": True,
        }
        ramo = _ramo_existente(*llave) or Ramo()
        cambios = asignar(ramo, valores)
        if not persistir(ctx, ENTIDAD, primera, ramo, cambios):
            continue
        ctx.ramos[llave] = ramo
        _comisiones(ctx, ramo, miembros)
    for ramo in Ramo.objects.all():
        ctx.ramos.setdefault((ramo.ramo_principal, normalizar(ramo.subramo)), ramo)


def _ramo_existente(principal: str, subramo_normalizado: str) -> Ramo | None:
    for ramo in Ramo.objects.filter(ramo_principal=principal):
        if normalizar(ramo.subramo) == subramo_normalizado:
            return ramo
    return None


def _comisiones(ctx: Contexto, ramo: Ramo, miembros: list[tuple[Fila, dict]]) -> None:
    vistas: dict[int, object] = {}
    for orden, (fila, datos) in enumerate(miembros):
        aseguradora = ctx.aseguradoras.get(datos["aseguradora"])
        if aseguradora is None:
            ctx.anotar(
                ENTIDAD,
                fila,
                Aviso(
                    fila.columna(*C_ASEGURADORA),
                    fila.get(*C_ASEGURADORA),
                    "Aseguradora desconocida: no se registra su comisión",
                    ERROR,
                ),
            )
            continue
        if aseguradora.pk in vistas:
            if vistas[aseguradora.pk] != datos["pct_comision"]:
                ctx.anotar(
                    ENTIDAD,
                    fila,
                    Aviso(
                        fila.columna(*C_COMISION),
                        fila.get(*C_COMISION),
                        "Comisión distinta para el mismo ramo en una aseguradora con NIT unido "
                        f"(se conserva {vistas[aseguradora.pk]} %)",
                    ),
                )
            continue
        vistas[aseguradora.pk] = datos["pct_comision"]
        comision = ComisionRamo.objects.filter(ramo=ramo, aseguradora=aseguradora).first()
        if comision is None:
            ComisionRamo.objects.create(
                ramo=ramo, aseguradora=aseguradora, pct=datos["pct_comision"], orden=orden
            )
        elif comision.pct != datos["pct_comision"]:
            comision.pct = datos["pct_comision"]
            comision.save(update_fields=["pct"])
        identificador = f"{v.texto(fila.get(*C_ID))}|{aseguradora.nit}"
        extra = fila.no_vacias(USADAS)
        if datos["pct_iva"] is not None:
            extra["% IVA del ramo en la aseguradora"] = datos["pct_iva"]
        ctx.contar_sin_lugar(fila, fila.no_vacias(USADAS | {"% iva"}))
        registrar_origen("ramos", identificador, fila, ramo, extra)
