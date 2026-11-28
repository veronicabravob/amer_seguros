"""Clientes (HU-008, HU-009) desde el listado de clientes y, en su defecto, desde las pólizas.

Fuente principal: la hoja «Clientes» del listado de clientes. Llave natural: el documento
normalizado (sin puntos ni guiones; un NIT, por su base de nueve dígitos con o sin DV). Varias
filas con el mismo documento son el mismo cliente: manda la de menor IDENTIFICADOR y las demás
sólo completan lo que le falte.

El tomador de una póliza se busca por documento en estos clientes; sólo si no está se crea un
cliente con los datos de la fila de la póliza (y se cuenta aparte). Cuando los dos archivos
traen datos distintos del mismo cliente, gana el listado de clientes y la diferencia se reporta.
"""

import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import date

from django.core.exceptions import ValidationError

from apps.clientes.documentos import normalizar_documento
from apps.clientes.models import Cliente, documento_para_buscar
from apps.core.busqueda import normalizar

from . import valores as v
from .contexto import (
    ERROR,
    INFO,
    Aviso,
    Contexto,
    Mapeo,
    asignar,
    fijar_creado_en,
    objeto_de_origen,
    persistir,
    registrar_origen,
)
from .lector import Fila

ENTIDAD = "clientes"
T = Cliente.TipoDocumento

TIPOS_DOCUMENTO = {
    "cedula": T.CC,
    "cedula de ciudadania": T.CC,
    "cc": T.CC,
    "c.c.": T.CC,
    "c.c": T.CC,
    "nit": T.NIT,
    "cedula de extranjeria": T.CE,
    "ce": T.CE,
    "c.e.": T.CE,
    "pasaporte": T.PASAPORTE,
    "pa": T.PASAPORTE,
}
# Documentos de identidad que la aplicación no distingue: el número es el mismo de la cédula.
TIPOS_COMO_CEDULA = {"nuip", "tarjeta de identidad", "ti", "registro civil", "rc"}

ESTADOS = {
    "cliente": Cliente.Estado.CLIENTE,
    "prospecto": Cliente.Estado.PROSPECTO,
    "cliente perdido": Cliente.Estado.INACTIVO,
    "inactivo": Cliente.Estado.INACTIVO,
}
GENEROS = {
    "masculino": Cliente.Genero.MASCULINO,
    "m": Cliente.Genero.MASCULINO,
    "hombre": Cliente.Genero.MASCULINO,
    "femenino": Cliente.Genero.FEMENINO,
    "f": Cliente.Genero.FEMENINO,
    "mujer": Cliente.Genero.FEMENINO,
    "otro": Cliente.Genero.OTRO,
}
CATEGORIAS = {normalizar(c): c for c in Cliente.Categoria.values}

ENCABEZADO_OBSERVACIONES = "Datos del sistema anterior"

# --- columnas de cada fuente ------------------------------------------------------------------

# Campo intermedio → columnas (normalizadas) del listado de clientes.
COLUMNAS_LISTADO = {
    "identificador": ("identificador",),
    "nombre": ("nombre", "nombres"),
    "apellidos": ("apellidos",),
    "alias": ("sobrenombre (alias)", "sobrenombre", "alias"),
    "documento": ("numero de documento", "documento", "cedula"),
    "tipo_documento": ("tipo documento", "tipo de documento"),
    "direccion": ("direccion principal", "direccion"),
    "direcciones_sec": ("direcciones secundarias",),
    "celular": ("celular principal", "celular"),
    "celulares_sec": ("celulares secundarios",),
    "telefono": ("telefono principal", "telefono"),
    "telefonos_sec": ("telefonos secundarios",),
    "correo": ("email principal", "email", "correo"),
    "correos_sec": ("emails secundarios",),
    "fecha_nacimiento": ("fecha nacimiento", "fecha de nacimiento"),
    "genero": ("genero",),
    "ocupacion": ("ocupacion",),
    "ciudad": ("ciudad",),
    "expedicion_documento": ("fecha expedicion cedula", "fecha de expedicion cedula"),
    "cuenta_bancaria": ("numero cuenta bancaria", "cuenta bancaria"),
    "observaciones": ("observaciones",),
    "sede": ("sede",),
    "categorias": ("categorias",),
    "estado": ("estado",),
    "fecha_creacion": ("fecha creacion",),
    "contacto": ("nombre de contacto",),
}
# Las columnas del cliente dentro de la hoja «Polizas».
COLUMNAS_POLIZA = {
    "nombre": ("nombres cliente", "nombre cliente"),
    "apellidos": ("apellidos cliente",),
    "documento": ("cedula cliente",),
    "tipo_documento": ("tipo documento",),
    "telefono": ("telefono cliente",),
    "celular": ("celular cliente",),
    "expedicion_documento": ("fecha de expedicion cedula",),
    "fecha_nacimiento": ("fecha de nacimiento",),
    "direccion": ("direccion",),
    "correo": ("correo cliente",),
    "correos_sec": ("correo(s) secundario(s)",),
    "observaciones": ("observaciones cliente",),
}
C_TOMADOR_NOMBRE = ("nombre tomador",)
C_TOMADOR_DOCUMENTO = ("documento tomador",)
C_ASEGURADO_NOMBRE = ("nombre asegurado",)
C_ASEGURADO_DOCUMENTO = ("documento asegurado",)
COLUMNAS_PARTES_POLIZA = {
    c
    for grupo in (
        *COLUMNAS_POLIZA.values(),
        C_TOMADOR_NOMBRE,
        C_TOMADOR_DOCUMENTO,
        C_ASEGURADO_NOMBRE,
        C_ASEGURADO_DOCUMENTO,
    )
    for c in grupo
}

# Datos sin campo en `Cliente`: van a las observaciones con su etiqueta (y a la procedencia).
A_OBSERVACIONES = (
    ("alias", "Alias"),
    ("ocupacion", "Ocupación"),
    ("telefono_fijo", "Teléfono fijo"),
    ("telefonos_sec", "Otros teléfonos"),
    ("celulares_sec", "Otros celulares"),
    ("correos_sec", "Otros correos"),
    ("direcciones_sec", "Otras direcciones"),
    ("expedicion_documento", "Expedición del documento"),
    ("cuenta_bancaria", "Cuenta bancaria"),
    ("contacto", "Contacto"),
    ("categorias", "Categorías"),
)
SIN_LUGAR = {
    "alias",
    "ocupacion",
    "telefonos_sec",
    "celulares_sec",
    "correos_sec",
    "direcciones_sec",
    "expedicion_documento",
    "cuenta_bancaria",
    "contacto",
    "sede",
}


def extraer(fila: Fila, columnas: dict) -> dict:
    """Los datos intermedios de la fila: campo → (valor, encabezado original)."""
    return {campo: (fila.get(*cols), fila.columna(*cols)) for campo, cols in columnas.items()}


# --- mapeo puro -------------------------------------------------------------------------------


def tipo_documento(texto_tipo: str, documento: str) -> tuple[str, str | None]:
    """(tipo de documento de la app, aviso)."""
    clave = normalizar(texto_tipo)
    if clave in TIPOS_DOCUMENTO:
        return TIPOS_DOCUMENTO[clave], None
    if clave in TIPOS_COMO_CEDULA:
        return T.CC, f"«{texto_tipo}» se registra como C.C. (la aplicación no tiene ese tipo)"
    adivinado = T.NIT if v.base_nit(documento) and "-" in documento else T.CC
    if not clave:
        return adivinado, f"Sin tipo de documento: se registra como {adivinado}"
    return adivinado, f"Tipo de documento «{texto_tipo}» desconocido: se registra como {adivinado}"


def es_consorcio(nombre: str) -> bool:
    """Consorcios y uniones temporales («UT») son el tipo Consorcio de la aplicación."""
    texto = normalizar(nombre).replace(".", "")
    palabras = texto.split()
    return (
        "consorcio" in palabras
        or "union temporal" in texto
        or (bool(palabras) and (palabras[0] == "ut" or palabras[-1] == "ut"))
    )


def documento_app(tipo_doc: str, crudo: str) -> tuple[str, str | None]:
    """(documento como lo guarda la app, aviso). Uno que no cumple el formato se guarda tal cual."""
    if not crudo:
        return "", None
    limpio = crudo.replace(",", "") if tipo_doc != T.NIT else crudo
    try:
        return normalizar_documento(tipo_doc, limpio), None
    except ValidationError as error:
        if tipo_doc == T.NIT and v.base_nit(crudo) and len(re.sub(r"\D", "", crudo)) == 9:
            completo = v.nit_con_dv(crudo)
            return completo, f"NIT sin dígito de verificación: se completa como {completo}"
        guardado = re.sub(r"\s", "", limpio)[:20]
        motivo = error.messages[0] if error.messages else "Formato no válido"
        return guardado, f"{motivo}: se guarda tal cual ({guardado}); corrígelo en la ficha"


def clave_principal(tipo_doc: str, documento: str) -> str:
    """La llave con la que se agrupan los duplicados: la base del NIT o el documento limpio."""
    claves = v.claves_documento(documento, es_nit=tipo_doc == T.NIT)
    if tipo_doc == T.NIT:
        nit = [c for c in claves if c.startswith("nit:")]
        if nit:
            return nit[0]
    return claves[0] if claves else ""


@dataclass
class DatosCliente:
    valores: dict
    extra: dict  # etiqueta → valor (van a observaciones)
    sin_lugar: dict  # encabezado original → valor (columnas sin campo en el modelo)
    estado_origen: str | None
    creado: object
    clave: str


def construir(datos: dict, *, extra_obs: bool = True) -> Mapeo:
    """Mapeo común a las dos fuentes. `datos`: campo → (valor, encabezado) de `extraer`."""

    def val(campo):
        return datos.get(campo, (None, campo))[0]

    def col(campo):
        return datos.get(campo, (None, campo))[1]

    avisos: list[Aviso] = []
    nombre = v.texto(val("nombre"))
    apellidos = v.texto(val("apellidos"))
    documento_crudo = v.texto(val("documento"))
    tipo_doc, aviso = tipo_documento(v.texto(val("tipo_documento")), documento_crudo)
    if aviso:
        avisos.append(Aviso(col("tipo_documento"), val("tipo_documento"), aviso, INFO))
    if not nombre and not apellidos:
        return Mapeo({}, [Aviso(col("nombre"), "", "Falta el nombre", ERROR)], False)

    documento, aviso = documento_app(tipo_doc, documento_crudo)
    if aviso:
        avisos.append(Aviso(col("documento"), documento_crudo, aviso))
    if not documento:
        avisos.append(Aviso(col("documento"), "", "Sin número de documento"))

    if tipo_doc == T.NIT:
        razon = " ".join(p for p in (nombre, apellidos) if p)
        tipo = Cliente.Tipo.CONSORCIO if es_consorcio(razon) else Cliente.Tipo.EMPRESA
        valores = {"tipo": tipo, "razon_social": razon[:160], "nombres": "", "apellidos": ""}
        if len(razon) > 160:
            avisos.append(
                Aviso(col("nombre"), razon, "Razón social de más de 160 caracteres: se recorta")
            )
    else:
        valores = {
            "tipo": Cliente.Tipo.PERSONA,
            "nombres": nombre[:80],
            "apellidos": apellidos[:80],
            "razon_social": "",
        }
        if len(nombre) > 80 or len(apellidos) > 80:
            avisos.append(
                Aviso(col("nombre"), nombre, "Nombre de más de 80 caracteres: se recorta")
            )
        if not apellidos:
            avisos.append(Aviso(col("apellidos"), "", "Persona sin apellidos", INFO))
    valores["tipo_documento"] = tipo_doc
    valores["documento"] = documento

    extra: dict[str, str] = {}
    celular = fijo = ""
    for campo in ("celular", "telefono"):
        try:
            numero = v.telefono(val(campo))
        except v.ValorInvalido as error:
            avisos.append(Aviso(col(campo), val(campo), str(error)))
            numero = ""
        if campo == "celular":
            celular = numero
        else:
            fijo = numero
    valores["telefono"] = (celular or fijo)[:30]
    if celular and fijo and celular != fijo:
        extra["telefono_fijo"] = fijo

    try:
        valores["correo"] = v.correo(val("correo"))
    except v.ValorInvalido as error:
        avisos.append(Aviso(col("correo"), val("correo"), str(error)))
        valores["correo"] = ""
    valores["direccion"] = v.texto(val("direccion"))[:160]
    if len(v.texto(val("direccion"))) > 160:
        avisos.append(
            Aviso(
                col("direccion"), val("direccion"), "Dirección de más de 160 caracteres: se recorta"
            )
        )
    valores["ciudad"] = v.texto(val("ciudad"))[:80]

    if valores["tipo"] == Cliente.Tipo.PERSONA:
        try:
            valores["fecha_nacimiento"] = v.fecha(val("fecha_nacimiento"))
        except v.ValorInvalido as error:
            avisos.append(Aviso(col("fecha_nacimiento"), val("fecha_nacimiento"), str(error)))
            valores["fecha_nacimiento"] = None
        genero = normalizar(v.texto(val("genero")))
        if genero in GENEROS:
            valores["genero"] = GENEROS[genero]
        else:
            valores["genero"] = ""
            if genero:
                avisos.append(
                    Aviso(col("genero"), val("genero"), "Género desconocido: se deja vacío")
                )
    else:
        valores["fecha_nacimiento"] = None
        valores["genero"] = ""

    categoria = normalizar(v.texto(val("categorias")))
    valores["categoria"] = CATEGORIAS.get(categoria, "")
    for campo in ("alias", "ocupacion", "cuenta_bancaria", "contacto", "direcciones_sec",
                  "telefonos_sec", "celulares_sec"):  # fmt: skip
        if v.texto(val(campo)):
            extra[campo] = v.texto(val(campo))
    if categoria and not valores["categoria"]:
        extra["categorias"] = v.texto(val("categorias"))
    if v.texto(val("correos_sec")):
        extra["correos_sec"] = ", ".join(v.correos(val("correos_sec")))
    try:
        expedicion = v.fecha(val("expedicion_documento"))
    except v.ValorInvalido:
        expedicion = v.texto(val("expedicion_documento"))
    if expedicion:
        extra["expedicion_documento"] = (
            expedicion.strftime("%d/%m/%Y") if isinstance(expedicion, date) else expedicion
        )

    observaciones = v.texto(val("observaciones"))
    lineas = [
        f"{etiqueta}: {extra[campo]}" for campo, etiqueta in A_OBSERVACIONES if campo in extra
    ]
    if lineas and extra_obs:
        bloque = f"{ENCABEZADO_OBSERVACIONES} — " + " · ".join(lineas)
        observaciones = f"{observaciones}\n{bloque}" if observaciones else bloque
    valores["observaciones"] = observaciones

    estado_texto = normalizar(v.texto(val("estado")))
    estado = ESTADOS.get(estado_texto)
    if estado_texto and estado is None:
        avisos.append(
            Aviso(col("estado"), val("estado"), "Estado desconocido: se decide por las pólizas")
        )
    try:
        creado = v.fecha_hora(val("fecha_creacion"))
    except v.ValorInvalido:
        creado = None
    sin_lugar = {col(c): val(c) for c in SIN_LUGAR if c in datos and not v.vacio(val(c))}
    return Mapeo(
        {
            "cliente": valores,
            "datos": DatosCliente(
                valores=valores,
                extra=extra,
                sin_lugar=sin_lugar,
                estado_origen=estado,
                creado=creado,
                clave=clave_principal(tipo_doc, documento or documento_crudo),
            ),
        },
        avisos,
    )


def estado_final(
    estado_origen: str | None, en_vigor: bool, *, tuvo_polizas: bool
) -> tuple[str, str | None]:
    """Estado del cliente (HU-009 RN-2, HU-011 CA-4) y, si se corrige el del origen, el motivo.

    - Con una póliza en vigor es Cliente (un Prospecto pasa a Cliente; un Inactivo no puede
      tener pólizas vigentes).
    - Sin pólizas en vigor manda el estado del origen; sin estado de origen (creado desde las
      pólizas), Inactivo si tuvo pólizas que ya no están en vigor y Prospecto si no tuvo.
    """
    if en_vigor:
        if estado_origen == Cliente.Estado.PROSPECTO:
            return (
                Cliente.Estado.CLIENTE,
                "Prospecto con póliza en vigor: pasa a Cliente (HU-009 RN-2)",
            )
        if estado_origen == Cliente.Estado.INACTIVO:
            return (
                Cliente.Estado.CLIENTE,
                "Inactivo con póliza en vigor: queda como Cliente (HU-011 CA-4)",
            )
        return Cliente.Estado.CLIENTE, None
    if estado_origen:
        return estado_origen, None
    return (Cliente.Estado.INACTIVO if tuvo_polizas else Cliente.Estado.PROSPECTO), None


# --- índice por documento ---------------------------------------------------------------------


class IndiceClientes:
    """Clientes por llave de documento (`valores.claves_documento`)."""

    def __init__(self):
        self._por_clave: dict[str, Cliente] = {}

    def agregar(self, cliente: Cliente) -> None:
        es_nit = cliente.tipo_documento == T.NIT
        for clave in v.claves_documento(cliente.documento, es_nit=es_nit):
            if clave.startswith("nit:") and not es_nit:
                continue
            self._por_clave.setdefault(clave, cliente)

    def buscar(self, documento: str) -> Cliente | None:
        for clave in v.claves_documento(documento):
            if clave in self._por_clave:
                return self._por_clave[clave]
        return None

    @classmethod
    def desde_base(cls) -> "IndiceClientes":
        indice = cls()
        for cliente in Cliente.objects.filter(es_borrador=False).exclude(documento=""):
            indice.agregar(cliente)
        return indice


# --- información que viene de las pólizas -----------------------------------------------------


def documentos_en_vigor(filas_polizas: list[Fila], hoy: date) -> tuple[set[str], set[str]]:
    """Llaves de documento con alguna póliza en vigor y con alguna póliza, según el origen."""
    from .polizas import en_vigor_en_origen

    en_vigor, con_polizas = set(), set()
    for fila in filas_polizas:
        documentos = [
            v.texto(fila.get(*C_TOMADOR_DOCUMENTO)),
            v.texto(fila.get(*COLUMNAS_POLIZA["documento"])),
        ]
        claves = {c for d in documentos if d for c in v.claves_documento(d)}
        con_polizas |= claves
        if en_vigor_en_origen(fila, hoy):
            en_vigor |= claves
    return en_vigor, con_polizas


def completar_documentos(filas_clientes: list[Fila], filas_polizas: list[Fila]) -> dict:
    """Documento para los clientes del listado que no lo traen, tomado de sus pólizas.

    Sólo cuando la póliza tampoco trae la cédula del cliente, su nombre coincide exactamente con
    un único cliente sin documento y todas esas pólizas dan el mismo documento de tomador.
    Devuelve fila de Excel del listado → documento, y en `"ambiguos"` las filas cuyo nombre
    coincide pero con varios documentos (o varios clientes) posibles.
    """
    sin_documento: dict[str, list[Fila]] = defaultdict(list)
    for fila in filas_clientes:
        if not v.texto(fila.get(*COLUMNAS_LISTADO["documento"])):
            nombre = normalizar(
                f"{v.texto(fila.get(*COLUMNAS_LISTADO['nombre']))} "
                f"{v.texto(fila.get(*COLUMNAS_LISTADO['apellidos']))}"
            )
            sin_documento[nombre].append(fila)
    documentos: dict[str, set[str]] = defaultdict(set)
    for fila in filas_polizas:
        if v.texto(fila.get(*COLUMNAS_POLIZA["documento"])):
            continue
        nombre = normalizar(
            f"{v.texto(fila.get(*COLUMNAS_POLIZA['nombre']))} "
            f"{v.texto(fila.get(*COLUMNAS_POLIZA['apellidos']))}"
        )
        tomador = v.texto(fila.get(*C_TOMADOR_DOCUMENTO))
        if nombre in sin_documento and tomador:
            documentos[nombre].add(tomador)
    resultado = {}
    for nombre, filas in sin_documento.items():
        candidatos = documentos.get(nombre, set())
        distintos = {documento_para_buscar(d) for d in candidatos}
        if len(filas) == 1 and len(distintos) == 1:
            resultado[filas[0].numero] = sorted(candidatos)[0]
        elif distintos:
            # Ambiguo: el reporte lo muestra y el tomador se crea desde la póliza.
            for fila in filas:
                resultado.setdefault("ambiguos", []).append((fila, sorted(candidatos)))
    return resultado


# --- importación ------------------------------------------------------------------------------


def _orden(fila: Fila):
    identificador = fila.get("identificador")
    return (0, int(identificador)) if isinstance(identificador, int | float) else (1, fila.numero)


def _identificador(fila: Fila) -> str:
    return v.texto(fila.get("identificador")) or f"fila-{fila.numero}"


CONSERVAR = ("documento", "telefono", "correo", "direccion", "ciudad", "observaciones")
COMPARABLES = (
    "nombres",
    "apellidos",
    "razon_social",
    "tipo_documento",
    "telefono",
    "correo",
    "direccion",
    "fecha_nacimiento",
)


def importar(
    ctx: Contexto, filas_clientes: list[Fila], filas_polizas: list[Fila], hoy: date
) -> None:
    ctx.clientes = IndiceClientes.desde_base()
    ctx.resumen_extra.setdefault("clientes", defaultdict(int))
    en_vigor, con_polizas = documentos_en_vigor(filas_polizas, hoy)
    ctx.resumen_extra["en_vigor"] = en_vigor
    ctx.resumen_extra["con_polizas"] = con_polizas
    completados = completar_documentos(filas_clientes, filas_polizas)
    for fila, candidatos in completados.pop("ambiguos", []):
        ctx.resumen_extra["clientes"]["sin documento y con pólizas de varios documentos"] += 1
        ctx.anotar(
            ENTIDAD,
            fila,
            Aviso(
                fila.columna(*COLUMNAS_LISTADO["documento"]),
                ", ".join(candidatos),
                "Sin documento en el listado y sus pólizas traen documentos distintos: no se "
                "completa (el tomador de cada póliza se crea aparte); revisa cuál es el correcto",
            ),
        )

    grupos: dict[str, list[tuple[Fila, Mapeo]]] = defaultdict(list)
    for fila in sorted(filas_clientes, key=_orden):
        datos = extraer(fila, COLUMNAS_LISTADO)
        if fila.numero in completados:
            datos["documento"] = (completados[fila.numero], datos["documento"][1])
        mapeo = construir(datos)
        ctx.anotar_todos(ENTIDAD, fila, mapeo.avisos)
        if not mapeo.valido:
            ctx.contadores[ENTIDAD].errores += 1
            continue
        if fila.numero in completados:
            ctx.resumen_extra["clientes"]["documento completado desde pólizas"] += 1
            ctx.anotar(
                ENTIDAD,
                fila,
                Aviso(
                    fila.columna(*COLUMNAS_LISTADO["documento"]),
                    completados[fila.numero],
                    "Sin documento en el listado: se toma el del tomador de sus pólizas "
                    "(mismo nombre)",
                ),
            )
        clave = mapeo.valores["datos"].clave or f"id:{_identificador(fila)}"
        grupos[clave].append((fila, mapeo))

    for clave, miembros in grupos.items():
        _importar_grupo(ctx, clave, miembros)


def _fusionar(ctx: Contexto, miembros: list[tuple[Fila, Mapeo]]) -> DatosCliente:
    """La fila de menor IDENTIFICADOR manda; las demás sólo completan campos vacíos."""
    principal_fila, principal = miembros[0]
    datos: DatosCliente = principal.valores["datos"]
    valores = dict(datos.valores)
    for fila, mapeo in miembros[1:]:
        otro: DatosCliente = mapeo.valores["datos"]
        nombre_principal = normalizar(
            f"{valores['nombres']} {valores['apellidos']} {valores['razon_social']}"
        )
        nombre_otro = normalizar(
            f"{otro.valores['nombres']} {otro.valores['apellidos']} {otro.valores['razon_social']}"
        )
        motivo = f"Documento repetido en el listado: se une al IDENTIFICADOR {_identificador(principal_fila)}"  # noqa: E501
        if nombre_principal != nombre_otro:
            motivo += " (con otro nombre: revisa cuál es el correcto)"
        ctx.anotar(
            ENTIDAD, fila, Aviso(fila.columna("numero de documento"), valores["documento"], motivo)
        )
        ctx.resumen_extra["clientes"]["filas duplicadas en el listado"] += 1
        for campo, valor in otro.valores.items():
            if valores.get(campo) in ("", None) and valor not in ("", None):
                valores[campo] = valor
        if datos.estado_origen is None and otro.estado_origen:
            datos.estado_origen = otro.estado_origen
    datos.valores = valores
    return datos


def _importar_grupo(ctx: Contexto, clave: str, miembros: list[tuple[Fila, Mapeo]]) -> None:
    fila, _ = miembros[0]
    datos = _fusionar(ctx, miembros)
    valores = dict(datos.valores)
    cliente = None
    if valores["documento"]:
        cliente = ctx.clientes.buscar(valores["documento"])
    if cliente is None:
        cliente = objeto_de_origen("clientes", _identificador(fila), Cliente)
    cliente = cliente or Cliente()
    claves = v.claves_documento(valores["documento"]) if valores["documento"] else []
    estado, motivo = estado_final(
        datos.estado_origen,
        any(c in ctx.resumen_extra["en_vigor"] for c in claves),
        tuvo_polizas=any(c in ctx.resumen_extra["con_polizas"] for c in claves),
    )
    if motivo:
        ctx.anotar(ENTIDAD, fila, Aviso("ESTADO", datos.estado_origen, motivo, INFO))
        ctx.resumen_extra["clientes"][motivo.split(":")[0]] += 1
    valores["estado"] = estado
    cambios = asignar(cliente, valores, conservar=CONSERVAR)
    if not persistir(ctx, ENTIDAD, fila, cliente, cambios):
        return
    fijar_creado_en(cliente, datos.creado)
    ctx.clientes.agregar(cliente)
    for fila_miembro, mapeo in miembros:
        otro: DatosCliente = mapeo.valores["datos"]
        ctx.contar_sin_lugar(fila_miembro, otro.sin_lugar)
        registrar_origen(
            "clientes",
            _identificador(fila_miembro),
            fila_miembro,
            cliente,
            {**otro.sin_lugar, "_clave": clave},
        )
    ctx.resumen_extra.setdefault("clientes_del_listado", {})[cliente.pk] = valores


# --- partes de la póliza ----------------------------------------------------------------------


def comparar_con_listado(ctx: Contexto, fila: Fila, cliente: Cliente, vistos: set) -> None:
    """Reporta los datos del cliente en la póliza que difieren del listado (gana el listado)."""
    del_listado = ctx.resumen_extra.get("clientes_del_listado", {}).get(cliente.pk)
    if del_listado is None:
        return
    mapeo = construir(extraer(fila, COLUMNAS_POLIZA), extra_obs=False)
    if not mapeo.valido:
        return
    de_poliza = mapeo.valores["cliente"]
    for campo in COMPARABLES:
        a, b = del_listado.get(campo), de_poliza.get(campo)
        if b in ("", None) or (cliente.pk, campo) in vistos:
            continue
        iguales = (normalizar(str(a)) == normalizar(str(b))) if isinstance(b, str) else a == b
        if not iguales:
            vistos.add((cliente.pk, campo))
            ctx.resumen_extra["clientes"][f"conflicto pólizas vs listado: {campo}"] += 1
            ctx.anotar(
                ENTIDAD,
                fila,
                Aviso(campo, b, f"Difiere del listado de clientes («{a}»): gana el listado", INFO),
            )


def parte_de_poliza(ctx: Contexto, fila: Fila, *, asegurado: bool = False) -> Cliente | None:
    """El tomador (o el asegurado) de la fila de póliza; lo crea si no está en ningún archivo."""
    columnas_doc = C_ASEGURADO_DOCUMENTO if asegurado else C_TOMADOR_DOCUMENTO
    columnas_nombre = C_ASEGURADO_NOMBRE if asegurado else C_TOMADOR_NOMBRE
    documento = v.texto(fila.get(*columnas_doc))
    cedula_cliente = v.texto(fila.get(*COLUMNAS_POLIZA["documento"]))
    if not documento and not asegurado:
        documento = cedula_cliente
    if documento:
        cliente = ctx.clientes.buscar(documento)
        if cliente is not None:
            return cliente
    elif asegurado:
        return None
    # No está en el listado: se crea con los datos de la póliza.
    misma_persona = bool(cedula_cliente) and set(v.claves_documento(cedula_cliente)) & set(
        v.claves_documento(documento)
    )
    if misma_persona or not documento:
        datos = extraer(fila, COLUMNAS_POLIZA)
        if documento:
            datos["documento"] = (documento, fila.columna(*columnas_doc))
    else:
        datos = {
            "nombre": (fila.get(*columnas_nombre), fila.columna(*columnas_nombre)),
            "documento": (documento, fila.columna(*columnas_doc)),
            "tipo_documento": (
                "NIT" if v.base_nit(documento) and "-" in documento else "",
                "TIPO DOCUMENTO",
            ),
        }
    mapeo = construir(datos)
    entidad = ENTIDAD
    ctx.anotar_todos(entidad, fila, mapeo.avisos)
    if not mapeo.valido:
        ctx.contadores[entidad].errores += 1
        return None
    info: DatosCliente = mapeo.valores["datos"]
    identificador = f"poliza:{info.clave or _identificador(fila)}"
    cliente = objeto_de_origen("clientes", identificador, Cliente) or Cliente()
    claves = v.claves_documento(info.valores["documento"]) if info.valores["documento"] else []
    estado, _ = estado_final(
        None,
        any(c in ctx.resumen_extra.get("en_vigor", set()) for c in claves),
        tuvo_polizas=True,
    )
    valores = {**info.valores, "estado": estado}
    cambios = asignar(cliente, valores, conservar=CONSERVAR)
    nuevo = cliente._state.adding
    if not persistir(ctx, entidad, fila, cliente, cambios):
        return None
    if nuevo:
        ctx.resumen_extra["clientes"]["creados desde pólizas (no están en el listado)"] += 1
        ctx.anotar(
            entidad,
            fila,
            Aviso(
                fila.columna(*columnas_doc),
                documento,
                "El documento no está en el listado de clientes: se crea desde la póliza",
            ),
        )
    ctx.clientes.agregar(cliente)
    registrar_origen("clientes", identificador, fila, cliente, info.sin_lugar)
    return cliente
