"""Endpoints de clientes (HU-008..011). Montado en `/api/clientes`.

Permisos de la matriz de HU-020 (`apps/usuarios/permisos.py`) con `requiere_permiso`:

- `clientes.ver`: listado, ficha, pólizas y actividad.
- `clientes.crear`: alta, validar documento y borradores (retomar un borrador es terminar un
  alta: el borrador aún no es un cliente registrado).
- `clientes.editar`: editar datos, preferencias de notificación y cambiar el estado.
- HU-031, archivos del cliente: listar y descargar con `clientes.ver`; cargar y eliminar con
  `clientes.editar` (Recepción crea clientes pero no los edita: sólo consulta sus archivos).

Las rutas fijas (`validar-documento`, `posibles-duplicados`, `borradores`) se declaran antes que
las de `/{cliente_id}`.
"""

from ninja import File, Form, Query, Router, Schema, Status
from ninja.files import UploadedFile

from apps.core import adjuntos, lotes
from apps.core.filtros import Textos, Valores
from apps.core.limites import Busqueda
from apps.core.permisos import requiere_permiso
from apps.core.schemas import ErrorOut, LoteIn, LoteOut

from . import archivos, services
from .schemas import (
    ArchivoClienteOut,
    BorradorFilaOut,
    BorradorIn,
    ClienteDatosIn,
    ClienteFichaOut,
    ClienteIn,
    ClienteOut,
    ClientePaginaOut,
    DocumentoDisponibleOut,
    EstadoCliente,
    EventoOut,
    PolizaClienteOut,
    PosibleDuplicadoOut,
    PreferenciasIn,
    TipoCliente,
    TipoDocumento,
)

router = Router(tags=["clientes"])

ERRORES_LECTURA = {401: ErrorOut, 403: ErrorOut, 404: ErrorOut}
ERRORES_ESCRITURA = {401: ErrorOut, 403: ErrorOut, 404: ErrorOut, 409: ErrorOut, 422: ErrorOut}


class FiltrosIn(Schema):
    """HU-047: `?estado=Cliente&estado=Prospecto`, `?tipo_excluir=Consorcio`,
    `?ciudad=Tunja&ciudad=…` (la ciudad no se parte por comas). Ver `apps.core.filtros`."""

    q: Busqueda = None
    estado: Valores(EstadoCliente) = []
    tipo: Valores(TipoCliente) = []
    tipo_excluir: Valores(TipoCliente) = []
    ciudad: Textos = []
    ciudad_excluir: Textos = []
    seleccionables: bool = False
    pagina: int = 1
    tam: int = services.TAM_PAGINA


@router.get(
    "",
    response={200: ClientePaginaOut, **ERRORES_LECTURA, 422: ErrorOut},
    summary="Listar clientes paginados",
)
@requiere_permiso("clientes.ver")
def listar(request, filtros: Query[FiltrosIn]):
    """Búsqueda por nombre, documento o correo; filtros combinables; 25 por página."""
    datos = filtros.dict()
    pagina, tam = datos.pop("pagina"), datos.pop("tam")
    return services.listar_clientes(services.Filtros(**datos), pagina=pagina, tam=tam)


@router.post("", response={201: ClienteOut, **ERRORES_ESCRITURA}, summary="Crear cliente")
@requiere_permiso("clientes.crear")
def crear(request, data: ClienteIn):
    """Nace Prospecto (RN-2). Con `borrador=true` se guarda sin exigir los mínimos (CA-6)."""
    datos = data.dict()
    borrador = datos.pop("borrador")
    return Status(201, services.crear_cliente(request.auth, datos, borrador=borrador))


@router.get(
    "/validar-documento",
    response={200: DocumentoDisponibleOut, **ERRORES_LECTURA},
    summary="¿Está libre este documento?",
)
@requiere_permiso("clientes.crear")
def validar_documento(
    request, tipo_documento: TipoDocumento, doc: str = "", excluir: int | None = None
):
    """Formato y unicidad del documento (RN-1); no crea nada. `excluir`: el propio cliente."""
    return services.validar_documento(tipo_documento, doc, excluir_id=excluir)


@router.get(
    "/posibles-duplicados",
    response={200: list[PosibleDuplicadoOut], **ERRORES_LECTURA},
    summary="Clientes que podrían ser el mismo que se está creando",
)
@requiere_permiso("clientes.crear")
def posibles_duplicados(
    request,
    nombres: str = "",
    apellidos: str = "",
    razon_social: str = "",
    tipo_documento: str = "",
    doc: str = "",
    telefono: str = "",
    correo: str = "",
    excluir: int | None = None,
):
    """HU-040: mismo nombre, teléfono, correo o número de documento (también con otro tipo).
    Es un aviso: no impide crear el cliente."""
    return services.posibles_duplicados(
        nombres=nombres,
        apellidos=apellidos,
        razon_social=razon_social,
        tipo_documento=tipo_documento,
        documento=doc,
        telefono=telefono,
        correo=correo,
        excluir_id=excluir,
    )


@router.get(
    "/borradores",
    response={200: list[BorradorFilaOut], **ERRORES_LECTURA},
    summary="Borradores de cliente pendientes",
)
@requiere_permiso("clientes.crear")
def listar_borradores(request):
    return services.listar_borradores()


@router.get(
    "/borradores/{borrador_id}",
    response={200: ClienteOut, **ERRORES_LECTURA},
    summary="Un borrador para retomarlo",
)
@requiere_permiso("clientes.crear")
def obtener_borrador(request, borrador_id: int):
    return services.obtener_borrador(borrador_id)


@router.put(
    "/borradores/{borrador_id}",
    response={200: ClienteOut, **ERRORES_ESCRITURA},
    summary="Guardar o completar un borrador",
)
@requiere_permiso("clientes.crear")
def actualizar_borrador(request, borrador_id: int, data: BorradorIn):
    """Con `borrador=false` valida los mínimos y lo registra como cliente Prospecto."""
    datos = data.dict()
    borrador = datos.pop("borrador")
    return services.actualizar_borrador(request.auth, borrador_id, datos, borrador=borrador)


@router.delete(
    "/borradores/{borrador_id}",
    response={204: None, **ERRORES_ESCRITURA},
    summary="Descartar un borrador",
)
@requiere_permiso("clientes.crear")
def descartar_borrador(request, borrador_id: int):
    services.descartar_borrador(request.auth, borrador_id)
    return Status(204, None)


# --- HU-024: acciones masivas -------------------------------------------------------------


@router.post(
    "/acciones-masivas",
    response={200: LoteOut, **ERRORES_LECTURA, 422: ErrorOut},
    summary="Aplicar una acción a varios clientes",
)
@requiere_permiso("clientes.ver")
def acciones_masivas(request, data: LoteIn):
    """Una petición por lote con el resultado de cada cliente (HU-024 D3)."""
    return lotes.ejecutar_lote(request.auth, "clientes", data.accion, data.ids, request)


# --- HU-010: ficha -------------------------------------------------------------------------


@router.get(
    "/{cliente_id}", response={200: ClienteFichaOut, **ERRORES_LECTURA}, summary="Ficha del cliente"
)
@requiere_permiso("clientes.ver")
def obtener(request, cliente_id: int):
    """Datos, preferencias y conteo de pólizas. Un borrador o un id inexistente → 404."""
    return services.obtener_cliente(cliente_id)


@router.get(
    "/{cliente_id}/polizas",
    response={200: list[PolizaClienteOut], **ERRORES_LECTURA},
    summary="Pólizas del cliente (tomador o asegurado)",
)
@requiere_permiso("clientes.ver")
def polizas(request, cliente_id: int):
    return services.polizas_del_cliente(services.obtener_cliente(cliente_id), request.auth)


@router.get(
    "/{cliente_id}/actividad",
    response={200: list[EventoOut], **ERRORES_LECTURA},
    summary="Últimos 10 eventos del cliente",
)
@requiere_permiso("clientes.ver")
def actividad(request, cliente_id: int):
    return services.actividad_del_cliente(services.obtener_cliente(cliente_id))


@router.patch(
    "/{cliente_id}/notificaciones",
    response={200: ClienteFichaOut, **ERRORES_ESCRITURA},
    summary="Cambiar preferencias de notificación",
)
@requiere_permiso("clientes.editar")
def notificaciones(request, cliente_id: int, data: PreferenciasIn):
    cambios = data.dict(exclude_none=True)
    return services.cambiar_preferencias(request.auth, cliente_id, cambios)


# --- HU-011: edición y estado --------------------------------------------------------------


class EstadoIn(Schema):
    estado: EstadoCliente


@router.put(
    "/{cliente_id}", response={200: ClienteFichaOut, **ERRORES_ESCRITURA}, summary="Editar cliente"
)
@requiere_permiso("clientes.editar")
def editar(request, cliente_id: int, data: ClienteDatosIn):
    """Mismas reglas del alta. El documento no cambia si hay pólizas emitidas (CA-2)."""
    return services.editar_cliente(request.auth, cliente_id, data.dict())


@router.patch(
    "/{cliente_id}/estado",
    response={200: ClienteFichaOut, **ERRORES_ESCRITURA},
    summary="Cambiar el estado del cliente",
)
@requiere_permiso("clientes.editar")
def cambiar_estado(request, cliente_id: int, data: EstadoIn):
    """Prospecto→Cliente, Cliente→Inactivo, Inactivo→Cliente (RN-1); no inactiva con vigentes."""
    return services.cambiar_estado_cliente(request.auth, cliente_id, data.estado)


# --- HU-031: archivos del cliente ------------------------------------------------------------


@router.get(
    "/{cliente_id}/archivos",
    response={200: list[ArchivoClienteOut], **ERRORES_LECTURA},
    summary="Archivos del cliente (HU-031)",
)
@requiere_permiso("clientes.ver")
def listar_archivos(request, cliente_id: int):
    """Los no eliminados, del más reciente al más antiguo."""
    return archivos.listar(cliente_id)


@router.post(
    "/{cliente_id}/archivos",
    response={201: ArchivoClienteOut, **ERRORES_ESCRITURA},
    summary="Cargar un archivo del cliente (HU-031, multipart)",
)
@requiere_permiso("clientes.editar")
def cargar_archivo(
    request,
    cliente_id: int,
    archivo: UploadedFile | None = File(None),
    tipo_documento: str | None = Form(None),
):
    """PDF, JPG o PNG de hasta 10 MB, validado por contenido → 201; si no, 422 en `archivo`.

    `tipo_documento` (opcional): `cedula`, `rut`, `camara_comercio`, `autorizacion_datos` u
    `otro`; otro valor → 422 en `tipo_documento`.
    """
    registro = archivos.subir(request.auth, cliente_id, archivo, tipo_documento, request)
    return Status(201, registro)


@router.get(
    "/{cliente_id}/archivos/{archivo_id}/descarga",
    response={200: None, **ERRORES_LECTURA},
    summary="Descargar el archivo original del cliente (HU-031)",
)
@requiere_permiso("clientes.ver")
def descargar_archivo(request, cliente_id: int, archivo_id: int):
    """El documento tal cual se cargó, como adjunto con su nombre original. Eliminado → 404."""
    return adjuntos.respuesta_descarga(archivos.para_descargar(cliente_id, archivo_id))


@router.delete(
    "/{cliente_id}/archivos/{archivo_id}",
    response={204: None, **ERRORES_LECTURA},
    summary="Eliminar un archivo del cliente (HU-031, lógico)",
)
@requiere_permiso("clientes.editar")
def eliminar_archivo(request, cliente_id: int, archivo_id: int):
    """Deja de listarse pero se conserva para auditoría (RN-3)."""
    archivos.eliminar(request.auth, cliente_id, archivo_id, request)
    return Status(204, None)
