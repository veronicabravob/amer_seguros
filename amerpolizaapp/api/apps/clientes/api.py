"""Endpoints de clientes (HU-008..011). Montado en `/api/clientes`.

Consultar: cualquier usuario con sesión. Las escrituras usan las tuplas de roles de
`apps/clientes/permisos.py` con `requiere_rol`.
"""

from ninja import Query, Router, Schema

from apps.core.schemas import ErrorOut

from . import services
from .schemas import ClientePaginaOut, EstadoCliente, TipoCliente

router = Router(tags=["clientes"])

ERRORES = {403: ErrorOut, 404: ErrorOut, 409: ErrorOut, 422: ErrorOut}


class FiltrosIn(Schema):
    q: str | None = None
    estado: EstadoCliente | None = None
    tipo: TipoCliente | None = None
    ciudad: str | None = None
    seleccionables: bool = False
    pagina: int = 1
    tam: int = services.TAM_PAGINA


@router.get(
    "", response={200: ClientePaginaOut, 422: ErrorOut}, summary="Listar clientes paginados"
)
def listar(request, filtros: Query[FiltrosIn]):
    """Búsqueda por nombre, documento o correo; filtros combinables; 25 por página."""
    datos = filtros.dict()
    pagina, tam = datos.pop("pagina"), datos.pop("tam")
    return services.listar_clientes(services.Filtros(**datos), pagina=pagina, tam=tam)
