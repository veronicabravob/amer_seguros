"""Endpoints de los catálogos simples (HU-006). Montado en `/api/parametros`.

Un sub-router por catálogo, generado por `_router_de` para que los cuatro tengan exactamente
el mismo contrato:

    GET    /api/parametros/<catalogo>?q=&activo=      (motivos: también ?accion=)
    POST   /api/parametros/<catalogo>
    PUT    /api/parametros/<catalogo>/{id}
    PATCH  /api/parametros/<catalogo>/{id}/estado      {"activo": bool}
    DELETE /api/parametros/<catalogo>/{id}

Consultar: `parametros.ver` (todos los perfiles). Escribir: `parametros.gestionar` (HU-020).
"""

from dataclasses import dataclass

from ninja import Router, Schema, Status

from apps.core.permisos import requiere_permiso
from apps.core.schemas import ErrorOut

from . import services
from .models import CatalogoSimple, Cobertura, EstadoSiniestro, MotivoPoliza, TipoAfiliacion
from .schemas import (
    CatalogoIn,
    CatalogoOut,
    EstadoIn,
    EstadoSiniestroIn,
    EstadoSiniestroOut,
    MotivoIn,
    MotivoOut,
)

ERRORES = {403: ErrorOut, 404: ErrorOut, 409: ErrorOut, 422: ErrorOut}


@dataclass(frozen=True)
class Catalogo:
    ruta: str
    modelo: type[CatalogoSimple]
    entrada: type[Schema]
    salida: type[Schema]


CATALOGOS = [
    Catalogo("coberturas", Cobertura, CatalogoIn, CatalogoOut),
    Catalogo("motivos", MotivoPoliza, MotivoIn, MotivoOut),
    Catalogo("estados-siniestro", EstadoSiniestro, EstadoSiniestroIn, EstadoSiniestroOut),
    Catalogo("tipos-afiliacion", TipoAfiliacion, CatalogoIn, CatalogoOut),
]


def _router_de(catalogo: Catalogo) -> Router:
    modelo, Entrada, Salida = catalogo.modelo, catalogo.entrada, catalogo.salida
    nombre = modelo._meta.verbose_name_plural
    op = catalogo.ruta.replace("-", "_")
    router = Router(tags=[f"parámetros · {nombre}"])

    if modelo is MotivoPoliza:

        def listar(
            request,
            q: str | None = None,
            activo: bool | None = None,
            accion: MotivoPoliza.Accion | None = None,
        ):
            """`accion` (cancelacion, no_renovacion, anexo) deja sólo los motivos de esa acción."""
            return list(services.listar(modelo, q, activo, accion))

    else:

        def listar(request, q: str | None = None, activo: bool | None = None):
            return list(services.listar(modelo, q, activo))

    router.get(
        "",
        response={200: list[Salida], 422: ErrorOut},
        summary=f"Listar {nombre}",
        operation_id=f"{op}_listar",
    )(requiere_permiso("parametros.ver")(listar))

    @router.post(
        "",
        response={201: Salida, **ERRORES},
        summary=f"Crear en {nombre}",
        operation_id=f"{op}_crear",
    )
    @requiere_permiso("parametros.gestionar")
    def crear(request, data: Entrada):
        return Status(201, services.crear(modelo, request.auth, data.dict()))

    @router.put(
        "/{elemento_id}",
        response={200: Salida, **ERRORES},
        summary=f"Editar en {nombre}",
        operation_id=f"{op}_editar",
    )
    @requiere_permiso("parametros.gestionar")
    def editar(request, elemento_id: int, data: Entrada):
        return services.editar(modelo, request.auth, elemento_id, data.dict())

    @router.patch(
        "/{elemento_id}/estado",
        response={200: Salida, **ERRORES},
        summary=f"Activar o inactivar en {nombre}",
        operation_id=f"{op}_estado",
    )
    @requiere_permiso("parametros.gestionar")
    def cambiar_estado(request, elemento_id: int, data: EstadoIn):
        return services.cambiar_estado(modelo, request.auth, elemento_id, data.activo)

    @router.delete(
        "/{elemento_id}",
        response={204: None, **ERRORES},
        summary=f"Eliminar de {nombre}",
        operation_id=f"{op}_eliminar",
    )
    @requiere_permiso("parametros.gestionar")
    def eliminar(request, elemento_id: int):
        """Responde 409 `en_uso` si algún registro usa el elemento: hay que inactivarlo."""
        services.eliminar(modelo, request.auth, elemento_id)
        return Status(204, None)

    return router


router = Router()
for _catalogo in CATALOGOS:
    router.add_router(f"/{_catalogo.ruta}", _router_de(_catalogo))
