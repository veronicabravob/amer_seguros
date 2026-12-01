/** Utilidad de pruebas: un usuario con sesión, con el rol y las secciones que se pidan. */

import type { Accion, Seccion, UsuarioSesion } from '../api/sesion';

const LECTURA: Accion[] = [
  'dashboard.ver',
  'clientes.ver',
  'polizas.ver',
  'aseguradoras.ver',
  'ramos.ver',
  'sedes.ver',
  'parametros.ver',
];

/**
 * Acciones de cada perfil como las entrega `GET /api/auth/me` (copia de prueba de la matriz de
 * `api/apps/usuarios/permisos.py`). La interfaz sólo decide con `acciones`, nunca con el rol.
 */
export const ACCIONES_POR_ROL: Record<string, Accion[]> = {
  Administrador: [
    ...LECTURA,
    'clientes.crear',
    'clientes.editar',
    'polizas.crear',
    'polizas.editar',
    'polizas.cancelar',
    'cobros.ver',
    'cobros.registrar',
    'caja.cuadrar',
    'caja.anular',
    'giros.registrar',
    'giros.anular',
    'comisiones.ver',
    'comisiones.cobrar',
    'comisiones.anular',
    'configuracion.ver',
    'aseguradoras.gestionar',
    'ramos.gestionar',
    'sedes.gestionar',
    'parametros.gestionar',
    'usuarios.ver',
    'usuarios.gestionar',
    'notificaciones.enviar',
    'notificaciones.procesar',
    'vendedores.ver',
    'vendedores.gestionar',
  ],
  'Asesor comercial': [
    ...LECTURA,
    'clientes.crear',
    'clientes.editar',
    'polizas.crear',
    'polizas.editar',
    'cobros.ver',
    'notificaciones.enviar',
  ],
  Cobros: [...LECTURA, 'cobros.ver', 'cobros.registrar', 'caja.cuadrar', 'giros.registrar'],
  Recepción: [...LECTURA, 'clientes.crear'],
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
