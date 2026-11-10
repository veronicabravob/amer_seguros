"""Secciones de la aplicación que cada rol puede ver (HU-002).

PROVISIONAL hasta HU-020: la matriz definitiva será configurable. Lo que HU-020 debe conservar
es el contrato: `GET /api/auth/me` devuelve `permisos` como la lista de nombres de sección, en
el orden del menú. La SPA arma el menú y decide el acceso a cada ruta sólo con esa lista.

Ocultar una sección en la interfaz no es control de acceso: cada endpoint sigue validando con
`apps.core.permisos.requiere_rol` / `verificar_rol`.
"""

from .models import Usuario

# Orden del menú: Principal (Inicio, Clientes), Operación (Pólizas), Sistema (Configuración).
SECCIONES = ("dashboard", "clientes", "polizas", "configuracion")

_SIN_CONFIGURACION = tuple(s for s in SECCIONES if s != "configuracion")

# Matriz provisional rol → secciones (design.md D1 de hu-002-navegacion).
MATRIZ_PROVISIONAL: dict[str, tuple[str, ...]] = {
    Usuario.Rol.ADMINISTRADOR.value: SECCIONES,
    Usuario.Rol.ASESOR.value: _SIN_CONFIGURACION,
    Usuario.Rol.COBROS.value: _SIN_CONFIGURACION,
    Usuario.Rol.RECEPCION.value: _SIN_CONFIGURACION,
}


def secciones_del_rol(rol) -> list[str]:
    """Secciones visibles para un rol (miembro de `Usuario.Rol` o su texto).

    Un rol desconocido no recibe ninguna: la matriz falla cerrada.
    """
    if not rol:
        return []
    return list(MATRIZ_PROVISIONAL.get(str(rol), ()))


def secciones_de(usuario) -> list[str]:
    """Secciones visibles para un usuario; sin usuario, ninguna."""
    if usuario is None:
        return []
    return secciones_del_rol(getattr(usuario, "rol", None))
