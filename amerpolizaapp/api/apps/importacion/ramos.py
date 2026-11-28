"""Ramos principales y ramos (HU-005) con su comisión por aseguradora desde la hoja «Listado Ramos».

Cada fila es una pareja ramo × aseguradora: el IDENTIFICADOR se repite por aseguradora.

El RAMO PRINCIPAL del origen se lleva 1:1 a un `RamoPrincipal` (HU-005 design D13): se reutiliza
el que tenga el mismo nombre sin distinguir mayúsculas ni acentos o se crea con el nombre en
mayúsculas iniciales («AUTOS/VEHÍCULOS» → «Autos/Vehículos»). Una línea nueva admite beneficiario
oneroso si su nombre habla de autos, vehículos o cumplimiento (la regla que antes era fija). El
subramo conserva el texto del origen. Llave natural del ramo: (ramo principal, subramo), ambos
sin mayúsculas ni acentos.
"""

import re
from collections import defaultdict

from apps.catalogos.models import ComisionRamo, Ramo, RamoPrincipal
from apps.core.busqueda import normalizar

from . import valores as v
from .contexto import ERROR, INFO, Aviso, Contexto, Mapeo, asignar, persistir, registrar_origen
from .lector import Fila

ENTIDAD = "ramos"
ENTIDAD_LINEAS = "ramos principales"

C_ID = ("identificador",)
C_PRINCIPAL = ("ramo principal",)
C_SUBRAMO = ("subramo",)
C_ASEGURADORA = ("aseguradora",)
C_COMISION = ("% comision", "porcentaje de comision", "porcentaje comision")
C_IVA = ("% iva", "porcentaje de iva", "porcentaje iva")
USADAS = {c for g in (C_ID, C_PRINCIPAL, C_SUBRAMO, C_ASEGURADORA, C_COMISION, C_IVA) for c in g}

# Siglas que se dejan en mayúsculas y conectores que van en minúscula (salvo al inicio).
SIGLAS = {"arl", "eps", "ips", "pyme", "pymes", "rc", "sas", "soat"}
CONECTORES = {"a", "al", "con", "de", "del", "e", "el", "en", "la", "las", "los", "o", "para",
              "por", "sin", "u", "y"}  # fmt: skip
SEPARADORES = re.compile(r"([\s/\-]+)")
# HU-013 CA-4: una línea nueva admite beneficiario oneroso si su nombre contiene alguna de estas.
PALABRAS_ONEROSO = ("auto", "vehiculo", "cumplimiento")


def nombre_legible(texto: str) -> str:
    """«AUTOS/VEHÍCULOS» → «Autos/Vehículos»; «CUMPLIMIENTO DE CONTRATO» → «Cumplimiento de
    Contrato»; «ARL» sigue «ARL». Un texto que ya mezcla mayúsculas y minúsculas se respeta."""
    limpio = " ".join((texto or "").split())
    if limpio not in (limpio.upper(), limpio.lower()):
        return limpio
    partes = []
    for i, parte in enumerate(SEPARADORES.split(limpio.lower())):
        clave = normalizar(parte)
        if not clave or SEPARADORES.fullmatch(parte):
            partes.append(parte)
        elif clave in SIGLAS:
            partes.append(parte.upper())
        elif i > 0 and clave in CONECTORES:
            partes.append(parte)
        else:
            partes.append(parte[:1].upper() + parte[1:])
    return "".join(partes)


def admite_oneroso(nombre: str) -> bool:
    """¿La línea nueva pide beneficiario oneroso? Autos, vehículos o cumplimiento (D13)."""
    clave = normalizar(nombre)
    return any(palabra in clave for palabra in PALABRAS_ONEROSO)


def llave_ramo(principal: str, subramo: str) -> tuple[str, str] | None:
    """(ramo principal normalizado, subramo normalizado): la llave natural del ramo."""
    clave = normalizar(principal)
    if not clave:
        return None
    return clave, normalizar(subramo or principal)


def mapear(fila: Fila) -> Mapeo:
    principal = v.texto(fila.get(*C_PRINCIPAL))
    subramo = v.texto(fila.get(*C_SUBRAMO)) or principal
    if not principal:
        return Mapeo(
            {}, [Aviso(fila.columna(*C_PRINCIPAL), "", "Falta el ramo principal", ERROR)], False
        )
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
            "ramo_principal": nombre_legible(principal)[:120],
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
        llave = llave_ramo(mapeo.valores["principal_origen"], mapeo.valores["subramo"])
        grupos[llave].append((fila, mapeo.valores))

    lineas: dict[str, RamoPrincipal | None] = {}
    for llave, miembros in grupos.items():
        primera, datos = miembros[0]
        linea = _linea(ctx, lineas, llave[0], primera, datos["ramo_principal"])
        if linea is None:
            ctx.contadores[ENTIDAD].errores += 1
            continue
        # IVA del ramo (HU-015 CA-2): exento sólo si ninguna aseguradora lo cobra.
        ivas = [d["pct_iva"] for _, d in miembros if d["pct_iva"] is not None]
        valores = {
            "ramo_principal": linea,
            "subramo": datos["subramo"],
            "aplica_iva": not ivas or any(i > 0 for i in ivas),
            # El sistema anterior liquida el IVA sobre prima + gastos (ver el reporte).
            "calcular_iva_gastos": True,
            "activo": True,
        }
        ramo = _ramo_existente(linea, llave[1]) or Ramo()
        cambios = asignar(ramo, valores)
        if not persistir(ctx, ENTIDAD, primera, ramo, cambios):
            continue
        ctx.ramos[llave] = ramo
        _comisiones(ctx, ramo, miembros)
    for ramo in Ramo.objects.select_related("ramo_principal"):
        ctx.ramos.setdefault(
            (ramo.ramo_principal.nombre_normalizado, normalizar(ramo.subramo)), ramo
        )
    _resumir_lineas(ctx, lineas)


def _linea(
    ctx: Contexto, lineas: dict, clave: str, fila: Fila, nombre: str
) -> RamoPrincipal | None:
    """El ramo principal de la clave: el ya resuelto, el existente o uno nuevo (activo)."""
    if clave in lineas:
        return lineas[clave]
    linea = RamoPrincipal.objects.filter(nombre_normalizado=clave).first()
    if linea is not None:
        ctx.contadores[ENTIDAD_LINEAS].sin_cambios += 1
        if not linea.activo:
            motivo = "El ramo principal está inactivo en la aplicación: el ramo queda asociado"
            ctx.anotar(ENTIDAD_LINEAS, fila, Aviso(fila.columna(*C_PRINCIPAL), nombre, motivo))
    else:
        linea = RamoPrincipal(nombre=nombre, admite_beneficiario_oneroso=admite_oneroso(nombre))
        if persistir(ctx, ENTIDAD_LINEAS, fila, linea, []):
            oneroso = "sí" if linea.admite_beneficiario_oneroso else "no"
            motivo = f"Ramo principal creado (admite beneficiario oneroso: {oneroso})"
            ctx.anotar(
                ENTIDAD_LINEAS, fila, Aviso(fila.columna(*C_PRINCIPAL), nombre, motivo, INFO)
            )
        else:
            linea = None
    lineas[clave] = linea
    return linea


def _resumir_lineas(ctx: Contexto, lineas: dict) -> None:
    """Para el reporte: las líneas usadas y cuáles admiten beneficiario oneroso."""
    usadas = sorted((linea for linea in lineas.values() if linea is not None), key=str)
    ctx.resumen_extra[ENTIDAD_LINEAS] = {
        "usados": len(usadas),
        "con beneficiario oneroso": ", ".join(
            linea.nombre for linea in usadas if linea.admite_beneficiario_oneroso
        )
        or "ninguno",
    }


def _ramo_existente(linea: RamoPrincipal, subramo_normalizado: str) -> Ramo | None:
    for ramo in Ramo.objects.filter(ramo_principal=linea):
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
