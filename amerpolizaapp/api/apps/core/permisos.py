"""Permisos verificados siempre en el backend (HU-020).

La matriz de qué puede hacer cada perfil vive en un solo lugar,
`apps.usuarios.permisos.MATRIZ`. Aquí están las piezas que la aplican.

Uso en un endpoint de Ninja (el decorador va *debajo* del de la ruta)::

    from apps.core.permisos import requiere_permiso

    @router.post("/", response={201: AseguradoraOut, 403: ErrorOut})
    @requiere_permiso("aseguradoras.gestionar")
    def crear_aseguradora(request, data: AseguradoraIn):
        ...

Y dentro de un servicio, sobre un registro concreto::

    verificar_permiso(usuario, "polizas.editar", propietario_id=poliza.asesor_id)

Toda denegación con sesión queda registrada en la bitácora (`acceso_denegado`, RN-3) y responde
`403 sin_permiso`.

`requiere_rol` / `verificar_rol` (E0) se conservan por compatibilidad; los routers usan
`requiere_permiso`.
"""

from functools import wraps

from .excepciones import AccesoNegado, NoAutenticado

MENSAJE_SIN_PERMISO = "Tu rol no tiene permiso para esta operación"
ENTIDAD_AUDITORIA = "control_acceso"


def _exigir_sesion(usuario) -> None:
    if usuario is None or not getattr(usuario, "is_authenticated", False):
        raise NoAutenticado("sin_sesion", "Sesión no válida")


def registrar_denegacion(usuario, accion: str, request=None) -> None:
    """Deja en la bitácora el intento denegado (RN-3): quién, qué acción, método y ruta."""
    from .models import Bitacora
    from .services import registrar_evento

    datos = {"accion": accion, "rol": str(getattr(usuario, "rol", ""))}
    if request is not None:
        datos["metodo"] = request.method
        datos["ruta"] = request.path
    resumen = f"Acceso denegado a {accion}"
    if request is not None:
        resumen += f" ({request.method} {request.path})"
    registrar_evento(
        usuario,
        Bitacora.Accion.ACCESO_DENEGADO,
        ENTIDAD_AUDITORIA,
        accion,
        resumen=resumen,
        datos=datos,
    )


def verificar_permiso(usuario, accion: str, *, propietario_id=None, request=None) -> None:
    """Lanza `AccesoNegado` (403 `sin_permiso`) si el usuario no puede ejecutar `accion`.

    Sin sesión lanza `NoAutenticado` (401) y no audita. Con alcance `propias`, `propietario_id`
    es el id del responsable del registro (design.md D2). La denegación queda en la bitácora.
    """
    from apps.usuarios.permisos import puede, validar_accion

    validar_accion(accion)
    _exigir_sesion(usuario)
    if not puede(usuario, accion, propietario_id):
        registrar_denegacion(usuario, accion, request)
        raise AccesoNegado("sin_permiso", MENSAJE_SIN_PERMISO)


def requiere_permiso(accion: str):
    """Decorador de endpoints: sólo deja pasar a usuarios (`request.auth`) con `accion`.

    Una acción que no existe en la matriz es un error al importar el router, no al atender.
    """
    from apps.usuarios.permisos import validar_accion

    validar_accion(accion)

    def decorador(vista):
        @wraps(vista)
        def envoltura(request, *args, **kwargs):
            verificar_permiso(getattr(request, "auth", None), accion, request=request)
            return vista(request, *args, **kwargs)

        envoltura.accion_requerida = accion
        return envoltura

    return decorador


def verificar_rol(usuario, *roles) -> None:
    """Lanza `AccesoNegado` (403 `sin_permiso`) si el rol del usuario no está en `roles`.

    Sin usuario lanza `NoAutenticado` (401 `sin_sesion`). Los roles pueden ser miembros de
    `Usuario.Rol` o su valor en texto.
    """
    if not roles:
        raise ValueError("verificar_rol necesita al menos un rol.")
    _exigir_sesion(usuario)
    permitidos = {str(rol) for rol in roles}
    if str(getattr(usuario, "rol", "")) not in permitidos:
        raise AccesoNegado("sin_permiso", MENSAJE_SIN_PERMISO)


def requiere_rol(*roles):
    """Decorador de endpoints por rol (E0). Preferir `requiere_permiso`."""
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
