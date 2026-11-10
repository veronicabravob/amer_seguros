import { defineConfig, devices } from '@playwright/test';
import {
  PUERTO_API,
  PUERTO_SPA,
  URL_BASE,
  VENTANA_BLOQUEO_SEG,
} from './e2e/apoyo/entorno';

/**
 * Pruebas funcionales end-to-end de AMER Pólizas.
 *
 * Levanta el API y la SPA, y entra por el mismo origen (el proxy de Vite) para que la
 * cookie de sesión viaje igual que en el navegador de una persona.
 */

export { URL_BASE };

export default defineConfig({
  testDir: './e2e/specs',
  outputDir: './e2e/evidencia/resultados',
  fullyParallel: false,
  workers: 1,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  reporter: [
    ['list'],
    ['html', { outputFolder: 'e2e/evidencia/reporte', open: 'never' }],
  ],
  use: {
    baseURL: URL_BASE,
    // Evidencia obligatoria del gate de entrega.
    // AMER_E2E_SIN_VIDEO=1 apaga el video (p. ej. con poco disco); el gate de épica lo exige.
    video: process.env.AMER_E2E_SIN_VIDEO ? 'off' : 'on',
    screenshot: 'on',
    trace: 'retain-on-failure',
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
  webServer: [
    {
      // Base de datos nueva en cada corrida (ver e2e/apoyo/reset-db.mjs): así el bloqueo
      // de RN-2 de una corrida anterior no se filtra a la siguiente.
      command:
        'node ../e2e/apoyo/reset-db.mjs' +
        ' && uv run python manage.py migrate --noinput' +
        ' && uv run python manage.py seed' +
        ` && uv run python manage.py runserver 127.0.0.1:${PUERTO_API} --noreload`,
      cwd: 'api',
      url: `http://127.0.0.1:${PUERTO_API}/api/docs`,
      // Nunca se reutiliza: un API ya levantado tendría otra base y otra ventana de bloqueo.
      reuseExistingServer: false,
      timeout: 120_000,
      env: {
        AMER_DB: 'e2e',
        AMER_VENTANA_BLOQUEO_SEGUNDOS: String(VENTANA_BLOQUEO_SEG),
      },
    },
    {
      command: `npm run dev -- --port ${PUERTO_SPA} --strictPort`,
      cwd: 'app',
      url: URL_BASE,
      // Tampoco la SPA: necesita el puerto del API y el mínimo de revalidación de abajo.
      reuseExistingServer: false,
      timeout: 120_000,
      env: {
        AMER_API_PUERTO: String(PUERTO_API),
        // Sin mínimo entre revalidaciones de la sesión (30 s por defecto): así CA-3 y RN-3
        // no dependen de cuánto tardó el paso anterior. El mínimo lo cubre Vitest.
        VITE_REVALIDAR_SESION_MS: '0',
      },
    },
  ],
});
