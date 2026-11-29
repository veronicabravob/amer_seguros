/**
 * Menú lateral de la aplicación (HU-002).
 *
 * El menú se declara aquí una sola vez y se recorta con los permisos del usuario, que llegan
 * ya calculados del backend en `GET /api/auth/me` (`permisos`). Ocultar un ítem no es control
 * de acceso: la ruta directa la cubre `RutaConPermiso` y cada operación la valida el backend.
 */

import type { Seccion } from '../../api/sesion';

export type IconoMenu = 'inicio' | 'clientes' | 'polizas' | 'cobros' | 'configuracion';

export type ItemMenu = {
  seccion: Seccion;
  ruta: string;
  etiqueta: string;
  icono: IconoMenu;
  testid: string;
};

export type GrupoMenu = {
  titulo: string;
  items: ItemMenu[];
};

/** Grupos y orden del prototipo: Principal (Inicio, Clientes), Operación (Pólizas y, desde HU-033,
 * Cobros), Sistema. */
export const MENU: readonly GrupoMenu[] = [
  {
    titulo: 'Principal',
    items: [
      { seccion: 'dashboard', ruta: '/dashboard', etiqueta: 'Inicio', icono: 'inicio', testid: 'menu-dashboard' },
      { seccion: 'clientes', ruta: '/clientes', etiqueta: 'Clientes', icono: 'clientes', testid: 'menu-clientes' },
    ],
  },
  {
    titulo: 'Operación',
    items: [
      { seccion: 'polizas', ruta: '/polizas', etiqueta: 'Pólizas', icono: 'polizas', testid: 'menu-polizas' },
      { seccion: 'cobros', ruta: '/cobros', etiqueta: 'Cobros', icono: 'cobros', testid: 'menu-cobros' },
    ],
  },
  {
    titulo: 'Sistema',
    items: [
      {
        seccion: 'configuracion',
        ruta: '/configuracion',
        etiqueta: 'Configuración',
        icono: 'configuracion',
        testid: 'menu-configuracion',
      },
    ],
  },
];

/** ¿Puede el usuario ver esta sección? Sin lista de permisos, no. */
export function tienePermiso(permisos: readonly string[] | undefined, seccion: Seccion): boolean {
  return permisos?.includes(seccion) ?? false;
}

/**
 * Grupos del menú con sólo los ítems permitidos, en el orden del menú; los grupos que se
 * quedan sin ítems no aparecen. Función pura: no modifica `MENU`.
 */
export function gruposVisibles(permisos: readonly string[] | undefined): GrupoMenu[] {
  return MENU.map((grupo) => ({
    titulo: grupo.titulo,
    items: grupo.items.filter((item) => tienePermiso(permisos, item.seccion)),
  })).filter((grupo) => grupo.items.length > 0);
}
