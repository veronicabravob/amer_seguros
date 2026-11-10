/**
 * Contrato del contexto de sesión y su hook.
 *
 * Vive aparte de `SesionContext.tsx` para que ese archivo exporte sólo el componente
 * proveedor (requisito de Fast Refresh, regla `only-export-components`).
 */

import { createContext, useContext } from 'react';
import type { ApiError } from '../api/client';
import type { UsuarioSesion } from '../api/sesion';

const MINIMO_POR_DEFECTO_MS = 30_000;
const crudo = import.meta.env.VITE_REVALIDAR_SESION_MS;
const minimoConfigurado = crudo === undefined || crudo.trim() === '' ? Number.NaN : Number(crudo);

/**
 * Mínimo entre dos revalidaciones de la sesión (cambio de ruta, foco, visibilidad), para no
 * inundar el API. 30 s por defecto; las pruebas E2E lo ponen en 0 (playwright.config.ts)
 * para que el resultado no dependa de cuánto tardó el paso anterior.
 */
export const MINIMO_ENTRE_REVALIDACIONES_MS =
  Number.isFinite(minimoConfigurado) && minimoConfigurado >= 0
    ? minimoConfigurado
    : MINIMO_POR_DEFECTO_MS;

export type Sesion = {
  usuario: UsuarioSesion | null;
  /** Todavía no se sabe si hay sesión (primera consulta a /auth/me en vuelo). */
  cargando: boolean;
  /**
   * La primera consulta falló por red o por el servidor (no por falta de sesión): no se
   * sabe si hay sesión, así que no se manda a /login sino que se ofrece reintentar.
   */
  errorCarga: ApiError | null;
  /** La persona cerró la sesión a propósito: no hay ruta a la que "volver". */
  salidaExplicita: boolean;
  ingresar: (correo: string, password: string) => Promise<UsuarioSesion>;
  cerrarSesion: () => Promise<void>;
  /** Repite la consulta inicial tras un `errorCarga`. */
  reintentar: () => void;
  /**
   * Confirma con el API que la sesión sigue viva. Respeta un mínimo de
   * `MINIMO_ENTRE_REVALIDACIONES_MS` entre consultas salvo con `forzar`. Un 401 vacía la
   * sesión (y RutaProtegida lleva a /login); un fallo de red se ignora.
   */
  revalidar: (opciones?: { forzar?: boolean }) => void;
};

export const SesionCtx = createContext<Sesion | null>(null);

export function useSesion(): Sesion {
  const valor = useContext(SesionCtx);
  if (valor === null) {
    throw new Error('useSesion debe usarse dentro de <SesionProvider>');
  }
  return valor;
}
