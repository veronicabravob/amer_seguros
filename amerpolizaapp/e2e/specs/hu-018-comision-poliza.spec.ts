/**
 * HU-018 — Comisión liquidada por póliza.
 *
 * Un `test()` por cada `#### Scenario` de
 * `openspec/changes/archive/2026-11-27-hu-018-comision-poliza/specs/comisiones/spec.md`
 * (sincronizado en `openspec/specs/comisiones/spec.md`).
 *
 * Las pólizas se emiten por el API con la configuración de la póliza 994-0024-14 de la semilla
 * (Berkley · Cumplimiento, 15 % de comisión de la agencia) y con vendedores propios de cada
 * prueba, para no depender del orden.
 */

import { expect, test, type Page } from '@playwright/test';
import { entrarComo, llamarApi, nombreUnico } from '../apoyo/catalogos';
import { URL_BASE } from '../apoyo/entorno';
import { crearClientePorApi, crearPolizaEnBase, idDePoliza, numeroUnico } from '../apoyo/polizas';

/** "$ 14.880.000" → 14880000 */
const pesosDe = (texto: string | null) => Number((texto ?? '').replace(/[^\d]/g, ''));
const valor = async (page: Page, testId: string) => pesosDe(await page.getByTestId(testId).locator('.v').textContent());

const hoy = () => new Date();
const iso = (d: Date) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
const masDias = (dias: number) => {
  const d = hoy();
  d.setDate(d.getDate() + dias);
  return iso(d);
};

async function crearVendedor(page: Page, extra: Record<string, unknown> = {}) {
  const { cuerpo: sedes } = await llamarApi<{ id: number; nombre: string }[]>(page, 'GET', '/sedes?q=Tunja');
  const { estado, cuerpo } = await llamarApi<{ id: number; nombre: string }>(page, 'POST', '/vendedores', {
    nombre: nombreUnico('Vendedor HU-018'),
    documento: `2${String(Date.now()).slice(-8)}${Math.floor(Math.random() * 10)}`,
    sede_id: sedes[0].id,
    pct_comision: '10',
    base_comision: 'prima_neta',
    ...extra,
  });
  expect(estado).toBe(201);
  return cuerpo;
}

/** Emite por el API una póliza con prima neta de $ 1.000.000 asignada al vendedor. */
async function emitir(page: Page, vendedorId: number, extra: Record<string, unknown> = {}) {
  const origen = await idDePoliza(page, '994-0024-14');
  const { cuerpo: config } = await llamarApi<{ ramo_id: number; aseguradora_id: number }>(page, 'GET', `/polizas/${origen}`);
  const { estado, cuerpo } = await llamarApi<{ id: number; numero: string }>(page, 'POST', '/polizas', {
    numero: numeroUnico('COM'),
    cliente_id: await crearClientePorApi(page),
    aseguradora_id: config.aseguradora_id,
    ramo_id: config.ramo_id,
    fecha_inicio: masDias(0),
    fecha_expedicion: masDias(0), // HU-051: obligatoria
    fecha_fin: masDias(365),
    riesgo: 'Contrato E2E',
    prima_neta: '1000000',
    gastos_expedicion: '0',
    vendedor_id: vendedorId,
    ...extra,
  });
  expect(estado, JSON.stringify(cuerpo)).toBe(201);
  return cuerpo;
}

test.describe('Requirement · Comisión de agencia y de vendedor', () => {
  test('@regresion CA-1 · póliza con vendedor asignado', async ({ page }, testInfo) => {
    await entrarComo(page);
    const vendedor = await crearVendedor(page, { base_comision: 'agencia_sin_deducciones', pct_comision: '30' });
    const poliza = await emitir(page, vendedor.id);

    await page.goto(`/polizas/${poliza.id}`);

    const tarjeta = page.getByTestId('comision-vendedor');
    await expect(tarjeta.getByTestId('comision-vendedor-nombre')).toContainText(vendedor.nombre);
    await expect(tarjeta.getByTestId('comision-vendedor-base')).toContainText('Comisión agencia sin deducciones');
    const agencia = await valor(page, 'comision-agencia');
    expect(agencia).toBe(150_000);
    expect(await valor(page, 'comision-vendedor-bruta')).toBe(agencia * 0.3);
    await page.screenshot({ path: testInfo.outputPath('hu-018-ca1-tarjeta.png'), fullPage: true });

    // HU-020 RN-2: el asesor no ve la tarjeta ni el endpoint.
    const asesor = await page.context().browser()!.newContext({ baseURL: URL_BASE });
    try {
      const otra = await asesor.newPage();
      await entrarComo(otra, 'asesor');
      await otra.goto(`/polizas/${poliza.id}`);
      await expect(otra.getByTestId('poliza-numero')).toHaveText(poliza.numero);
      await expect(otra.getByTestId('comision-vendedor')).toHaveCount(0);
      expect((await llamarApi(otra, 'GET', `/polizas/${poliza.id}/comision`)).estado).toBe(403);
    } finally {
      await asesor.close();
    }
  });
});

test.describe('Requirement · Retenciones aplicadas', () => {
  test('@regresion CA-2 · vendedor con retención e ICA', async ({ page }, testInfo) => {
    await entrarComo(page);
    const vendedor = await crearVendedor(page, { pct_retencion: '10', pct_retencion_ica: '0.97' });
    const poliza = await emitir(page, vendedor.id);

    await page.goto(`/polizas/${poliza.id}`);

    await expect(page.getByTestId('comision-vendedor-bruta').locator('.v')).toHaveText('$ 100.000');
    await expect(page.getByTestId('comision-vendedor-retencion').locator('.v')).toHaveText('$ 10.000');
    await expect(page.getByTestId('comision-vendedor-ica').locator('.v')).toHaveText('$ 970');
    await expect(page.getByTestId('comision-vendedor-neto').locator('.v')).toHaveText('$ 89.030');
    await page.screenshot({ path: testInfo.outputPath('hu-018-ca2-retenciones.png'), fullPage: true });
  });
});

test.describe('Requirement · Póliza sin vendedor', () => {
  test('@regresion CA-3 · comisión de vendedor en cero', async ({ page }, testInfo) => {
    await entrarComo(page);
    const id = crearPolizaEnBase({ numero: numeroUnico('SINV'), clienteId: await crearClientePorApi(page) });

    await page.goto(`/polizas/${id}`);

    await expect(page.getByTestId('comision-vendedor-nombre')).toContainText('Sin vendedor asignado');
    await expect(page.getByTestId('comision-vendedor-bruta').locator('.v')).toHaveText('$ 0');
    await page.screenshot({ path: testInfo.outputPath('hu-018-ca3-sin-vendedor.png'), fullPage: true });
  });
});

test.describe('Requirement · Consulta por vendedor y periodo', () => {
  test('@regresion CA-4 · rango de fechas con total', async ({ page }, testInfo) => {
    await entrarComo(page);
    const vendedor = await crearVendedor(page);
    await emitir(page, vendedor.id, { fecha_expedicion: masDias(-5) });
    await emitir(page, vendedor.id, { fecha_expedicion: masDias(0) });
    // Fuera del rango: expedida hace 40 días (con inicio también hace 40 días).
    await emitir(page, vendedor.id, { fecha_inicio: masDias(-40), fecha_fin: masDias(325), fecha_expedicion: masDias(-40) });

    await page.goto('/configuracion');
    await page.getByRole('link', { name: /Comisiones por vendedor/ }).click();
    await expect(page).toHaveURL(/\/configuracion\/comisiones$/);
    await page.getByTestId('comisiones-vendedor').selectOption({ label: vendedor.nombre });
    await page.getByTestId('comisiones-desde').fill(masDias(-10));
    await page.getByTestId('comisiones-hasta').fill(masDias(0));

    await expect(page.getByTestId('comision-fila')).toHaveCount(2);
    await expect(page.getByTestId('comisiones-total')).toContainText('2 pólizas');
    await expect(page.getByTestId('comisiones-total-bruta')).toHaveText('$ 200.000');
    await page.screenshot({ path: testInfo.outputPath('hu-018-ca4-periodo.png'), fullPage: true });

    // Rango invertido: lo rechaza el API.
    await page.getByTestId('comisiones-desde').fill(masDias(1));
    await expect(page.getByTestId('comisiones-error')).toContainText('posterior a la final');
  });
});

test.describe('Requirement · Congelado histórico', () => {
  test('@regresion CA-5 · cambio del esquema después de emitir', async ({ page }, testInfo) => {
    await entrarComo(page);
    const vendedor = await crearVendedor(page);
    const poliza = await emitir(page, vendedor.id);
    const { cuerpo: actual } = await llamarApi<Record<string, unknown>>(page, 'GET', `/vendedores/${vendedor.id}`);

    const { estado } = await llamarApi(page, 'PUT', `/vendedores/${vendedor.id}`, { ...actual, pct_comision: '25' });
    expect(estado).toBe(200);

    await page.goto(`/polizas/${poliza.id}`);
    await expect(page.getByTestId('comision-vendedor-bruta')).toContainText('(10%)');
    await expect(page.getByTestId('comision-vendedor-bruta').locator('.v')).toHaveText('$ 100.000');
    await page.screenshot({ path: testInfo.outputPath('hu-018-ca5-congelado.png'), fullPage: true });

    const { cuerpo } = await llamarApi<{ totales: { valor_comision: string } }>(
      page,
      'GET',
      `/comisiones?vendedor=${vendedor.id}&desde=${masDias(-1)}&hasta=${masDias(1)}`,
    );
    expect(Number(cuerpo.totales.valor_comision)).toBe(100_000);
  });
});
