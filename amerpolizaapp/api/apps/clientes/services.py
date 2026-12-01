"""Lógica de negocio de los clientes (HU-008..011).

Puntos de extensión para pólizas (design D3 de hu-008)
-----------------------------------------------------
Todo lo que depende de las pólizas pasa por las funciones de la sección "pólizas del cliente"
(pólizas donde el cliente es tomador **o** asegurado). Desde HU-012 (design D6) consultan el
modelo `apps.polizas.models.Poliza` (sólo el modelo: los servicios de pólizas importan este
módulo, no al revés).
"""

import math
from dataclasses import dataclass
from datetime import date

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Count, IntegerField, OuterRef, Q, QuerySet, Subquery, Value
from django.db.models.functions import Coalesce
from django.utils import timezone

from apps.core.busqueda import buscar, normalizar
from apps.core.excepciones import ReglaDeNegocio
from apps.core.filtros import aplicar, como_lista, total_de
from apps.core.models import Bitacora
from apps.core.services import guardar, registrar_evento
from apps.polizas.models import Poliza

from .documentos import MENSAJE_OBLIGATORIO, normalizar_documento
from .duplicados import nombre_clave, solo_digitos, un_error_de_digitacion
from .models import Cliente, documento_para_buscar

TAM_PAGINA = 25
TAM_MAXIMO = 100


# --- pólizas del cliente (puntos de extensión) ---------------------------------------------


def contar_polizas(cliente: Cliente) -> int:
    """Pólizas asociadas al cliente (tomador o asegurado), en cualquier estado."""
    return Poliza.objects.de_cliente(cliente).count()


def anotar_conteo_polizas(queryset: QuerySet) -> QuerySet:
    """Anota `polizas` en cada cliente en la misma consulta (RN-1 de HU-008, sin N+1).

    Subconsulta y no `Count` con JOIN: una póliza donde el cliente es tomador y asegurado a la
    vez cuenta una sola vez.
    """
    conteo = (
        Poliza.objects.filter(Q(cliente=OuterRef("pk")) | Q(asegurado=OuterRef("pk")))
        .order_by()
        .annotate(uno=Value(1))
        .values("uno")
        .annotate(total=Count("pk"))
        .values("total")
    )
    return queryset.annotate(
        polizas=Coalesce(Subquery(conteo, output_field=IntegerField()), Value(0))
    )


# --- consultas ------------------------------------------------------------------------------


def _agencia() -> QuerySet:
    """Todos los registros de la agencia, borradores incluidos.

    Único punto donde se filtrará por agencia (design hu-008).
    """
    return Cliente.objects.all()


def _base() -> QuerySet:
    """Clientes de la agencia sin borradores (HU-009 CA-6): listado, contadores y selectores."""
    return _agencia().filter(es_borrador=False)


def clientes_visibles(usuario=None) -> QuerySet:
    """Clientes que el usuario puede consultar: todos los registrados (sin borradores).

    Es el alcance de las acciones masivas y la exportación (HU-024, HU-025); como en pólizas,
    hoy todo perfil ve los de todas las sedes.
    """
    return _base()


def clientes_seleccionables() -> QuerySet:
    """Clientes que pueden elegirse al crear una póliza: todos menos los inactivos (RN-3)."""
    return _base().exclude(estado=Cliente.Estado.INACTIVO)


def _buscar_texto(queryset: QuerySet, q: str | None) -> QuerySet:
    """CA-3: nombre, correo o documento; en el documento se ignoran puntos y guion.

    HU-043 D4: también el documento del representante legal (no su nombre).
    """
    if not normalizar(q):
        return queryset
    por_texto = buscar(
        queryset,
        q,
        "nombre_normalizado",
        "correo",
        "documento_normalizado",
        "representante_documento_normalizado",
    )
    digitos = documento_para_buscar(q)
    if digitos:
        por_texto = por_texto | queryset.filter(
            Q(documento_normalizado__contains=digitos)
            | Q(representante_documento_normalizado__contains=digitos)
        )
    return por_texto


@dataclass
class Filtros:
    """HU-047: estado, tipo y ciudad admiten un valor o una lista; `_excluir` excluye."""

    q: str | None = None
    estado: list[str] | str | None = None
    tipo: list[str] | str | None = None
    tipo_excluir: list[str] | str | None = None
    ciudad: list[str] | str | None = None
    ciudad_excluir: list[str] | str | None = None
    seleccionables: bool = False


@dataclass
class Pagina:
    resultados: list
    total: int
    total_agencia: int
    pagina: int
    tam: int
    paginas: int
    conteos: dict
    ciudades: list


def _filtrar_sin_estado(filtros: Filtros) -> QuerySet:
    clientes = clientes_seleccionables() if filtros.seleccionables else _base()
    clientes = _buscar_texto(clientes, filtros.q)
    clientes = aplicar(clientes, "tipo", filtros.tipo, filtros.tipo_excluir)
    # La ciudad se compara normalizada (sin tildes ni mayúsculas), con su índice.
    return aplicar(
        clientes,
        "ciudad_normalizada",
        [c for c in como_lista(filtros.ciudad) if normalizar(c)],
        [c for c in como_lista(filtros.ciudad_excluir) if normalizar(c)],
        transformar=normalizar,
    )


def contar_por_estado(queryset: QuerySet) -> dict:
    """Contadores de los chips en una sola consulta agregada."""
    agregados = {"todos": Count("pk")}
    for estado in Cliente.Estado.values:
        agregados[estado] = Count("pk", filter=Q(estado=estado))
    return queryset.order_by().aggregate(**agregados)


def ciudades_registradas() -> list[str]:
    """Ciudades distintas de los clientes (una por ciudad normalizada), para el selector."""
    # De las variantes de una misma ciudad ("Bogotá", "bogota") se muestra la menor por punto de
    # código (las mayúsculas primero). Se elige en Python y no con `ORDER BY ciudad`, porque ese
    # orden depende de la intercalación de la base: en SQLite y en PostgreSQL con `C` es binario,
    # pero con `es_CO.UTF-8` las minúsculas van antes.
    vistas: dict[str, str] = {}
    for ciudad, normalizada in (
        _base()
        .exclude(ciudad_normalizada="")
        .order_by()
        .values_list("ciudad", "ciudad_normalizada")
        .distinct()
    ):
        vistas[normalizada] = min(vistas.get(normalizada, ciudad), ciudad)
    return sorted(vistas.values(), key=normalizar)


def clientes_filtrados(filtros: Filtros) -> QuerySet:
    """Todos los clientes del filtro (todas las páginas), en el orden del listado (HU-025 CA-1)."""
    clientes = aplicar(_filtrar_sin_estado(filtros), "estado", filtros.estado)
    return clientes.order_by("-creado_en", "-id")


def listar_clientes(filtros: Filtros, pagina: int = 1, tam: int = TAM_PAGINA) -> Pagina:
    """Listado paginado del lado del servidor (HU-008, design D2)."""
    tam = max(1, min(tam, TAM_MAXIMO))
    sin_estado = _filtrar_sin_estado(filtros)
    conteos = contar_por_estado(sin_estado)
    filtrados = aplicar(sin_estado, "estado", filtros.estado)
    total = total_de(conteos, filtros.estado, filtrados, "todos")
    paginas = max(1, math.ceil(total / tam))
    pagina = max(1, min(pagina, paginas))
    inicio = (pagina - 1) * tam
    resultados = list(
        anotar_conteo_polizas(filtrados).order_by("-creado_en", "-id")[inicio : inicio + tam]
    )
    return Pagina(
        resultados=resultados,
        total=total,
        total_agencia=_base().count(),
        pagina=pagina,
        tam=tam,
        paginas=paginas,
        conteos=conteos,
        ciudades=ciudades_registradas(),
    )


# --- alta (HU-009) --------------------------------------------------------------------------

MENSAJE_DOCUMENTO_DUPLICADO = "Ya existe un cliente con este documento"
MENSAJE_TIPO_DOCUMENTO = "Tipo de documento no válido para este tipo de cliente"

# Tipos de documento válidos por tipo de cliente (design D2 de hu-009).
TIPOS_DOCUMENTO_POR_TIPO = {
    Cliente.Tipo.PERSONA: ("C.C.", "C.E.", "NIT", "Pasaporte"),
    Cliente.Tipo.EMPRESA: ("NIT",),
    Cliente.Tipo.CONSORCIO: ("NIT",),
}

# Mínimos para registrar un cliente (design D3 de hu-009). Un borrador no los exige.
MINIMOS_PERSONA = ("documento", "nombres", "apellidos", "telefono")
MINIMOS_EMPRESA = ("documento", "razon_social", "telefono")

# Campos que el formulario puede escribir. `tipo`, `estado`, `es_borrador` y la fecha y el
# usuario de la autorización los fija el servicio, nunca la entrada.
CAMPOS_EDITABLES = (
    "tipo_documento",
    "documento",
    "nombres",
    "apellidos",
    "razon_social",
    "fecha_nacimiento",
    "genero",
    "estado_civil",
    "correo",
    "telefono",
    "direccion",
    "pais",
    "departamento",
    "ciudad",
    "categoria",
    "referido_por",
    "ingreso_mensual",
    "patrimonio",
    "casa_propia",
    "tiene_hijos",
    "vehiculo_propio",
    "observaciones",
    *Cliente.CAMPOS_REPRESENTANTE,
    "autoriza_datos",
    *Cliente.PREFERENCIAS,
)

_ANULABLES = (
    "ingreso_mensual",
    "patrimonio",
    "fecha_nacimiento",
    "representante_fecha_nacimiento",
)

_VACIOS_PERSONA = {
    "nombres": "",
    "apellidos": "",
    "fecha_nacimiento": None,
    "genero": "",
    "estado_civil": "",
    "tiene_hijos": False,
}

# HU-043 D3: una persona natural nunca guarda representante legal.
_VACIOS_REPRESENTANTE = {
    "representante_nombre": "",
    "representante_tipo_documento": "",
    "representante_documento": "",
    "representante_fecha_nacimiento": None,
}

# HU-043 D2: el representante es una persona natural (sin NIT) y mayor de edad.
TIPOS_DOCUMENTO_REPRESENTANTE = ("C.C.", "C.E.", "Pasaporte")
EDAD_MINIMA_REPRESENTANTE = 18
MENSAJE_REPRESENTANTE_TIPO = "El representante legal se identifica con C.C., C.E. o pasaporte"
MENSAJE_REPRESENTANTE_NOMBRE = "Escribe el nombre del representante legal"
MENSAJE_FECHA_FUTURA = "La fecha de nacimiento no puede ser futura"
MENSAJE_MENOR_DE_EDAD = "El representante legal debe ser mayor de edad"


def _tipo_documento_por_defecto(tipo: str) -> str:
    return "C.C." if tipo == Cliente.Tipo.PERSONA else "NIT"


def documento_disponible(tipo_documento: str, documento: str, excluir_id=None) -> bool:
    """¿Nadie más de la agencia (borradores incluidos) usa este documento? (RN-1)."""
    normalizado = documento_para_buscar(documento)
    if not normalizado:
        return True
    usados = _agencia().filter(tipo_documento=tipo_documento, documento_normalizado=normalizado)
    if excluir_id is not None:
        usados = usados.exclude(pk=excluir_id)
    return not usados.exists()


def validar_documento(tipo_documento: str, documento: str, excluir_id=None) -> dict:
    """Consulta de disponibilidad para la pantalla (design D2). No lanza errores."""
    if tipo_documento not in Cliente.TipoDocumento.values:
        return {
            "disponible": False,
            "documento": documento or "",
            "mensaje": MENSAJE_TIPO_DOCUMENTO,
        }
    try:
        normalizado = normalizar_documento(tipo_documento, documento)
    except ValidationError as error:
        return {"disponible": False, "documento": documento or "", "mensaje": error.messages[0]}
    if not documento_disponible(tipo_documento, normalizado, excluir_id):
        return {
            "disponible": False,
            "documento": normalizado,
            "mensaje": MENSAJE_DOCUMENTO_DUPLICADO,
        }
    return {"disponible": True, "documento": normalizado, "mensaje": ""}


# --- HU-040: posibles duplicados ----------------------------------------------------------

LIMITE_DUPLICADOS = 10
# Un teléfono o correo que comparten más clientes es de la agencia o genérico: no es evidencia.
MAXIMO_COMPARTIDO = 3
MOTIVO_NOMBRE = "Mismo nombre"
MOTIVO_TELEFONO = "Mismo teléfono"
MOTIVO_CORREO = "Mismo correo"
MOTIVO_DOCUMENTO = "Mismo número de documento"
MOTIVO_OTRO_TIPO = "Mismo número de documento con otro tipo ({tipo})"
MOTIVO_DIGITACION = "Documento casi igual (un dígito distinto o dos intercambiados)"


def posibles_duplicados(
    *,
    nombres: str = "",
    apellidos: str = "",
    razon_social: str = "",
    tipo_documento: str = "",
    documento: str = "",
    telefono: str = "",
    correo: str = "",
    excluir_id: int | None = None,
    limite: int = LIMITE_DUPLICADOS,
) -> list[dict]:
    """Clientes registrados que podrían ser el que se está creando o editando (HU-040).

    Coinciden por nombre (limpio, sin mayúsculas, acentos ni puntuación; al menos dos palabras),
    por teléfono o correo (si no los comparten más de `MAXIMO_COMPARTIDO` clientes), por número
    de documento con cualquier tipo, o por un documento casi igual con el mismo nombre. Es sólo
    un aviso para la pantalla: el alta sigue siendo posible.
    """
    clave = nombre_clave(nombres, apellidos, razon_social)
    if len(clave.split()) < 2:
        clave = ""
    tel = solo_digitos(telefono)[-10:]
    tel = tel if len(tel) >= 7 else ""
    correo = (correo or "").strip().lower()
    doc = documento_para_buscar(documento)
    if not (clave or tel or correo or doc):
        return []
    candidatos = _base()
    if excluir_id is not None:
        candidatos = candidatos.exclude(pk=excluir_id)
    filas = list(
        candidatos.only(
            "id", "tipo", "nombres", "apellidos", "razon_social", "nombre", "tipo_documento",
            "documento", "documento_normalizado", "telefono", "correo", "estado",
        )
    )  # fmt: skip

    def telefono_de(c):
        numero = solo_digitos(c.telefono)[-10:]
        return numero if len(numero) >= 7 else ""

    usos_tel = sum(1 for c in filas if tel and telefono_de(c) == tel)
    usos_correo = sum(1 for c in filas if correo and c.correo == correo)
    resultado = []
    for c in filas:
        motivos = []
        mismo_nombre = bool(clave) and nombre_clave(c.nombres, c.apellidos, c.razon_social) == clave
        if mismo_nombre:
            motivos.append(MOTIVO_NOMBRE)
        if tel and telefono_de(c) == tel and usos_tel <= MAXIMO_COMPARTIDO:
            motivos.append(MOTIVO_TELEFONO)
        if correo and c.correo == correo and usos_correo <= MAXIMO_COMPARTIDO:
            motivos.append(MOTIVO_CORREO)
        if doc and c.documento_normalizado == doc:
            if tipo_documento and c.tipo_documento != tipo_documento:
                motivos.append(MOTIVO_OTRO_TIPO.format(tipo=c.tipo_documento))
            else:
                motivos.append(MOTIVO_DOCUMENTO)
        elif mismo_nombre and doc and un_error_de_digitacion(doc, c.documento_normalizado):
            motivos.append(MOTIVO_DIGITACION)
        if motivos:
            resultado.append(
                {
                    "id": c.pk,
                    "nombre": c.nombre,
                    "tipo": c.tipo,
                    "tipo_documento": c.tipo_documento,
                    "documento": c.documento,
                    "telefono": c.telefono,
                    "correo": c.correo,
                    "estado": c.estado,
                    "motivos": motivos,
                }
            )
    resultado.sort(key=lambda r: (-len(r["motivos"]), r["nombre"]))
    return resultado[:limite]


def _aplicar_datos(usuario, cliente: Cliente, datos: dict) -> None:
    """Copia la entrada al cliente aplicando las reglas de tipo y de autorización."""
    autorizaba = cliente.autoriza_datos
    for campo in CAMPOS_EDITABLES:
        if campo not in datos:
            continue
        valor = datos[campo]
        if campo in _ANULABLES:
            valor = None if valor in ("", None) else valor
        elif isinstance(valor, str):
            valor = valor.strip()
        elif valor is None:
            valor = ""
        setattr(cliente, campo, valor)
    if not cliente.tipo_documento:
        cliente.tipo_documento = _tipo_documento_por_defecto(cliente.tipo)
    if not cliente.es_persona:
        # Empresa y consorcio: sin campos de persona natural (design D1).
        for campo, vacio in _VACIOS_PERSONA.items():
            setattr(cliente, campo, vacio)
    else:
        # HU-043 D3: persona natural sin representante legal.
        for campo, vacio in _VACIOS_REPRESENTANTE.items():
            setattr(cliente, campo, vacio)
    # HU-043 D1: el tipo de documento del representante sólo acompaña a un número.
    if not cliente.representante_documento:
        cliente.representante_tipo_documento = ""
    elif not cliente.representante_tipo_documento:
        cliente.representante_tipo_documento = "C.C."
    # CA-5: la marca guarda cuándo y quién la registró; al quitarla se limpian.
    if cliente.autoriza_datos and not autorizaba:
        cliente.autoriza_datos_en = timezone.now()
        cliente.autoriza_datos_por = usuario
    elif not cliente.autoriza_datos:
        cliente.autoriza_datos_en = None
        cliente.autoriza_datos_por = None


def cumple_anios(nacimiento: date, edad: int, dia: date) -> bool:
    """¿Quien nació en `nacimiento` tiene `edad` años cumplidos en `dia`? (29-feb → 1-mar)."""
    return (dia.year - nacimiento.year, dia.month, dia.day) >= (
        edad,
        nacimiento.month,
        nacimiento.day,
    )


def errores_representante(cliente: Cliente, *, exigir_nombre: bool) -> dict[str, list[str]]:
    """Validaciones del representante legal (HU-043 D2). Normaliza su documento."""
    errores: dict[str, list[str]] = {}
    if cliente.es_persona:
        return errores
    if cliente.representante_documento:
        tipo = cliente.representante_tipo_documento
        if tipo not in TIPOS_DOCUMENTO_REPRESENTANTE:
            errores["representante_tipo_documento"] = [MENSAJE_REPRESENTANTE_TIPO]
        else:
            try:
                cliente.representante_documento = normalizar_documento(
                    tipo, cliente.representante_documento
                )
            except ValidationError as error:
                errores["representante_documento"] = error.messages
    nacimiento = cliente.representante_fecha_nacimiento
    if nacimiento is not None:
        hoy = timezone.localdate()
        if nacimiento > hoy:
            errores["representante_fecha_nacimiento"] = [MENSAJE_FECHA_FUTURA]
        elif not cumple_anios(nacimiento, EDAD_MINIMA_REPRESENTANTE, hoy):
            errores["representante_fecha_nacimiento"] = [MENSAJE_MENOR_DE_EDAD]
    if (
        exigir_nombre
        and not cliente.representante_nombre.strip()
        and (cliente.representante_documento or nacimiento is not None)
    ):
        errores["representante_nombre"] = [MENSAJE_REPRESENTANTE_NOMBRE]
    return errores


def validar_documento_y_minimos(cliente: Cliente, *, exigir_minimos: bool) -> None:
    """Tipo de documento según el tipo, formato y unicidad del documento, y mínimos (D2, D3).

    También el representante legal (HU-043). Normaliza `cliente.documento`. Lanza
    `ValidationError` (422) por formato o faltantes y
    `ReglaDeNegocio` (409 `documento_duplicado`) por documento repetido.
    """
    errores: dict[str, list[str]] = {}
    if cliente.tipo_documento not in TIPOS_DOCUMENTO_POR_TIPO.get(cliente.tipo, ()):
        errores["tipo_documento"] = [MENSAJE_TIPO_DOCUMENTO]
    elif cliente.documento or exigir_minimos:
        try:
            cliente.documento = normalizar_documento(cliente.tipo_documento, cliente.documento)
        except ValidationError as error:
            errores["documento"] = error.messages
    if exigir_minimos:
        minimos = MINIMOS_PERSONA if cliente.es_persona else MINIMOS_EMPRESA
        for campo in minimos:
            if campo not in errores and not str(getattr(cliente, campo) or "").strip():
                errores[campo] = [MENSAJE_OBLIGATORIO]
    errores.update(errores_representante(cliente, exigir_nombre=exigir_minimos))
    if errores:
        raise ValidationError(errores)
    if cliente.documento and not documento_disponible(
        cliente.tipo_documento, cliente.documento, excluir_id=cliente.pk
    ):
        raise ReglaDeNegocio("documento_duplicado", MENSAJE_DOCUMENTO_DUPLICADO, campo="documento")


@transaction.atomic
def crear_cliente(usuario, datos: dict, *, borrador: bool = False) -> Cliente:
    """Alta de un cliente (CA-2) o de un borrador (CA-6). Siempre nace Prospecto (RN-2)."""
    tipo = datos.get("tipo")
    if tipo not in Cliente.Tipo.values:
        raise ValidationError({"tipo": ["Tipo de cliente no válido"]})
    cliente = Cliente(tipo=tipo, estado=Cliente.Estado.PROSPECTO, es_borrador=borrador)
    _aplicar_datos(usuario, cliente, datos)
    validar_documento_y_minimos(cliente, exigir_minimos=not borrador)
    guardar(cliente, usuario)
    if borrador:
        resumen = " ".join(f"Guardó un borrador de cliente {cliente.nombre}".split())
    else:
        resumen = f"Creó el cliente {cliente.nombre}"
    registrar_evento(
        usuario, Bitacora.Accion.CREAR, cliente, resumen=resumen, datos={"borrador": borrador}
    )
    return cliente


# --- borradores (HU-009 CA-6) ---------------------------------------------------------------


def listar_borradores() -> QuerySet:
    """Borradores pendientes de la agencia, más recientes primero."""
    return _agencia().filter(es_borrador=True).order_by("-actualizado_en", "-id")


def obtener_borrador(borrador_id: int) -> Cliente:
    """El borrador o `Cliente.DoesNotExist` (404)."""
    return listar_borradores().get(pk=borrador_id)


@transaction.atomic
def actualizar_borrador(usuario, borrador_id: int, datos: dict, *, borrador: bool) -> Cliente:
    """Guarda los cambios del borrador; con `borrador=False` lo completa como cliente."""
    cliente = obtener_borrador(borrador_id)
    _aplicar_datos(usuario, cliente, datos)
    validar_documento_y_minimos(cliente, exigir_minimos=not borrador)
    if not borrador:
        cliente.es_borrador = False
        cliente.estado = Cliente.Estado.PROSPECTO
    guardar(cliente, usuario)
    if not borrador:
        registrar_evento(
            usuario,
            Bitacora.Accion.CREAR,
            cliente,
            resumen=f"Creó el cliente {cliente.nombre}",
            datos={"borrador": False, "desde_borrador": True},
        )
    return cliente


@transaction.atomic
def descartar_borrador(usuario, borrador_id: int) -> None:
    cliente = obtener_borrador(borrador_id)
    registrar_evento(
        usuario,
        Bitacora.Accion.ELIMINAR,
        cliente,
        resumen=" ".join(f"Descartó el borrador de cliente {cliente.nombre}".split()),
    )
    cliente.delete()


# --- reglas que usarán otras épicas (puntos de extensión) ---------------------------------


def puede_notificar(cliente: Cliente, preferencia: str) -> bool:
    """RN-3 de HU-009: sólo con autorización de datos **y** la preferencia activa (HU-026)."""
    if preferencia not in Cliente.PREFERENCIAS:
        raise ValueError(f"Preferencia de notificación desconocida: {preferencia!r}")
    return bool(cliente.autoriza_datos and getattr(cliente, preferencia))


def marcar_cliente_por_poliza_vigente(usuario, cliente: Cliente) -> bool:
    """RN-2 de HU-009 (design D4): un Prospecto pasa a Cliente con su primera póliza vigente.

    Único lugar de la regla: la emisión de pólizas (HU-014) la invoca al dejar una póliza
    vigente. Devuelve `True` si hubo transición; no toca a un cliente Inactivo ni a un
    borrador.
    """
    if cliente.estado != Cliente.Estado.PROSPECTO or cliente.es_borrador:
        return False
    cliente.estado = Cliente.Estado.CLIENTE
    guardar(cliente, usuario)
    registrar_evento(
        usuario,
        Bitacora.Accion.CAMBIAR_ESTADO,
        cliente,
        resumen=f"{cliente.nombre} pasó de Prospecto a Cliente por su primera póliza vigente",
        datos={"cambios": {"estado": {"antes": "Prospecto", "despues": "Cliente"}}},
    )
    return True


# --- ficha (HU-010) -------------------------------------------------------------------------

ENTIDAD = Cliente._meta.label  # "clientes.Cliente", como la escribe `registrar_evento`
LIMITE_ACTIVIDAD = 10


def obtener_cliente(cliente_id: int) -> Cliente:
    """La ficha del cliente con `polizas` anotado; un borrador o un id inexistente → 404."""
    return anotar_conteo_polizas(_base()).get(pk=cliente_id)


def polizas_del_cliente(cliente: Cliente, usuario=None) -> list[dict]:
    """Pólizas donde el cliente es tomador **o** asegurado (HU-010 RN-1, design D2).

    Más recientes primero, con el contrato `PolizaClienteOut`: `prima` es la prima anual con
    IVA y `estado`, el estado de vigencia calculado hoy (HU-012 design D6). Con `usuario`, sólo
    las que ese usuario puede abrir (`polizas_visibles`, HU-012 D4: hoy todas las sedes).
    """
    from apps.polizas import services as polizas

    dia = polizas.hoy()
    base = Poliza.objects.all() if usuario is None else polizas.polizas_visibles(usuario)
    consulta = (
        base.de_cliente(cliente)
        .select_related("ramo__ramo_principal", "aseguradora")
        .order_by("-fecha_expedicion", "-id")
    )
    return [
        {
            "id": p.pk,
            "numero": p.numero,
            "ramo": polizas.nombre_ramo(p.ramo),
            "aseguradora": p.aseguradora.nombre,
            "prima": p.prima_total,
            "estado": polizas.vigencia.calcular(p, dia).estado,
        }
        for p in consulta
    ]


def actividad_del_cliente(cliente: Cliente, limite: int = LIMITE_ACTIVIDAD) -> list[Bitacora]:
    """Últimos eventos del cliente en la bitácora, del más reciente al más antiguo (RN-2)."""
    return list(
        Bitacora.objects.filter(entidad=ENTIDAD, entidad_id=str(cliente.pk))
        .select_related("usuario")
        .order_by("-fecha", "-id")[:limite]
    )


def _cambios(antes: dict, despues: dict) -> dict:
    """`{campo: {"antes": a, "despues": d}}` sólo de los campos que cambiaron."""
    return {
        campo: {"antes": antes[campo], "despues": despues[campo]}
        for campo in despues
        if antes.get(campo) != despues[campo]
    }


@transaction.atomic
def cambiar_preferencias(usuario, cliente_id: int, cambios: dict) -> Cliente:
    """Guarda preferencias de notificación y la autorización de datos desde la ficha (CA-4).

    Se guardan aunque no haya autorización: el envío las ignora (`puede_notificar`, D3).
    """
    cliente = _base().get(pk=cliente_id)
    permitidos = {*Cliente.PREFERENCIAS, "autoriza_datos"}
    datos = {campo: bool(valor) for campo, valor in cambios.items() if campo in permitidos}
    antes = {campo: getattr(cliente, campo) for campo in datos}
    _aplicar_datos(usuario, cliente, datos)
    diferencias = _cambios(antes, {campo: getattr(cliente, campo) for campo in datos})
    if diferencias:
        guardar(cliente, usuario)
        registrar_evento(
            usuario,
            Bitacora.Accion.EDITAR,
            cliente,
            resumen="Cambió las preferencias de notificación",
            datos={"cambios": diferencias},
        )
    return obtener_cliente(cliente.pk)


# --- edición y estado (HU-011) --------------------------------------------------------------

# RN-1: únicas transiciones permitidas (design D2 de hu-011).
TRANSICIONES = {
    Cliente.Estado.PROSPECTO: (Cliente.Estado.CLIENTE,),
    Cliente.Estado.CLIENTE: (Cliente.Estado.INACTIVO,),
    Cliente.Estado.INACTIVO: (Cliente.Estado.CLIENTE,),
}


def contar_polizas_emitidas(cliente: Cliente) -> int:
    """Pólizas emitidas del cliente (tomador o asegurado), en cualquier estado (CA-2)."""
    return contar_polizas(cliente)


def contar_polizas_vigentes(cliente: Cliente) -> int:
    """Pólizas en vigor del cliente (CA-4): `estado = Vigente` y no vencidas (HU-012 RN-1)."""
    return Poliza.objects.de_cliente(cliente).en_vigor().count()


def _plural(n: int, singular: str, plural: str) -> str:
    return f"{n} {singular if n == 1 else plural}"


def _valor_auditable(valor):
    """Fechas y decimales como texto para que la bitácora guarde lo mismo que se muestra."""
    if valor is None or isinstance(valor, bool | int | str):
        return valor
    return str(valor)


def _foto(cliente: Cliente) -> dict:
    return {campo: _valor_auditable(getattr(cliente, campo)) for campo in CAMPOS_EDITABLES}


def _etiqueta(campo: str) -> str:
    return str(Cliente._meta.get_field(campo).verbose_name)


@transaction.atomic
def editar_cliente(usuario, cliente_id: int, datos: dict) -> Cliente:
    """Edita los datos del cliente (CA-1) con las reglas del alta y deja la auditoría (CA-5).

    El tipo y el estado no se editan aquí. El documento no cambia si el cliente ya tiene
    pólizas emitidas (CA-2). Sin cambios reales no se escribe nada.
    """
    cliente = _base().select_for_update().get(pk=cliente_id)
    antes = _foto(cliente)
    documento_antes = (cliente.tipo_documento, cliente.documento_normalizado)
    _aplicar_datos(usuario, cliente, datos)
    validar_documento_y_minimos(cliente, exigir_minimos=True)
    cliente.documento_normalizado = documento_para_buscar(cliente.documento)
    if (cliente.tipo_documento, cliente.documento_normalizado) != documento_antes:
        emitidas = contar_polizas_emitidas(cliente)
        if emitidas > 0:
            raise ReglaDeNegocio(
                "documento_con_polizas",
                "No se puede cambiar el documento: el cliente tiene "
                f"{_plural(emitidas, 'póliza emitida', 'pólizas emitidas')}. "
                "Solicita una corrección administrativa.",
                campo="documento",
            )
    cambios = _cambios(antes, _foto(cliente))
    if not cambios:
        return obtener_cliente(cliente.pk)
    guardar(cliente, usuario)
    etiquetas = ", ".join(_etiqueta(campo) for campo in cambios)
    registrar_evento(
        usuario,
        Bitacora.Accion.EDITAR,
        cliente,
        resumen=f"Editó {etiquetas}",
        datos={"cambios": cambios},
    )
    return obtener_cliente(cliente.pk)


@transaction.atomic
def cambiar_estado_cliente(usuario, cliente_id: int, estado: str) -> Cliente:
    """Ciclo de estado (RN-1) con el bloqueo por pólizas vigentes al inactivar (CA-4)."""
    cliente = _base().select_for_update().get(pk=cliente_id)
    anterior = cliente.estado
    if estado not in TRANSICIONES.get(anterior, ()):
        raise ReglaDeNegocio(
            "transicion_no_permitida",
            f"No se puede pasar un cliente de {anterior} a {estado}",
            campo="estado",
        )
    if estado == Cliente.Estado.INACTIVO:
        vigentes = contar_polizas_vigentes(cliente)
        if vigentes > 0:
            raise ReglaDeNegocio(
                "cliente_con_polizas_vigentes",
                "No se puede inactivar el cliente: tiene "
                f"{_plural(vigentes, 'póliza vigente', 'pólizas vigentes')}",
                campo="estado",
            )
    cliente.estado = estado
    guardar(cliente, usuario)
    registrar_evento(
        usuario,
        Bitacora.Accion.CAMBIAR_ESTADO,
        cliente,
        resumen=f"Cambió el estado de {anterior} a {estado}",
        datos={"cambios": {"estado": {"antes": anterior, "despues": estado}}},
    )
    return obtener_cliente(cliente.pk)
