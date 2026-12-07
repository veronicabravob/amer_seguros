"""HU-048: los esquemas de entrada no son más laxos que las columnas que alimentan.

SQLite no aplica `max_length` ni `max_digits`; PostgreSQL sí (y respondía 500). Esta prueba
recorre una lista explícita de pares esquema → modelo y exige, para cada campo con el mismo
nombre (o el que indica `RENOMBRADOS`):

- Texto (`CharField`, `EmailField`, `TextField` con `max_length`): el esquema declara
  `max_length` y no es mayor que el del modelo, o es un `Literal`/enum cuyos valores caben.
- Campo con opciones (`choices`): el esquema es un `Literal`/enum con valores válidos, salvo las
  excepciones de `OPCIONES_VALIDADAS_EN_SERVICIO` (el servicio responde un 422 por campo).
- Decimal: el esquema declara `max_digits` y `decimal_places`, y no admite más dígitos enteros
  ni más decimales que la columna.
- Entero: el esquema acota el máximo (`le`/`lt`) dentro del rango de la columna.
"""

import enum
import types
import typing

import pytest
from django.db import models

from apps.catalogos.models import Aseguradora, ComisionRamo, Ramo, RamoPrincipal
from apps.catalogos.schemas import AseguradoraIn, ComisionIn, RamoIn, RamoPrincipalIn
from apps.clientes.models import Cliente
from apps.clientes.schemas import ClienteDatosIn
from apps.cobros.models import CuadreCaja, GiroAseguradora, PagoComisionAseguradora, ReciboCaja
from apps.cobros.schemas import (
    AnularGiroIn,
    AnularReciboIn,
    CerrarCajaIn,
    GiroIn,
    PagoComisionIn,
)
from apps.comisiones.models import ComisionAnualVendedor, Vendedor
from apps.comisiones.schemas import ComisionAnualIn, VendedorIn
from apps.parametros.models import Cobertura, EstadoSiniestro, MotivoPoliza
from apps.parametros.schemas import CatalogoIn, EstadoSiniestroIn, MotivoIn
from apps.polizas.models import (
    Anexo,
    ArchivoPoliza,
    GestionCobro,
    PagoCobro,
    Poliza,
    RiesgoPoliza,
    Siniestro,
)
from apps.polizas.schemas import PolizaIn
from apps.polizas.schemas_expediente import (
    AnexoIn,
    ArchivoDescripcionIn,
    GestionIn,
    PagoIn,
    SiniestroGestionIn,
    SiniestroIn,
)
from apps.polizas.schemas_riesgos import RetiroRiesgoIn, RiesgoIn
from apps.sedes.models import Sede
from apps.sedes.schemas import SedeIn
from apps.usuarios.models import Usuario
from apps.usuarios.schemas import UsuarioCrearIn, UsuarioEditarIn

PARES = [
    (AseguradoraIn, Aseguradora),
    (RamoPrincipalIn, RamoPrincipal),
    (RamoIn, Ramo),
    (ComisionIn, ComisionRamo),
    (ClienteDatosIn, Cliente),
    (AnularReciboIn, ReciboCaja),
    (CerrarCajaIn, CuadreCaja),
    (GiroIn, GiroAseguradora),
    (AnularGiroIn, GiroAseguradora),
    (PagoComisionIn, PagoComisionAseguradora),
    (ComisionAnualIn, ComisionAnualVendedor),
    (VendedorIn, Vendedor),
    (CatalogoIn, Cobertura),
    (MotivoIn, MotivoPoliza),
    (EstadoSiniestroIn, EstadoSiniestro),
    (PolizaIn, Poliza),
    (AnexoIn, Anexo),
    (GestionIn, GestionCobro),
    (PagoIn, PagoCobro),
    (SiniestroIn, Siniestro),
    (SiniestroGestionIn, Siniestro),  # HU-053
    (ArchivoDescripcionIn, ArchivoPoliza),  # HU-052
    (RiesgoIn, RiesgoPoliza),  # HU-050
    (RetiroRiesgoIn, RiesgoPoliza),
    (SedeIn, Sede),
    (UsuarioCrearIn, Usuario),
    (UsuarioEditarIn, Usuario),
]

# (esquema, campo del esquema) → campo del modelo, cuando no se llaman igual.
RENOMBRADOS = {
    (AnularReciboIn, "motivo"): "motivo_anulacion",
    (AnularGiroIn, "motivo"): "motivo_anulacion",
    (RamoIn, "ramo_principal"): None,  # nombre de la línea (se busca), no una columna
    (RetiroRiesgoIn, "observacion"): "observacion_retiro",  # HU-050
}

# Entradas que el servicio normaliza antes de guardar: se admite más texto que la columna
# porque la forma guardada es más corta (y el servicio valida el formato con un 422 por campo).
NORMALIZADOS = {
    (AseguradoraIn, "nit"): "Se acepta con espacios; se guarda como NNN.NNN.NNN-D (13)",
}

# Opciones que el servicio valida con un mensaje propio por campo (422 con `campo`): el esquema
# es `str` con `max_length` en lugar de `Literal`.
OPCIONES_VALIDADAS_EN_SERVICIO = {
    (GiroIn, "medio"),
    (PagoComisionIn, "medio"),
}

LIMITES_ENTEROS = {
    models.SmallIntegerField: 32767,
    models.PositiveSmallIntegerField: 32767,
    models.IntegerField: 2147483647,
    models.PositiveIntegerField: 2147483647,
    models.BigIntegerField: 9223372036854775807,
    models.PositiveBigIntegerField: 9223372036854775807,
}


def _desplegar(anotacion) -> list:
    """Los tipos de una anotación, abriendo `X | None`, `Optional`, `Annotated` y `list`."""
    origen = typing.get_origin(anotacion)
    if origen is typing.Annotated:
        return _desplegar(typing.get_args(anotacion)[0])
    if origen in (typing.Union, types.UnionType):
        return [t for a in typing.get_args(anotacion) for t in _desplegar(a)]
    return [anotacion]


def _metadatos(info) -> list:
    """Restricciones del campo: las del `Field` y las de los `Annotated` de su anotación."""
    encontrados = list(info.metadata)

    def recorrer(anotacion):
        origen = typing.get_origin(anotacion)
        if origen is typing.Annotated:
            for meta in anotacion.__metadata__:
                # `Annotated[Decimal, Field(...)]` guarda un FieldInfo con sus propias reglas.
                encontrados.extend(getattr(meta, "metadata", None) or [meta])
            recorrer(typing.get_args(anotacion)[0])
        elif origen in (typing.Union, types.UnionType):
            for a in typing.get_args(anotacion):
                recorrer(a)

    recorrer(info.annotation)
    return encontrados


def _restriccion(info, nombre: str):
    valores = [getattr(m, nombre) for m in _metadatos(info) if getattr(m, nombre, None) is not None]
    return min(valores) if valores else None


def _opciones(info) -> list | None:
    """Valores admitidos si el campo es un `Literal` o un enum; None si es texto libre."""
    valores = []
    for tipo in _desplegar(info.annotation):
        if tipo is type(None):
            continue
        if typing.get_origin(tipo) is typing.Literal:
            valores.extend(typing.get_args(tipo))
        elif isinstance(tipo, type) and issubclass(tipo, enum.Enum):
            valores.extend(m.value for m in tipo)
        else:
            return None
    return valores


def _es_tipo(info, tipo) -> bool:
    return any(t is tipo for t in _desplegar(info.annotation))


def _campos_comparables():
    for esquema, modelo in PARES:
        for nombre, info in esquema.model_fields.items():
            destino = RENOMBRADOS.get((esquema, nombre), nombre)
            if destino is None:
                continue
            try:
                campo = modelo._meta.get_field(destino)
            except Exception:  # noqa: BLE001 - el campo del esquema no es una columna
                continue
            if campo.is_relation or not campo.concrete:
                continue
            yield pytest.param(esquema, nombre, info, campo, id=f"{esquema.__name__}.{nombre}")


def _problemas(esquema, nombre, info, campo) -> list[str]:
    problemas = []
    opciones = _opciones(info)
    if campo.choices and (esquema, nombre) not in OPCIONES_VALIDADAS_EN_SERVICIO:
        if opciones is None:
            problemas.append("el modelo tiene opciones y el esquema acepta texto libre")
        else:
            validas = {str(v) for v, _ in campo.flatchoices} | {""}
            ajenas = [o for o in opciones if str(o) not in validas]
            if ajenas:
                problemas.append(f"el esquema admite opciones que el modelo no: {ajenas}")
    if isinstance(campo, models.CharField | models.TextField) and campo.max_length:
        if opciones is not None:
            largas = [o for o in opciones if len(str(o)) > campo.max_length]
            if largas:
                problemas.append(f"opciones más largas que la columna: {largas}")
        elif (esquema, nombre) not in NORMALIZADOS:
            maximo = _restriccion(info, "max_length")
            if maximo is None:
                problemas.append(f"sin max_length (la columna admite {campo.max_length})")
            elif maximo > campo.max_length:
                problemas.append(f"max_length {maximo} > {campo.max_length} de la columna")
    if isinstance(campo, models.DecimalField):
        digitos = _restriccion(info, "max_digits")
        decimales = _restriccion(info, "decimal_places")
        if digitos is None or decimales is None:
            problemas.append("decimal sin max_digits/decimal_places")
        else:
            if decimales > campo.decimal_places:
                problemas.append(f"{decimales} decimales > {campo.decimal_places}")
            if digitos - decimales > campo.max_digits - campo.decimal_places:
                problemas.append(f"{digitos - decimales} dígitos enteros > columna")
    tipo_entero = next((t for t in LIMITES_ENTEROS if type(campo) is t), None)
    if tipo_entero is not None and _es_tipo(info, int):
        maximo = _restriccion(info, "le")
        menor_que = _restriccion(info, "lt")
        tope = maximo if maximo is not None else (menor_que - 1 if menor_que else None)
        if tope is None or tope > LIMITES_ENTEROS[tipo_entero]:
            problemas.append("entero sin tope (le/lt) dentro del rango de la columna")
    return problemas


@pytest.mark.parametrize(("esquema", "nombre", "info", "campo"), list(_campos_comparables()))
def test_hu048_el_esquema_de_entrada_no_es_mas_laxo_que_la_columna(esquema, nombre, info, campo):
    assert _problemas(esquema, nombre, info, campo) == []


def test_hu048_la_lista_de_pares_cubre_los_esquemas_de_entrada_principales():
    # Si alguien agrega un esquema de alta/edición, que lo sume a PARES.
    assert len({e for e, _ in PARES}) >= 20
    assert all(issubclass(m, models.Model) for _, m in PARES)
