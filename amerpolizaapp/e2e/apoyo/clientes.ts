/** Utilidades de las pruebas E2E de clientes (HU-008..011). */

import { expect, type Page } from '@playwright/test';
import { entrarComo, llamarApi } from './catalogos';
import { CUENTAS, enLaBaseDePruebas } from './sesion';

export const sufijo = () => `${Date.now().toString(36)}${Math.floor(Math.random() * 1e4)}`;

/** Una cédula de diez dígitos distinta en cada llamada (fuera del rango de la semilla). */
export function cedulaNueva(): string {
  const n = String(3_000_000_000 + Math.floor(Math.random() * 999_999_999));
  return `${n.slice(0, 1)}.${n.slice(1, 4)}.${n.slice(4, 7)}.${n.slice(7)}`;
}

export type PaginaClientesApi = {
  resultados: { id: number; nombre: string; estado: string; tipo: string; ciudad: string }[];
  total: number;
  total_agencia: number;
  paginas: number;
  conteos: Record<string, number>;
};

/** `GET /api/clientes?…` con la sesión de la página. */
export async function listarPorApi(page: Page, query = ''): Promise<PaginaClientesApi> {
  const { estado, cuerpo } = await llamarApi<PaginaClientesApi>(page, 'GET', `/clientes${query}`);
  expect(estado).toBe(200);
  return cuerpo;
}

/**
 * Inicia sesión y abre `/clientes` con la tabla ya cargada. Por omisión con el Técnico, que crea y
 * edita clientes (HU-049: el asesor comercial sólo consulta).
 */
export async function abrirClientes(
  page: Page,
  cuenta: keyof typeof CUENTAS = 'tecnico',
): Promise<void> {
  await entrarComo(page, cuenta);
  await page.goto('/clientes');
  await expect(page.getByTestId('cliente-fila').first()).toBeVisible();
}

/**
 * Crea `cantidad` clientes de una ciudad inventada directamente en la base E2E y devuelve la
 * ciudad. Sirve para escenarios que necesitan muchos registros (paginación).
 */
export function sembrarClientesEnCiudad(cantidad: number, ciudad: string): void {
  const base = String(Math.floor(Math.random() * 1e6)).padStart(6, '0');
  enLaBaseDePruebas(
    [
      'from apps.clientes.models import Cliente',
      `for i in range(${cantidad}):`,
      `    Cliente.objects.create(tipo="Persona", tipo_documento="C.C.",` +
        ` documento=f"5${base}{i:03d}", nombres=f"Ficticio {i}",` +
        ` apellidos="Paginado", ciudad="${ciudad}", estado="Cliente")`,
      'print("ok")',
    ].join('\n'),
  );
}

/** Borra los clientes de una ciudad inventada por la prueba. */
export function borrarClientesDeCiudad(ciudad: string): void {
  enLaBaseDePruebas(
    'from apps.clientes.models import Cliente;' +
      `Cliente.objects.filter(ciudad="${ciudad}").delete()`,
  );
}

/** La fila del listado de un cliente, por su nombre exacto. */
export function filaDe(page: Page, nombre: string) {
  return page.getByTestId('cliente-fila').filter({
    has: page.getByTestId('cliente-nombre').getByText(nombre, { exact: true }),
  });
}
