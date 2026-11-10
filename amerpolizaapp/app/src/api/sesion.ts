/** Llamadas de sesión (HU-001). */

import { pedir } from './client';

export type UsuarioSesion = {
  nombre: string;
  correo: string;
  rol: string;
  sede: string;
  estado: string;
  iniciales: string;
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
