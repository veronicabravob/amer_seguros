/**
 * HU-003 — Búsqueda global.
 *
 * Un `test()` por cada `#### Scenario` de
 * `openspec/changes/archive/2026-11-27-hu-003-busqueda-global/specs/busqueda-global/spec.md`
 * (sincronizado en `openspec/specs/busqueda-global/spec.md`).
 *
 * Sin `waitForTimeout`: el retardo de 300 ms (RN-1) se espera por el resultado, comparando la
 * tabla con lo que responde el API para la misma búsqueda.
 */

import { expect, test, type Page } from '@playwright/test';
import { entrarComo } from '../apoyo/catalogos';
import { listarPolizasPorApi } from '../apoyo/polizas';

const filas = (page: Page) => page.getByTestId('poliza-fila');
const buscador = (page: Page) => page.getByTestId('busqueda-global');

async function abrirPolizas(page: Page) {
  await entrarComo(page, 'administradora');
  await page.goto('/polizas');
  await expect(filas(page).first()).toBeVisible();
}

/** Escribe en la barra superior y espera a que la tabla muestre lo que responde el API. */
async function buscar(page: Page, texto: string, filtros = ''): Promise<string[]> {
  await buscador(page).fill(texto);
  const esperado = await listarPolizasPorApi(page, `?q=${encodeURIComponent(texto)}${filtros}&tam=100`);
  if (esperado.total === 0) {
    await expect(page.getByTestId('polizas-vacio')).toBeVisible();
    return [];
  }
  await expect(filas(page)).toHaveCount(esperado.total);
  const numeros = esperado.resultados.map((p) => p.numero);
  await expect(filas(page).getByTestId('poliza-numero')).toHaveText(numeros);
  return numeros;
}

test.describe('Requirement · Búsqueda por número de póliza', () => {
  test('@regresion CA-1 · texto parcial de número', async ({ page }, testInfo) => {
    await abrirPolizas(page);

    const numeros = await buscar(page, '994-0024');

    expect(numeros).toContain('994-0024-14');
    for (const numero of numeros) expect(numero).toContain('994-0024');
    await expect(page.getByTestId('polizas-conteo')).toContainText(`${numeros.length} de `);
    await page.screenshot({ path: testInfo.outputPath('hu-003-ca1-numero.png'), fullPage: true });
  });
});

test.describe('Requirement · Búsqueda por cliente o documento', () => {
  test('@regresion CA-2 · texto parcial de nombre o documento', async ({ page }, testInfo) => {
    await abrirPolizas(page);

    const porNombre = await buscar(page, 'Estructuras Liv');
    expect(porNombre).toEqual(['100-0575-31']);
    await expect(filas(page).getByTestId('poliza-cliente')).toHaveText(['Estructuras Livianas SAS']);

    // Documento 800.451.223-2 de Andina Construcciones SAS, escrito sin puntos.
    const porDocumento = await buscar(page, '800451');
    expect(porDocumento).toEqual(expect.arrayContaining(['994-0024-14', 'AUT-7788-21']));
    for (const cliente of await filas(page).getByTestId('poliza-cliente').allTextContents()) {
      expect(cliente).toBe('Andina Construcciones SAS');
    }
    await page.screenshot({ path: testInfo.outputPath('hu-003-ca2-documento.png'), fullPage: true });
  });
});

test.describe('Requirement · Búsqueda sin resultados', () => {
  test('@regresion CA-3 · estado vacío con acción de limpiar', async ({ page }, testInfo) => {
    await abrirPolizas(page);
    const total = (await listarPolizasPorApi(page)).total_agencia;

    await buscar(page, 'Sin coincidencias XYZ');

    await expect(page.getByTestId('polizas-vacio')).toContainText(
      'Ninguna póliza coincide con "Sin coincidencias XYZ"',
    );
    await page.screenshot({ path: testInfo.outputPath('hu-003-ca3-vacio.png'), fullPage: true });
    await page.getByTestId('btn-limpiar-busqueda').click();

    await expect(buscador(page)).toHaveValue('');
    await expect(page.getByTestId('polizas-conteo')).toContainText(`${total} de ${total} pólizas`);
  });
});

test.describe('Requirement · Normalización de mayúsculas y acentos', () => {
  test('@regresion CA-4 · "andina", "ANDINA" y "Ándina"', async ({ page }, testInfo) => {
    await abrirPolizas(page);

    const exacta = await buscar(page, 'Andina');
    expect(exacta.length).toBeGreaterThan(0);
    expect(await buscar(page, 'andina')).toEqual(exacta);
    expect(await buscar(page, 'ANDINA')).toEqual(exacta);
    expect(await buscar(page, 'Ándina')).toEqual(exacta);
    await page.screenshot({ path: testInfo.outputPath('hu-003-ca4-acentos.png'), fullPage: true });
  });
});

test.describe('Requirement · Convivencia con los filtros', () => {
  test('@regresion CA-5 · filtro de estado activo más texto de búsqueda', async ({ page }, testInfo) => {
    await abrirPolizas(page);
    await page.getByTestId('chip-nueva').click();
    await expect(page).toHaveURL(/estado=nueva/);

    const numeros = await buscar(page, 'andina', '&estado=nueva');

    const sinChip = await listarPolizasPorApi(page, '?q=andina');
    expect(numeros).toContain('994-0024-14');
    expect(sinChip.total).toBeGreaterThan(numeros.length); // la búsqueda sola trae más
    for (const fila of await filas(page).all()) {
      await expect(fila.getByTestId('poliza-tag-nueva')).toBeVisible();
      await expect(fila.getByTestId('poliza-cliente')).toHaveText(/andina/i);
    }
    await expect(page.getByTestId('polizas-conteo')).toContainText(
      `${numeros.length} de ${sinChip.total_agencia} pólizas`,
    );
    await expect(page.getByTestId('chip-nueva')).toContainText(String(numeros.length));

    // RN-3: el texto se conserva al cambiar a tarjetas.
    await page.getByTestId('vista-tarjetas').click();
    await expect(page.getByTestId('poliza-tarjeta')).toHaveCount(numeros.length);
    await expect(buscador(page)).toHaveValue('andina');
    await page.screenshot({ path: testInfo.outputPath('hu-003-ca5-interseccion.png'), fullPage: true });
  });
});
