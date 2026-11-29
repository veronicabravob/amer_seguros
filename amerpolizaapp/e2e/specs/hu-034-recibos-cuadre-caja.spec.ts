/**
 * HU-034 — Recibos de caja y cuadre de caja.
 *
 * Un `test()` por cada `#### Scenario` de
 * `openspec/changes/archive/2026-11-29-hu-034-recibos-cuadre-caja/specs/{recibos-caja,control-acceso}/spec.md`
 * (el escenario modificado de `bitacora-cobro` sigue en la prueba de HU-029). Cada prueba usa su
 * propia sede con su cajero (una caja por sede y día) y pólizas sintéticas.
 */

import { expect, test, type Page } from '@playwright/test';
import { entrarComo, llamarApi } from '../apoyo/catalogos';
import { abrirCartera, polizaConPlan } from '../apoyo/cobros';
import { masDias } from '../apoyo/expediente';
import { numeroUnico } from '../apoyo/polizas';
import { cajeroEnSedeNueva, cuadreDeAyer, numeroDeRecibo } from '../apoyo/recibos';
import { entrarCon } from '../apoyo/tablero';

type PagoApi = { id: number; recibo_id: number | null; recibo_numero: string | null };
type CajaApi = { recibos: { id: number }[]; anulaciones: { numero: string }[]; efectivo_esperado: string };

async function pagar(page: Page, polizaId: number, valor: number, datos: Record<string, unknown> = {}): Promise<PagoApi> {
  const { estado, cuerpo } = await llamarApi<PagoApi>(page, 'POST', `/polizas/${polizaId}/pagos`, {
    valor: String(valor),
    fecha: masDias(0),
    recibido_por: 'amer',
    medio: 'efectivo',
    ...datos,
  });
  expect(estado, JSON.stringify(cuerpo)).toBe(201);
  return cuerpo;
}

async function caja(page: Page, sedeId: number): Promise<CajaApi> {
  const { estado, cuerpo } = await llamarApi<CajaApi>(page, 'GET', `/cobros/caja?sede=${sedeId}`);
  expect(estado).toBe(200);
  return cuerpo;
}

/** Entra con otra cuenta: sin cerrar la sesión anterior, `/login` llevaría al tablero. */
async function cambiarA(page: Page, cuenta: 'administradora' | 'asesor') {
  await page.context().clearCookies();
  await entrarComo(page, cuenta);
}

const poliza = () => polizaConPlan({ numero: numeroUnico('REC'), periodicidad: 'Mensual', total: 1_200_000 });

test.describe('Requirement · Recibo de caja por pago recibido por AMER', () => {
  test('@regresion Pago recibido por AMER emite su recibo', async ({ page }, testInfo) => {
    const cajero = cajeroEnSedeNueva();
    const id = poliza();
    await entrarCon(page, cajero.correo);
    await abrirCartera(page, id);

    await page.getByTestId('btn-registrar-pago').click();
    await page.getByTestId('pago-valor').fill('150.000');
    await page.getByTestId('pago-medio').selectOption('efectivo');
    await page.getByTestId('btn-guardar-pago').click();

    const numero = numeroDeRecibo(cajero.sedeId, 1);
    await expect(page.getByTestId('pago-recibo-numero')).toHaveText(numero);
    await expect(page.getByTestId('pago-recibo-ver')).toBeVisible();
    await page.screenshot({ path: testInfo.outputPath('hu-034-ca1-modal-recibo.png'), fullPage: true });
    // La bitácora de cobro, detrás del modal, ya muestra el número del recibo junto al pago.
    await expect(page.getByTestId('cobro-entrada').first().getByTestId('cobro-recibo')).toHaveText(numero);

    await page.getByTestId('pago-recibo-ver').click();
    await expect(page).toHaveURL(/\/cobros\/recibos\/\d+$/);
    await expect(page.getByTestId('recibo-numero')).toHaveText(numero);
    await expect(page.getByTestId('recibo-cliente')).not.toBeEmpty();
    await expect(page.getByTestId('recibo-pago')).toHaveCount(1);
    await expect(page.getByTestId('recibo-cuotas')).toHaveText('Cuota 1/12 ($ 100.000) · Cuota 2/12 ($ 50.000)');
    await expect(page.getByTestId('recibo-total')).toHaveText('$ 150.000');
    await expect(page.getByTestId('recibo-medio')).toHaveText('Efectivo');
    await page.screenshot({ path: testInfo.outputPath('hu-034-ca1-recibo.png'), fullPage: true });
  });
});

test.describe('Requirement · Sin recibo para pagos directos a la aseguradora', () => {
  test('@regresion Pago directo a la aseguradora', async ({ page }) => {
    const cajero = cajeroEnSedeNueva();
    const id = poliza();
    await entrarCon(page, cajero.correo);
    await abrirCartera(page, id);

    await page.getByTestId('btn-registrar-pago').click();
    await page.getByTestId('pago-valor').fill('100.000');
    await page.getByTestId('pago-recibido-por').selectOption('aseguradora');
    await page.getByTestId('pago-medio').selectOption('link_aseguradora');
    await page.getByTestId('btn-guardar-pago').click();

    await expect(page.getByTestId('btn-guardar-pago')).toHaveCount(0);
    await expect(page.getByTestId('pago-recibo')).toHaveCount(0);
    await expect(page.getByTestId('cobro-entrada').first()).toContainText('Recibió Aseguradora directo');
    await expect(page.getByTestId('cobro-entrada').first().getByTestId('cobro-recibo')).toHaveCount(0);
    expect((await caja(page, cajero.sedeId)).recibos).toHaveLength(0);
  });
});

test.describe('Requirement · Recibo imprimible', () => {
  test('@regresion Impresión del recibo', async ({ page }, testInfo) => {
    const cajero = cajeroEnSedeNueva();
    const id = poliza();
    await entrarCon(page, cajero.correo);
    const pago = await pagar(page, id, 80_000);

    await page.goto(`/cobros/recibos/${pago.recibo_id}`);
    await expect(page.getByTestId('recibo-numero')).toHaveText(pago.recibo_numero!);
    await page.evaluate(() => {
      (window as unknown as { impresiones: number }).impresiones = 0;
      window.print = () => {
        (window as unknown as { impresiones: number }).impresiones += 1;
      };
    });
    await page.getByTestId('btn-imprimir-recibo').click();
    expect(await page.evaluate(() => (window as unknown as { impresiones: number }).impresiones)).toBe(1);

    await page.emulateMedia({ media: 'print' });
    await expect(page.getByTestId('recibo')).toBeVisible();
    await expect(page.getByTestId('menu-cobros')).toBeHidden();
    await expect(page.getByRole('banner')).toBeHidden();
    await expect(page.getByTestId('btn-imprimir-recibo')).toBeHidden();
    await page.screenshot({ path: testInfo.outputPath('hu-034-impresion.png'), fullPage: true });
  });
});

test.describe('Requirement · Listado de recibos', () => {
  test('@regresion Búsqueda de un recibo', async ({ page }, testInfo) => {
    const cajero = cajeroEnSedeNueva();
    const id = poliza();
    await entrarCon(page, cajero.correo);
    await pagar(page, id, 10_000);
    const segundo = await pagar(page, id, 20_000, { medio: 'transferencia' });

    await page.setViewportSize({ width: 1280, height: 900 });
    await page.goto('/cobros');
    await page.getByTestId('tab-recibos-caja').click();
    await expect(page).toHaveURL(/\/cobros\/recibos$/);
    await page.getByTestId('recibos-buscador').fill(segundo.recibo_numero!);
    await expect(page.getByTestId('recibo-fila')).toHaveCount(1);
    await expect(page.getByTestId('recibo-numero')).toHaveText(segundo.recibo_numero!);
    // Sin desplazamiento horizontal a 1280 px.
    const desborda = await page.evaluate(() => {
      const contenido = document.querySelector('.content')!;
      return contenido.scrollWidth > contenido.clientWidth;
    });
    expect(desborda).toBe(false);
    await page.screenshot({ path: testInfo.outputPath('hu-034-listado.png'), fullPage: true });

    await page.getByTestId('recibo-fila').click();
    await expect(page).toHaveURL(new RegExp(`/cobros/recibos/${segundo.recibo_id}$`));
    await expect(page.getByTestId('recibo-numero')).toHaveText(segundo.recibo_numero!);
  });
});

test.describe('Requirement · Cuadre de caja', () => {
  test('@regresion Cierre de caja con faltante', async ({ page }, testInfo) => {
    const cajero = cajeroEnSedeNueva();
    const id = poliza();
    await entrarCon(page, cajero.correo);
    await pagar(page, id, 200_000, { medio: 'efectivo' });
    await pagar(page, id, 300_000, { medio: 'transferencia' });

    await page.goto('/cobros/recibos');
    await expect(page.getByTestId('caja-sede')).toHaveText(cajero.sede);
    await expect(page.getByTestId('caja-medio')).toHaveCount(2);
    await expect(page.getByTestId('caja-efectivo-esperado')).toHaveText('$ 200.000');
    await expect(page.getByTestId('caja-total-neto')).toHaveText('$ 500.000');

    await page.getByTestId('btn-cerrar-caja').click();
    await page.getByTestId('cierre-contado').fill('190.000');
    await expect(page.getByTestId('cierre-diferencia')).toHaveText('Faltante · −$ 10.000');
    await page.getByTestId('btn-confirmar-cierre').click();
    await expect(page.getByTestId('cierre-observacion-error')).toBeVisible();
    await page.getByTestId('cierre-observacion').fill('Faltó un billete de diez mil');
    await page.screenshot({ path: testInfo.outputPath('hu-034-ca3-cierre.png'), fullPage: true });
    await page.getByTestId('btn-confirmar-cierre').click();

    await expect(page).toHaveURL(/\/cobros\/cuadres\/\d+$/);
    await expect(page.getByTestId('cuadre-estado')).toHaveText('Cerrado');
    await expect(page.getByTestId('cuadre-esperado')).toHaveText('$ 200.000');
    await expect(page.getByTestId('cuadre-diferencia')).toHaveText('−$ 10.000');
    await expect(page.getByTestId('cuadre-medio')).toHaveCount(2);
    await expect(page.getByTestId('cuadre-recibo')).toHaveCount(2);
    await page.screenshot({ path: testInfo.outputPath('hu-034-ca3-cuadre.png'), fullPage: true });

    await page.goto('/cobros/recibos');
    await expect(page.getByTestId('caja-vacia')).toBeVisible();
    await expect(page.getByTestId('caja-cerrada-hoy')).toBeVisible();
    expect((await caja(page, cajero.sedeId)).recibos).toHaveLength(0);
  });
});

test.describe('Requirement · Anulación de recibos', () => {
  test('@regresion Anular un recibo de la caja en curso', async ({ page }, testInfo) => {
    const cajero = cajeroEnSedeNueva();
    const id = poliza();
    await entrarCon(page, cajero.correo);
    const pago = await pagar(page, id, 150_000);
    await pagar(page, id, 40_000);
    expect((await caja(page, cajero.sedeId)).efectivo_esperado).toBe('190000.00');

    await cambiarA(page, 'administradora');
    await page.goto(`/cobros/recibos/${pago.recibo_id}`);
    await page.getByTestId('btn-anular-recibo').click();
    await page.getByTestId('anular-motivo').fill('El cliente pagó con un cheque devuelto');
    await page.getByTestId('btn-confirmar-anulacion').click();
    await expect(page.getByTestId('recibo-estado')).toHaveText('Anulado');
    await expect(page.getByTestId('recibo-anulado')).toContainText('Motivo: El cliente pagó con un cheque devuelto');
    await page.screenshot({ path: testInfo.outputPath('hu-034-ca4-anulado.png'), fullPage: true });

    await abrirCartera(page, id);
    // El recibo abonó 100.000 a la cuota 1 y 50.000 a la 2; el segundo pago, 40.000 a la 2. Al
    // anular, las cuotas recuperan lo del recibo y sólo queda el segundo abono.
    await expect(page.getByTestId('cuota-fila').nth(0).getByTestId('cuota-pagado')).toHaveText('$ 0');
    await expect(page.getByTestId('cuota-fila').nth(1).getByTestId('cuota-pagado')).toHaveText('$ 40.000');
    const entradas = page.getByTestId('cobro-entrada');
    await expect(entradas.filter({ hasText: 'Anulación de pago −$ 150.000' })).toHaveCount(1);
    await expect(entradas.filter({ hasText: 'Pago de $ 150.000' }).getByTestId('cobro-resultado')).toHaveText('Anulado');

    const abierta = await caja(page, cajero.sedeId);
    expect(abierta.efectivo_esperado).toBe('40000.00');
  });

  test('@regresion Anulación después del cierre de la caja', async ({ page }, testInfo) => {
    const cajero = cajeroEnSedeNueva();
    const id = poliza();
    await entrarCon(page, cajero.correo);
    const pago = await pagar(page, id, 100_000);
    const cierre = await llamarApi<{ id: number }>(page, 'POST', '/cobros/caja/cerrar', { efectivo_contado: '100000' });
    expect(cierre.estado).toBe(201);

    await cambiarA(page, 'administradora');
    const anulado = await llamarApi(page, 'POST', `/cobros/recibos/${pago.recibo_id}/anular`, {
      motivo: 'Consignación rechazada por el banco',
    });
    expect(anulado.estado).toBe(200);

    // El cuadre cerrado no cambia.
    await page.goto(`/cobros/cuadres/${cierre.cuerpo.id}`);
    await expect(page.getByTestId('cuadre-esperado')).toHaveText('$ 100.000');
    // La caja en curso de la sede muestra la anulación pendiente restando en efectivo.
    await page.goto('/cobros/recibos');
    await page.getByTestId('caja-sede-select').selectOption(String(cajero.sedeId));
    await expect(page.getByTestId('caja-sede')).toHaveText(cajero.sede);
    await expect(page.getByTestId('caja-anulacion')).toContainText(pago.recibo_numero!);
    await expect(page.getByTestId('caja-anulacion')).toContainText('−$ 100.000');
    await expect(page.getByTestId('caja-efectivo-esperado')).toHaveText('−$ 100.000');
    await page.screenshot({ path: testInfo.outputPath('hu-034-ca4-anulacion-pendiente.png'), fullPage: true });

    // Al cerrar la caja siguiente (el cuadre anterior pasa a ayer) la anulación queda en ese cuadre.
    cuadreDeAyer(cierre.cuerpo.id);
    await page.reload();
    await page.getByTestId('caja-sede-select').selectOption(String(cajero.sedeId));
    await page.getByTestId('btn-cerrar-caja').click();
    await page.getByTestId('cierre-contado').fill('0');
    await page.getByTestId('cierre-observacion').fill('Se devolvió el efectivo al cliente');
    await page.getByTestId('btn-confirmar-cierre').click();
    await expect(page).toHaveURL(/\/cobros\/cuadres\/\d+$/);
    await expect(page.getByTestId('cuadre-recibo').filter({ hasText: 'Anulación posterior' })).toContainText(pago.recibo_numero!);
    expect((await caja(page, cajero.sedeId)).anulaciones).toHaveLength(0);
  });
});

test.describe('Requirement · Permisos de caja', () => {
  test('@regresion Cobros cuadra la caja pero no anula recibos', async ({ page }) => {
    const id = poliza();
    await entrarComo(page, 'cobros');
    const pago = await pagar(page, id, 30_000);

    await page.goto('/cobros/recibos');
    await expect(page.getByTestId('caja')).toBeVisible();
    await expect(page.getByTestId('btn-cerrar-caja')).toBeVisible();
    await page.goto(`/cobros/recibos/${pago.recibo_id}`);
    await expect(page.getByTestId('recibo-numero')).toHaveText(pago.recibo_numero!);
    await expect(page.getByTestId('btn-anular-recibo')).toHaveCount(0);
    const anular = await llamarApi(page, 'POST', `/cobros/recibos/${pago.recibo_id}/anular`, {
      motivo: 'Intento sin permiso de anular',
    });
    expect(anular.estado).toBe(403);

    await cambiarA(page, 'asesor');
    await page.goto('/cobros/recibos');
    await expect(page.getByTestId('recibo-fila').first()).toBeVisible();
    await expect(page.getByTestId('caja')).toHaveCount(0);
    expect((await llamarApi(page, 'GET', '/cobros/caja')).estado).toBe(403);
  });
});
