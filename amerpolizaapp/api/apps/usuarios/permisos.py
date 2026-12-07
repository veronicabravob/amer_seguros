"""Matriz de permisos por perfil (HU-020; perfiles y alcances vigentes desde HU-049).

Única fuente de verdad de qué puede hacer cada perfil. Cada acción se nombra
`"<modulo>.<accion>"` y declara, por perfil, su alcance:

- `TODAS`: sobre cualquier registro.
- `PROPIAS`: sólo sobre los registros donde la persona figura como responsable (p. ej. el asesor
  asignado a la póliza, design.md D2 de hu-020-roles-permisos).

Un perfil que no aparece en una acción no la tiene. La matriz falla cerrada: un rol o una acción
desconocidos no tienen permiso.

Contrato con la SPA (`GET /api/auth/me`):

- `permisos`: secciones del menú visibles (HU-002), derivadas de `<seccion>.ver`, en el orden
  del menú.
- `acciones`: todas las acciones del perfil, en el orden de la matriz.

Ocultar algo en la interfaz no es control de acceso: cada endpoint valida con
`apps.core.permisos.requiere_permiso` y cada servicio con `verificar_permiso`.
"""

from enum import StrEnum

from .models import Usuario


class Alcance(StrEnum):
    TODAS = "todas"
    PROPIAS = "propias"


ADMIN = Usuario.Rol.ADMINISTRADOR.value
ASESOR = Usuario.Rol.ASESOR.value
COBROS = Usuario.Rol.COBROS.value
# HU-049: el antiguo perfil Recepción. Un «Recepción» que quedara en la base es un rol
# desconocido: no tiene ninguna acción (la matriz falla cerrada).
TECNICO = Usuario.Rol.TECNICO.value
PERFILES = (ADMIN, ASESOR, COBROS, TECNICO)

T, P = Alcance.TODAS, Alcance.PROPIAS


def _todos() -> dict[str, Alcance]:
    return dict.fromkeys(PERFILES, T)


def _solo(*roles: str) -> dict[str, Alcance]:
    return dict.fromkeys(roles, T)


# Orden del menú: Principal (Inicio, Clientes), Operación (Pólizas, Cobros), Sistema
# (Configuración). HU-033: la sección Cobros sale de `cobros.ver`.
SECCIONES = ("dashboard", "clientes", "polizas", "cobros", "configuracion")

# HU-049 RN-2: acciones de las tarjetas de Configuración. Quien tiene alguna ve la sección
# (`configuracion.ver`); una prueba unitaria comprueba que la matriz lo respeta.
ACCIONES_CONFIGURACION = (
    "usuarios.ver",
    "sedes.gestionar",
    "vendedores.ver",
    "comisiones.ver",
    "afiliacion.gestionar",
    "aseguradoras.gestionar",
    "ramos.gestionar",
    "parametros.gestionar",
)

# Matriz definitiva (HU-020 design.md D1, ajustada con la hoja de AMER en HU-049). El orden es
# el de `acciones` en `/me`.
MATRIZ: dict[str, dict[str, Alcance]] = {
    # HU-021 CA-4: el Asesor ve el tablero de su cartera (pólizas donde es el asesor asignado).
    "dashboard.ver": {ADMIN: T, ASESOR: P, COBROS: T, TECNICO: T},
    "clientes.ver": _todos(),
    # HU-049: el Asesor comercial sólo consulta; Cobros y el Técnico crean y editan.
    "clientes.crear": _solo(ADMIN, COBROS, TECNICO),
    "clientes.editar": _solo(ADMIN, COBROS, TECNICO),
    "polizas.ver": _todos(),
    "polizas.crear": _solo(ADMIN, COBROS, TECNICO),
    # Alcance `PROPIAS` (sólo las del asesor asignado) sigue soportado, pero hoy nadie lo tiene.
    "polizas.editar": _solo(ADMIN, COBROS, TECNICO),
    # HU-045 D3 + HU-049: cancelar y reactivar una póliza (afecta cartera y comisiones):
    # Administrador, Cobros y Técnico.
    "polizas.cancelar": _solo(ADMIN, COBROS, TECNICO),
    # HU-029 CA-4: el asesor comercial consulta la bitácora de cobro (lectura).
    "cobros.ver": _todos(),
    "cobros.registrar": _solo(ADMIN, COBROS, TECNICO),
    # HU-034 D7 + HU-049: cuadrar la caja y anular recibos (Cobros y Administrador).
    "caja.cuadrar": _solo(ADMIN, COBROS),
    "caja.anular": _solo(ADMIN, COBROS),
    # HU-035 D7: ver lo adeudado a las aseguradoras y girarles (Cobros y Administrador);
    # anular un giro (sólo Administrador).
    "giros.registrar": _solo(ADMIN, COBROS),
    "giros.anular": _solo(ADMIN),
    "comisiones.ver": _solo(ADMIN),
    # HU-036 D7: comisiones por cobrar a las aseguradoras (ver y registrar pagos) y anular pagos.
    # Sólo con `comisiones.ver` (HU-020 RN-2): hoy, el Administrador.
    "comisiones.cobrar": _solo(ADMIN),
    "comisiones.anular": _solo(ADMIN),
    # HU-049 RN-2: quien gestiona alguna tarjeta de Configuración (`ACCIONES_CONFIGURACION`).
    "configuracion.ver": _solo(ADMIN, COBROS, TECNICO),
    # Lectura de catálogos para todos: los filtros y el detalle la usan (HU-049 RN-4, también
    # el Asesor). Gestionar los catálogos de pólizas: Administrador y Técnico.
    "aseguradoras.ver": _todos(),
    "aseguradoras.gestionar": _solo(ADMIN, TECNICO),
    "ramos.ver": _todos(),
    "ramos.gestionar": _solo(ADMIN, TECNICO),
    "sedes.ver": _todos(),
    "sedes.gestionar": _solo(ADMIN),
    # Coberturas, motivos de estado de póliza y estados de siniestro (HU-006).
    "parametros.ver": _todos(),
    "parametros.gestionar": _solo(ADMIN, TECNICO),
    # HU-049 RN-7: los tipos de afiliación (grupo «Organización») no son catálogo de pólizas.
    "afiliacion.ver": _todos(),
    "afiliacion.gestionar": _solo(ADMIN),
    "usuarios.ver": _solo(ADMIN),
    "usuarios.gestionar": _solo(ADMIN),
    # HU-026: aviso de vencimiento manual (barra de pólizas) y proceso diario por API.
    "notificaciones.enviar": _solo(ADMIN, ASESOR, TECNICO),
    "notificaciones.procesar": _solo(ADMIN),
    # HU-017 + HU-049: gestionar vendedores (Administrador, Cobros y Técnico). El esquema de
    # comisión del vendedor sigue siendo dato de comisiones (RN-2): sin `comisiones.ver` el API
    # no lo entrega ni lo cambia (`apps.comisiones.vendedores`).
    "vendedores.ver": _solo(ADMIN, COBROS, TECNICO),
    "vendedores.gestionar": _solo(ADMIN, COBROS, TECNICO),
}

ACCIONES = tuple(MATRIZ)


def validar_accion(accion: str) -> str:
    """Devuelve `accion` si existe en la matriz; si no, `ValueError` (error de programación)."""
    if accion not in MATRIZ:
        raise ValueError(f"Acción de permiso desconocida: {accion!r}")
    return accion


def alcance(rol, accion: str) -> Alcance | None:
    """Alcance de `accion` para `rol` (`Usuario.Rol` o su texto); `None` si no la tiene."""
    if not rol:
        return None
    return MATRIZ.get(accion, {}).get(str(rol))


def acciones_del_rol(rol) -> list[str]:
    """Acciones del perfil, en el orden de la matriz. Un rol desconocido no tiene ninguna."""
    return [accion for accion in ACCIONES if alcance(rol, accion) is not None]


def secciones_del_rol(rol) -> list[str]:
    """Secciones del menú visibles para el perfil: las que tienen `<seccion>.ver`."""
    return [s for s in SECCIONES if alcance(rol, f"{s}.ver") is not None]


def _rol_de(usuario):
    return None if usuario is None else getattr(usuario, "rol", None)


def acciones_de(usuario) -> list[str]:
    """Acciones de un usuario; sin usuario, ninguna."""
    return acciones_del_rol(_rol_de(usuario))


def secciones_de(usuario) -> list[str]:
    """Secciones visibles para un usuario; sin usuario, ninguna."""
    return secciones_del_rol(_rol_de(usuario))


def puede(usuario, accion: str, propietario_id=None) -> bool:
    """¿Puede `usuario` ejecutar `accion`?

    Con alcance `PROPIAS`, si se indica `propietario_id` sólo puede cuando es su propio id; sin
    `propietario_id` (la operación no es sobre un registro concreto) basta con tener la acción.
    """
    nivel = alcance(_rol_de(usuario), accion)
    if nivel is None:
        return False
    if nivel is Alcance.PROPIAS and propietario_id is not None:
        return str(propietario_id) == str(getattr(usuario, "pk", None))
    return True
