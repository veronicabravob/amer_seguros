"""Límites que usan los formularios del frontend (HU-048, design D7).

`generar()` arma el contenido de `app/src/data/limites.ts` a partir de los esquemas de entrada
reales (lo que admite el API). `python manage.py limites_frontend` lo escribe y una prueba de pytest
falla si el archivo del frontend no coincide: un límite del backend no cambia sin el del frontend.
"""

import typing
from pathlib import Path

from django.conf import settings

from apps.catalogos.schemas import AseguradoraIn, RamoIn
from apps.clientes.schemas import ClienteDatosIn
from apps.comisiones.schemas import VendedorIn
from apps.parametros.schemas import CatalogoIn, EstadoSiniestroIn
from apps.polizas.schemas import MAXIMO_CONTEO, PolizaIn
from apps.polizas.schemas_riesgos import RetiroRiesgoIn, RiesgoIn
from apps.sedes.schemas import SedeIn
from apps.usuarios.schemas import UsuarioCrearIn

from . import limites

ARCHIVO = Path(settings.BASE_DIR).parent / "app" / "src" / "data" / "limites.ts"

# Formulario → (esquema de entrada, campos de texto del formulario).
FORMULARIOS = {
    "cliente": (
        ClienteDatosIn,
        (
            "documento",
            "nombres",
            "apellidos",
            "razon_social",
            "correo",
            "telefono",
            "direccion",
            "pais",
            "departamento",
            "ciudad",
            "referido_por",
            "observaciones",
        ),
    ),  # fmt: skip
    "usuario": (UsuarioCrearIn, ("nombre", "correo", "nombre_usuario", "telefono", "password")),
    "vendedor": (VendedorIn, ("nombre", "documento", "celular", "correo", "cuenta_bancaria")),
    "aseguradora": (
        AseguradoraIn,
        (
            "nombre",
            "nit",
            "email",
            "telefono",
            "direccion",
            "codigo_intermediario",
            "cuenta_bancaria",
            "link_pago",
        ),
    ),  # fmt: skip
    "ramo": (RamoIn, ("subramo",)),
    "sede": (SedeIn, ("nombre", "correo", "telefono", "direccion", "ciudad")),
    "catalogo": (CatalogoIn, ("nombre",)),
    "estadoSiniestro": (EstadoSiniestroIn, ("nombre", "color")),
    "poliza": (PolizaIn, ("numero", "riesgo")),
    # HU-050: los riesgos de la póliza colectiva y su retiro.
    "riesgo": (RiesgoIn, ("placa", "nombre_asegurado", "numero_identificacion")),
    "retiroRiesgo": (RetiroRiesgoIn, ("observacion",)),
}


def max_length(esquema, campo: str) -> int:
    """El `max_length` que declara el esquema para `campo` (también dentro de `X | None`)."""
    info = esquema.model_fields[campo]
    valores = [m.max_length for m in info.metadata if getattr(m, "max_length", None)]
    for tipo in typing.get_args(info.annotation):
        for meta in getattr(tipo, "__metadata__", ()):
            valores += [m.max_length for m in getattr(meta, "metadata", ()) if m.max_length]
    if not valores:
        raise ValueError(f"{esquema.__name__}.{campo} no declara max_length")
    return min(valores)


def calcular() -> dict:
    return {
        formulario: {c: max_length(esquema, c) for c in campos}
        for formulario, (esquema, campos) in FORMULARIOS.items()
    }


def generar() -> str:
    """El texto de `app/src/data/limites.ts` (con el estilo del resto del frontend)."""
    lineas = [
        "// Generado por `python manage.py limites_frontend` (HU-048): no editar a mano.",
        "// Son los `max_length` de los esquemas de entrada del API, con sus nombres de campo.",
        "// Una prueba de pytest falla si cambian en el backend y este archivo no se regenera.",
        "",
        "export const LIMITES = {",
    ]
    for formulario, campos in calcular().items():
        lineas.append(f"  {formulario}: {{")
        lineas += [f"    {campo}: {valor}," for campo, valor in campos.items()]
        lineas.append("  },")
    lineas += [
        "} as const;",
        "",
        "/** Máximo del texto de búsqueda (`q`) de los listados. */",
        f"export const LIMITE_BUSQUEDA = {limites.LIMITE_BUSQUEDA};",
        "/** Años admitidos en las fechas de clientes, pagos, giros y recibos. */",
        f"export const ANIO_MINIMO = {limites.ANIO_MINIMO};",
        f"export const ANIO_MAXIMO = {limites.ANIO_MAXIMO};",
        "/** Dígitos de los conteos de la póliza (asegurados, pólizas a agrupar). */",
        f"export const DIGITOS_CONTEO = {len(str(MAXIMO_CONTEO - 1))};",
        "",
    ]
    return "\n".join(lineas)
