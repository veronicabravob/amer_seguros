"""Endpoints del módulo Cobros (HU-033, HU-034). Montado en `/api/cobros`.

`cobros.ver` (matriz de HU-020) para consultar Por cobrar y los recibos; el alcance lo decide
`polizas.services.polizas_visibles`. HU-034 D7: `caja.cuadrar` para la caja y los cuadres,
`caja.anular` para anular un recibo. HU-035 D7: `giros.registrar` para Por pagar a
aseguradoras y los giros, `giros.anular` para anular un giro. HU-036 D7: `comisiones.cobrar`
para las comisiones por cobrar y los pagos de comisiones, `comisiones.anular` para anular uno.
HU-037 agrega aquí sus rutas.
"""

from datetime import date

from ninja import Field, Query, Router, Schema, Status

from apps.core.filtros import Ids, Valores
from apps.core.limites import Busqueda
from apps.core.permisos import requiere_permiso
from apps.core.schemas import ErrorOut

from . import caja, comisiones, giros, recibos, recordatorios, services
from .schemas import (
    AnularGiroIn,
    AnularReciboIn,
    CajaOut,
    CerrarCajaIn,
    ClavePlantilla,
    ComisionesPorCobrarOut,
    CuadreOut,
    CuadresPaginaOut,
    DetalleComisionesOut,
    DetallePorPagarOut,
    EstadoPorCobrar,
    EstadoRecibo,
    GiroIn,
    GiroOut,
    GirosPaginaOut,
    PagoComisionIn,
    PagoComisionOut,
    PagosComisionPaginaOut,
    PlantillaCobroIn,
    PlantillaCobroOut,
    PorCobrarPaginaOut,
    PorPagarOut,
    ReciboAseguradoraIn,
    ReciboAseguradoraOut,
    ReciboOut,
    RecibosPaginaOut,
    RecordatorioEnvioIn,
    RecordatorioEnvioOut,
    RecordatorioOut,
)

router = Router(tags=["cobros"])


class AseguradorasIn(Schema):
    """HU-047: filtro de aseguradoras de giros y pagos de comisión (convención común)."""

    aseguradora: Ids = []
    aseguradora_excluir: Ids = []


ERRORES_LECTURA = {401: ErrorOut, 403: ErrorOut, 422: ErrorOut}
ERRORES_DETALLE = {**ERRORES_LECTURA, 404: ErrorOut}
ERRORES_ESCRITURA = {**ERRORES_DETALLE, 409: ErrorOut}


class PorCobrarIn(Schema):
    q: Busqueda = None
    estado: Valores(EstadoPorCobrar) = []
    aseguradora: Ids = []
    aseguradora_excluir: Ids = []
    vendedor: Ids = []
    vendedor_excluir: Ids = []
    desde: date | None = None
    hasta: date | None = None
    proximos: int | None = Field(None, ge=1, le=60, description="HU-060: vencen en N días")
    pagina: int = 1
    tam: int = services.TAM_PAGINA


@router.get(
    "/por-cobrar",
    response={200: PorCobrarPaginaOut, **ERRORES_LECTURA},
    summary="Cuotas por cobrar (HU-033)",
)
@requiere_permiso("cobros.ver")
def por_cobrar(request, filtros: Query[PorCobrarIn]):
    """Cuotas con saldo de las pólizas no canceladas, de la que vence primero.

    `q` busca por número de póliza, tomador o asegurado (nombre o documento) y aseguradora;
    `estado` (vencida, parcial, pendiente), `aseguradora`, `vendedor` y `desde`/`hasta`
    (vencimiento) se combinan.
    HU-060: `proximos=10` deja las que vencen de hoy a hoy + 10.
    HU-047: estado, aseguradora y vendedor admiten varios valores
    (`?estado=vencida&estado=parcial`) y `_excluir` (`?aseguradora_excluir=3`).
    25 por página (máx. 100). `conteos` por estado con los demás filtros; `totales` (saldo y
    vencido) del filtro completo.
    """
    datos = filtros.dict()
    pagina, tam = datos.pop("pagina"), datos.pop("tam")
    return services.listar(request.auth, services.Filtros(**datos), pagina, tam)


# --- HU-034: recibos de caja ----------------------------------------------------------------


class RecibosIn(Schema):
    q: Busqueda = None
    estado: Valores(EstadoRecibo) = []
    sede: Ids = []
    sede_excluir: Ids = []
    desde: date | None = None
    hasta: date | None = None
    pagina: int = 1
    tam: int = recibos.TAM_PAGINA


@router.get(
    "/recibos",
    response={200: RecibosPaginaOut, **ERRORES_LECTURA},
    summary="Recibos de caja (HU-034)",
)
@requiere_permiso("cobros.ver")
def listar_recibos(request, filtros: Query[RecibosIn]):
    """Del más reciente al más antiguo. `q` busca por número de recibo, cliente (nombre o
    documento) o número de póliza; `estado` (emitido, anulado), `sede` y `desde`/`hasta` (fecha
    de emisión) se combinan. `conteos` por estado con los demás filtros. HU-047: estado y sede
    admiten varios valores y `sede_excluir`."""
    datos = filtros.dict()
    pagina, tam = datos.pop("pagina"), datos.pop("tam")
    return recibos.listar(request.auth, recibos.Filtros(**datos), pagina, tam)


@router.get(
    "/recibos/{recibo_id}",
    response={200: ReciboOut, **ERRORES_DETALLE},
    summary="Recibo de caja imprimible (HU-034 CA-1)",
)
@requiere_permiso("cobros.ver")
def detalle_recibo(request, recibo_id: int):
    """Sede emisora, cliente, pólizas con sus cuotas abonadas, valor, medio y estado."""
    return recibos.detalle(request.auth, recibo_id)


@router.post(
    "/recibos/{recibo_id}/anular",
    response={200: ReciboOut, **ERRORES_ESCRITURA},
    summary="Anular un recibo de caja (HU-034 CA-4)",
)
@requiere_permiso("caja.anular")
def anular_recibo(request, recibo_id: int, data: AnularReciboIn):
    """Exige `caja.anular`. Revierte cada pago con un pago de reverso a las mismas cuotas; si el
    cuadre ya se cerró, la anulación se descuenta en el cuadre siguiente. 409 si ya está anulado;
    422 sin motivo."""
    recibos.anular(request.auth, recibo_id, data.motivo, request)
    return recibos.detalle(request.auth, recibo_id)


# --- HU-034: caja y cuadres -----------------------------------------------------------------


@router.get(
    "/caja",
    response={200: CajaOut, **ERRORES_LECTURA},
    summary="Caja en curso de una sede (HU-034 CA-3)",
)
@requiere_permiso("caja.cuadrar")
def caja_en_curso(request, sede: int | None = None):
    """Recibos sin cuadre, anulaciones pendientes, totales por medio y efectivo esperado. Por
    omisión, la sede del usuario."""
    return caja.caja(request.auth, sede)


@router.post(
    "/caja/cerrar",
    response={201: CuadreOut, **ERRORES_ESCRITURA},
    summary="Cerrar la caja de una sede (HU-034 CA-3)",
)
@requiere_permiso("caja.cuadrar")
def cerrar_caja(request, data: CerrarCajaIn):
    """Exige `caja.cuadrar`. Diferencia = contado − esperado; con diferencia, la observación es
    obligatoria. 409 si la caja no tiene movimientos o ya se cerró hoy."""
    cuadre = caja.cerrar(request.auth, data.dict(), request)
    return Status(201, caja.detalle_cuadre(request.auth, cuadre.pk))


@router.get(
    "/cuadres",
    response={200: CuadresPaginaOut, **ERRORES_LECTURA},
    summary="Cuadres de caja cerrados (HU-034)",
)
@requiere_permiso("caja.cuadrar")
def listar_cuadres(request, sede: int | None = None, pagina: int = 1, tam: int = caja.TAM_PAGINA):
    return caja.listar_cuadres(request.auth, sede, pagina, tam)


@router.get(
    "/cuadres/{cuadre_id}",
    response={200: CuadreOut, **ERRORES_DETALLE},
    summary="Detalle de un cuadre de caja (HU-034)",
)
@requiere_permiso("caja.cuadrar")
def detalle_cuadre(request, cuadre_id: int):
    return caja.detalle_cuadre(request.auth, cuadre_id)


# --- HU-035: por pagar a aseguradoras y giros -----------------------------------------------


@router.get(
    "/por-pagar",
    response={200: PorPagarOut, **ERRORES_LECTURA},
    summary="Saldo por girar a cada aseguradora (HU-035 CA-1)",
)
@requiere_permiso("giros.registrar")
def por_pagar(request):
    """Por aseguradora: recibido por AMER (neto de reversos), girado, saldo, cuotas por girar y
    pago más antiguo. Los pagos recibidos por la aseguradora o sin dato no cuentan (CA-2)."""
    return giros.resumen(request.auth)


@router.get(
    "/por-pagar/{aseguradora_id}",
    response={200: DetallePorPagarOut, **ERRORES_DETALLE},
    summary="Cuotas por girar a una aseguradora (HU-035 CA-1)",
)
@requiere_permiso("giros.registrar")
def detalle_por_pagar(request, aseguradora_id: int):
    """Cuotas con saldo por girar y saldos a favor (pendiente negativo, se descuentan)."""
    return giros.detalle(request.auth, aseguradora_id)


@router.post(
    "/giros",
    response={201: GiroOut, **ERRORES_ESCRITURA},
    summary="Registrar un giro a una aseguradora (HU-035 CA-3, CA-4)",
)
@requiere_permiso("giros.registrar")
def registrar_giro(request, data: GiroIn):
    """Cuotas elegidas (con valor parcial) o `todo`. Los saldos a favor se descuentan siempre;
    con la aseguradora en «gira neto» se descuenta la comisión. 409 si el giro no tiene saldo."""
    giro = giros.registrar(request.auth, data.dict(), request)
    return Status(201, giros.detalle_giro(request.auth, giro.pk))


@router.get(
    "/giros",
    response={200: GirosPaginaOut, **ERRORES_LECTURA},
    summary="Giros a aseguradoras (HU-035)",
)
@requiere_permiso("giros.registrar")
def listar_giros(
    request, filtros: Query[AseguradorasIn], pagina: int = 1, tam: int = giros.TAM_PAGINA
):
    """Del más reciente al más antiguo, filtrables por aseguradora (HU-047: varias o
    `aseguradora_excluir`). 25 por página (máx. 100)."""
    return giros.listar(
        request.auth,
        filtros.aseguradora,
        pagina,
        tam,
        aseguradora_excluir=filtros.aseguradora_excluir,
    )


@router.get(
    "/giros/{giro_id}",
    response={200: GiroOut, **ERRORES_DETALLE},
    summary="Comprobante de un giro (HU-035)",
)
@requiere_permiso("giros.registrar")
def detalle_giro(request, giro_id: int):
    return giros.detalle_giro(request.auth, giro_id)


@router.post(
    "/giros/{giro_id}/anular",
    response={200: GiroOut, **ERRORES_ESCRITURA},
    summary="Anular un giro (HU-035 D6)",
)
@requiere_permiso("giros.anular")
def anular_giro(request, giro_id: int, data: AnularGiroIn):
    """Exige `giros.anular`. Lo girado vuelve a quedar pendiente. 409 si ya está anulado."""
    giros.anular(request.auth, giro_id, data.motivo, request)
    return giros.detalle_giro(request.auth, giro_id)


# --- HU-036: comisiones por cobrar y pagos de comisiones ------------------------------------


@router.get(
    "/comisiones-por-cobrar",
    response={200: ComisionesPorCobrarOut, **ERRORES_LECTURA},
    summary="Comisiones por cobrar a cada aseguradora (HU-036 CA-2)",
)
@requiere_permiso("comisiones.cobrar")
def comisiones_por_cobrar(request):
    """Por aseguradora: comisión causada por lo pagado (AMER y aseguradora directo, sin los pagos
    sin dato), cobrada (pagos de comisiones y giros netos), por cobrar, cuotas y pago más
    antiguo."""
    return comisiones.resumen(request.auth)


@router.get(
    "/comisiones-por-cobrar/{aseguradora_id}",
    response={200: DetalleComisionesOut, **ERRORES_DETALLE},
    summary="Comisiones de una aseguradora por póliza y cuota (HU-036 CA-2)",
)
@requiere_permiso("comisiones.cobrar")
def detalle_comisiones(request, aseguradora_id: int, saldadas: bool = False):
    """Cuotas con comisión por cobrar o cobrada de más; con `saldadas`, también las cobradas."""
    return comisiones.detalle(request.auth, aseguradora_id, saldadas)


@router.post(
    "/pagos-comision",
    response={201: PagoComisionOut, **ERRORES_ESCRITURA},
    summary="Registrar un pago de comisiones de una aseguradora (HU-036 CA-3)",
)
@requiere_permiso("comisiones.cobrar")
def registrar_pago_comision(request, data: PagoComisionIn):
    """Cuotas elegidas (con valor parcial) o `todo` (con `valor`, de lo más antiguo a lo más
    nuevo). Lo cobrado de más se descuenta siempre. 409 si el pago no tiene saldo."""
    pago = comisiones.registrar(request.auth, data.dict(), request)
    return Status(201, comisiones.detalle_pago(request.auth, pago.pk))


@router.get(
    "/pagos-comision",
    response={200: PagosComisionPaginaOut, **ERRORES_LECTURA},
    summary="Pagos de comisiones recibidos (HU-036)",
)
@requiere_permiso("comisiones.cobrar")
def listar_pagos_comision(
    request, filtros: Query[AseguradorasIn], pagina: int = 1, tam: int = comisiones.TAM_PAGINA
):
    """Del más reciente al más antiguo, filtrables por aseguradora (HU-047: varias o
    `aseguradora_excluir`). 25 por página (máx. 100)."""
    return comisiones.listar(
        request.auth,
        filtros.aseguradora,
        pagina,
        tam,
        aseguradora_excluir=filtros.aseguradora_excluir,
    )


@router.get(
    "/pagos-comision/{pago_id}",
    response={200: PagoComisionOut, **ERRORES_DETALLE},
    summary="Comprobante de un pago de comisiones (HU-036)",
)
@requiere_permiso("comisiones.cobrar")
def detalle_pago_comision(request, pago_id: int):
    return comisiones.detalle_pago(request.auth, pago_id)


@router.post(
    "/pagos-comision/{pago_id}/anular",
    response={200: PagoComisionOut, **ERRORES_ESCRITURA},
    summary="Anular un pago de comisiones (HU-036 D6)",
)
@requiere_permiso("comisiones.anular")
def anular_pago_comision(request, pago_id: int, data: AnularGiroIn):
    """Exige `comisiones.anular`. Lo cobrado vuelve a quedar por cobrar. 409 si ya está anulado."""
    comisiones.anular(request.auth, pago_id, data.motivo, request)
    return comisiones.detalle_pago(request.auth, pago_id)


# --- HU-060: recordatorios de pago ----------------------------------------------------------


@router.get(
    "/plantillas",
    response={200: list[PlantillaCobroOut], **ERRORES_LECTURA},
    summary="Plantillas del recordatorio de pago (HU-060 CA-5)",
)
@requiere_permiso("cobros.ver")
def listar_plantillas(request):
    return recordatorios.listar_plantillas()


@router.put(
    "/plantillas/{clave}",
    response={200: PlantillaCobroOut, **ERRORES_ESCRITURA},
    summary="Editar una plantilla del recordatorio (HU-060 CA-5)",
)
@requiere_permiso("cobros.registrar")
def guardar_plantilla(request, clave: str, data: PlantillaCobroIn):
    """Con `cobros.registrar`. Sólo admite los campos de la plantilla (`{cliente}`, `{valor}`…)."""
    return recordatorios.guardar_plantilla(request.auth, clave, data.texto, request)


@router.delete(
    "/plantillas/{clave}",
    response={200: PlantillaCobroOut, **ERRORES_ESCRITURA},
    summary="Volver al texto de fábrica (HU-060 CA-5)",
)
@requiere_permiso("cobros.registrar")
def restaurar_plantilla(request, clave: str):
    return recordatorios.restaurar_plantilla(request.auth, clave, request)


@router.get(
    "/cuotas/{cuota_id}/recordatorio",
    response={200: RecordatorioOut, **ERRORES_DETALLE},
    summary="Mensaje del recordatorio de una cuota (HU-060 CA-4)",
)
@requiere_permiso("cobros.ver")
def recordatorio_de_cuota(request, cuota_id: int, plantilla: ClavePlantilla | None = None):
    """Sin `plantilla`: riesgo de cancelación si la cuota venció; si no, recordatorio."""
    return recordatorios.de_cuota(request.auth, cuota_id, plantilla)


@router.get(
    "/clientes/{cliente_id}/recordatorio",
    response={200: RecordatorioOut, **ERRORES_ESCRITURA},
    summary="Un mensaje con todas las cuotas por vencer del cliente (HU-060 CA-8)",
)
@requiere_permiso("cobros.ver")
def recordatorio_de_cliente(request, cliente_id: int, dias: int | None = Query(None, ge=1, le=60)):
    return recordatorios.de_cliente(request.auth, cliente_id, dias)


@router.post(
    "/recordatorios",
    response={201: RecordatorioEnvioOut, **ERRORES_ESCRITURA},
    summary="Registrar el recordatorio enviado por WhatsApp (HU-060 CA-6)",
)
@requiere_permiso("cobros.registrar")
def registrar_recordatorio(request, data: RecordatorioEnvioIn):
    """Con `cobros.registrar`. 409 `ya_enviado` si ya se envió (RN-2): repetir con
    `confirmar=true`; 409 `sin_autorizacion` si el cliente no autorizó los avisos (RN-1)."""
    resultado = recordatorios.registrar_envio(
        request.auth, data.cuotas, data.plantilla, data.confirmar, request
    )
    return Status(201, resultado)


@router.patch(
    "/cuotas/{cuota_id}/recibo",
    response={200: ReciboAseguradoraOut, **ERRORES_ESCRITURA},
    summary="N.º de recibo de la aseguradora de la cuota (HU-060 CA-4b)",
)
@requiere_permiso("cobros.registrar")
def cambiar_recibo(request, cuota_id: int, data: ReciboAseguradoraIn):
    """Con `cobros.registrar`."""
    return recordatorios.cambiar_recibo(
        request.auth, cuota_id, data.numero_recibo_aseguradora, request
    )
