/**
 * HU-036 — Comisiones por cobrar a las aseguradoras.
 *
 * Un `test()` por cada `#### Scenario` de
 * `openspec/changes/hu-036-comisiones-por-cobrar/specs/{comisiones-por-cobrar,control-acceso}/spec.md`
 * (archivado en `openspec/changes/archive/…-hu-036-comisiones-por-cobrar`). Cada prueba usa su propia
 * aseguradora y pólizas sintéticas Mensuales de $ 1.200.000 (12 cuotas de $ 100.000) con comisión
 * bruta de $ 150.000 y neta de $ 120.000: cada cuota pagada causa $ 10.000.
 */

import { expect, test, type Page } from '@playwright/test';
import { entrarComo, llamarApi } from '../apoyo/catalogos';
import { polizaConPlan } from '../apoyo/cobros';
import { cobrarTodo, comisionPorApi, fijarComision, pagarEl } from '../apoyo/comisiones';
import {
  aseguradoraParaGiros,
  girarTodo,
  pagar,
  pagoDelSistemaAnterior,
  sinDesplazamientoHorizontal,
  type AseguradoraGiros,
} from '../apoyo/giros';
import { numeroUnico } from '../apoyo/polizas';

/** Póliza de la aseguradora con comisión: devuelve su id y su número. */
function poliza(a: AseguradoraGiros): { id: number; numero: string } {
  const numero = numeroUnico('COM');
  const id = polizaConPlan({ numero, aseguradoraId: a.id, periodicidad: 'Mensual', total: 1_200_000 });
  fijarComision(id, 150_000, 120_000);
  return { id, numero };
}

/** Entra con otra cuenta: sin cerrar la sesión anterior, `/login` llevaría al tablero. */
async function cambiarA(page: Page, cuenta: 'administradora' | 'asesor' | 'cobros') {
  await page.context().clearCookies();
  await entrarComo(page, cuenta);
}

const filaDe = (page: Page, a: AseguradoraGiros) => page.getByTestId('comisiones-fila').filter({ hasText: a.nombre });

test.describe('Requirement · Comisión causada al pagarse la cuota', () => {
  test('@regresion Cuota pagada por la aseguradora directo', async ({ page }, testInfo) => {
    const a = aseguradoraParaGiros();
    const p = poliza(a);
    await entrarComo(page, 'administradora');
    await pagar(page, p.id, 100_000, 'aseguradora');

    await page.setViewportSize({ width: 1280, height: 900 });
    await page.goto(`/cobros/comisiones/${a.id}`);
    await expect(page.getByTestId('comisiones-nombre')).toHaveText(a.nombre);
    const cuota = page.getByTestId('comision-cuota');
    await expect(cuota).toHaveCount(1);
    await expect(cuota.getByTestId('comision-cuota-poliza')).toHaveText(p.numero);
    await expect(cuota).toContainText('Aseguradora directo');
    await expect(cuota.getByTestId('comision-cuota-causada')).toContainText('$ 10.000');
    await expect(cuota.getByTestId('comision-cuota-causada')).toContainText('Bruta $ 12.500 · Ret. $ 2.500');
    await expect(cuota.getByTestId('comision-cuota-por-cobrar')).toHaveText('$ 10.000');
    await expect(page.getByTestId('detalle-por-cobrar')).toHaveText('$ 10.000');
    await sinDesplazamientoHorizontal(page);
    await page.screenshot({ path: testInfo.outputPath('hu-036-ca1-causada.png'), fullPage: true });
  });

  test('@regresion Pagado en el sistema anterior', async ({ page }) => {
    const a = aseguradoraParaGiros();
    const p = poliza(a);
    pagoDelSistemaAnterior(p.id, 300_000);
    await entrarComo(page, 'administradora');

    expect(await comisionPorApi(page, a.id)).toBeUndefined();
    await page.goto(`/cobros/comisiones/${a.id}`);
    await expect(page.getByTestId('comisiones-sin-cuotas')).toBeVisible();
    await expect(page.getByTestId('btn-cobrar-todo')).toBeDisabled();
  });
});

test.describe('Requirement · Comisiones por cobrar por aseguradora', () => {
  test('@regresion Resumen y detalle de una aseguradora', async ({ page }, testInfo) => {
    const a = aseguradoraParaGiros();
    const [una, otra] = [poliza(a), poliza(a)];
    await entrarComo(page, 'administradora');
    await pagar(page, una.id, 100_000, 'aseguradora');
    await pagar(page, otra.id, 50_000);

    await page.setViewportSize({ width: 1280, height: 900 });
    await page.goto('/cobros');
    await page.getByTestId('tab-comisiones').click();
    await expect(page).toHaveURL(/\/cobros\/comisiones$/);
    const fila = filaDe(page, a);
    await expect(fila.getByTestId('comisiones-causada')).toHaveText('$ 15.000');
    await expect(fila.getByTestId('comisiones-cobrada')).toHaveText('$ 0');
    await expect(fila.getByTestId('comisiones-por-cobrar')).toHaveText('$ 15.000');
    await expect(fila.getByTestId('comisiones-cuotas')).toHaveText('2');
    await sinDesplazamientoHorizontal(page);
    await page.screenshot({ path: testInfo.outputPath('hu-036-ca2-resumen.png'), fullPage: true });

    await fila.click();
    await expect(page).toHaveURL(new RegExp(`/cobros/comisiones/${a.id}$`));
    const cuotas = page.getByTestId('comision-cuota');
    await expect(cuotas).toHaveCount(2);
    await expect(cuotas.getByTestId('comision-cuota-poliza')).toHaveText([una.numero, otra.numero].sort());
    await expect(page.getByTestId('detalle-causada')).toHaveText('$ 15.000');
    await expect(page.getByTestId('detalle-por-cobrar')).toHaveText('$ 15.000');
    await sinDesplazamientoHorizontal(page);
    await page.screenshot({ path: testInfo.outputPath('hu-036-ca2-detalle.png'), fullPage: true });
  });
});

test.describe('Requirement · La comisión retenida en un giro neto cuenta como cobrada', () => {
  test('@regresion Giro neto registrado y luego anulado', async ({ page }) => {
    const a = aseguradoraParaGiros(true);
    const p = poliza(a);
    await entrarComo(page, 'administradora');
    await pagar(page, p.id, 100_000);
    const giro = await girarTodo(page, a.id, 'TRF-NETO-COM');

    await page.goto('/cobros/comisiones');
    const fila = filaDe(page, a);
    await expect(fila.getByTestId('comisiones-cobrada')).toContainText('$ 10.000');
    await expect(fila.getByTestId('comisiones-cobrada-giros')).toHaveText('En giros netos $ 10.000');
    await expect(fila.getByTestId('comisiones-por-cobrar')).toHaveText('$ 0');
    await expect(fila.getByTestId('comisiones-cuotas')).toHaveText('0');
    await page.goto(`/cobros/comisiones/${a.id}`);
    await expect(page.getByTestId('comisiones-sin-cuotas')).toBeVisible();

    const anular = await llamarApi(page, 'POST', `/cobros/giros/${giro.id}/anular`, { motivo: 'Transferencia devuelta por el banco' });
    expect(anular.estado).toBe(200);
    await page.reload();
    await expect(page.getByTestId('comision-cuota-por-cobrar')).toHaveText('$ 10.000');
    expect((await comisionPorApi(page, a.id))?.por_cobrar).toBe('10000.00');
  });
});

test.describe('Requirement · Registro de un pago de comisiones', () => {
  test('@regresion Pago parcial de una cuota seleccionada', async ({ page }, testInfo) => {
    const a = aseguradoraParaGiros();
    const p = poliza(a);
    await entrarComo(page, 'administradora');
    await pagar(page, p.id, 100_000, 'aseguradora');

    await page.setViewportSize({ width: 1280, height: 900 });
    await page.goto(`/cobros/comisiones/${a.id}`);
    const cuota = page.getByTestId('comision-cuota').first();
    await cuota.getByTestId('comision-casilla').check();
    await cuota.getByTestId('comision-cuota-valor').fill('4.000');
    await expect(page.getByTestId('comision-seleccion-total')).toHaveText('$ 4.000');
    await page.getByTestId('btn-registrar-pago-comision').click();
    await expect(page.getByTestId('pago-comision-modal-valor')).toHaveText('$ 4.000');
    await page.getByTestId('pago-comision-referencia').fill('CONS-445566');
    await page.getByTestId('pago-comision-retenciones').fill('440');
    await page.screenshot({ path: testInfo.outputPath('hu-036-ca3-modal.png'), fullPage: true });
    await page.getByTestId('btn-confirmar-pago-comision').click();

    await expect(page).toHaveURL(/\/cobros\/pagos-comision\/\d+$/);
    await expect(page.getByTestId('pago-comision-numero')).toHaveText(/^PC-\d{6}$/);
    await expect(page.getByTestId('pago-comision-referencia')).toHaveText('CONS-445566');
    await expect(page.getByTestId('pago-comision-total')).toHaveText('$ 4.000');
    await expect(page.getByTestId('pago-comision-retenciones')).toHaveText('$ 440');
    await page.screenshot({ path: testInfo.outputPath('hu-036-ca3-comprobante.png'), fullPage: true });

    await page.getByTestId('btn-volver-pago-comision').click();
    await expect(page.getByTestId('comision-cuota-cobrada').first()).toHaveText('$ 4.000');
    await expect(page.getByTestId('comision-cuota-por-cobrar').first()).toHaveText('$ 6.000');
  });

  test('@regresion Todo lo pendiente con un valor recibido menor', async ({ page }) => {
    const a = aseguradoraParaGiros();
    const [antigua, reciente] = [poliza(a), poliza(a)];
    await entrarComo(page, 'administradora');
    await pagarEl(page, antigua.id, 100_000, 5);
    await pagarEl(page, reciente.id, 50_000, 0);

    await page.goto(`/cobros/comisiones/${a.id}`);
    await expect(page.getByTestId('comision-cuota')).toHaveCount(2);
    await page.getByTestId('btn-cobrar-todo').click();
    await expect(page.getByTestId('pago-comision-modal-valor')).toHaveText('$ 15.000');
    await page.getByTestId('pago-comision-recibido').fill('12.000');
    await page.getByTestId('pago-comision-referencia').fill('CONS-PARCIAL');
    await page.getByTestId('btn-confirmar-pago-comision').click();

    await expect(page.getByTestId('pago-comision-total')).toHaveText('$ 12.000');
    const cobradas = page.getByTestId('pago-comision-cuota');
    await expect(cobradas).toHaveCount(2);
    await expect(cobradas.filter({ hasText: antigua.numero }).getByTestId('pago-comision-cuota-valor')).toHaveText('$ 10.000');
    await expect(cobradas.filter({ hasText: reciente.numero }).getByTestId('pago-comision-cuota-valor')).toHaveText('$ 2.000');
    await page.goto(`/cobros/comisiones/${a.id}`);
    await expect(page.getByTestId('comision-cuota')).toHaveCount(1);
    await expect(page.getByTestId('comision-cuota-poliza')).toHaveText(reciente.numero);
    await expect(page.getByTestId('detalle-por-cobrar')).toHaveText('$ 3.000');
  });
});

test.describe('Requirement · Cobrado de más por recibos anulados', () => {
  test('@regresion Cobrado de más descontado del pago siguiente', async ({ page }, testInfo) => {
    const a = aseguradoraParaGiros();
    const [anulada, nueva] = [poliza(a), poliza(a)];
    await entrarComo(page, 'administradora');
    const pago = await pagar(page, anulada.id, 100_000);
    await cobrarTodo(page, a.id, 'CONS-PRIMERO');
    const anular = await llamarApi(page, 'POST', `/cobros/recibos/${pago.recibo_id}/anular`, { motivo: 'Cheque devuelto por el banco' });
    expect(anular.estado).toBe(200);
    await pagar(page, nueva.id, 150_000, 'aseguradora');

    await page.goto(`/cobros/comisiones/${a.id}`);
    const deMas = page.getByTestId('comision-cuota').filter({ has: page.getByTestId('comision-cuota-de-mas') });
    await expect(deMas).toHaveCount(1);
    await expect(deMas.getByTestId('comision-cuota-poliza')).toHaveText(anulada.numero);
    await expect(deMas.getByTestId('comision-cuota-por-cobrar')).toHaveText('−$ 10.000');
    await expect(page.getByTestId('detalle-de-mas')).toHaveText('−$ 10.000');
    expect((await comisionPorApi(page, a.id))?.por_cobrar).toBe('5000.00');
    await page.screenshot({ path: testInfo.outputPath('hu-036-cobrado-de-mas.png'), fullPage: true });

    await page.getByTestId('btn-cobrar-todo').click();
    await expect(page.getByTestId('pago-comision-modal-de-mas')).toHaveText('−$ 10.000');
    await expect(page.getByTestId('pago-comision-modal-valor')).toHaveText('$ 5.000');
    await page.getByTestId('pago-comision-referencia').fill('CONS-SEGUNDO');
    await page.getByTestId('btn-confirmar-pago-comision').click();
    await expect(page.getByTestId('pago-comision-total')).toHaveText('$ 5.000');
    expect((await comisionPorApi(page, a.id))?.por_cobrar).toBe('0.00');
  });
});

test.describe('Requirement · Comprobante, historial y anulación de pagos de comisiones', () => {
  test('@regresion Impresión del comprobante', async ({ page }, testInfo) => {
    const a = aseguradoraParaGiros();
    const p = poliza(a);
    await entrarComo(page, 'administradora');
    await pagar(page, p.id, 70_000, 'aseguradora');
    const cobro = await cobrarTodo(page, a.id, 'CONS-IMPRIMIR');

    await page.goto('/cobros/comisiones');
    await page.getByTestId('pagos-comision-filtro-aseguradora').selectOption(String(a.id));
    await expect(page.getByTestId('pago-comision-fila')).toHaveCount(1);
    await page.getByTestId('pago-comision-fila').click();
    await expect(page.getByTestId('pago-comision-numero')).toHaveText(cobro.numero);
    await page.evaluate(() => {
      (window as unknown as { impresiones: number }).impresiones = 0;
      window.print = () => {
        (window as unknown as { impresiones: number }).impresiones += 1;
      };
    });
    await page.getByTestId('btn-imprimir-pago-comision').click();
    expect(await page.evaluate(() => (window as unknown as { impresiones: number }).impresiones)).toBe(1);

    await page.emulateMedia({ media: 'print' });
    await expect(page.getByTestId('pago-comision')).toBeVisible();
    await expect(page.getByTestId('menu-cobros')).toBeHidden();
    await expect(page.getByRole('banner')).toBeHidden();
    await expect(page.getByTestId('btn-imprimir-pago-comision')).toBeHidden();
    await page.screenshot({ path: testInfo.outputPath('hu-036-impresion.png'), fullPage: true });
  });

  test('@regresion Anular un pago registrado por error', async ({ page }, testInfo) => {
    const a = aseguradoraParaGiros();
    const p = poliza(a);
    await entrarComo(page, 'administradora');
    await pagar(page, p.id, 90_000, 'aseguradora');
    const cobro = await cobrarTodo(page, a.id, 'CONS-AJENA');
    expect((await comisionPorApi(page, a.id))?.por_cobrar).toBe('0.00');

    await page.goto(`/cobros/pagos-comision/${cobro.id}`);
    await page.getByTestId('btn-anular-pago-comision').click();
    await page.getByTestId('anular-pago-comision-motivo').fill('Consignación de otra agencia');
    await page.getByTestId('btn-confirmar-anular-pago-comision').click();

    await expect(page.getByTestId('pago-comision-anulado')).toContainText('Consignación de otra agencia');
    await expect(page.getByTestId('pago-comision-estado')).toHaveText('Anulado');
    await expect(page.getByTestId('btn-anular-pago-comision')).toHaveCount(0);
    await page.screenshot({ path: testInfo.outputPath('hu-036-pago-anulado.png'), fullPage: true });
    await page.goto('/cobros/comisiones');
    await expect(filaDe(page, a).getByTestId('comisiones-por-cobrar')).toHaveText('$ 9.000');
  });
});

test.describe('Requirement · Permisos de comisiones por cobrar', () => {
  test('@regresion Cobros y el asesor no ven las comisiones por cobrar', async ({ page }) => {
    const a = aseguradoraParaGiros();
    const p = poliza(a);
    await entrarComo(page, 'cobros');
    await pagar(page, p.id, 100_000, 'aseguradora');

    for (const cuenta of ['cobros', 'asesor'] as const) {
      if (cuenta === 'asesor') await cambiarA(page, 'asesor');
      await page.goto('/cobros');
      await expect(page.getByTestId('tab-recibos-caja')).toBeVisible();
      await expect(page.getByTestId('tab-comisiones')).toHaveCount(0);
      await page.goto('/cobros/comisiones');
      await expect(page.getByTestId('sin-permiso')).toContainText('No tienes permiso');
      await page.goto(`/cobros/comisiones/${a.id}`);
      await expect(page.getByTestId('sin-permiso')).toContainText('No tienes permiso');
      expect((await llamarApi(page, 'GET', '/cobros/comisiones-por-cobrar')).estado).toBe(403);
      expect((await llamarApi(page, 'GET', '/cobros/pagos-comision')).estado).toBe(403);
      const registrar = await llamarApi(page, 'POST', '/cobros/pagos-comision', {
        aseguradora_id: a.id,
        medio: 'otro',
        referencia: 'SIN-PERMISO',
        todo: true,
      });
      expect(registrar.estado).toBe(403);
    }
  });
});
