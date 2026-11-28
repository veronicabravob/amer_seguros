/**
 * HU-024 — Selección múltiple y acciones masivas.
 *
 * Un `test()` por cada `#### Scenario` verificable en pantalla de
 * `openspec/changes/hu-024-acciones-masivas/specs/acciones-masivas/spec.md`: CA-1, CA-2, CA-3,
 * CA-6 y RN-1. CA-4, CA-5, RN-2 y RN-3 se verifican aquí contra el API cuando hay una acción
 * registrada (HU-026, "Enviar aviso", en `hu-026-notificaciones.spec.ts`) y siempre en pytest
 * (`apps/polizas/tests/test_acciones_masivas.py`) y Vitest (`components/seleccion`).
 */

import { expect, test, type Page } from '@playwright/test';
import { entrarComo } from '../apoyo/catalogos';
import { listarPolizasPorApi } from '../apoyo/polizas';

const filas = (page: Page) => page.getByTestId('poliza-fila');
const casillas = (page: Page) => page.getByTestId('poliza-casilla');

async function abrirPolizas(page: Page, ruta = '/polizas') {
  await entrarComo(page, 'asesor');
  await page.goto(ruta);
  await expect(filas(page).first()).toBeVisible();
}

test.describe('Requirement · Selección y conteo', () => {
  test('@regresion CA-1 · marcado de tres filas', async ({ page }, testInfo) => {
    await abrirPolizas(page);
    await expect(page.getByTestId('bulkbar')).toHaveCount(0);

    for (let i = 0; i < 3; i++) await casillas(page).nth(i).check();

    await expect(page.getByTestId('bulk-conteo')).toHaveText('3 seleccionadas');
    await expect(page.getByTestId('polizas-conteo')).toContainText('3 seleccionadas');
    await expect(page.getByRole('checkbox', { checked: true })).toHaveCount(3);
    await page.screenshot({ path: testInfo.outputPath('hu-024-ca1-tres-seleccionadas.png'), fullPage: true });
  });
});

test.describe('Requirement · Selección de todo lo filtrado', () => {
  test('@regresion CA-2 · casilla del encabezado', async ({ page }, testInfo) => {
    await abrirPolizas(page, '/polizas?estado=por_vencer');
    const esperadas = (await listarPolizasPorApi(page, '?estado=por_vencer')).resultados.length;
    await expect(filas(page)).toHaveCount(esperadas);

    await page.getByTestId('sel-todas').check();

    await expect(page.getByTestId('bulk-conteo')).toHaveText(
      `${esperadas} ${esperadas === 1 ? 'seleccionada' : 'seleccionadas'} · todas las de esta página`,
    );
    for (const casilla of await casillas(page).all()) await expect(casilla).toBeChecked();
    await page.screenshot({ path: testInfo.outputPath('hu-024-ca2-todo-lo-filtrado.png'), fullPage: true });
  });
});

test.describe('Requirement · Limpieza de la selección', () => {
  test('@regresion CA-3 · acción "Limpiar"', async ({ page }) => {
    await abrirPolizas(page);
    await page.getByTestId('sel-todas').check();
    await expect(page.getByTestId('bulkbar')).toBeVisible();

    await page.getByTestId('bulk-limpiar').click();

    await expect(page.getByTestId('bulkbar')).toHaveCount(0);
    await expect(page.getByTestId('polizas-conteo')).toContainText('0 seleccionadas');
    for (const casilla of await casillas(page).all()) await expect(casilla).not.toBeChecked();
  });
});

test.describe('Requirement · La selección no navega', () => {
  test('@regresion CA-6 · clic sobre la casilla de una fila', async ({ page }) => {
    await abrirPolizas(page);

    await casillas(page).first().click();

    await expect(casillas(page).first()).toBeChecked();
    await expect(page).toHaveURL(/\/polizas$/);
    await expect(page.getByTestId('bulk-conteo')).toHaveText('1 seleccionada');
  });

  test('CA-6 · también en clientes', async ({ page }) => {
    await entrarComo(page, 'asesor');
    await page.goto('/clientes');
    const casilla = page.getByTestId('cliente-casilla').first();
    await casilla.click();
    await expect(casilla).toBeChecked();
    await expect(page).toHaveURL(/\/clientes$/);
    await expect(page.getByTestId('bulk-conteo')).toHaveText('1 seleccionado');
  });
});

test.describe('Requirement · Aviso antes de perder la selección', () => {
  test('@regresion RN-1 · cambio de filtro con registros seleccionados', async ({ page }, testInfo) => {
    await abrirPolizas(page);
    await casillas(page).nth(0).check();
    await casillas(page).nth(1).check();

    await page.getByTestId('chip-vencida').click();
    await expect(page.getByTestId('aviso-seleccion')).toContainText('2 pólizas');
    await page.screenshot({ path: testInfo.outputPath('hu-024-rn1-aviso.png'), fullPage: true });

    // Conservar: no cambia nada.
    await page.getByTestId('btn-conservar-seleccion').click();
    await expect(page.getByTestId('aviso-seleccion')).toHaveCount(0);
    await expect(page).toHaveURL(/\/polizas$/);
    await expect(page.getByTestId('bulk-conteo')).toHaveText('2 seleccionadas');

    // Seguir: se aplica el filtro con la selección vacía.
    await page.getByTestId('chip-vencida').click();
    await page.getByTestId('btn-seguir-sin-seleccion').click();
    await expect(page).toHaveURL(/estado=vencida/);
    await expect(page.getByTestId('bulkbar')).toHaveCount(0);
    await expect(page.getByTestId('polizas-conteo')).toContainText('0 seleccionadas');
  });

  test('RN-1 · en clientes el buscador también avisa', async ({ page }) => {
    await entrarComo(page, 'asesor');
    await page.goto('/clientes');
    await page.getByTestId('cliente-casilla').first().check();

    await page.getByTestId('cliente-buscador').press('a');

    await expect(page.getByTestId('aviso-seleccion')).toContainText('1 cliente');
    await page.getByTestId('btn-seguir-sin-seleccion').click();
    await expect(page.getByTestId('cliente-buscador')).toHaveValue('a');
    await expect(page.getByTestId('bulkbar')).toHaveCount(0);
  });
});
