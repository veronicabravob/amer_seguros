"""Esquemas de entrada y salida de los clientes."""

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

from ninja import Field, Schema

TipoCliente = Literal["Persona", "Empresa", "Consorcio"]
EstadoCliente = Literal["Prospecto", "Cliente", "Inactivo"]
TipoDocumento = Literal["C.C.", "C.E.", "NIT", "Pasaporte"]
Genero = Literal["", "Femenino", "Masculino", "Otro"]
EstadoCivil = Literal["", "Soltero(a)", "Casado(a)", "Unión libre", "Divorciado(a)", "Viudo(a)"]
Categoria = Literal["", "VIP", "Corporativo", "Referido"]


class ClienteFilaOut(Schema):
    """Una fila del listado (HU-008)."""

    id: int
    tipo: TipoCliente
    nombre: str
    tipo_documento: str
    documento: str
    telefono: str
    correo: str
    ciudad: str
    estado: EstadoCliente
    polizas: int = Field(..., description="Pólizas asociadas, calculado")
    creado_en: datetime


class ConteosOut(Schema):
    todos: int
    Cliente: int
    Prospecto: int
    Inactivo: int


class ClientePaginaOut(Schema):
    resultados: list[ClienteFilaOut]
    total: int = Field(..., description="Clientes que cumplen todos los filtros")
    total_agencia: int = Field(..., description="Todos los clientes de la agencia")
    pagina: int
    tam: int
    paginas: int
    conteos: ConteosOut = Field(..., description="Por estado, con los filtros salvo el estado")
    ciudades: list[str]


# --- HU-009: alta y borradores ---------------------------------------------------------------


class ClienteDatosIn(Schema):
    """Datos que escribe el formulario. `tipo` y `estado` no se editan aquí (design D4)."""

    tipo_documento: TipoDocumento | None = None
    documento: str = Field("", max_length=20)
    nombres: str = Field("", max_length=80)
    apellidos: str = Field("", max_length=80)
    razon_social: str = Field("", max_length=160)
    fecha_nacimiento: date | None = None
    genero: Genero = ""
    estado_civil: EstadoCivil = ""
    correo: str = Field("", max_length=254)
    telefono: str = Field("", max_length=30)
    direccion: str = Field("", max_length=160)
    pais: str = Field("Colombia", max_length=60)
    departamento: str = Field("", max_length=60)
    ciudad: str = Field("", max_length=80)
    categoria: Categoria = ""
    referido_por: str = Field("", max_length=120)
    ingreso_mensual: Decimal | None = Field(None, ge=0, max_digits=14, decimal_places=2)
    patrimonio: Decimal | None = Field(None, ge=0, max_digits=14, decimal_places=2)
    casa_propia: bool = False
    tiene_hijos: bool = False
    vehiculo_propio: bool = False
    observaciones: str = Field("", max_length=2000)
    # HU-043: representante legal (sólo Empresa y Consorcio; a una persona se le ignora).
    representante_nombre: str = Field("", max_length=160)
    representante_tipo_documento: Literal["", "C.C.", "C.E.", "Pasaporte"] = Field(
        "", description="C.C. (por omisión), C.E. o Pasaporte"
    )
    representante_documento: str = Field("", max_length=20)
    representante_fecha_nacimiento: date | None = None
    autoriza_datos: bool = False
    notif_poliza_por_vencer: bool = True
    notif_cobros_por_vencer: bool = True
    notif_soat_por_vencer: bool = False
    notif_cumpleanos: bool = False
    notif_aviso_cancelacion: bool = False


class ClienteIn(ClienteDatosIn):
    """Alta (`POST /api/clientes`). Con `borrador=true` no se exigen los mínimos (CA-6)."""

    tipo: TipoCliente
    borrador: bool = False


class BorradorIn(ClienteDatosIn):
    """Cambios de un borrador. Con `borrador=false` se completa como cliente."""

    borrador: bool = True


class ClienteOut(Schema):
    """Todos los datos del cliente (alta, borradores y, desde HU-010, la ficha)."""

    id: int
    tipo: TipoCliente
    tipo_documento: str
    documento: str
    nombre: str
    nombres: str
    apellidos: str
    razon_social: str
    fecha_nacimiento: date | None
    genero: str
    estado_civil: str
    correo: str
    telefono: str
    direccion: str
    pais: str
    departamento: str
    ciudad: str
    categoria: str
    referido_por: str
    ingreso_mensual: Decimal | None
    patrimonio: Decimal | None
    casa_propia: bool
    tiene_hijos: bool
    vehiculo_propio: bool
    observaciones: str
    representante_nombre: str
    representante_tipo_documento: str
    representante_documento: str
    representante_fecha_nacimiento: date | None
    autoriza_datos: bool
    autoriza_datos_en: datetime | None
    autoriza_datos_por: str | None = Field(
        None, description="Nombre de quien registró la autorización"
    )
    notif_poliza_por_vencer: bool
    notif_cobros_por_vencer: bool
    notif_soat_por_vencer: bool
    notif_cumpleanos: bool
    notif_aviso_cancelacion: bool
    estado: EstadoCliente
    es_borrador: bool
    creado_en: datetime
    actualizado_en: datetime

    @staticmethod
    def resolve_autoriza_datos_por(obj) -> str | None:
        usuario = obj.autoriza_datos_por
        return usuario.nombre if usuario is not None else None


class BorradorFilaOut(Schema):
    id: int
    tipo: TipoCliente
    nombre: str
    documento: str
    actualizado_en: datetime


class PosibleDuplicadoOut(Schema):
    """HU-040: un cliente existente que podría ser el mismo que se está creando."""

    id: int
    nombre: str
    tipo: str
    tipo_documento: str
    documento: str
    telefono: str
    correo: str
    estado: str
    motivos: list[str] = Field(..., description="Por qué podría ser el mismo")


class DocumentoDisponibleOut(Schema):
    disponible: bool
    documento: str = Field(..., description="El documento normalizado (o el recibido)")
    mensaje: str


# --- HU-010: ficha, pólizas, actividad y preferencias -------------------------------------


class ClienteFichaOut(ClienteOut):
    polizas: int = Field(..., description="Pólizas asociadas (tomador o asegurado), calculado")


class PolizaClienteOut(Schema):
    """Contrato de una póliza en la ficha. Hoy no hay pólizas: lo llena E4/E5."""

    id: int
    numero: str
    ramo: str
    aseguradora: str
    prima: Decimal
    estado: str


class CambioOut(Schema):
    campo: str
    antes: Any = None
    despues: Any = None


class EventoOut(Schema):
    id: int
    accion: str
    resumen: str
    usuario: str | None
    fecha: datetime
    cambios: list[CambioOut]

    @staticmethod
    def resolve_usuario(obj) -> str | None:
        return obj.usuario.nombre if obj.usuario is not None else None

    @staticmethod
    def resolve_cambios(obj) -> list[dict]:
        cambios = (obj.datos or {}).get("cambios") or {}
        return [
            {"campo": campo, "antes": valores.get("antes"), "despues": valores.get("despues")}
            for campo, valores in cambios.items()
        ]


class PreferenciasIn(Schema):
    """Cualquier subconjunto de las preferencias y la autorización de datos."""

    autoriza_datos: bool | None = None
    notif_poliza_por_vencer: bool | None = None
    notif_cobros_por_vencer: bool | None = None
    notif_soat_por_vencer: bool | None = None
    notif_cumpleanos: bool | None = None
    notif_aviso_cancelacion: bool | None = None


# --- HU-031: archivos del cliente ----------------------------------------------------------

TipoDocumentoArchivo = Literal["cedula", "rut", "camara_comercio", "autorizacion_datos", "otro"]


class ArchivoClienteOut(Schema):
    """Como `ArchivoOut` de HU-028 más el tipo de documento; sin ruta interna ni huella."""

    id: int
    nombre: str
    tamano: int = Field(..., description="Bytes")
    tipo_contenido: str
    tipo_documento: TipoDocumentoArchivo | None = Field(
        None, description="Cédula, RUT, Cámara de comercio, Autorización de datos u Otro"
    )
    tipo_documento_texto: str | None
    subido_por: str | None
    subido_en: datetime

    @staticmethod
    def resolve_tipo_documento(obj) -> str | None:
        return obj.tipo_documento or None

    @staticmethod
    def resolve_tipo_documento_texto(obj) -> str | None:
        return obj.get_tipo_documento_display() if obj.tipo_documento else None

    @staticmethod
    def resolve_subido_por(obj) -> str | None:
        return obj.creado_por.nombre if obj.creado_por_id else None

    @staticmethod
    def resolve_subido_en(obj) -> datetime:
        return obj.creado_en
