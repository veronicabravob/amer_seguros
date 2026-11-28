/**
 * HU-017 — Gestionar vendedores.
 *
 * Un `test()` por cada `#### Scenario` de
 * `openspec/changes/archive/2026-11-27-hu-017-vendedores/specs/vendedores/spec.md`
 * (sincronizado en `openspec/specs/vendedores/spec.md`).
 *
 * Cada prueba crea sus vendedores con nombre y documento únicos, para correr en cualquier orden
 * sin tocar los de la semilla.
 */

import { expect, test, type Page } from '@playwright/test';
import { entrarComo, llamarApi, nitNuevo, nombreUnico } from '../apoyo/catalogos';

type Vendedor = { id: number; nombre: string; documento: string; activo: boolean };

const documentoUnico = () => `1${String(Date.now()).slice(-8)}${Math.floor(Math.random() * 10)}`;

async function abrirListado(page: Page) {
  await entrarComo(page);
  await page.goto('/configuracion/vendedores');
  await expect(page.getByTestId('vendedor-fila').first()).toBeVisible();
}

function fila(page: Page, nombre: string) {
  return page.getByTestId('vendedor-fila').filter({
    has: page.getByTestId('vendedor-nombre').getByText(nombre, { exact: true }),
  });
}

async function idDeSede(page: Page, nombre: string): Promise<number> {
  const { cuerpo } = await llamarApi<{ id: number; nombre: string }[]>(page, 'GET', `/sedes?q=${nombre}`);
  return cuerpo.find((s) => s.nombre === nombre)!.id;
}

/** Crea un vendedor Natural por el API (sesión de administradora). */
async function crearPorApi(page: Page, extra: Record<string, unknown> = {}): Promise<Vendedor> {
  const { estado, cuerpo } = await llamarApi<Vendedor>(page, 'POST', '/vendedores', {
    nombre: nombreUnico('Vendedor E2E'),
    documento: documentoUnico(),
    sede_id: await idDeSede(page, 'Tunja'),
    pct_comision: '10',
    ...extra,
  });
  expect(estado).toBe(201);
  return cuerpo;
}

/** Llena los datos mínimos de un vendedor Natural en el formulario. */
async function llenarNatural(page: Page, nombre: string, documento: string) {
  await page.getByTestId('campo-nombre').fill(nombre);
  await page.getByTestId('campo-documento').fill(documento);
  await page.getByTestId('campo-sede_id').selectOption({ label: 'Tunja' });
  await page.getByTestId('campo-pct_comision').fill('10');
}

test.describe('Requirement · Registro de vendedor natural', () => {
  test('@regresion CA-1 · alta con documento, sede y porcentaje válidos', async ({ page }, testInfo) => {
    await abrirListado(page);
    await page.getByTestId('btn-crear-vendedor').click();
    await expect(page).toHaveURL(/\/configuracion\/vendedores\/nuevo$/);
    const nombre = nombreUnico('Natural E2E');

    await llenarNatural(page, nombre, documentoUnico());
    await page.screenshot({ path: testInfo.outputPath('hu-017-ca1-formulario.png'), fullPage: true });
    await page.getByTestId('btn-guardar-vendedor').click();

    await expect(page).toHaveURL(/\/configuracion\/vendedores$/);
    await page.getByTestId('vendedor-buscador').fill(nombre);
    const creada = fila(page, nombre);
    await expect(creada).toHaveCount(1);
    await expect(creada.getByTestId('vendedor-comision')).toHaveText('10%');
    await expect(creada.getByTestId('vendedor-base')).toHaveText('Prima neta');
    await expect(creada.getByTestId('vendedor-sede')).toHaveText('Tunja');
    await page.screenshot({ path: testInfo.outputPath('hu-017-ca1-listado.png'), fullPage: true });
  });
});

test.describe('Requirement · Documento único', () => {
  test('@regresion CA-2 · documento ya registrado', async ({ page }, testInfo) => {
    await entrarComo(page);
    const existente = await crearPorApi(page);
    await page.goto('/configuracion/vendedores/nuevo');

    await llenarNatural(page, nombreUnico('Repetido E2E'), existente.documento);
    await page.getByTestId('btn-guardar-vendedor').click();

    await expect(page.getByTestId('error-documento')).toHaveText('Ya existe un vendedor con este documento');
    await expect(page).toHaveURL(/\/configuracion\/vendedores\/nuevo$/);
    await page.screenshot({ path: testInfo.outputPath('hu-017-ca2-duplicado.png'), fullPage: true });
  });
});

test.describe('Requirement · Vendedor persona jurídica', () => {
  test('@regresion CA-3 · tipo Jurídica valida NIT y habilita "Es agencia"', async ({ page }, testInfo) => {
    await entrarComo(page);
    await page.goto('/configuracion/vendedores/nuevo');
    const agencia = page.getByTestId('switch-es-agencia');
    await expect(agencia).toHaveAttribute('aria-disabled', 'true');

    await page.getByTestId('campo-tipo_persona').selectOption('Jurídica');
    await expect(page.getByTestId('campo-tipo_documento')).toHaveValue('NIT');
    await expect(agencia).not.toHaveAttribute('aria-disabled');
    await agencia.click();
    await expect(agencia).toHaveAttribute('aria-checked', 'true');

    const nit = nitNuevo();
    const nombre = nombreUnico('Agencia E2E');
    await page.getByTestId('campo-nombre').fill(nombre);
    await page.getByTestId('campo-sede_id').selectOption({ label: 'Tunja' });
    await page.getByTestId('campo-pct_comision').fill('30');
    // Dígito de verificación errado: se rechaza.
    await page.getByTestId('campo-documento').fill(`${nit.base}-${(nit.dv + 1) % 10}`);
    await page.getByTestId('btn-guardar-vendedor').click();
    await expect(page.getByTestId('error-documento')).toHaveText('El dígito de verificación del NIT no es válido');
    await page.screenshot({ path: testInfo.outputPath('hu-017-ca3-nit-errado.png'), fullPage: true });

    await page.getByTestId('campo-documento').fill(nit.digitos);
    await page.getByTestId('btn-guardar-vendedor').click();
    await expect(page).toHaveURL(/\/configuracion\/vendedores$/);
    await page.getByTestId('vendedor-buscador').fill(nombre);
    await expect(fila(page, nombre).getByTestId('vendedor-documento')).toHaveText(nit.formateado);
    await expect(fila(page, nombre).getByTestId('vendedor-agencia')).toHaveAttribute('aria-label', 'Es agencia');
  });
});

test.describe('Requirement · Base de cálculo de la comisión', () => {
  test('@regresion CA-4 · selección de "Prima neta"', async ({ page }) => {
    await entrarComo(page);
    const vendedor = await crearPorApi(page, { base_comision: 'agencia_sin_deducciones' });
    await page.goto(`/configuracion/vendedores/nuevo?id=${vendedor.id}`);
    await expect(page.getByTestId('campo-nombre')).toHaveValue(vendedor.nombre);

    await page.getByTestId('campo-base_comision').selectOption({ label: 'Prima neta' });
    await page.getByTestId('btn-guardar-vendedor').click();

    await expect(page).toHaveURL(/\/configuracion\/vendedores$/);
    await page.getByTestId('vendedor-buscador').fill(vendedor.nombre);
    await expect(fila(page, vendedor.nombre).getByTestId('vendedor-base')).toHaveText('Prima neta');
    const { cuerpo } = await llamarApi<{ base_comision: string }>(page, 'GET', `/vendedores/${vendedor.id}`);
    expect(cuerpo.base_comision).toBe('prima_neta');
  });
});

test.describe('Requirement · Comisiones diferenciadas por año', () => {
  test('@regresion CA-5 · porcentaje distinto por año de vigencia', async ({ page }, testInfo) => {
    await entrarComo(page);
    const vendedor = await crearPorApi(page);
    await page.goto(`/configuracion/vendedores/nuevo?id=${vendedor.id}`);
    await expect(page.getByTestId('campo-nombre')).toHaveValue(vendedor.nombre);

    await page.getByTestId('switch-comisiones-por-anio').click();
    await page.getByTestId('btn-agregar-anio').click();
    await page.getByTestId('btn-agregar-anio').click();
    await page.getByTestId('campo-pct-0').fill('12');
    await page.getByTestId('campo-pct-1').fill('8');
    await page.screenshot({ path: testInfo.outputPath('hu-017-ca5-anios.png'), fullPage: true });
    await page.getByTestId('btn-guardar-vendedor').click();
    await expect(page).toHaveURL(/\/configuracion\/vendedores$/);

    await page.goto(`/configuracion/vendedores/nuevo?id=${vendedor.id}`);
    await expect(page.getByTestId('vendedor-anio-fila')).toHaveCount(2);
    await expect(page.getByTestId('campo-anio-0')).toHaveValue('1');
    await expect(page.getByTestId('campo-pct-0')).toHaveValue('12.00');
    await expect(page.getByTestId('campo-anio-1')).toHaveValue('2');
    await expect(page.getByTestId('campo-pct-1')).toHaveValue('8.00');
  });
});

test.describe('Requirement · Búsqueda del listado', () => {
  test('@regresion CA-6 · texto de nombre o cédula', async ({ page }) => {
    await abrirListado(page);
    const vendedor = await crearPorApi(page);
    await page.reload();

    const buscador = page.getByTestId('vendedor-buscador');
    await buscador.fill(vendedor.nombre.split(' ').slice(-1)[0]);
    await expect(page.getByTestId('vendedor-fila')).toHaveCount(1);
    await expect(fila(page, vendedor.nombre)).toHaveCount(1);

    await buscador.fill(vendedor.documento.slice(0, 7));
    await expect(fila(page, vendedor.nombre)).toHaveCount(1);
    await expect(fila(page, 'Carlos Rincón')).toHaveCount(0);

    // Por nombre de la semilla, sin acentos.
    await buscador.fill('alvaro rueda');
    await expect(page.getByTestId('vendedor-fila')).toHaveCount(1);
    await expect(fila(page, 'Álvaro Rueda Tovar')).toHaveCount(1);
  });
});

test.describe('Requirement · Vendedores inactivos', () => {
  test('@regresion D6 · desactivar un vendedor', async ({ page }, testInfo) => {
    await entrarComo(page);
    const vendedor = await crearPorApi(page);
    const antes = await llamarApi<{ id: number }[]>(page, 'GET', '/polizas/vendedores');
    expect(antes.cuerpo.map((v) => v.id)).toContain(vendedor.id);

    await page.goto(`/configuracion/vendedores/nuevo?id=${vendedor.id}`);
    await page.getByTestId('btn-estado-vendedor').click();
    await expect(page.getByTestId('btn-estado-vendedor')).toHaveText('Activar');

    await page.goto('/configuracion/vendedores');
    await page.getByTestId('tab-inactivos').click();
    await page.getByTestId('vendedor-buscador').fill(vendedor.nombre);
    await expect(fila(page, vendedor.nombre)).toHaveCount(1);
    await page.screenshot({ path: testInfo.outputPath('hu-017-d6-inactivos.png'), fullPage: true });
    await page.getByTestId('tab-activos').click();
    await expect(fila(page, vendedor.nombre)).toHaveCount(0);

    // Ya no se ofrece en el paso 4 del asistente de emisión.
    const despues = await llamarApi<{ id: number }[]>(page, 'GET', '/polizas/vendedores');
    expect(despues.cuerpo.map((v) => v.id)).not.toContain(vendedor.id);
  });
});
