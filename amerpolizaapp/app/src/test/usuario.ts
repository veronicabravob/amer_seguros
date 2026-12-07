/** Utilidad de pruebas: un usuario con sesión, con el rol y las secciones que se pidan. */

import type { Accion, Seccion, UsuarioSesion } from '../api/sesion';

const LECTURA: Accion[] = [
  'dashboard.ver',
  'clientes.ver',
  'polizas.ver',
  'cobros.ver',
  'aseguradoras.ver',
  'ramos.ver',
  'sedes.ver',
  'parametros.ver',
  'afiliacion.ver',
];

/** Lo que opera Cobros y el Técnico (HU-049): clientes y pólizas de cualquier asesor. */
const OPERACION: Accion[] = [
  'clientes.crear',
  'clientes.editar',
  'polizas.crear',
  'polizas.editar',
  'polizas.cancelar',
  'cobros.registrar',
  'configuracion.ver',
  'vendedores.ver',
  'vendedores.gestionar',
];

/**
 * Acciones de cada perfil como las entrega `GET /api/auth/me` (copia de prueba de la matriz de
 * `api/apps/usuarios/permisos.py`, HU-049). La interfaz sólo decide con `acciones`, nunca con el rol.
 */
export const ACCIONES_POR_ROL: Record<string, Accion[]> = {
  Administrador: [
    ...LECTURA,
    ...OPERACION,
    'caja.cuadrar',
    'caja.anular',
    'giros.registrar',
    'giros.anular',
    'comisiones.ver',
    'comisiones.cobrar',
    'comisiones.anular',
    'aseguradoras.gestionar',
    'ramos.gestionar',
    'sedes.gestionar',
    'parametros.gestionar',
    'afiliacion.gestionar',
    'usuarios.ver',
    'usuarios.gestionar',
    'notificaciones.enviar',
    'notificaciones.procesar',
  ],
  // HU-049: el asesor comercial sólo consulta (y envía avisos).
  'Asesor comercial': [...LECTURA, 'notificaciones.enviar'],
  Cobros: [...LECTURA, ...OPERACION, 'caja.cuadrar', 'caja.anular', 'giros.registrar'],
  Técnico: [
    ...LECTURA,
    ...OPERACION,
    'notificaciones.enviar',
    'aseguradoras.gestionar',
    'ramos.gestionar',
    'parametros.gestionar',
  ],
};

export function usuarioDePrueba(
  rol = 'Asesor comercial',
  permisos: Seccion[] = ['dashboard', 'clientes', 'polizas'],
  acciones: Accion[] = ACCIONES_POR_ROL[rol] ?? [],
): UsuarioSesion {
  return {
    nombre: 'Carlos Rincón',
    correo: 'carlos.rincon@amerseguros.com',
    rol,
    sede: 'Duitama',
    estado: 'Activo',
    iniciales: 'CR',
    agencia: 'AMER Seguros',
    permisos,
    acciones,
  };
}
