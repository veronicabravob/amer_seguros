/** Llamadas de sesión (HU-001) y datos de navegación del usuario (HU-002). */

import { pedir } from './client';

/**
 * Secciones de la aplicación que un rol puede ver (HU-002). Las calcula el backend con la
 * matriz provisional de `apps/usuarios/permisos.py` hasta que HU-020 la haga configurable.
 */
export type Seccion = 'dashboard' | 'clientes' | 'polizas' | 'configuracion';

export type UsuarioSesion = {
  nombre: string;
  correo: string;
  rol: string;
  sede: string;
  estado: string;
  iniciales: string;
  /** Nombre de la agencia, para la barra superior. */
  agencia: string;
  /** Secciones visibles para el rol, en el orden del menú. */
  permisos: Seccion[];
};

/** El token viaja sólo en la cookie HttpOnly: el cuerpo trae únicamente al usuario. */
export type LoginOut = {
  usuario: UsuarioSesion;
};

export function login(correo: string, password: string): Promise<LoginOut> {
  return pedir<LoginOut>('/auth/login', {
    metodo: 'POST',
    cuerpo: { correo, password },
    // Un 401 aquí significa "credenciales incorrectas", no "se acabó la sesión".
    silenciarSinSesion: true,
  });
}

export function logout(): Promise<{ mensaje: string }> {
  return pedir<{ mensaje: string }>('/auth/logout', {
    metodo: 'POST',
    silenciarSinSesion: true,
  });
}

/**
 * Consulta la sesión vigente.
 *
 * Por defecto un 401 se calla: al arrancar la SPA no se sabe si hay sesión y un 401 es la
 * respuesta normal. Para revalidar una sesión que se creía viva se pasa
 * `avisarSiNoHaySesion: true`, de modo que el 401 vacíe la sesión y lleve a /login.
 */
export function me(
  opciones: { signal?: AbortSignal; avisarSiNoHaySesion?: boolean } = {},
): Promise<UsuarioSesion> {
  return pedir<UsuarioSesion>('/auth/me', {
    signal: opciones.signal,
    silenciarSinSesion: !opciones.avisarSiNoHaySesion,
  });
}
