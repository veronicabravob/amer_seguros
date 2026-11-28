/**
 * HU-012 — Listar pólizas con filtros y vistas.
 *
 * Un `test()` por cada `#### Scenario` de
 * `openspec/changes/archive/2026-11-27-hu-012-listar-polizas/specs/polizas/spec.md`
 * (sincronizado en `openspec/specs/polizas/spec.md`).
 *
 * Se apoya en las 12 pólizas de la semilla, con fechas relativas a hoy (design D8). Los conteos
 * se leen del API para no depender de las pólizas que crean otras pruebas.
 */

import { expect, test, type Page } from '@playwright/test';
import { entrarComo, llamarApi } from '../apoyo/catalogos';
import { cedulaNueva, sufijo } from '../apoyo/clientes';
import { URL_BASE } from '../apoyo/entorno';
import { crearPolizaEnBase, listarPolizasPorApi, numeroUnico } from '../apoyo/polizas';

const filas = (page: Page) => page.getByTestId('poliza-fila');

/** La fila del listado de una póliza por su número exacto. */
const filaDe = (page: Page, numero: string) =>
  filas(page).filter({ has: page.getByTestId('poliza-numero').getByText(numero, { exact: true }) });

async function abrirPolizas(page: Page, cuenta: 'administradora' | 'asesor' = 'administradora') {
  await entrarComo(page, cuenta);
  await page.goto('/polizas');
  await expect(filas(page).first()).toBeVisible();
}

async function crearCliente(page: Page): Promise<number> {
  const { estado, cuerpo } = await llamarApi<{ id: number }>(page, 'POST', '/clientes', {
    tipo: 'Persona',
    documento: cedulaNueva(),
    nombres: 'Póliza',
    apellidos: `E2E ${sufijo()}`,
    telefono: '+57 311 000 0012',
  });
  expect(estado).toBe(201);
  return cuerpo.id;
}

test.describe('Requirement · Listado con estado de vigencia', () => {
  test('@regresion CA-1 · apertura de /polizas con barra y días', async ({ page }, testInfo) => {
    await abrirPolizas(page);

    const porVencer = filaDe(page, '100-0575-31');
    await expect(porVencer.getByTestId('poliza-estado')).toHaveText('Por vencer');
    await expect(porVencer.getByTestId('poliza-dias')).toHaveText('Vence en 12 días');
    await expect(porVencer.getByTestId('poliza-avance')).toBeVisible();

    const vencida = filaDe(page, 'AUT-4451-08');
    await expect(vencida.getByTestId('poliza-estado')).toHaveText('Vencida');
    await expect(vencida.getByTestId('poliza-dias')).toHaveText('Vencida hace 26 días');
    await expect(vencida.getByTestId('poliza-avance')).toHaveAttribute('aria-valuenow', '100');

    const vigente = filaDe(page, '100-0162-23');
    await expect(vigente.getByTestId('poliza-estado')).toHaveText('Vigente');
    await expect(vigente.getByTestId('poliza-dias')).toHaveText('245 días restantes');
    await page.screenshot({ path: testInfo.outputPath('hu-012-ca1-listado.png'), fullPage: true });
  });

  test('@regresion RN-1 · cálculo de estado, avance y días en los bordes', async ({ page }) => {
    await abrirPolizas(page);
    const cliente = await crearCliente(page);
    const hoy = numeroUnico('HOY');
    const ayer = numeroUnico('AYER');
    crearPolizaEnBase({ numero: hoy, clienteId: cliente, inicio: -365, fin: 0 });
    crearPolizaEnBase({ numero: ayer, clienteId: cliente, inicio: -365, fin: -1 });

    await page.reload();

    const venceHoy = filaDe(page, hoy);
    await expect(venceHoy.getByTestId('poliza-estado')).toHaveText('Por vencer');
    await expect(venceHoy.getByTestId('poliza-dias')).toHaveText('Vence hoy');
    await expect(venceHoy.getByTestId('poliza-avance')).toHaveAttribute('aria-valuenow', '100');
    const vencidaAyer = filaDe(page, ayer);
    await expect(vencidaAyer.getByTestId('poliza-estado')).toHaveText('Vencida');
    await expect(vencidaAyer.getByTestId('poliza-dias')).toHaveText('Vencida hace 1 día');
    for (const barra of await page.getByTestId('poliza-avance').all()) {
      const valor = Number(await barra.getAttribute('aria-valuenow'));
      expect(valor).toBeGreaterThanOrEqual(0);
      expect(valor).toBeLessThanOrEqual(100);
    }
  });
});

test.describe('Requirement · Filtro por estado', () => {
  test('@regresion CA-2 · chip "Por vencer"', async ({ page }, testInfo) => {
    await abrirPolizas(page);
    const api = await listarPolizasPorApi(page, '?estado=por_vencer');
    expect(api.total).toBeGreaterThan(0);

    await page.getByTestId('chip-por_vencer').click();

    await expect(page).toHaveURL(/\/polizas\?estado=por_vencer$/);
    await expect(filas(page)).toHaveCount(api.total);
    for (const fila of await filas(page).all()) {
      await expect(fila.getByTestId('poliza-estado')).toHaveText('Por vencer');
      await expect(fila.getByTestId('poliza-dias')).toHaveText(/^Vence (hoy|en \d+ días?)$/);
    }
    await expect(page.getByTestId('polizas-conteo')).toContainText(
      `${api.total} de ${api.total_agencia} pólizas`,
    );
    await expect(page.getByTestId('chip-por_vencer')).toContainText(String(api.conteos.por_vencer));
    await page.screenshot({ path: testInfo.outputPath('hu-012-ca2-por-vencer.png'), fullPage: true });
  });
});

test.describe('Requirement · Filtro por aseguradora y ramo', () => {
  test('@regresion CA-3 · ambos selectores con chip activo', async ({ page }, testInfo) => {
    await abrirPolizas(page);
    await page.getByTestId('chip-vencida').click();

    await page.getByTestId('poliza-filtro-aseguradora').selectOption({ label: 'Allianz Seguros' });
    await page
      .getByTestId('poliza-filtro-ramo')
      .selectOption({ label: 'Autos/Vehículos · Vehículos livianos' });

    await expect(page).toHaveURL(/estado=vencida&aseguradora=\d+&ramo=\d+/);
    // Se espera a que la tabla muestre exactamente lo que responde el API con los tres filtros.
    const esperadas = await listarPolizasPorApi(page, new URL(page.url()).search);
    await expect(filas(page)).toHaveCount(esperadas.total);
    await expect(filaDe(page, 'AUT-4451-08')).toBeVisible();
    for (const fila of await filas(page).all()) {
      await expect(fila.getByTestId('poliza-aseguradora')).toHaveText('Allianz Seguros');
      await expect(fila.getByTestId('poliza-ramo')).toHaveText('Autos/Vehículos · Vehículos livianos');
      await expect(fila.getByTestId('poliza-estado')).toHaveText('Vencida');
    }
    await page.screenshot({ path: testInfo.outputPath('hu-012-ca3-selectores.png'), fullPage: true });
  });
});

test.describe('Requirement · Cambio de vista', () => {
  test('@regresion CA-4 · paso a tarjetas conservando filtros', async ({ page }, testInfo) => {
    await abrirPolizas(page);
    await page.getByTestId('chip-vigente').click();
    // Texto sin dígitos: la búsqueda (HU-003) también compara dígitos con los documentos.
    const buscador = page.getByTestId('busqueda-global');
    await buscador.fill('andina');
    const esperadas = await listarPolizasPorApi(page, '?estado=vigente&q=andina');
    expect(esperadas.total).toBeGreaterThan(0);
    await expect(filas(page)).toHaveCount(esperadas.total);
    const numeros = await filas(page).getByTestId('poliza-numero').allTextContents();

    await page.getByTestId('vista-tarjetas').click();

    const tarjetas = page.getByTestId('poliza-tarjeta');
    await expect(tarjetas).toHaveCount(esperadas.total);
    expect(await tarjetas.getByTestId('poliza-numero').allTextContents()).toEqual(numeros);
    const primera = tarjetas.first();
    for (const dato of ['poliza-cliente', 'poliza-aseguradora', 'poliza-ramo', 'poliza-prima', 'poliza-vence']) {
      await expect(primera.getByTestId(dato)).not.toBeEmpty();
    }
    await expect(primera.getByTestId('poliza-prima')).toHaveText(/^\$ [\d.]+$/);
    await expect(page.getByTestId('chip-vigente')).toHaveClass(/\bon\b/);
    await expect(buscador).toHaveValue('andina');
    await expect(page).toHaveURL(/estado=vigente&vista=tarjetas/);
    await page.screenshot({ path: testInfo.outputPath('hu-012-ca4-tarjetas.png'), fullPage: true });
  });
});

test.describe('Requirement · Marcas de póliza nueva y renovada', () => {
  test('@regresion CA-5 · etiquetas NUEVA y RENOV', async ({ page }, testInfo) => {
    await abrirPolizas(page);

    const nueva = filaDe(page, '994-0024-14');
    await expect(nueva.getByTestId('poliza-tag-nueva')).toHaveText('NUEVA');
    await expect(nueva.getByTestId('poliza-tag-renov')).toHaveCount(0);
    const renovada = filaDe(page, '100-0598-47');
    await expect(renovada.getByTestId('poliza-tag-renov')).toHaveText('RENOV');
    await expect(renovada.getByTestId('poliza-tag-nueva')).toHaveCount(0);

    await page.getByTestId('chip-nueva').click();
    const nuevas = await listarPolizasPorApi(page, '?estado=nueva');
    await expect(filas(page)).toHaveCount(nuevas.total);
    await expect(filaDe(page, '994-0024-14')).toBeVisible();
    await expect(filaDe(page, '100-0598-47')).toHaveCount(0);
    for (const fila of await filas(page).all()) {
      await expect(fila.getByTestId('poliza-tag-nueva')).toBeVisible();
    }
    await page.screenshot({ path: testInfo.outputPath('hu-012-ca5-marcas.png'), fullPage: true });
  });
});

test.describe('Requirement · Apertura del detalle', () => {
  test('@regresion CA-6 · clic en la fila y en la casilla', async ({ page }) => {
    await abrirPolizas(page);
    const fila = filaDe(page, '100-0575-31');

    await fila.getByTestId('poliza-casilla').check();
    await expect(fila.getByTestId('poliza-casilla')).toBeChecked();
    await expect(page).toHaveURL(/\/polizas$/);
    await expect(page.getByTestId('polizas-conteo')).toContainText('1 seleccionadas');

    await fila.getByTestId('poliza-dias').click();
    await expect(page).toHaveURL(/\/polizas\/\d+$/);
  });
});

test.describe('Requirement · Resultado vacío', () => {
  test('@regresion CA-7 · combinación de filtros sin resultados', async ({ page }, testInfo) => {
    await abrirPolizas(page);
    const total = (await listarPolizasPorApi(page)).total_agencia;

    await page.getByTestId('chip-nueva').click();
    await page.getByTestId('poliza-filtro-ramo').selectOption({ label: 'Vida · Vida Grupo' });

    await expect(page.getByTestId('polizas-vacio')).toContainText('Ninguna póliza cumple los filtros');
    await page.screenshot({ path: testInfo.outputPath('hu-012-ca7-vacio.png'), fullPage: true });
    await page.getByTestId('btn-limpiar-filtros').click();

    await expect(page).toHaveURL(/\/polizas$/);
    await expect(page.getByTestId('polizas-conteo')).toContainText(`${total} de ${total} pólizas`);
    await expect(page.getByTestId('chip-todas')).toHaveClass(/\bon\b/);
  });
});

test.describe('Requirement · Alcance del listado: todas las sedes para todo perfil', () => {
  test('@regresion D4 · administrador y asesor de una sede ven las mismas pólizas', async ({ page, browser, request }) => {
    await entrarComo(page, 'administradora');
    const admin = await listarPolizasPorApi(page, '?tam=100');
    const numerosAdmin = admin.resultados.map((p) => p.numero);
    expect(numerosAdmin).toEqual(expect.arrayContaining(['994-0024-14', '100-0575-31']));

    const contexto = await browser.newContext({ baseURL: URL_BASE });
    try {
      const otra = await contexto.newPage();
      await entrarComo(otra, 'asesor');
      const asesor = await listarPolizasPorApi(otra, '?tam=100');
      const numerosAsesor = asesor.resultados.map((p) => p.numero);
      // Carlos Rincón es asesor de la sede Tunja y también ve las de Duitama (decisión del
      // producto: todo perfil ve las pólizas de todas las sedes).
      expect(numerosAsesor).toEqual(expect.arrayContaining(['100-0575-31', 'AUT-4451-08', '994-0024-14']));
      expect(asesor.total_agencia).toBe(admin.total_agencia);
      await otra.goto('/polizas');
      // La pantalla pagina de a 25 (RN-4): con más pólizas sembradas por otras pruebas, una página.
      await expect(filas(otra)).toHaveCount(Math.min(asesor.total, 25));
    } finally {
      await contexto.close();
    }

    // Sin sesión (otro contexto de peticiones, sin la cookie): 401.
    expect((await request.get('/api/polizas')).status()).toBe(401);
  });
});
