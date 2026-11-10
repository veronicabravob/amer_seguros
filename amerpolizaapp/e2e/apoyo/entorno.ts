/**
 * Constantes del entorno E2E, compartidas por `playwright.config.ts` y las pruebas.
 *
 * Una sola fuente: la config las usa para levantar el API y la SPA, y las pruebas para
 * saber, por ejemplo, cuánto dura el bloqueo de RN-2 en este entorno.
 */

export const PUERTO_SPA = 5180;
export const PUERTO_API = 8010;
export const URL_BASE = `http://localhost:${PUERTO_SPA}`;

/**
 * Segundos que dura el bloqueo de RN-2 en el entorno de pruebas. La ventana real son 15
 * minutos (api/config/settings/base.py, fijada por las pruebas unitarias); aquí se acorta
 * para poder comprobar que el bloqueo vence.
 */
export const VENTANA_BLOQUEO_SEG = 20;
