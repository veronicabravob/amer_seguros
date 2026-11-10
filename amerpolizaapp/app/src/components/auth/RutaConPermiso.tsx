/**
 * Puerta de una sección según los permisos del rol (HU-002 CA-5).
 *
 * Va dentro de `RutaProtegida` y de `AppShell`, así que siempre hay sesión y el marco de la
 * aplicación sigue visible. Sin permiso no redirige: la ruta queda como está y se responde
 * "No tienes permiso" (design.md D5 de hu-002-navegacion). Es sólo la cara de la interfaz:
 * el backend valida cada operación.
 */

import { Outlet } from 'react-router-dom';
import type { Seccion } from '../../api/sesion';
import { useSesion } from '../../context/useSesion';
import { tienePermiso } from '../layout/menu';
import SinPermiso from './SinPermiso';

export default function RutaConPermiso({ seccion }: { seccion: Seccion }) {
  const { usuario } = useSesion();

  if (!tienePermiso(usuario?.permisos, seccion)) {
    return <SinPermiso />;
  }

  return <Outlet />;
}
