/**
 * Constantes del entorno E2E, compartidas por `playwright.config.ts` y las pruebas.
 *
 * Una sola fuente: la config las usa para levantar el API y la SPA, y las pruebas para
 * saber, por ejemplo, cuánto dura el bloqueo de RN-2 en este entorno.
 */

// Se pueden cambiar con AMER_E2E_PUERTO_SPA / AMER_E2E_PUERTO_API para correr varias suites a
// la vez (p. ej. en worktrees distintos) sin que choquen los servidores.
export const PUERTO_SPA = Number(process.env.AMER_E2E_PUERTO_SPA ?? 5180);
export const PUERTO_API = Number(process.env.AMER_E2E_PUERTO_API ?? 8010);
export const URL_BASE = `http://localhost:${PUERTO_SPA}`;

/**
 * Segundos que dura el bloqueo de RN-2 en el entorno de pruebas. La ventana real son 15
 * minutos (api/config/settings/base.py, fijada por las pruebas unitarias); aquí se acorta
 * para poder comprobar que el bloqueo vence.
 */
export const VENTANA_BLOQUEO_SEG = 20;
