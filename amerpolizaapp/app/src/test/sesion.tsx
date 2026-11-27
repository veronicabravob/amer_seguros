/** Utilidad de pruebas: monta un árbol con una sesión fija (sin consultar /auth/me). */

import type { ReactNode } from 'react';
import { vi } from 'vitest';
import type { UsuarioSesion } from '../api/sesion';
import { SesionCtx, type Sesion } from '../context/useSesion';

export function ConSesion({
  usuario,
  children,
}: {
  usuario: UsuarioSesion | null;
  children: ReactNode;
}) {
  const sesion: Sesion = {
    usuario,
    cargando: false,
    errorCarga: null,
    salidaExplicita: false,
    ingresar: vi.fn(),
    cerrarSesion: vi.fn(),
    reintentar: vi.fn(),
    revalidar: vi.fn(),
  };
  return <SesionCtx.Provider value={sesion}>{children}</SesionCtx.Provider>;
}
