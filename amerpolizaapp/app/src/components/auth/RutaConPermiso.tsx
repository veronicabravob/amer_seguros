/**
 * Puerta de una sección (HU-002 CA-5) o de una acción (HU-020 CA-5) según el perfil.
 *
 * Va dentro de `RutaProtegida` y de `AppShell`, así que siempre hay sesión y el marco de la
 * aplicación sigue visible. Sin permiso no redirige: la ruta queda como está y se responde
 * "No tienes permiso" (design.md D5 de hu-002-navegacion). Es sólo la cara de la interfaz:
 * el backend valida cada operación.
 */

import { Outlet } from 'react-router-dom';
import type { Accion, Seccion } from '../../api/sesion';
import { useSesion } from '../../context/useSesion';
import { tienePermiso } from '../layout/menu';
import { puede } from './permisos';
import SinPermiso from './SinPermiso';

type Props =
  | { seccion: Seccion; accion?: never }
  /** HU-020: ruta de una acción concreta (p. ej. `/polizas/nueva` exige `polizas.crear`). */
  | { accion: Accion; seccion?: never };

export default function RutaConPermiso({ seccion, accion }: Props) {
  const { usuario } = useSesion();
  const permitido =
    accion !== undefined
      ? puede(usuario?.acciones, accion)
      : tienePermiso(usuario?.permisos, seccion);

  if (!permitido) {
    return <SinPermiso />;
  }

  return <Outlet />;
}
