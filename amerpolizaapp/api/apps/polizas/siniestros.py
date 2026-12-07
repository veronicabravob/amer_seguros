"""Siniestros de la póliza (HU-030, design D1–D5).

- `registrar(usuario, poliza_id, datos)`: fecha de ocurrencia, descripción y valor reclamado, en
  estado "Solicitado" (CA-1). Una ocurrencia fuera de la vigencia exige confirmación (CA-3).
- `cambiar_estado(usuario, siniestro_id, estado_id)`: cualquier estado activo del catálogo distinto
  del actual (RN-3, D3), con quién y cuándo (CA-2, RN-1).
- `actualizar_gestion(usuario, siniestro_id, datos)` (HU-053): número de radicado y observación
  de la gestión; cada cambio queda en `EdicionSiniestro` y en la actividad de la póliza.
"""

from datetime import date

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Max

from apps.core.busqueda import normalizar
from apps.core.excepciones import ReglaDeNegocio
from apps.core.models import Bitacora
from apps.core.services import guardar, registrar_evento
from apps.parametros.models import EstadoSiniestro

from . import services
from .models import (
    LARGO_RADICADO,
    MAX_OBSERVACION_SINIESTRO,
    CambioEstadoSiniestro,
    EdicionSiniestro,
    Siniestro,
)

ESTADO_INICIAL = "Solicitado"

MENSAJE_SIN_ESTADO_INICIAL = (
    f'Falta el estado "{ESTADO_INICIAL}" activo en el catálogo de estados de siniestro'
)
MENSAJE_FUERA_DE_VIGENCIA = (
    "La fecha de ocurrencia ({fecha}) está fuera de la vigencia de la póliza ({inicio} a {fin}). "
    "Confirma para registrarlo de todos modos"
)
MENSAJE_FECHA_FUTURA = "La fecha de ocurrencia no puede ser posterior a hoy"
MENSAJE_FECHA = "Indica la fecha de ocurrencia"
MENSAJE_DESCRIPCION = "Describe qué ocurrió"
MENSAJE_VALOR = "El valor reclamado debe ser mayor que cero"
MENSAJE_ESTADO = "Elige un estado activo del catálogo"
MENSAJE_MISMO_ESTADO = "El siniestro ya está en ese estado"
MENSAJE_RADICADO_LARGO = f"El número de radicado admite hasta {LARGO_RADICADO} caracteres"
MENSAJE_OBSERVACION_LARGA = f"La observación admite hasta {MAX_OBSERVACION_SINIESTRO} caracteres"


def _dia(fecha: date) -> str:
    return fecha.strftime("%d/%m/%Y")


def estado_inicial() -> EstadoSiniestro:
    estado = EstadoSiniestro.objects.filter(
        nombre_normalizado=normalizar(ESTADO_INICIAL), activo=True
    ).first()
    if estado is None:
        raise ReglaDeNegocio("sin_estado_inicial", MENSAJE_SIN_ESTADO_INICIAL)
    return estado


def fuera_de_vigencia(poliza, fecha: date) -> bool:
    return not poliza.fecha_inicio <= fecha <= poliza.fecha_fin


def listar(usuario, poliza_id: int):
    poliza = services.obtener_poliza(usuario, poliza_id)
    return list(
        poliza.siniestros.select_related("estado", "creado_por")
        .prefetch_related(
            "cambios__estado_anterior",
            "cambios__estado_nuevo",
            "cambios__creado_por",
            "ediciones__creado_por",
        )
        .order_by("-numero")
    )


def limpiar_radicado(valor: str | None) -> str:
    """HU-053: sin espacios a los lados ni repetidos; hasta 40 caracteres (422 si no cabe)."""
    texto = " ".join((valor or "").split())
    if len(texto) > LARGO_RADICADO:
        raise ValidationError({"numero_radicado": MENSAJE_RADICADO_LARGO})
    return texto


def limpiar_observacion(valor: str | None) -> str:
    """HU-053: sin espacios a los lados (se conservan los saltos de línea); hasta 2000."""
    texto = (valor or "").strip()
    if len(texto) > MAX_OBSERVACION_SINIESTRO:
        raise ValidationError({"observacion": MENSAJE_OBSERVACION_LARGA})
    return texto


def _validar(poliza, datos: dict) -> None:
    errores = {}
    fecha = datos.get("fecha_ocurrencia")
    if fecha is None:
        errores["fecha_ocurrencia"] = MENSAJE_FECHA
    elif fecha > services.hoy():
        errores["fecha_ocurrencia"] = MENSAJE_FECHA_FUTURA
    if not (datos.get("descripcion") or "").strip():
        errores["descripcion"] = MENSAJE_DESCRIPCION
    valor = datos.get("valor_reclamado")
    if valor is None or valor <= 0:
        errores["valor_reclamado"] = MENSAJE_VALOR
    if errores:
        raise ValidationError(errores)


@transaction.atomic
def registrar(usuario, poliza_id: int, datos: dict, request=None) -> Siniestro:
    """`POST /api/polizas/{id}/siniestros`: 403 sin edición, 409 fuera de vigencia sin confirmar."""
    poliza = services.obtener_poliza(usuario, poliza_id)
    services.exigir_edicion(usuario, poliza, request)
    _validar(poliza, datos)
    radicado = limpiar_radicado(datos.get("numero_radicado"))
    observacion = limpiar_observacion(datos.get("observacion"))
    fecha = datos["fecha_ocurrencia"]
    fuera = fuera_de_vigencia(poliza, fecha)
    if fuera and not datos.get("confirmar_fuera_de_vigencia"):
        raise ReglaDeNegocio(
            "fuera_de_vigencia",
            MENSAJE_FUERA_DE_VIGENCIA.format(
                fecha=_dia(fecha), inicio=_dia(poliza.fecha_inicio), fin=_dia(poliza.fecha_fin)
            ),
            "fecha_ocurrencia",
        )
    estado = estado_inicial()
    numero = (poliza.siniestros.aggregate(m=Max("numero"))["m"] or 0) + 1
    siniestro = guardar(
        Siniestro(
            poliza=poliza,
            numero=numero,
            fecha_ocurrencia=fecha,
            descripcion=" ".join(datos["descripcion"].split()),
            valor_reclamado=datos["valor_reclamado"],
            estado=estado,
            fuera_de_vigencia=fuera,
            numero_radicado=radicado,
            observacion=observacion,
        ),
        usuario,
    )
    guardar(
        CambioEstadoSiniestro(siniestro=siniestro, estado_anterior=None, estado_nuevo=estado),
        usuario,
    )
    registrar_evento(
        usuario,
        Bitacora.Accion.CREAR,
        poliza,
        resumen=f"Registró el siniestro N.º {numero} ({estado.nombre})"
        + (" fuera de la vigencia" if fuera else ""),
        datos={"tipo": "siniestro", "siniestro_id": siniestro.pk, "numero": numero},
    )
    return siniestro


@transaction.atomic
def cambiar_estado(usuario, siniestro_id: int, estado_id: int | None, request=None) -> Siniestro:
    """`PATCH /api/siniestros/{id}/estado` (CA-2): deja la traza con autor y fecha (RN-1)."""
    siniestro = (
        Siniestro.objects.select_related("poliza", "estado")
        .select_for_update()
        .get(pk=siniestro_id, poliza__in=services.polizas_visibles(usuario))
    )
    services.exigir_edicion(usuario, siniestro.poliza, request)
    nuevo = EstadoSiniestro.objects.filter(pk=estado_id, activo=True).first()
    if nuevo is None:
        raise ValidationError({"estado_id": MENSAJE_ESTADO})
    if nuevo.pk == siniestro.estado_id:
        raise ReglaDeNegocio("mismo_estado", MENSAJE_MISMO_ESTADO, "estado_id")
    anterior = siniestro.estado
    siniestro.estado = nuevo
    guardar(siniestro, usuario)
    guardar(
        CambioEstadoSiniestro(siniestro=siniestro, estado_anterior=anterior, estado_nuevo=nuevo),
        usuario,
    )
    registrar_evento(
        usuario,
        Bitacora.Accion.CAMBIAR_ESTADO,
        siniestro.poliza,
        resumen=f"Siniestro N.º {siniestro.numero}: {anterior.nombre} → {nuevo.nombre}",
        datos={
            "tipo": "siniestro",
            "siniestro_id": siniestro.pk,
            "cambios": {"estado": {"antes": anterior.nombre, "despues": nuevo.nombre}},
        },
    )
    return siniestro


# --- HU-053: número de radicado y observación de la gestión ---------------------------------

CAMPOS_GESTION = {
    EdicionSiniestro.Campo.NUMERO_RADICADO: limpiar_radicado,
    EdicionSiniestro.Campo.OBSERVACION: limpiar_observacion,
}


@transaction.atomic
def actualizar_gestion(usuario, siniestro_id: int, datos: dict, request=None) -> Siniestro:
    """`PATCH /api/siniestros/{id}` (HU-053): cambia el radicado y/o la observación.

    Sólo se tocan los campos que vienen (no `None`). Cada valor que cambia deja una
    `EdicionSiniestro` (antes, después, quién y cuándo) y un evento en la actividad de la póliza;
    si nada cambia no escribe nada.
    """
    siniestro = (
        Siniestro.objects.select_related("poliza")
        .select_for_update()
        .get(pk=siniestro_id, poliza__in=services.polizas_visibles(usuario))
    )
    services.exigir_edicion(usuario, siniestro.poliza, request)
    nuevos = {
        campo: limpiar(datos[campo])
        for campo, limpiar in CAMPOS_GESTION.items()
        if datos.get(campo) is not None
    }
    cambios = {
        campo: (getattr(siniestro, campo), valor)
        for campo, valor in nuevos.items()
        if getattr(siniestro, campo) != valor
    }
    if not cambios:
        return siniestro
    for campo, (_antes, despues) in cambios.items():
        setattr(siniestro, campo, despues)
    guardar(siniestro, usuario)
    for campo, (antes, despues) in cambios.items():
        guardar(
            EdicionSiniestro(siniestro=siniestro, campo=campo, antes=antes, despues=despues),
            usuario,
        )
    etiquetas = [EdicionSiniestro.Campo(c).label.lower() for c in cambios]
    registrar_evento(
        usuario,
        Bitacora.Accion.EDITAR,
        siniestro.poliza,
        resumen=f"Siniestro N.º {siniestro.numero}: actualizó {' y '.join(etiquetas)}",
        datos={
            "tipo": "siniestro",
            "siniestro_id": siniestro.pk,
            "cambios": {
                EdicionSiniestro.Campo(c).label: {"antes": antes, "despues": despues}
                for c, (antes, despues) in cambios.items()
            },
        },
    )
    return siniestro
