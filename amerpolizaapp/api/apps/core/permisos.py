"""Permisos por rol, verificados siempre en el backend (HU-020).

Uso en un endpoint de Ninja (el decorador va *debajo* del de la ruta)::

    from apps.core.permisos import requiere_rol
    from apps.usuarios.models import Usuario

    @router.post("/", response={201: AseguradoraOut, 403: ErrorOut})
    @requiere_rol(Usuario.Rol.ADMINISTRADOR)
    def crear_aseguradora(request, data: AseguradoraIn):
        ...

Y dentro de un servicio, sin decorador: `verificar_rol(usuario, Usuario.Rol.ADMINISTRADOR)`.
"""

from functools import wraps

from .excepciones import AccesoNegado, NoAutenticado


def verificar_rol(usuario, *roles) -> None:
    """Lanza `AccesoNegado` (403 `sin_permiso`) si el rol del usuario no está en `roles`.

    Sin usuario lanza `NoAutenticado` (401 `sin_sesion`). Los roles pueden ser miembros de
    `Usuario.Rol` o su valor en texto.
    """
    if not roles:
        raise ValueError("verificar_rol necesita al menos un rol.")
    if usuario is None or not getattr(usuario, "is_authenticated", False):
        raise NoAutenticado("sin_sesion", "Sesión no válida")
    permitidos = {str(rol) for rol in roles}
    if str(getattr(usuario, "rol", "")) not in permitidos:
        raise AccesoNegado("sin_permiso", "Tu rol no tiene permiso para esta operación")


def requiere_rol(*roles):
    """Decorador de endpoints: sólo deja pasar a usuarios (`request.auth`) con esos roles."""
    if not roles:
        raise ValueError("requiere_rol necesita al menos un rol.")

    def decorador(vista):
        @wraps(vista)
        def envoltura(request, *args, **kwargs):
            verificar_rol(getattr(request, "auth", None), *roles)
            return vista(request, *args, **kwargs)

        envoltura.roles_permitidos = tuple(str(rol) for rol in roles)
        return envoltura

    return decorador
