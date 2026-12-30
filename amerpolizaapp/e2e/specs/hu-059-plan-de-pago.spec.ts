/**
 * HU-059 — Plan de pago: forma de pago, número de cuotas y día de pago (y valores del acuerdo).
 *
 * Un `test()` por criterio de `docs/hu/HU-059-plan-de-financiacion.md`. Cada prueba registra sus
 * propias pólizas sintéticas. El día 28 existe en todos los meses: así las fechas no dependen del
 * día en que corra la prueba (sólo la primera puede ser «15 días después de la emisión»).
 */

import { expect, test, type Page } from '@playwright/test';
import { entrarComo, llamarApi } from '../apoyo/catalogos';
import { abrirCartera, numero, polizaConPlan } from '../apoyo/cobros';
import { masDias } from '../apoyo/expediente';
import { numeroUnico } from '../apoyo/polizas';

const DIA = '28';
const filasCuota = (page: Page) => page.getByTestId('cuota-fila');

async function abrirPlan(page: Page) {
  await page.getByTestId('btn-cambiar-plan').click();
  await expect(page.getByTestId('plan-forma_pago')).toBeVisible();
}

async function elegirPlan(page: Page, forma: string, cuotas: string, dia = DIA) {
  await page.getByTestId('plan-forma_pago').selectOption(forma);
  await page.getByTestId('plan-periodicidad').selectOption('Mensual');
  await page.getByTestId('plan-numero_cuotas').selectOption(cuotas);
  await page.getByTestId('plan-dia_pago').fill(dia);
}

/** Las fechas `dd/mm/aaaa` de la vista previa, salvo la primera, caen el día elegido. */
async function esperarDiaDePago(page: Page, n: number) {
  const fechas = page.getByTestId('plan-cuota-fecha');
  await expect(fechas).toHaveCount(n);
  for (const fecha of (await fechas.allTextContents()).slice(1)) {
    expect(fecha.startsWith(`${DIA}/`), fecha).toBe(true);
  }
}

test.describe('HU-059 · Plan de pago en la pestaña Cobros', () => {
  test('@regresion CA-5 · Cobros cambia el plan con vista previa y queda en la cartera', async ({ page }, testInfo) => {
    const id = polizaConPlan({ numero: numeroUnico('PLN'), periodicidad: 'Mensual', total: 1_200_000 });
    await entrarComo(page, 'cobros');
    await abrirCartera(page, id);
    await expect(filasCuota(page)).toHaveCount(12);

    await abrirPlan(page);
    await elegirPlan(page, 'Financiado', '6');
    await page.getByTestId('plan-ver-cuotas').click();
    await esperarDiaDePago(page, 6);
    await page.screenshot({ path: testInfo.outputPath('hu-059-vista-previa.png'), fullPage: true });
    await page.getByTestId('btn-guardar-plan').click();

    await expect(page.getByTestId('cartera-plan-texto')).toHaveText(
      `Plan de pago: Financiado · Mensual · 6 cuotas · día ${DIA}`,
    );
    await expect(filasCuota(page)).toHaveCount(6);
    await expect(filasCuota(page).last().getByTestId('cuota-numero')).toHaveText('6/6');
    await page.screenshot({ path: testInfo.outputPath('hu-059-plan-guardado.png'), fullPage: true });
  });

  test('@regresion CA-4 · Lo pagado no cambia y la vista previa lo avisa', async ({ page }) => {
    const id = polizaConPlan({ numero: numeroUnico('PLP'), periodicidad: 'Mensual', total: 1_200_000 });
    await entrarComo(page, 'cobros');
    const pago = await llamarApi(page, 'POST', `/polizas/${id}/pagos`, {
      valor: '100000',
      recibido_por: 'amer',
      medio: 'transferencia',
      fecha: masDias(0),
    });
    expect(pago.estado, JSON.stringify(pago.cuerpo)).toBe(201);
    await abrirCartera(page, id);

    await abrirPlan(page);
    await elegirPlan(page, 'Financiado', '4');
    await page.getByTestId('plan-ver-cuotas').click();
    await expect(page.getByTestId('plan-aviso')).toHaveText(
      'Ya hay $ 100.000 pagados; el plan nuevo reparte los $ 1.100.000 pendientes',
    );
    await expect(page.getByTestId('plan-cuota')).toHaveCount(4);
    await expect(page.getByTestId('plan-cuota-conservada')).toHaveCount(1);
    await page.getByTestId('btn-guardar-plan').click();

    await expect(filasCuota(page)).toHaveCount(4);
    await expect(filasCuota(page).first().getByTestId('cuota-estado')).toHaveText('Pagada');
  });

  test('@regresion CA-3 · Acuerdo de pago con valores distintos que suman el total', async ({ page }, testInfo) => {
    const id = polizaConPlan({ numero: numeroUnico('ACU'), periodicidad: 'Mensual', total: 1_200_000 });
    await entrarComo(page, 'cobros');
    await abrirCartera(page, id);

    await abrirPlan(page);
    await elegirPlan(page, 'Acuerdo', '3');
    await page.getByTestId('plan-ver-cuotas').click();
    const valores = page.getByTestId('plan-cuota-valor');
    await expect(valores).toHaveCount(3);
    await valores.nth(0).fill('600000');
    await expect(page.getByTestId('plan-suma')).toContainText('Sobran $ 200.000');
    await valores.nth(1).fill('300000');
    await valores.nth(2).fill('300000');
    await expect(page.getByTestId('plan-suma')).not.toContainText('Sobran');
    await expect(page.getByTestId('plan-suma')).not.toContainText('Faltan');
    await page.screenshot({ path: testInfo.outputPath('hu-059-acuerdo.png'), fullPage: true });
    await page.getByTestId('btn-guardar-plan').click();

    await expect(page.getByTestId('cartera-plan-texto')).toHaveText(
      `Plan de pago: Acuerdo de pago · Mensual · 3 cuotas · día ${DIA}`,
    );
    const primeras = await Promise.all(
      [0, 1, 2].map(async (i) => numero(await filasCuota(page).nth(i).locator('td.money').first().textContent())),
    );
    expect(primeras).toEqual([600000, 300000, 300000]);
  });

  test('CA-5 · El asesor sin cobros ni edición no ve «Cambiar plan de pago»', async ({ page }) => {
    const id = polizaConPlan({ numero: numeroUnico('PLA'), periodicidad: 'Mensual' });
    await entrarComo(page, 'asesor');
    await abrirCartera(page, id);
    await expect(page.getByTestId('cartera-plan-texto')).toBeVisible();
    await expect(page.getByTestId('btn-cambiar-plan')).toHaveCount(0);
  });
});

test.describe('HU-059 · Plan de pago en Prima y cobro', () => {
  test('@regresion CA-1 y CA-2 · Editar póliza: forma, número de cuotas y día de pago', async ({ page }, testInfo) => {
    const id = polizaConPlan({ numero: numeroUnico('EDP'), periodicidad: 'Mensual', total: 1_200_000 });
    await entrarComo(page, 'administradora');
    await page.goto(`/polizas/${id}/editar`);

    await page.getByTestId('campo-forma_pago').selectOption('Financiado');
    await page.getByTestId('campo-numero_cuotas').selectOption('4');
    await page.getByTestId('campo-dia_pago').fill(DIA);
    await expect(page.getByTestId('campo-dia_pago-ayuda')).toHaveText(`El ${DIA} de cada mes`);
    await page.screenshot({ path: testInfo.outputPath('hu-059-editar.png'), fullPage: true });
    await page.getByTestId('btn-guardar-edicion').click();
    await expect(page).toHaveURL(new RegExp(`/polizas/${id}$`));
    await expect(page.getByTestId('poliza-dato-forma-pago')).toHaveText('Financiado');

    await abrirCartera(page, id);
    await expect(page.getByTestId('cartera-plan-texto')).toHaveText(
      `Plan de pago: Financiado · Mensual · 4 cuotas · día ${DIA}`,
    );
    await expect(filasCuota(page)).toHaveCount(4);
  });

  test('CA-2 · Con Contado no se piden cuotas ni día y queda una sola cuota', async ({ page }) => {
    const id = polizaConPlan({ numero: numeroUnico('CON'), periodicidad: 'Mensual', total: 1_200_000 });
    await entrarComo(page, 'administradora');
    await page.goto(`/polizas/${id}/editar`);

    await page.getByTestId('campo-forma_pago').selectOption('Contado');
    await expect(page.getByTestId('campo-numero_cuotas')).toHaveCount(0);
    await expect(page.getByTestId('campo-dia_pago')).toHaveCount(0);
    await expect(page.getByTestId('campo-periodicidad')).toHaveValue('Unica');
    await page.getByTestId('btn-guardar-edicion').click();
    await expect(page).toHaveURL(new RegExp(`/polizas/${id}$`));

    await abrirCartera(page, id);
    await expect(filasCuota(page)).toHaveCount(1);
  });
});
