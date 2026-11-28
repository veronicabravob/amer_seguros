"""Aseguradoras (HU-004) desde la hoja «Aseguradoras».

Llave natural: el NIT normalizado `NNN.NNN.NNN-D` (con el DV de la DIAN recalculado si falta o
no cuadra), y si no hay NIT, el nombre. Dos filas con el mismo NIT son la misma aseguradora: la
segunda queda como alias de la primera (pólizas y ramos que la nombran apuntan a la misma).
"""

from apps.catalogos.models import Aseguradora
from apps.catalogos.nit import normalizar_nit
from apps.core.busqueda import normalizar

from . import valores as v
from .contexto import ERROR, Aviso, Contexto, Mapeo, asignar, persistir, registrar_origen
from .lector import Fila

ENTIDAD = "aseguradoras"

C_ID = ("identificador",)
C_NOMBRE = ("nombre", "aseguradora")
C_NIT = ("nit",)
C_EMAIL = ("email", "correo")
C_DIRECCION = ("direccion",)
C_TELEFONO = ("telefono",)
C_CUENTA = ("cuenta bancaria",)
C_LINK = ("link de pago",)
C_CODIGO = ("codigo intermediario", "codigo de intermediario")
C_RETENCION = ("porcentaje retencion", "% retencion")
C_IVA = ("porcentaje iva", "% iva")
C_RETENCION_IVA = ("porcentaje retencion iva", "% retencion iva")
C_RETENCION_ICA = ("porcentaje retencion ica", "% retencion ica")
USADAS = {
    c
    for grupo in (
        C_ID, C_NOMBRE, C_NIT, C_EMAIL, C_DIRECCION, C_TELEFONO, C_CUENTA, C_LINK, C_CODIGO,
        C_RETENCION, C_IVA, C_RETENCION_IVA, C_RETENCION_ICA,
    )
    for c in grupo
}  # fmt: skip

PORCENTAJES = {
    "pct_retencion": C_RETENCION,
    "pct_iva": C_IVA,
    "pct_retencion_iva": C_RETENCION_IVA,
    "pct_retencion_ica": C_RETENCION_ICA,
}


def normalizar_nit_origen(texto: str) -> tuple[str, Aviso | None]:
    """NIT normalizado; si el DV falta o no cuadra se recalcula y se avisa."""
    try:
        return normalizar_nit(texto), None
    except Exception:
        corregido = v.nit_con_dv(texto)
        if corregido is None:
            raise v.ValorInvalido("El NIT no tiene nueve dígitos de base") from None
        return corregido, Aviso("NIT", texto, f"DV ausente o incorrecto: se guarda {corregido}")


def mapear(fila: Fila) -> Mapeo:
    avisos: list[Aviso] = []
    nombre = v.texto(fila.get(*C_NOMBRE))
    if not nombre:
        return Mapeo({}, [Aviso(fila.columna(*C_NOMBRE), "", "Falta el nombre", ERROR)], False)
    valores = {"nombre": nombre[:150]}
    nit_crudo = v.texto(fila.get(*C_NIT))
    if not nit_crudo:
        return Mapeo({}, [Aviso(fila.columna(*C_NIT), "", "Falta el NIT", ERROR)], False)
    try:
        valores["nit"], aviso = normalizar_nit_origen(nit_crudo)
    except v.ValorInvalido as error:
        return Mapeo({}, [Aviso(fila.columna(*C_NIT), nit_crudo, str(error), ERROR)], False)
    if aviso:
        avisos.append(aviso)
    try:
        valores["email"] = v.correo(fila.get(*C_EMAIL))
    except v.ValorInvalido as error:
        avisos.append(Aviso(fila.columna(*C_EMAIL), fila.get(*C_EMAIL), str(error)))
        valores["email"] = ""
    valores["direccion"] = v.texto(fila.get(*C_DIRECCION))[:200]
    valores["telefono"] = v.texto(fila.get(*C_TELEFONO))[:40]
    valores["cuenta_bancaria"] = v.texto(fila.get(*C_CUENTA))[:60]
    valores["link_pago"] = v.texto(fila.get(*C_LINK))[:255]
    valores["codigo_intermediario"] = v.texto(fila.get(*C_CODIGO))[:40]
    for campo, columnas in PORCENTAJES.items():
        try:
            pct = v.porcentaje(fila.get(*columnas))
        except v.ValorInvalido as error:
            avisos.append(Aviso(fila.columna(*columnas), fila.get(*columnas), str(error), ERROR))
            return Mapeo({}, avisos, False)
        if pct is not None:
            valores[campo] = pct
    return Mapeo(valores, avisos)


CONSERVAR = (
    "email",
    "direccion",
    "telefono",
    "cuenta_bancaria",
    "link_pago",
    "codigo_intermediario",
)


def importar(ctx: Contexto, filas: list[Fila]) -> None:
    por_nit: dict[str, Aseguradora] = {}
    for fila in filas:
        mapeo = mapear(fila)
        ctx.anotar_todos(ENTIDAD, fila, mapeo.avisos)
        if not mapeo.valido:
            ctx.contadores[ENTIDAD].errores += 1
            continue
        valores = mapeo.valores
        nombre_origen = normalizar(valores["nombre"])
        if valores["nit"] in por_nit:
            # Mismo NIT que una fila anterior: es la misma compañía con otro nombre.
            principal = por_nit[valores["nit"]]
            ctx.aseguradoras[nombre_origen] = principal
            ctx.anotar(
                ENTIDAD,
                fila,
                Aviso(
                    fila.columna(*C_NIT),
                    valores["nit"],
                    f"NIT repetido: «{valores['nombre']}» se une a «{principal.nombre}»",
                ),
            )
            ctx.contadores[ENTIDAD].omitidos += 1
            continue
        aseguradora = (
            Aseguradora.objects.filter(nit=valores["nit"]).first()
            or _por_nombre(nombre_origen)
            or Aseguradora()
        )
        cambios = asignar(aseguradora, valores, conservar=CONSERVAR)
        if not persistir(ctx, ENTIDAD, fila, aseguradora, cambios):
            continue
        por_nit[valores["nit"]] = aseguradora
        ctx.aseguradoras[nombre_origen] = aseguradora
        ctx.contar_sin_lugar(fila, fila.no_vacias(USADAS))
        identificador = v.texto(fila.get(*C_ID)) or valores["nit"]
        registrar_origen("aseguradoras", identificador, fila, aseguradora, fila.no_vacias(USADAS))
    # Las aseguradoras que ya existían también se reconocen por su nombre.
    for aseguradora in Aseguradora.objects.all():
        ctx.aseguradoras.setdefault(normalizar(aseguradora.nombre), aseguradora)


def _por_nombre(nombre_normalizado: str) -> Aseguradora | None:
    for aseguradora in Aseguradora.objects.all():
        if normalizar(aseguradora.nombre) == nombre_normalizado:
            return aseguradora
    return None
