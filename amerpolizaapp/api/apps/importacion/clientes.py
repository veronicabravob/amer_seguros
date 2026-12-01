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
from apps.clientes.duplicados import (
    documento_en_nombre,
    documento_plausible,
    limpiar_nombre,
    nombre_clave,
    solo_digitos,
    un_error_de_digitacion,
)
from apps.clientes.models import (
    LIMITE_OBSERVACIONES,
    Cliente,
    documento_para_buscar,
    recortar_observaciones,
)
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
    nombre = limpiar_nombre(v.texto(val("nombre")))
    apellidos = limpiar_nombre(v.texto(val("apellidos")))
    if (nombre, apellidos) != (v.texto(val("nombre")), v.texto(val("apellidos"))):
        avisos.append(
            Aviso(
                col("nombre"),
                " ".join(p for p in (v.texto(val("nombre")), v.texto(val("apellidos"))) if p),
                "Se quita la puntuación sobrante del nombre (HU-040)",
                INFO,
            )
        )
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
    if len(observaciones) > LIMITE_OBSERVACIONES:
        avisos.append(
            Aviso(
                col("observaciones"),
                val("observaciones"),
                f"Observaciones de más de {LIMITE_OBSERVACIONES} caracteres: se recortan",
            )
        )
    valores["observaciones"] = recortar_observaciones(observaciones)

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
    """Clientes por llave de documento (`valores.claves_documento`) y personas por nombre.

    El índice por nombre (`nombre_clave`) sólo tiene personas naturales: sirve para reconocer al
    tomador de una póliza cuyo documento no está (HU-040); nunca se usa con empresas ni NIT.
    """

    def __init__(self):
        self._por_clave: dict[str, Cliente] = {}
        self._por_nombre: dict[str, dict[int, Cliente]] = defaultdict(dict)

    def agregar(self, cliente: Cliente) -> None:
        self.alias(cliente.documento, cliente)
        if cliente.tipo == Cliente.Tipo.PERSONA:
            clave = nombre_clave(cliente.nombres, cliente.apellidos)
            if clave:
                self._por_nombre[clave][cliente.pk] = cliente

    def alias(self, documento: str, cliente: Cliente) -> None:
        """Indexa `documento` como del `cliente` (el suyo o uno que se unió a él)."""
        es_nit = cliente.tipo_documento == T.NIT
        for clave in v.claves_documento(documento, es_nit=es_nit):
            if clave.startswith("nit:") and not es_nit:
                continue
            self._por_clave.setdefault(clave, cliente)

    def buscar(self, documento: str) -> Cliente | None:
        for clave in v.claves_documento(documento):
            if clave in self._por_clave:
                return self._por_clave[clave]
        return None

    def por_nombre(self, clave: str) -> list[Cliente]:
        return list(self._por_nombre.get(clave, {}).values())

    @classmethod
    def desde_base(cls) -> "IndiceClientes":
        indice = cls()
        for cliente in Cliente.objects.filter(es_borrador=False):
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
            nombre = nombre_clave(
                v.texto(fila.get(*COLUMNAS_LISTADO["nombre"])),
                v.texto(fila.get(*COLUMNAS_LISTADO["apellidos"])),
            )
            sin_documento[nombre].append(fila)
    documentos: dict[str, set[str]] = defaultdict(set)
    for fila in filas_polizas:
        if v.texto(fila.get(*COLUMNAS_POLIZA["documento"])):
            continue
        nombre = nombre_clave(
            v.texto(fila.get(*COLUMNAS_POLIZA["nombre"])),
            v.texto(fila.get(*COLUMNAS_POLIZA["apellidos"])),
        )
        tomador = v.texto(fila.get(*C_TOMADOR_DOCUMENTO))
        if nombre in sin_documento and tomador:
            documentos[nombre].add(tomador)
    resultado: dict = {}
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

    ctx.resumen_extra["documentos_por_nombre"] = documentos_por_nombre(filas_polizas)
    _unir_en_el_listado(ctx, grupos)
    for clave, miembros in grupos.items():
        _importar_grupo(ctx, clave, miembros)


# --- duplicados por nombre (HU-040) -----------------------------------------------------------


def _nombre_y_documento(fila: Fila, columnas_nombre: tuple, columnas_doc: tuple):
    return nombre_clave(v.texto(fila.get(*columnas_nombre))), v.texto(fila.get(*columnas_doc))


def documentos_por_nombre(filas_polizas: list[Fila]) -> dict[str, set[str]]:
    """Nombre de persona (`nombre_clave`) → documentos plausibles con que aparece en las pólizas.

    Cuenta el tomador, el asegurado y, si la fila no trae la cédula del cliente, también los
    nombres del cliente con el documento del tomador. Sirve para completar el documento de un
    cliente sin documento sólo cuando todas sus pólizas dan el mismo (regla a).
    """
    resultado: dict[str, set[str]] = defaultdict(set)
    for fila in filas_polizas:
        cedula = v.texto(fila.get(*COLUMNAS_POLIZA["documento"]))
        tomador_nombre, tomador_doc = _nombre_y_documento(
            fila, C_TOMADOR_NOMBRE, C_TOMADOR_DOCUMENTO
        )
        pares = [
            (tomador_nombre, tomador_doc or cedula),
            _nombre_y_documento(fila, C_ASEGURADO_NOMBRE, C_ASEGURADO_DOCUMENTO),
        ]
        cliente_nombre = nombre_clave(
            v.texto(fila.get(*COLUMNAS_POLIZA["nombre"])),
            v.texto(fila.get(*COLUMNAS_POLIZA["apellidos"])),
        )
        pares.append((cliente_nombre, cedula or tomador_doc))
        for nombre, documento in pares:
            if nombre and documento_plausible(documento):
                resultado[nombre].add(documento_para_buscar(documento))
    return resultado


IDENTIDAD = ("tipo", "tipo_documento", "documento", "nombres", "apellidos", "razon_social")


def _nombre_de(valores: dict) -> str:
    return nombre_clave(valores["nombres"], valores["apellidos"], valores["razon_social"])


def _plausible(valores: dict) -> bool:
    return documento_plausible(valores["documento"], [valores["telefono"]])


def _motivo_para_unir(origen: dict, destino: dict) -> str | None:
    """Por qué la fila `origen` del listado es el mismo cliente que `destino` (de igual nombre),
    o `None` si no hay evidencia suficiente (HU-040)."""
    if not destino["documento"]:
        return None
    nit = T.NIT
    if origen["documento"]:
        if origen["tipo_documento"] == nit and destino["tipo_documento"] == nit:
            mal_escrito = not v.base_nit(origen["documento"]) and v.base_nit(destino["documento"])
            mismo = solo_digitos(origen["documento"])[:9] == solo_digitos(destino["documento"])[:9]
            if mal_escrito and mismo:
                return "mismo NIT mal escrito"
            return None
        persona = Cliente.Tipo.PERSONA
        if origen["tipo"] == persona == destino["tipo"]:
            if not _plausible(origen) and _plausible(destino):
                return "el documento no es una cédula válida (¿es el teléfono?) (regla b)"
        return None
    en_nombre = documento_en_nombre(origen["nombres"], origen["apellidos"], origen["razon_social"])
    if en_nombre and set(v.claves_documento(en_nombre)) & set(
        v.claves_documento(destino["documento"], es_nit=destino["tipo_documento"] == nit)
    ):
        return "no tiene documento y su nombre trae el documento del otro"
    if origen["tipo"] == Cliente.Tipo.PERSONA == destino["tipo"]:
        return "no tiene documento (regla a)"
    return None


def _unir_en_el_listado(ctx: Contexto, grupos: dict) -> None:
    """Une al cliente del listado que es el mismo que **el único** otro de igual nombre: sin
    documento, con un «documento» que no es una cédula (p. ej. su celular), con el documento
    escrito en el nombre o con el mismo NIT mal escrito (HU-040). Dos homónimos con documentos
    válidos distintos nunca se unen."""
    por_nombre: dict[str, list[str]] = defaultdict(list)
    for clave, miembros in grupos.items():
        por_nombre[_nombre_de(miembros[0][1].valores["cliente"])].append(clave)
    unidos = ctx.resumen_extra.setdefault("unidos_por_nombre", set())
    destinos: set[str] = set()
    for clave in list(grupos):
        if clave in destinos:
            continue
        valores = grupos[clave][0][1].valores["cliente"]
        otros = [k for k in por_nombre[_nombre_de(valores)] if k != clave]
        if len(otros) != 1 or otros[0] not in grupos:
            continue
        destino = grupos[otros[0]]
        datos_destino = destino[0][1].valores["cliente"]
        motivo = _motivo_para_unir(valores, datos_destino)
        if motivo is None:
            continue
        destinos.add(otros[0])
        for fila, mapeo in grupos.pop(clave):
            unidos.add((fila.archivo, fila.numero))
            ctx.resumen_extra["clientes"]["filas del listado unidas por nombre"] += 1
            ctx.anotar(
                ENTIDAD,
                fila,
                Aviso(
                    fila.columna(*COLUMNAS_LISTADO["documento"]),
                    valores["documento"],
                    f"Mismo nombre que el único otro cliente del listado (IDENTIFICADOR "
                    f"{_identificador(destino[0][0])}, documento {datos_destino['documento']}) y "
                    f"{motivo}: se une a él (HU-040)",
                ),
            )
            destino.append((fila, mapeo))


def _respetar_unificado(ctx: Contexto, fila: Fila, cliente: Cliente, valores: dict) -> dict:
    """La fila ya fue a parar a `cliente`, pero éste es de otro tipo, tiene otro documento o ya
    se escribió en esta corrida: es un registro que se unificó (`unificar_clientes`, HU-040) y la
    fila sólo completa lo que le falte, sin cambiarle el tipo, el documento ni el nombre."""
    propio = set(v.claves_documento(cliente.documento))
    del_origen = set(v.claves_documento(valores["documento"]))
    ya_escrito = cliente.pk in ctx.resumen_extra.get("clientes_del_listado", {})
    compatible = not propio or not del_origen or propio & del_origen
    if not ya_escrito and valores["tipo"] == cliente.tipo and compatible:
        return valores
    ctx.resumen_extra["clientes"]["filas de clientes ya unificados"] += 1
    ctx.anotar(
        ENTIDAD,
        fila,
        Aviso(
            "documento",
            valores["documento"],
            f"La fila es del cliente #{cliente.pk} ({cliente.documento or 'sin documento'}), con "
            "el que se unificó: sólo completa los datos que le falten",
            INFO,
        ),
    )
    conservar = set(IDENTIDAD)
    if not cliente.es_persona:
        conservar |= set(Cliente.CAMPOS_PERSONA)
    return {
        campo: getattr(cliente, campo)
        if campo in conservar or getattr(cliente, campo) not in ("", None)
        else valor
        for campo, valor in valores.items()
    }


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
        if (fila.archivo, fila.numero) not in ctx.resumen_extra.get("unidos_por_nombre", ()):
            ctx.anotar(
                ENTIDAD,
                fila,
                Aviso(fila.columna("numero de documento"), valores["documento"], motivo),
            )
            ctx.resumen_extra["clientes"]["filas duplicadas en el listado"] += 1
        omitir = set(IDENTIDAD)
        if valores["tipo"] != Cliente.Tipo.PERSONA:
            omitir |= set(Cliente.CAMPOS_PERSONA)
        for campo, valor in otro.valores.items():
            if campo in omitir:
                continue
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
        if cliente is not None:
            valores = _respetar_unificado(ctx, fila, cliente, valores)
    cliente = cliente or Cliente()
    documentos = {m.valores["datos"].valores["documento"] for _, m in miembros} - {""}
    claves = [c for d in documentos for c in v.claves_documento(d)]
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
    for documento in documentos:
        ctx.clientes.alias(documento, cliente)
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
    cliente = reconocer_por_nombre(ctx, fila, documento, asegurado=asegurado)
    if cliente is not None:
        return cliente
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
    if not cliente._state.adding:
        valores = _respetar_unificado(ctx, fila, cliente, valores)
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


# --- tomador reconocido por su nombre (HU-040) ------------------------------------------------

REGLA_SIN_DOCUMENTO = "a"
REGLA_DOCUMENTO_NO_VALIDO = "b"
REGLA_ERROR_DE_DIGITACION = "c"
REGLAS = {
    REGLA_SIN_DOCUMENTO: "el cliente no tiene documento",
    REGLA_DOCUMENTO_NO_VALIDO: "uno de los documentos no es una cédula válida (¿es el teléfono?)",
    REGLA_ERROR_DE_DIGITACION: "los documentos difieren en un dígito o dos vecinos intercambiados",
}


def _parece_nit(fila: Fila, documento: str, *, asegurado: bool) -> bool:
    """Empresas y NIT nunca se reconocen por nombre."""
    if v.base_nit(documento) and "-" in documento:
        return True
    if asegurado:
        return False
    cedula = v.texto(fila.get(*COLUMNAS_POLIZA["documento"]))
    tipo = normalizar(v.texto(fila.get(*COLUMNAS_POLIZA["tipo_documento"])))
    es_la_cedula = not documento or bool(
        set(v.claves_documento(cedula)) & set(v.claves_documento(documento))
    )
    return es_la_cedula and TIPOS_DOCUMENTO.get(tipo) == T.NIT


def reconocer_por_nombre(
    ctx: Contexto, fila: Fila, documento: str, *, asegurado: bool = False
) -> Cliente | None:
    """El tomador (o asegurado) cuyo documento no está, reconocido por su nombre (HU-040).

    Sólo personas naturales y sólo si el nombre limpio (el del tomador o, si la fila no trae la
    cédula del cliente, también el del cliente) es el de **un único** cliente, y además:

    - (a) ese cliente no tiene documento: se le completa sólo si en las pólizas su nombre aparece
      con un único documento; si no, queda sin documento y se reporta;
    - (b) el documento de la póliza (o el del cliente) no es una cédula plausible, p. ej. es el
      teléfono;
    - (c) los dos documentos difieren en un dígito o en dos dígitos vecinos intercambiados.

    Dos personas con el mismo nombre y documentos válidos distintos no se unen: se reporta y la
    póliza crea su propio cliente. Cada reconocimiento queda como aviso en el reporte.
    """
    if _parece_nit(fila, documento, asegurado=asegurado):
        return None
    columnas_nombre = C_ASEGURADO_NOMBRE if asegurado else C_TOMADOR_NOMBRE
    columnas_doc = C_ASEGURADO_DOCUMENTO if asegurado else C_TOMADOR_DOCUMENTO
    nombres = {nombre_clave(v.texto(fila.get(*columnas_nombre)))}
    if not asegurado and not v.texto(fila.get(*COLUMNAS_POLIZA["documento"])):
        nombres.add(
            nombre_clave(
                v.texto(fila.get(*COLUMNAS_POLIZA["nombre"])),
                v.texto(fila.get(*COLUMNAS_POLIZA["apellidos"])),
            )
        )
    nombres.discard("")
    candidatos = {c.pk: c for n in nombres for c in ctx.clientes.por_nombre(n)}
    if len(candidatos) > 1:
        ctx.resumen_extra["clientes"]["nombre de varios clientes: no se reconoce"] += 1
        ctx.anotar(
            ENTIDAD,
            fila,
            Aviso(
                fila.columna(*columnas_nombre),
                fila.get(*columnas_nombre),
                f"El nombre es el de {len(candidatos)} clientes "
                f"(#{', #'.join(str(pk) for pk in sorted(candidatos))}): no se reconoce por "
                "nombre",
                INFO,
            ),
        )
    if len(candidatos) != 1:
        return None
    cliente = next(iter(candidatos.values()))
    de_la_fila = [
        v.texto(fila.get(*COLUMNAS_POLIZA["telefono"])),
        v.texto(fila.get(*COLUMNAS_POLIZA["celular"])),
    ]
    if not cliente.documento:
        regla = REGLA_SIN_DOCUMENTO
    elif not documento_plausible(documento, [cliente.telefono, *de_la_fila]) or (
        not documento_plausible(cliente.documento, [cliente.telefono])
    ):
        regla = REGLA_DOCUMENTO_NO_VALIDO
    elif un_error_de_digitacion(documento, cliente.documento):
        regla = REGLA_ERROR_DE_DIGITACION
    else:
        ctx.resumen_extra["clientes"]["mismo nombre y otro documento válido: no se une"] += 1
        ctx.anotar(
            ENTIDAD,
            fila,
            Aviso(
                fila.columna(*columnas_doc),
                documento,
                f"Mismo nombre que el cliente #{cliente.pk} pero con otro documento válido "
                f"({cliente.documento}): no se une (revisa si es la misma persona)",
                INFO,
            ),
        )
        return None
    propio = solo_digitos(cliente.telefono)[-10:]
    mismo_telefono = len(propio) >= 7 and any(solo_digitos(t)[-10:] == propio for t in de_la_fila)
    ctx.resumen_extra["clientes"][f"reconocidos por nombre (regla {regla})"] += 1
    ctx.anotar(
        ENTIDAD,
        fila,
        Aviso(
            fila.columna(*columnas_nombre),
            f"{v.texto(fila.get(*columnas_nombre))} · {documento or 'sin documento'}",
            f"El documento no está pero el nombre es el del cliente #{cliente.pk} "
            f"({cliente.documento or 'sin documento'}"
            f"{', mismo teléfono' if mismo_telefono else ''}) y {REGLAS[regla]}: se usa ese "
            f"cliente (HU-040 regla {regla})",
        ),
    )
    if regla == REGLA_SIN_DOCUMENTO:
        _completar_documento(ctx, fila, cliente, documento, nombres)
    return cliente


def _completar_documento(
    ctx: Contexto, fila: Fila, cliente: Cliente, documento: str, nombres: set[str]
) -> None:
    """Regla a: el documento del cliente sin documento, si todas sus pólizas dan el mismo."""
    if not documento_plausible(documento):
        return
    vistos = ctx.resumen_extra.get("documentos_por_nombre", {})
    distintos = {documento_para_buscar(documento)}.union(*(vistos.get(n, set()) for n in nombres))
    if len(distintos) != 1:
        ctx.resumen_extra["clientes"]["sin documento y pólizas con varios: no se completa"] += 1
        ctx.anotar(
            ENTIDAD,
            fila,
            Aviso(
                "documento",
                ", ".join(sorted(distintos)),
                f"El cliente #{cliente.pk} no tiene documento y sus pólizas traen varios "
                "distintos: no se completa (confirma cuál es y fíjalo en la ficha o con "
                "unificar_clientes --documento)",
            ),
        )
        return
    guardado, aviso = documento_app(cliente.tipo_documento or T.CC, documento)
    if aviso:
        return
    cliente.documento = guardado
    if persistir(ctx, ENTIDAD, fila, cliente, ["documento"]):
        ctx.clientes.agregar(cliente)
        ctx.resumen_extra["clientes"]["documento completado desde pólizas"] += 1
        ctx.anotar(
            ENTIDAD,
            fila,
            Aviso(
                "documento",
                guardado,
                f"El cliente #{cliente.pk} no tenía documento: se toma el de sus pólizas "
                "(todas dan el mismo)",
            ),
        )
