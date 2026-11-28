/** Utilidades de las pruebas E2E de catálogos (HU-004, HU-005). */

import { expect, type Page } from '@playwright/test';
import { CUENTAS, ingresar } from './sesion';

const PESOS = [3, 7, 13, 17, 19, 23, 29, 37, 41];

/** Dígito de verificación de la DIAN para una base de nueve dígitos. */
export function digitoVerificacion(base: string): number {
  const residuo =
    [...base].reverse().reduce((suma, d, i) => suma + Number(d) * PESOS[i], 0) % 11;
  return residuo < 2 ? residuo : 11 - residuo;
}

/** Un NIT válido y distinto en cada llamada: `{ base, dv, formateado, digitos }`. */
export function nitNuevo() {
  // 7xx.xxx.xxx: fuera del rango de los NIT de la semilla (860…, 891…, 900…).
  const base = `7${String(Math.floor(Math.random() * 1e8)).padStart(8, '0')}`;
  const dv = digitoVerificacion(base);
  return {
    base,
    dv,
    formateado: `${base.slice(0, 3)}.${base.slice(3, 6)}.${base.slice(6)}-${dv}`,
    digitos: `${base}${dv}`,
  };
}

/** Un nombre que no choca con otras pruebas de la misma corrida. */
export function nombreUnico(prefijo: string): string {
  return `${prefijo} ${Date.now().toString(36)}${Math.floor(Math.random() * 1e4)}`;
}

export async function entrarComo(
  page: Page,
  cuenta: keyof typeof CUENTAS = 'administradora',
): Promise<void> {
  await page.goto('/login');
  await ingresar(page, CUENTAS[cuenta].correo);
  await expect(page).toHaveURL(/\/dashboard$/);
}

/** Llama al API con la cookie de la página (y el encabezado anti-CSRF). */
export async function llamarApi<T = unknown>(
  page: Page,
  metodo: 'GET' | 'POST' | 'PUT' | 'PATCH',
  ruta: string,
  cuerpo?: unknown,
): Promise<{ estado: number; cuerpo: T }> {
  const respuesta = await page.request.fetch(`/api${ruta}`, {
    method: metodo,
    headers: { 'X-AMER-Solicitud': '1', 'Content-Type': 'application/json' },
    data: cuerpo === undefined ? undefined : JSON.stringify(cuerpo),
  });
  return { estado: respuesta.status(), cuerpo: (await respuesta.json()) as T };
}

export type AseguradoraApi = { id: number; nombre: string; nit: string; activa: boolean };

/** Crea una aseguradora por el API (la página debe tener sesión de administradora). */
export async function crearAseguradoraPorApi(
  page: Page,
  nombre = nombreUnico('Aseguradora E2E'),
): Promise<AseguradoraApi> {
  const { estado, cuerpo } = await llamarApi<AseguradoraApi>(page, 'POST', '/aseguradoras', {
    nombre,
    nit: nitNuevo().formateado,
  });
  expect(estado).toBe(201);
  return cuerpo;
}
