"""Esquemas de entrada y salida de los catálogos."""

from datetime import datetime
from decimal import Decimal
from typing import Literal

from ninja import Schema
from pydantic import Field

from apps.core.limites import MAXIMO_COMISIONES_POR_RAMO, DigitosPorcentaje, Dinero
from apps.parametros.schemas import CatalogoIn, CatalogoOut
from apps.usuarios.permisos import puede


class AseguradoraIn(Schema):
    """Campos editables. `activa` no está: se cambia sólo con `PATCH …/estado` (CA-6)."""

    nombre: str = Field(max_length=150)
    # Se acepta con espacios y puntos; se guarda normalizado como NNN.NNN.NNN-D (13).
    nit: str = Field(max_length=30)
    email: str = Field("", max_length=254)
    telefono: str = Field("", max_length=40)
    direccion: str = Field("", max_length=200)
    codigo_intermediario: str = Field("", max_length=40)
    cuenta_bancaria: str = Field("", max_length=60)
    link_pago: str = Field("", max_length=255)
    pct_iva: DigitosPorcentaje = Decimal("19.00")
    pct_retencion: DigitosPorcentaje = Decimal("0.00")
    pct_retencion_iva: DigitosPorcentaje = Decimal("0.00")
    pct_retencion_ica: DigitosPorcentaje = Decimal("0.00")
    # HU-035 D4/D9: opcional; si no viene, no cambia.
    gira_neto: bool | None = None


class AseguradoraOut(Schema):
    id: int
    nombre: str
    nit: str
    email: str
    telefono: str
    direccion: str
    codigo_intermediario: str
    cuenta_bancaria: str
    link_pago: str
    pct_iva: Decimal
    pct_retencion: Decimal
    pct_retencion_iva: Decimal
    pct_retencion_ica: Decimal
    activa: bool
    gira_neto: bool = False
    ramos: int = 0
    creado_en: datetime


class EstadoAseguradoraIn(Schema):
    activa: bool


# --- ramos principales (HU-005 D13) -------------------------------------------------------


DocumentoExigible = Literal["poliza", "tarjeta_propiedad", "cedula", "contrato"]


class RamoPrincipalIn(CatalogoIn):
    nombre: str = Field(..., max_length=120, examples=["Hogar"])
    admite_beneficiario_oneroso: bool = Field(
        False, description="Los ramos de esta línea piden beneficiario oneroso (HU-013 CA-4)"
    )
    documentos_obligatorios: list[DocumentoExigible] = Field(
        default_factory=list,
        description="HU-032: documentos que se cargan al emitir una póliza de la línea",
        examples=[["poliza", "tarjeta_propiedad", "cedula"]],
    )
    aviso_cobro_por_correo: bool = Field(
        False, description="HU-060 CA-7: el correo automático de cuota por vencer sale en la línea"
    )


class RamoPrincipalOut(CatalogoOut):
    admite_beneficiario_oneroso: bool
    documentos_obligatorios: list[str]
    aviso_cobro_por_correo: bool
    ramos: int = Field(0, description="Ramos que usan la línea (con alguno no se elimina)")

    @staticmethod
    def resolve_ramos(obj):
        anotado = getattr(obj, "ramos_asociados", None)
        return anotado if anotado is not None else obj.ramos.count()


# --- ramos (HU-005) -----------------------------------------------------------------------


class ComisionIn(Schema):
    """HU-049 D5: sin `comisiones.ver` el porcentaje y los gastos se ignoran (se conservan)."""

    aseguradora_id: int
    pct: DigitosPorcentaje | None = None
    gastos_defecto: Dinero = Decimal("0.00")


class RamoIn(Schema):
    """`comisiones` reemplaza por completo las del ramo; el orden define la principal.

    El ramo principal se elige por `ramo_principal_id` (lo que envía el formulario) o, por
    compatibilidad, por su nombre en `ramo_principal`; si llegan los dos manda el id (D13).
    """

    ramo_principal_id: int | None = Field(None, examples=[1])
    ramo_principal: str | None = Field(None, max_length=120, examples=["Autos/Vehículos"])
    subramo: str = Field(max_length=120)
    calcular_iva_gastos: bool = False
    aplica_iva: bool = True
    mostrar_mapa_oportunidad: bool = True
    comisiones: list[ComisionIn] = Field(
        default_factory=list, max_length=MAXIMO_COMISIONES_POR_RAMO
    )


def _ve_comisiones(context) -> bool:
    """HU-020 RN-2: sólo quien tiene `comisiones.ver` recibe los valores de comisión."""
    request = (context or {}).get("request")
    return puede(getattr(request, "auth", None), "comisiones.ver")


class ComisionOut(Schema):
    """Comisión de un ramo con una aseguradora.

    `pct` y `gastos_defecto` salen en `null` para los perfiles sin `comisiones.ver` (HU-020,
    design.md D5); la aseguradora se conserva porque la necesita el flujo de pólizas.
    """

    aseguradora_id: int
    aseguradora_nombre: str
    aseguradora_pct_iva: Decimal
    aseguradora_activa: bool
    pct: Decimal | None
    gastos_defecto: Decimal | None

    @staticmethod
    def resolve_pct(obj, context):
        return obj.pct if _ve_comisiones(context) else None

    @staticmethod
    def resolve_gastos_defecto(obj, context):
        return obj.gastos_defecto if _ve_comisiones(context) else None

    @staticmethod
    def resolve_aseguradora_nombre(obj):
        return obj.aseguradora.nombre

    @staticmethod
    def resolve_aseguradora_pct_iva(obj):
        return obj.aseguradora.pct_iva

    @staticmethod
    def resolve_aseguradora_activa(obj):
        return obj.aseguradora.activa


class RamoOut(Schema):
    id: int
    ramo_principal_id: int
    # El nombre de la línea, como texto: la forma que ya consumían el listado y las pólizas.
    ramo_principal: str
    subramo: str
    calcular_iva_gastos: bool
    aplica_iva: bool
    mostrar_mapa_oportunidad: bool
    activo: bool
    creado_en: datetime
    comisiones: list[ComisionOut]
    aseguradora_principal: str | None
    adicionales: int
    riesgos_con_placa: bool = Field(
        False, description="HU-050: línea de vehículos (los riesgos de la colectiva llevan placa)"
    )

    @staticmethod
    def resolve_ramo_principal(obj):
        return obj.ramo_principal.nombre

    @staticmethod
    def resolve_riesgos_con_placa(obj):
        return obj.ramo_principal.riesgos_con_placa

    @staticmethod
    def resolve_comisiones(obj):
        return list(obj.comisiones.all())

    @staticmethod
    def resolve_aseguradora_principal(obj):
        comisiones = list(obj.comisiones.all())
        return comisiones[0].aseguradora.nombre if comisiones else None

    @staticmethod
    def resolve_adicionales(obj):
        return max(len(obj.comisiones.all()) - 1, 0)


class EstadoRamoIn(Schema):
    activo: bool
