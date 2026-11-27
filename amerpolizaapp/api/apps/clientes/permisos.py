"""Roles que pueden operar sobre los clientes (HU-008..011, design D4 de hu-008).

ÚNICO lugar donde se fijan estas tuplas: cuando HU-020 entregue `requiere_permiso`, se migra
desde aquí sin buscar roles sueltos por los endpoints. Consultar (listado, ficha, pólizas y
actividad) lo puede cualquier usuario con sesión: lo exige el `auth` del API.
"""

from apps.usuarios.models import Usuario

_Rol = Usuario.Rol

# Crear, editar, retomar borradores y cambiar preferencias de notificación (HU-009..011).
ROLES_EDICION = (_Rol.ADMINISTRADOR, _Rol.ASESOR, _Rol.RECEPCION)

# Cambiar el estado del cliente: Prospecto → Cliente → Inactivo → Cliente (HU-011).
ROLES_CAMBIO_ESTADO = (_Rol.ADMINISTRADOR, _Rol.ASESOR)
