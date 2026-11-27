/** Utilidad de pruebas: un usuario con sesión, con el rol y las secciones que se pidan. */

import type { Seccion, UsuarioSesion } from '../api/sesion';

export function usuarioDePrueba(
  rol = 'Asesor comercial',
  permisos: Seccion[] = ['dashboard', 'clientes', 'polizas'],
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
  };
}
