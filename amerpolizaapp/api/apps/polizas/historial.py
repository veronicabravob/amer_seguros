"""Historial de la póliza (HU-030 CA-4, CA-5, design D6–D8).

Una sola fuente: la bitácora de eventos (`apps.core.Bitacora`), que cada acción escribe al
ocurrir (append-only, RN-2). El historial es una vista de esa bitácora:

- todos los eventos de la póliza (creación, anexos, cambios de estado, archivos, cobros, pagos,
  siniestros), y
- de la cadena de renovaciones (HU-016), el alta de la póliza de origen y de sus renovaciones, para
  ver de dónde viene y a dónde fue sin salir de la pestaña.

Cada entrada lleva su tipo, autor y fecha, en orden cronológico inverso. No hay endpoints de
edición ni de borrado (CA-5).
"""

from django.db.models import Q

from apps.core.models import Bitacora

from . import services
from .models import Poliza

ENTIDAD = Poliza._meta.label

CREACION = "creacion"
RENOVACION = "renovacion"
ESTADO = "estado"
EDICION = "edicion"
TIPOS_EXPLICITOS = {"anexo", "archivo", "cobro", "pago", "siniestro", "riesgo"}

ETIQUETAS = {
    CREACION: "Creación",
    RENOVACION: "Renovación",
    ESTADO: "Cambio de estado",
    EDICION: "Edición",
    "anexo": "Anexo",
    "archivo": "Archivo",
    "cobro": "Gestión de cobro",
    "pago": "Pago",
    "siniestro": "Siniestro",
    "riesgo": "Riesgo",  # HU-050
}


def cadena(poliza: Poliza) -> list[Poliza]:
    """Las pólizas de la cadena de renovaciones de `poliza`, sin ella (origen y renovaciones)."""
    vistas, resultado = {poliza.pk}, []
    actual = poliza.poliza_origen
    while actual is not None and actual.pk not in vistas:
        vistas.add(actual.pk)
        resultado.append(actual)
        actual = actual.poliza_origen
    pendientes = list(poliza.renovaciones.all())
    while pendientes:
        siguiente = pendientes.pop()
        if siguiente.pk in vistas:
            continue
        vistas.add(siguiente.pk)
        resultado.append(siguiente)
        pendientes.extend(siguiente.renovaciones.all())
    return resultado


def tipo_de(evento: Bitacora, poliza_id: int) -> str:
    tipo = (evento.datos or {}).get("tipo")
    if tipo in TIPOS_EXPLICITOS:
        return tipo
    if evento.entidad_id != str(poliza_id):
        return RENOVACION
    if evento.accion == Bitacora.Accion.CREAR:
        return CREACION
    if evento.accion == Bitacora.Accion.CAMBIAR_ESTADO:
        return RENOVACION if (evento.datos or {}).get("renovacion_id") else ESTADO
    return EDICION


def historial(usuario, poliza_id: int) -> list[dict]:
    """`GET /api/polizas/{id}/historial` (CA-4): eventos de la póliza y de su cadena."""
    poliza = services.obtener_poliza(usuario, poliza_id)
    numeros = {str(p.pk): p.numero for p in cadena(poliza)}
    condicion = Q(entidad_id=str(poliza.pk))
    if numeros:
        condicion |= Q(entidad_id__in=list(numeros), accion=Bitacora.Accion.CREAR)
    eventos = (
        Bitacora.objects.filter(Q(entidad=ENTIDAD) & condicion)
        .select_related("usuario")
        .order_by("-fecha", "-id")
    )
    resultado = []
    for evento in eventos:
        otra = evento.entidad_id != str(poliza.pk)
        if otra and (evento.datos or {}).get("tipo"):
            continue  # de las otras pólizas de la cadena sólo interesa su alta, no su expediente
        tipo = tipo_de(evento, poliza.pk)
        cambios = (evento.datos or {}).get("cambios") or {}
        resultado.append(
            {
                "id": evento.pk,
                "tipo": tipo,
                "etiqueta": ETIQUETAS[tipo],
                "resumen": evento.resumen,
                "usuario": evento.usuario.nombre if evento.usuario_id else None,
                "fecha": evento.fecha,
                "poliza_id": int(evento.entidad_id),
                "poliza_numero": numeros.get(evento.entidad_id, poliza.numero),
                "cambios": [
                    {"campo": c, "antes": v.get("antes"), "despues": v.get("despues")}
                    for c, v in cambios.items()
                ],
            }
        )
    return resultado
