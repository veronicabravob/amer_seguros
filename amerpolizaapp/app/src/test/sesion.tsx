/** Utilidad de pruebas: monta un árbol con una sesión fija (sin consultar /auth/me). */

import type { ReactNode } from 'react';
import { vi } from 'vitest';
import type { Seccion, UsuarioSesion } from '../api/sesion';
import { SesionCtx, type Sesion } from '../context/useSesion';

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
