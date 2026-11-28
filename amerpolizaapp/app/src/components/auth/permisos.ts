/**
 * Acciones permitidas al perfil (HU-020).
 *
 * La matriz vive en el backend (`apps/usuarios/permisos.py`) y llega ya resuelta en
 * `GET /api/auth/me` como `acciones`. Aquí sólo se consulta para decidir qué se muestra: ocultar
 * un botón no es control de acceso, el API valida cada operación (RN-1).
 */

import { useCallback } from 'react';
import type { Accion } from '../../api/sesion';
import { useSesion } from '../../context/useSesion';

/** ¿Está `accion` entre las acciones del perfil? Sin lista, no (falla cerrada). */
export function puede(acciones: readonly string[] | undefined, accion: Accion): boolean {
  return acciones?.includes(accion) ?? false;
}

/** `puede(accion)` con las acciones del usuario de la sesión. */
export function usePuede(): (accion: Accion) => boolean {
  const { usuario } = useSesion();
  const acciones = usuario?.acciones;
  return useCallback((accion: Accion) => puede(acciones, accion), [acciones]);
}
