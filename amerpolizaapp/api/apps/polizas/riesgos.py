"""Riesgos de la póliza colectiva (HU-050, design D1–D8).

- `normalizar_placa` y `validar(...)`: las reglas de cada riesgo (D3), con errores por ruta
  (`riesgos[2].placa`) para la emisión o por campo (`placa`) al agregar uno.
- `preparar_emision(datos)` y `crear_en_emision(...)`: la colectiva del asistente (D4). La prima
  neta y el número de asegurados salen de los riesgos, nunca del total que envía la pantalla.
- `listar`, `agregar`, `retirar`, `cargar_tarjeta` y `exportar`: la pestaña «Riesgos» (D5–D7).
- `propuesta_renovacion(poliza, inicio)`: los activos que hereda la renovación (D8).

Agregar o retirar un riesgo **no** cambia la prima de la póliza (CA-9): si cambia su valor, se
registra un anexo. Sí actualiza el número de asegurados (los activos).
"""

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import UploadedFile
from django.db import transaction
from django.utils import timezone

from apps.catalogos.models import Ramo
from apps.core import adjuntos
from apps.core.busqueda import normalizar
from apps.core.excepciones import ReglaDeNegocio
from apps.core.models import Bitacora
from apps.core.services import guardar, registrar_evento
from apps.exportaciones.archivos import a_xlsx
from apps.exportaciones.columnas import Columna, Tipo

from . import services
from .models import ArchivoPoliza, Poliza, RiesgoPoliza

TIPO_EVENTO = "riesgo"
TARJETA = ArchivoPoliza.TipoDocumento.TARJETA_PROPIEDAD

LARGO_PLACA = (5, 8)
PATRON_IDENTIFICACION = re.compile(r"^[0-9A-Za-z.\-]+$")

MENSAJE_OBLIGATORIO = "Este campo es obligatorio"
MENSAJE_SIN_RIESGOS = "Agrega al menos un riesgo (vehículo) a la póliza colectiva"
MENSAJE_FECHA_FUERA = "La fecha de ingreso debe estar dentro de la vigencia ({inicio} a {fin})"
MENSAJE_PLACA = "La placa debe tener de 5 a 8 letras o números (p. ej. ABC123)"
MENSAJE_PLACA_REPETIDA = "La placa {placa} ya está en otro riesgo de la póliza"
MENSAJE_PLACA_ACTIVA = "La placa {placa} ya está activa en esta póliza"
MENSAJE_IDENTIFICACION = "Usa sólo letras, números, puntos o guiones"
MENSAJE_PRIMA = "La prima debe ser mayor que cero"
MENSAJE_NO_COLECTIVA = "Sólo las pólizas colectivas tienen riesgos"
MENSAJE_NO_VIGENTE = "La póliza está {estado}: no admite movimientos de riesgos"
MENSAJE_YA_RETIRADO = "El riesgo ya está retirado"
MENSAJE_RETIRO_ANTES = "La fecha de retiro no puede ser anterior al ingreso ({ingreso})"
MENSAJE_RETIRO_FUERA = "La fecha de retiro debe estar dentro de la vigencia ({inicio} a {fin})"

ESTADOS_FILTRO = {
    "activos": RiesgoPoliza.Estado.ACTIVO,
    "retirados": RiesgoPoliza.Estado.RETIRADO,
}


def _dia(fecha: date) -> str:
    return fecha.strftime("%d/%m/%Y")


def _texto(valor) -> str:
    return " ".join(str(valor or "").split())


def _pesos(valor: Decimal) -> str:
    """`1500000` → `$ 1.500.000` (al peso, sólo para los textos de la bitácora)."""
    return "$ " + f"{valor:,.0f}".replace(",", ".")


def _cantidad(n: int, palabra: str) -> str:
    return f"{n} {palabra}{'' if n == 1 else 's'}"


def normalizar_placa(placa: str | None) -> str:
    """RN-2: mayúsculas y sólo letras y números: `abc-12 3` → `ABC123`."""
    return "".join(c for c in normalizar(placa).upper() if c.isascii() and c.isalnum())


def con_placa(ramo) -> bool:
    """D2: ¿los riesgos de este ramo llevan placa? (línea de vehículos)."""
    return ramo.ramo_principal.riesgos_con_placa


# --- validación (D3) ---------------------------------------------------------------------------


@dataclass
class RiesgoLimpio:
    fecha_ingreso: date
    placa: str
    nombre_asegurado: str
    numero_identificacion: str
    prima_neta: Decimal


def _validar_uno(datos: dict, inicio, fin, placa_obligatoria: bool) -> tuple[dict, dict]:
    """`(limpio, errores)` de un riesgo; los errores con el nombre del campo."""
    errores = {}
    fecha = datos.get("fecha_ingreso")
    if fecha is None:
        errores["fecha_ingreso"] = MENSAJE_OBLIGATORIO
    elif inicio is not None and fin is not None and not inicio <= fecha <= fin:
        errores["fecha_ingreso"] = MENSAJE_FECHA_FUERA.format(inicio=_dia(inicio), fin=_dia(fin))
    placa = normalizar_placa(datos.get("placa"))
    if placa_obligatoria:
        if not placa:
            errores["placa"] = MENSAJE_OBLIGATORIO
        elif not LARGO_PLACA[0] <= len(placa) <= LARGO_PLACA[1]:
            errores["placa"] = MENSAJE_PLACA
    else:
        placa = ""  # D1: fuera de los ramos de vehículos no se guarda placa.
    nombre = _texto(datos.get("nombre_asegurado"))
    if not nombre:
        errores["nombre_asegurado"] = MENSAJE_OBLIGATORIO
    identificacion = _texto(datos.get("numero_identificacion")).replace(" ", "")
    if not identificacion:
        errores["numero_identificacion"] = MENSAJE_OBLIGATORIO
    elif not PATRON_IDENTIFICACION.match(identificacion):
        errores["numero_identificacion"] = MENSAJE_IDENTIFICACION
    prima = datos.get("prima_neta")
    if prima is None:
        errores["prima_neta"] = MENSAJE_OBLIGATORIO
    elif Decimal(prima) <= 0:
        errores["prima_neta"] = MENSAJE_PRIMA
    limpio = {
        "fecha_ingreso": fecha,
        "placa": placa,
        "nombre_asegurado": nombre,
        "numero_identificacion": identificacion,
        "prima_neta": Decimal(prima) if prima is not None else None,
    }
    return limpio, errores


def validar(lista: list[dict], inicio, fin, placa_obligatoria: bool) -> list[RiesgoLimpio]:
    """D3: los riesgos limpios o `ValidationError` con `riesgos[i].<campo>` (422)."""
    errores, limpios, placas = {}, [], {}
    for i, datos in enumerate(lista):
        limpio, propios = _validar_uno(datos or {}, inicio, fin, placa_obligatoria)
        placa = limpio["placa"]
        if placa and "placa" not in propios:
            if placa in placas:
                propios["placa"] = MENSAJE_PLACA_REPETIDA.format(placa=placa)
            placas.setdefault(placa, i)
        errores.update({f"riesgos[{i}].{campo}": m for campo, m in propios.items()})
        if not propios:
            limpios.append(RiesgoLimpio(**limpio))
    if errores:
        raise ValidationError(errores)
    return limpios


# --- emisión (D4) ------------------------------------------------------------------------------


def _ramo(datos: dict):
    ramo_id = datos.get("ramo_id")
    if not ramo_id:
        return None
    return Ramo.objects.select_related("ramo_principal").filter(pk=ramo_id).first()


def preparar_emision(datos: dict) -> tuple[dict, dict, list[RiesgoLimpio]]:
    """`(datos, errores, riesgos)`: los riesgos de la Colectiva validados y, con riesgos, la prima
    neta (su suma) y el número de asegurados (su cantidad) ya puestos en `datos`.

    En otro tipo los riesgos se ignoran. `errores` lleva `riesgos` cuando la colectiva es de
    vehículos y no tiene ninguno; los de cada riesgo se lanzan como `ValidationError`.
    """
    lista = list(datos.get("riesgos") or [])
    datos = {**datos, "riesgos": []}
    if (datos.get("tipo") or Poliza.Tipo.INDIVIDUAL) != Poliza.Tipo.COLECTIVA:
        return datos, {}, []
    ramo = _ramo(datos)
    placa_obligatoria = ramo is not None and con_placa(ramo)
    if not lista:
        if placa_obligatoria:
            return datos, {"riesgos": MENSAJE_SIN_RIESGOS}, []
        return datos, {}, []
    limpios = validar(lista, datos.get("fecha_inicio"), datos.get("fecha_fin"), placa_obligatoria)
    datos["prima_neta"] = sum((r.prima_neta for r in limpios), Decimal("0"))
    datos["numero_asegurados"] = len(limpios)
    return datos, {}, limpios


def _tarjetas_de(origen: Poliza | None) -> dict[str, ArchivoPoliza]:
    """D8: la tarjeta más reciente (no eliminada) de cada placa activa de la póliza anterior."""
    if origen is None:
        return {}
    tarjetas = {}
    for archivo in (
        ArchivoPoliza.objects.filter(
            poliza=origen,
            eliminado=False,
            tipo_documento=TARJETA,
            riesgo__estado=RiesgoPoliza.Estado.ACTIVO,
        )
        .select_related("riesgo")
        .order_by("-creado_en", "-id")
    ):
        tarjetas.setdefault(archivo.riesgo.placa, archivo)
    return tarjetas


def crear_en_emision(
    usuario, poliza: Poliza, riesgos: list[RiesgoLimpio], origen: Poliza | None = None
) -> list[RiesgoPoliza]:
    """Crea los riesgos de la póliza recién emitida (dentro de la transacción de la emisión) y,
    en una renovación, copia la tarjeta de cada placa que la tenía (D8)."""
    if not riesgos:
        return []
    creados = [guardar(RiesgoPoliza(poliza=poliza, **vars(r)), usuario) for r in riesgos]
    copiadas = 0
    tarjetas = _tarjetas_de(origen)
    for riesgo in creados:
        original = tarjetas.get(riesgo.placa) if riesgo.placa else None
        if original is None:
            continue
        copia = adjuntos.copiar(
            ArchivoPoliza(poliza=poliza, riesgo=riesgo, tipo_documento=TARJETA), original
        )
        guardar(copia, usuario)
        copiadas += 1
    total = sum((r.prima_neta for r in creados), Decimal("0"))
    resumen = f"Registró {_cantidad(len(creados), 'riesgo')} (prima neta {_pesos(total)})"
    if copiadas:
        resumen += f" y tomó {_cantidad(copiadas, 'tarjeta')} de la póliza anterior"
    registrar_evento(
        usuario,
        Bitacora.Accion.CREAR,
        poliza,
        resumen=resumen,
        datos={"tipo": TIPO_EVENTO, "riesgos": len(creados)},
    )
    return creados


# --- consulta (D5) -----------------------------------------------------------------------------


def _con_tarjeta(consulta):
    return consulta.select_related("creado_por", "retirado_por").prefetch_related("archivos")


def tarjeta(riesgo: RiesgoPoliza) -> ArchivoPoliza | None:
    """La tarjeta de propiedad vigente más reciente del riesgo (usa el `prefetch` de archivos)."""
    vigentes = [a for a in riesgo.archivos.all() if not a.eliminado and a.tipo_documento == TARJETA]
    return max(vigentes, key=lambda a: (a.creado_en, a.id), default=None)


def _coincide(riesgo: RiesgoPoliza, termino: str) -> bool:
    """`termino` ya normalizado; la placa se compara también normalizada (`tst-101` → TST101)."""
    texto = " ".join((riesgo.nombre_asegurado, riesgo.numero_identificacion))
    placa = normalizar_placa(termino)
    return termino in normalizar(texto) or bool(placa and riesgo.placa and placa in riesgo.placa)


def filtrar(poliza: Poliza, estado: str = "activos", q: str | None = None):
    """`(riesgos del chip, conteos)`; la búsqueda (sin acentos ni mayúsculas) aplica a ambos."""
    todos = list(_con_tarjeta(poliza.riesgos.all()).order_by("id"))
    termino = normalizar(q)
    if termino:
        todos = [r for r in todos if _coincide(r, termino)]
    conteos = {
        "activos": sum(1 for r in todos if r.activo),
        "retirados": sum(1 for r in todos if not r.activo),
        "todos": len(todos),
    }
    if estado in ESTADOS_FILTRO:
        todos = [r for r in todos if r.estado == ESTADOS_FILTRO[estado]]
    return todos, conteos


def como_dict(riesgo: RiesgoPoliza) -> dict:
    archivo = tarjeta(riesgo)
    return {
        "id": riesgo.pk,
        "poliza_id": riesgo.poliza_id,
        "fecha_ingreso": riesgo.fecha_ingreso,
        "placa": riesgo.placa,
        "nombre_asegurado": riesgo.nombre_asegurado,
        "numero_identificacion": riesgo.numero_identificacion,
        "prima_neta": riesgo.prima_neta,
        "estado": riesgo.estado,
        "fecha_retiro": riesgo.fecha_retiro,
        "observacion_retiro": riesgo.observacion_retiro,
        "registrado_por": riesgo.creado_por.nombre if riesgo.creado_por_id else None,
        "retirado_por": riesgo.retirado_por.nombre if riesgo.retirado_por_id else None,
        "tarjeta": {"id": archivo.pk, "nombre": archivo.nombre} if archivo else None,
    }


def listar(usuario, poliza_id: int, estado: str = "activos", q: str | None = None) -> dict:
    """`GET /api/polizas/{id}/riesgos` (CA-6)."""
    poliza = services.obtener_poliza(usuario, poliza_id)
    riesgos, conteos = filtrar(poliza, estado, q)
    total = sum(
        (r.prima_neta for r in poliza.riesgos.filter(estado=RiesgoPoliza.Estado.ACTIVO)),
        Decimal("0"),
    )
    return {
        "con_placa": con_placa(poliza.ramo),
        "resultados": [como_dict(r) for r in riesgos],
        "conteos": conteos,
        "total_prima_activos": total,
    }


def contar_activos(poliza: Poliza) -> int:
    return poliza.riesgos.filter(estado=RiesgoPoliza.Estado.ACTIVO).count()


# --- movimientos (D5) --------------------------------------------------------------------------


def _exigir_movimiento(poliza: Poliza) -> None:
    if poliza.tipo != Poliza.Tipo.COLECTIVA:
        raise ReglaDeNegocio("no_colectiva", MENSAJE_NO_COLECTIVA)
    if poliza.estado != Poliza.Estado.VIGENTE:
        raise ReglaDeNegocio(
            "poliza_no_vigente", MENSAJE_NO_VIGENTE.format(estado=poliza.estado.lower())
        )


def _poliza_para_editar(usuario, poliza_id: int, request=None) -> Poliza:
    poliza = services.obtener_poliza(usuario, poliza_id)
    services.exigir_edicion(usuario, poliza, request)
    return (
        Poliza.objects.select_for_update().select_related("ramo__ramo_principal").get(pk=poliza.pk)
    )


def _actualizar_asegurados(poliza: Poliza, usuario) -> None:
    """RN-4: después de emitir, el número de asegurados sigue a los riesgos activos."""
    poliza.numero_asegurados = contar_activos(poliza)
    poliza.actualizado_por = usuario
    poliza.save(update_fields=["numero_asegurados", "actualizado_por", "actualizado_en"])


def _etiqueta(riesgo: RiesgoPoliza) -> str:
    if riesgo.placa:
        return f"la placa {riesgo.placa} ({riesgo.nombre_asegurado})"
    return f"a {riesgo.nombre_asegurado} ({riesgo.numero_identificacion})"


@transaction.atomic
def agregar(usuario, poliza_id: int, datos: dict, request=None) -> RiesgoPoliza:
    """`POST /api/polizas/{id}/riesgos` (CA-7): 409 no colectiva o no vigente, 422 por campo."""
    poliza = _poliza_para_editar(usuario, poliza_id, request)
    _exigir_movimiento(poliza)
    limpio, errores = _validar_uno(
        datos, poliza.fecha_inicio, poliza.fecha_fin, con_placa(poliza.ramo)
    )
    placa = limpio["placa"]
    if placa and "placa" not in errores:
        activa = poliza.riesgos.filter(placa=placa, estado=RiesgoPoliza.Estado.ACTIVO).exists()
        if activa:
            errores["placa"] = MENSAJE_PLACA_ACTIVA.format(placa=placa)
    if errores:
        raise ValidationError(errores)
    riesgo = guardar(RiesgoPoliza(poliza=poliza, **limpio), usuario)
    _actualizar_asegurados(poliza, usuario)
    registrar_evento(
        usuario,
        Bitacora.Accion.CREAR,
        poliza,
        resumen=f"Ingresó el riesgo de {_etiqueta(riesgo)} desde el {_dia(riesgo.fecha_ingreso)}",
        datos={"tipo": TIPO_EVENTO, "riesgo_id": riesgo.pk, "placa": riesgo.placa},
    )
    return riesgo


def _riesgo_visible(usuario, riesgo_id: int) -> RiesgoPoliza:
    """El riesgo de una póliza visible para el usuario, o `DoesNotExist` (404)."""
    return RiesgoPoliza.objects.select_related("poliza").get(
        pk=riesgo_id, poliza__in=services.polizas_visibles(usuario)
    )


@transaction.atomic
def retirar(usuario, riesgo_id: int, datos: dict, request=None) -> RiesgoPoliza:
    """`POST /api/riesgos/{id}/retirar` (CA-8): fecha de retiro y observación opcional."""
    riesgo = _riesgo_visible(usuario, riesgo_id)
    poliza = _poliza_para_editar(usuario, riesgo.poliza_id, request)
    riesgo = RiesgoPoliza.objects.select_for_update().get(pk=riesgo.pk)
    _exigir_movimiento(poliza)
    if not riesgo.activo:
        raise ReglaDeNegocio("riesgo_retirado", MENSAJE_YA_RETIRADO)
    fecha = datos.get("fecha_retiro")
    if fecha is None:
        raise ValidationError({"fecha_retiro": MENSAJE_OBLIGATORIO})
    if fecha < riesgo.fecha_ingreso:
        raise ValidationError(
            {"fecha_retiro": MENSAJE_RETIRO_ANTES.format(ingreso=_dia(riesgo.fecha_ingreso))}
        )
    if not poliza.fecha_inicio <= fecha <= poliza.fecha_fin:
        raise ValidationError(
            {
                "fecha_retiro": MENSAJE_RETIRO_FUERA.format(
                    inicio=_dia(poliza.fecha_inicio), fin=_dia(poliza.fecha_fin)
                )
            }
        )
    riesgo.estado = RiesgoPoliza.Estado.RETIRADO
    riesgo.fecha_retiro = fecha
    riesgo.observacion_retiro = _texto(datos.get("observacion"))
    riesgo.retirado_por = usuario
    riesgo.retirado_en = timezone.now()
    guardar(riesgo, usuario)
    _actualizar_asegurados(poliza, usuario)
    resumen = f"Retiró el riesgo de {_etiqueta(riesgo)} el {_dia(fecha)}"
    if riesgo.observacion_retiro:
        resumen += f": {riesgo.observacion_retiro}"
    registrar_evento(
        usuario,
        Bitacora.Accion.CAMBIAR_ESTADO,
        poliza,
        resumen=resumen,
        datos={
            "tipo": TIPO_EVENTO,
            "riesgo_id": riesgo.pk,
            "placa": riesgo.placa,
            "cambios": {"estado": {"antes": "Activo", "despues": "Retirado"}},
        },
    )
    return riesgo


@adjuntos.atomico()
def cargar_tarjeta(
    usuario, riesgo_id: int, archivo: UploadedFile | None, request=None
) -> ArchivoPoliza:
    """`POST /api/riesgos/{id}/tarjeta` (CA-10): un archivo de la póliza (HU-028) con el tipo
    «Tarjeta de propiedad» y el riesgo enlazado. Se admite también en riesgos retirados."""
    riesgo = _riesgo_visible(usuario, riesgo_id)
    services.exigir_edicion(usuario, riesgo.poliza, request)
    registro = adjuntos.preparar(
        ArchivoPoliza(poliza=riesgo.poliza, riesgo=riesgo, tipo_documento=TARJETA), archivo
    )
    guardar(registro, usuario)
    registrar_evento(
        usuario,
        Bitacora.Accion.CREAR,
        riesgo.poliza,
        resumen=f"Cargó la tarjeta de propiedad de {_etiqueta(riesgo)}: {registro.nombre}",
        datos={
            "tipo": "archivo",
            "archivo_id": registro.pk,
            "nombre": registro.nombre,
            "tipo_documento": TARJETA,
            "riesgo_id": riesgo.pk,
        },
    )
    return registro


# --- Excel (D7) --------------------------------------------------------------------------------


def _col(clave: str, titulo: str, tipo: Tipo = Tipo.TEXTO) -> Columna:
    return Columna(clave, titulo, tipo, lambda fila, c=clave: fila.get(c))


COLUMNAS = (
    _col("placa", "Placa"),
    _col("nombre_asegurado", "Asegurado"),
    _col("numero_identificacion", "Identificación"),
    _col("fecha_ingreso", "Fecha de ingreso", Tipo.FECHA),
    _col("fecha_retiro", "Fecha de retiro", Tipo.FECHA),
    _col("estado", "Estado"),
    _col("prima_neta", "Prima neta", Tipo.DINERO),
    _col("tiene_tarjeta", "Tiene tarjeta"),
)

TIPO_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@dataclass(frozen=True)
class ArchivoRiesgos:
    nombre: str
    contenido: bytes
    registros: int
    tipo: str = TIPO_XLSX


def exportar(usuario, poliza_id: int, estado: str = "activos", q: str | None = None):
    """`GET /api/polizas/{id}/riesgos/exportar` (CA-11): el Excel con el filtro de la pestaña."""
    poliza = services.obtener_poliza(usuario, poliza_id)
    riesgos, _ = filtrar(poliza, estado, q)
    filas = [{**como_dict(r), "tiene_tarjeta": "Sí" if tarjeta(r) else "No"} for r in riesgos]
    columnas = list(COLUMNAS) if con_placa(poliza.ramo) else list(COLUMNAS[1:])
    numero = re.sub(r"[^0-9A-Za-z-]+", "-", poliza.numero).strip("-") or str(poliza.pk)
    return ArchivoRiesgos(
        nombre=f"riesgos-{numero}.xlsx",
        contenido=a_xlsx("Riesgos", columnas, filas),
        registros=len(filas),
    )


# --- renovación (D8) ---------------------------------------------------------------------------


def propuesta_renovacion(poliza: Poliza, inicio: date) -> list[dict]:
    """Los riesgos activos con fecha de ingreso = inicio de la nueva vigencia."""
    return [
        {
            "fecha_ingreso": inicio,
            "placa": r.placa,
            "nombre_asegurado": r.nombre_asegurado,
            "numero_identificacion": r.numero_identificacion,
            "prima_neta": r.prima_neta,
        }
        for r in poliza.riesgos.filter(estado=RiesgoPoliza.Estado.ACTIVO).order_by("id")
    ]
