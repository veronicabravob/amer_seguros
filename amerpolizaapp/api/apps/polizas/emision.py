"""Emisión de pólizas desde el asistente (HU-014).

`crear_poliza` replica en el backend todas las validaciones del asistente (design D2): avanzar de
paso en la pantalla no sustituye a ésta. La liquidación sale de HU-015
(`services.calcular_liquidacion`) y el alta pasa por `services.registrar_alta` (HU-012 D6), que
deja el evento y convierte al Prospecto en Cliente.

HU-032: si la línea del ramo exige documentos, la emisión los recibe en `documentos`
(`{tipo: archivo}`), los valida antes de escribir y los adjunta dentro de la misma transacción;
si algo falla no quedan ni la póliza ni archivos en disco (`adjuntos.atomico`, design D3).
"""

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import UploadedFile

from apps.catalogos.models import Aseguradora, ComisionRamo, Ramo
from apps.clientes.models import Cliente
from apps.comisiones import services as comisiones
from apps.comisiones import vendedores
from apps.core import adjuntos
from apps.core.excepciones import ReglaDeNegocio
from apps.core.limites import MENSAJE_ANIO, fecha_razonable

from . import cuotas, plan_pago, riesgos, services
from . import documentos as docs
from .models import BorradorPoliza, Poliza, numero_para_buscar

MENSAJE_OBLIGATORIO = "Este campo es obligatorio"
MENSAJE_CLIENTE = "El cliente debe existir y estar activo"
MENSAJE_ASEGURADORA = "La aseguradora debe existir y estar activa"
MENSAJE_RAMO = "El ramo debe existir y estar activo"
MENSAJE_RAMO_SIN_ASEGURADORA = "El ramo no está asociado a la aseguradora"
MENSAJE_VENDEDOR = "El vendedor asignado debe ser un vendedor activo"
MENSAJE_ASEGURADOS = "Debe haber al menos un asegurado"
# HU-051: la expedición se captura siempre a conciencia (sin valor por omisión al emitir).
MENSAJE_EXPEDICION_OBLIGATORIA = "La fecha de expedición es obligatoria"

# CA-3: obligatorios propios de cada tipo de póliza.
OBLIGATORIOS_POR_TIPO = {
    Poliza.Tipo.INDIVIDUAL: ("riesgo",),
    Poliza.Tipo.COLECTIVA: ("tipo_colectivo", "numero_asegurados"),
    Poliza.Tipo.AGRUPADORA: ("criterio_agrupacion",),
}
OBLIGATORIOS = (
    "numero",
    "cliente_id",
    "aseguradora_id",
    "ramo_id",
    "fecha_inicio",
    "fecha_fin",
    "prima_neta",
)
# HU-051: obligatorios con un mensaje propio.
OBLIGATORIOS_CON_MENSAJE = {"fecha_expedicion": MENSAJE_EXPEDICION_OBLIGATORIA}


def _vacio(valor) -> bool:
    return valor is None or (isinstance(valor, str) and valor.strip() == "")


def campos_faltantes(datos: dict) -> dict:
    """CA-2 y CA-3: `{campo: mensaje}` de los obligatorios generales y del tipo que faltan."""
    tipo = datos.get("tipo") or Poliza.Tipo.INDIVIDUAL
    errores = {
        campo: MENSAJE_OBLIGATORIO
        for campo in (*OBLIGATORIOS, *OBLIGATORIOS_POR_TIPO.get(tipo, ()))
        if _vacio(datos.get(campo))
    }
    errores.update(
        {
            campo: mensaje
            for campo, mensaje in OBLIGATORIOS_CON_MENSAJE.items()
            if _vacio(datos.get(campo))
        }
    )
    expedicion = datos.get("fecha_expedicion")
    if "fecha_expedicion" not in errores and not fecha_razonable(expedicion):
        errores["fecha_expedicion"] = MENSAJE_ANIO  # HU-048: año entre 1900 y 2100
    asegurados = datos.get("numero_asegurados")
    if tipo == Poliza.Tipo.COLECTIVA and asegurados is not None and asegurados < 1:
        errores["numero_asegurados"] = MENSAJE_ASEGURADOS
    return errores


# --- número único por aseguradora (RN-1, CA-5; HU-044 D2) --------------------------------

MENSAJE_NUMERO_EXISTENTE = "Ya existe la póliza Nº {numero} ({aseguradora}, {cliente})"
AVISO_OTRA_ASEGURADORA = (
    "Ya existe la póliza Nº {numero} ({aseguradora}, {cliente}) en otra aseguradora: verifica que "
    "no sea la misma; puedes continuar"
)
AVISO_SIN_ASEGURADORA = (
    "Ya existe la póliza Nº {numero} ({aseguradora}, {cliente}): si es de la misma aseguradora, "
    "no podrás crearla"
)


def polizas_con_numero(numero: str):
    """Las pólizas con ese número en cualquier aseguradora (número normalizado: sin mayúsculas,
    acentos ni espacios repetidos), la más antigua primero."""
    return (
        Poliza.objects.select_related("aseguradora", "cliente")
        .filter(numero_normalizado=numero_para_buscar(numero))
        .order_by("id")
    )


def poliza_con_numero(numero: str, aseguradora_id: int | None = None) -> Poliza | None:
    """HU-044 D2 (respuesta de AMER): la póliza con ese número **en la misma aseguradora** (la
    que bloquea) o, sin aseguradora, la primera que tenga el número."""
    polizas = polizas_con_numero(numero)
    if aseguradora_id is not None:
        polizas = polizas.filter(aseguradora_id=aseguradora_id)
    return polizas.first()


def _formato(plantilla: str, poliza: Poliza) -> str:
    return plantilla.format(
        numero=poliza.numero, aseguradora=poliza.aseguradora.nombre, cliente=poliza.cliente.nombre
    )


def mensaje_numero_existente(poliza: Poliza) -> str:
    return _formato(MENSAJE_NUMERO_EXISTENTE, poliza)


def _ref(poliza: Poliza) -> dict:
    return {
        "id": poliza.pk,
        "numero": poliza.numero,
        "aseguradora": poliza.aseguradora.nombre,
        "cliente": poliza.cliente.nombre,
    }


def validar_numero(numero: str, aseguradora_id: int | None = None) -> dict:
    """`GET /api/polizas/validar-numero`: aviso mientras se escribe el número (HU-044 D2).

    - Mismo número en la misma aseguradora → `disponible = False` (bloquea), `misma_aseguradora`.
    - En otra aseguradora → `disponible = True` con advertencia y la póliza existente.
    - Sin aseguradora todavía → `disponible = True` con aviso; se valida otra vez al elegirla.
    """
    if _vacio(numero):
        return {
            "disponible": False,
            "mensaje": MENSAJE_OBLIGATORIO,
            "poliza": None,
            "misma_aseguradora": False,
        }
    if aseguradora_id is not None:
        misma = poliza_con_numero(numero, aseguradora_id)
        if misma is not None:
            return {
                "disponible": False,
                "mensaje": mensaje_numero_existente(misma),
                "poliza": _ref(misma),
                "misma_aseguradora": True,
            }
    otra = polizas_con_numero(numero).first()
    if otra is None:
        return {"disponible": True, "mensaje": "", "poliza": None, "misma_aseguradora": False}
    plantilla = AVISO_OTRA_ASEGURADORA if aseguradora_id is not None else AVISO_SIN_ASEGURADORA
    return {
        "disponible": True,
        "mensaje": _formato(plantilla, otra),
        "poliza": _ref(otra),
        "misma_aseguradora": False,
    }


# --- vendedor (HU-017 D1) -------------------------------------------------------------------


def vendedores_asignables(usuario):
    """Vendedores activos que `usuario` puede asignar (el Asesor, sólo el de su cuenta)."""
    return vendedores.asignables(usuario)


def _vendedor(datos: dict, usuario):
    """El vendedor elegido o, sin elección, el enlazado a quien emite (RN-2: siempre activo)."""
    vendedor_id = datos.get("vendedor_id")
    if vendedor_id:
        return vendedores.asignables(usuario).filter(pk=vendedor_id).first()
    return vendedores.vendedor_de(usuario)


def cuenta_duena(vendedor, usuario):
    """D1: la cuenta enlazada al vendedor o, si no tiene, quien emite (HU-020 "sus pólizas")."""
    return vendedor.usuario if vendedor.usuario_id else usuario


# --- referencias (RN-3) ---------------------------------------------------------------------


def _referencias(datos: dict, usuario) -> tuple:
    errores = {}
    cliente = (
        Cliente.objects.filter(pk=datos["cliente_id"], es_borrador=False)
        .exclude(estado=Cliente.Estado.INACTIVO)
        .first()
    )
    if cliente is None:
        errores["cliente_id"] = MENSAJE_CLIENTE
    aseguradora = Aseguradora.objects.filter(pk=datos["aseguradora_id"], activa=True).first()
    if aseguradora is None:
        errores["aseguradora_id"] = MENSAJE_ASEGURADORA
    ramo = Ramo.objects.filter(pk=datos["ramo_id"], activo=True).first()
    if ramo is None:
        errores["ramo_id"] = MENSAJE_RAMO
    elif (
        aseguradora is not None
        and not ComisionRamo.objects.filter(ramo=ramo, aseguradora=aseguradora).exists()
    ):
        errores["ramo_id"] = MENSAJE_RAMO_SIN_ASEGURADORA
    vendedor = _vendedor(datos, usuario)
    if vendedor is None:
        errores["vendedor_id"] = MENSAJE_VENDEDOR
    if errores:
        raise ValidationError(errores)
    return cliente, aseguradora, ramo, vendedor


# --- emisión (CA-7) -------------------------------------------------------------------------


@adjuntos.atomico()
def crear_poliza(
    usuario,
    datos: dict,
    request=None,
    origen: Poliza | None = None,
    documentos: dict[str, UploadedFile | None] | None = None,
    otros: list[tuple[UploadedFile | None, str | None]] | None = None,
) -> Poliza:
    """Emite la póliza en estado Vigente (D3) y borra el borrador del usuario.

    Con `origen` es una renovación (HU-016 D6): queda marcada y enlazada, y el borrador de la
    emisión nueva no se toca. Quién puede renovar y si se puede lo decide `renovacion`.

    HU-032: `documentos` (`{tipo: archivo}`) son los obligatorios de la línea; sin ellos → 422
    en `documento_<tipo>`. En una renovación cuentan la tarjeta y la cédula de `origen`.

    HU-052: `otros` son documentos adicionales `[(archivo, nombre)]` (tipo «Otro»); cada uno
    exige su nombre y un archivo válido (422 en `otro_documento_<i>`).
    """
    documentos = {tipo: archivo for tipo, archivo in (documentos or {}).items() if archivo}
    # HU-050 D4: en la Colectiva, la prima neta y los asegurados salen de sus riesgos.
    datos, sin_riesgos, lista_riesgos = riesgos.preparar_emision(datos)
    faltantes = {**campos_faltantes(datos), **sin_riesgos}
    if sin_riesgos:
        faltantes.pop("numero_asegurados", None)
    if faltantes:
        raise ValidationError(faltantes)
    cliente, aseguradora, ramo, vendedor = _referencias(datos, usuario)
    asesor = cuenta_duena(vendedor, usuario)
    # HU-044 D2: sólo bloquea el mismo número en la misma aseguradora; en otra, se permite.
    existente = poliza_con_numero(datos["numero"], aseguradora.pk)
    if existente is not None:
        raise ReglaDeNegocio("numero_duplicado", mensaje_numero_existente(existente), "numero")

    try:
        calculo = services.calcular_liquidacion(
            usuario,
            {**datos, "prima": datos["prima_neta"], "modo": "neta"},
            ramo=ramo,
            aseguradora=aseguradora,
        )
    except ValidationError as error:
        # En el asistente la prima que se captura es la neta (HU-015 D2).
        errores = error.message_dict
        if "prima" in errores:
            errores["prima_neta"] = errores.pop("prima")
        raise ValidationError(errores) from error
    tipo = datos.get("tipo") or Poliza.Tipo.INDIVIDUAL
    # HU-033 D1: la elegida; si no, la de la póliza de origen (renovación) o Única.
    periodicidad = datos.get("periodicidad") or (
        origen.periodicidad if origen is not None and origen.periodicidad else None
    )
    periodicidad = periodicidad or Poliza.Periodicidad.UNICA
    forma_pago = cuotas.forma_para(
        periodicidad,
        datos["fecha_inicio"],
        datos["fecha_fin"],
        origen.forma_pago if origen is not None else None,
    )
    # HU-059: el plan acordado (forma de pago, número de cuotas y día de pago); al renovar se
    # heredan el día y el número de cuotas de la póliza de origen.
    heredado = (lambda campo: getattr(origen, campo)) if origen is not None else (lambda c: None)
    plan = plan_pago.normalizar(
        {
            "forma_pago": datos.get("forma_pago") or forma_pago,
            "periodicidad": periodicidad,
            "numero_cuotas": datos.get("numero_cuotas") or heredado("numero_cuotas"),
            "dia_pago": datos.get("dia_pago") or heredado("dia_pago"),
        },
        datos["fecha_inicio"],
        datos["fecha_fin"],
        calculo.campos_poliza()["total_pagar"],
    )
    colectiva, agrupadora = tipo == Poliza.Tipo.COLECTIVA, tipo == Poliza.Tipo.AGRUPADORA
    poliza = Poliza(
        numero=datos["numero"],
        tipo=tipo,
        aseguradora=aseguradora,
        ramo=ramo,
        cliente=cliente,
        sede=vendedor.sede,
        asesor=asesor,
        vendedor=vendedor,
        riesgo=datos.get("riesgo") or "",
        tipo_colectivo=(datos.get("tipo_colectivo") or "") if colectiva else "",
        numero_asegurados=datos.get("numero_asegurados") if colectiva else None,
        criterio_agrupacion=(datos.get("criterio_agrupacion") or "") if agrupadora else "",
        polizas_a_agrupar=datos.get("polizas_a_agrupar") if agrupadora else None,
        fecha_inicio=datos["fecha_inicio"],
        fecha_fin=datos["fecha_fin"],
        # HU-051: obligatoria (campos_faltantes); el modelo la valida contra el inicio.
        fecha_expedicion=datos["fecha_expedicion"],
        renovable=datos.get("renovable", True),
        periodicidad=plan["periodicidad"],
        forma_pago=plan["forma_pago"],
        numero_cuotas=plan["numero_cuotas"],
        dia_pago=plan["dia_pago"],
        estado=Poliza.Estado.VIGENTE,
        es_renovacion=origen is not None,
        poliza_origen=origen,
        # HU-044 D4: notas libres; la renovación no las hereda (no vienen en su propuesta).
        observaciones=datos.get("observaciones") or "",
        **calculo.campos_poliza(),
    )
    # HU-018 D1: la comisión del vendedor se congela con la póliza.
    comisiones.congelar(poliza)
    # D1: quien emite debe poder editar lo que emite (el Asesor sólo asigna su propio vendedor).
    services.exigir_edicion(usuario, poliza, request)
    # HU-032: los documentos se validan todos antes de escribir la póliza o un archivo.
    requisitos = docs.verificar(ramo, cliente, documentos, origen, tipo)
    adicionales = docs.verificar_otros(otros or [])
    services.registrar_alta(usuario, poliza)
    riesgos.crear_en_emision(usuario, poliza, lista_riesgos, origen)
    docs.adjuntar(usuario, poliza, documentos, requisitos, origen)
    docs.adjuntar_otros(usuario, poliza, adicionales)
    if origen is None:
        BorradorPoliza.objects.filter(usuario=usuario).delete()
    return poliza


# --- borrador (CA-8, D5) --------------------------------------------------------------------


def obtener_borrador(usuario) -> BorradorPoliza:
    """El borrador del usuario o `BorradorPoliza.DoesNotExist` (404)."""
    return BorradorPoliza.objects.get(usuario=usuario)


def guardar_borrador(usuario, datos: dict, paso: int) -> BorradorPoliza:
    borrador, _ = BorradorPoliza.objects.update_or_create(
        usuario=usuario, defaults={"datos": datos, "paso": paso}
    )
    return borrador


def descartar_borrador(usuario) -> None:
    BorradorPoliza.objects.filter(usuario=usuario).delete()
