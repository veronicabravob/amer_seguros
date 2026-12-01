/**
 * HU-035 — Por pagar a aseguradoras.
 *
 * Un `test()` por cada `#### Scenario` de
 * `openspec/changes/archive/2026-11-29-hu-035-por-pagar-aseguradoras/specs/{giros-aseguradoras,control-acceso,aseguradoras}/spec.md`.
 * Cada prueba usa su propia aseguradora (sus saldos no se mezclan con los de otras pruebas) y
 * pólizas sintéticas.
 */

import { expect, test, type Page } from '@playwright/test';
import { entrarComo, llamarApi } from '../apoyo/catalogos';
import { polizaConPlan } from '../apoyo/cobros';
import {
  aseguradoraParaGiros,
  fijarComisionNeta,
  girarTodo,
  pagar,
  pagoDelSistemaAnterior,
  sinDesplazamientoHorizontal,
  type AseguradoraGiros,
} from '../apoyo/giros';
import { numeroUnico } from '../apoyo/polizas';
import { elegirEnFiltro } from '../apoyo/filtros';

type SaldoApi = { aseguradora_id: number; saldo: string };

/** Póliza de la aseguradora: Mensual de 1.200.000 (12 cuotas de 100.000) o Única. */
const poliza = (a: AseguradoraGiros, periodicidad: 'Mensual' | 'Unica' = 'Mensual') =>
  polizaConPlan({ numero: numeroUnico('GIR'), aseguradoraId: a.id, periodicidad, total: 1_200_000 });

/** Entra con otra cuenta: sin cerrar la sesión anterior, `/login` llevaría al tablero. */
async function cambiarA(page: Page, cuenta: 'administradora' | 'asesor' | 'cobros') {
  await page.context().clearCookies();
  await entrarComo(page, cuenta);
}

const filaDe = (page: Page, a: AseguradoraGiros) => page.getByTestId('por-pagar-fila').filter({ hasText: a.nombre });

async function saldoPorApi(page: Page, a: AseguradoraGiros): Promise<string | undefined> {
  const { cuerpo } = await llamarApi<{ resultados: SaldoApi[] }>(page, 'GET', '/cobros/por-pagar');
  return cuerpo.resultados.find((r) => r.aseguradora_id === a.id)?.saldo;
}

test.describe('Requirement · Saldo por girar a cada aseguradora', () => {
  test('@regresion Saldo de una aseguradora con pagos recibidos por AMER', async ({ page }, testInfo) => {
    const a = aseguradoraParaGiros();
    const [una, otra] = [poliza(a), poliza(a)];
    await entrarComo(page, 'cobros');
    const recibo = await pagar(page, una, 100_000);
    await pagar(page, otra, 50_000);

    await page.setViewportSize({ width: 1280, height: 900 });
    await page.goto('/cobros');
    await page.getByTestId('tab-por-pagar').click();
    await expect(page).toHaveURL(/\/cobros\/por-pagar$/);
    const fila = filaDe(page, a);
    await expect(fila.getByTestId('por-pagar-recibido')).toHaveText('$ 150.000');
    await expect(fila.getByTestId('por-pagar-girado')).toHaveText('$ 0');
    await expect(fila.getByTestId('por-pagar-saldo')).toHaveText('$ 150.000');
    await expect(fila.getByTestId('por-pagar-cuotas')).toHaveText('2');
    await sinDesplazamientoHorizontal(page);
    await page.screenshot({ path: testInfo.outputPath('hu-035-ca1-resumen.png'), fullPage: true });

    await fila.click();
    await expect(page).toHaveURL(new RegExp(`/cobros/por-pagar/${a.id}$`));
    await expect(page.getByTestId('por-pagar-nombre')).toHaveText(a.nombre);
    await expect(page.getByTestId('giro-cuota')).toHaveCount(2);
    await expect(page.getByTestId('giro-cuota').first()).toContainText(recibo.recibo_numero!);
    await expect(page.getByTestId('giro-cuota-pendiente').first()).toHaveText('$ 100.000');
    await expect(page.getByTestId('detalle-por-girar')).toHaveText('$ 150.000');
    await sinDesplazamientoHorizontal(page);
    await page.screenshot({ path: testInfo.outputPath('hu-035-ca1-detalle.png'), fullPage: true });
  });
});

test.describe('Requirement · Los pagos que no recibió AMER no generan deuda', () => {
  test('@regresion Pago directo a la aseguradora', async ({ page }) => {
    const a = aseguradoraParaGiros();
    const [numeroDirecta, numeroAmer] = [numeroUnico('GIR'), numeroUnico('GIR')];
    const directa = polizaConPlan({ numero: numeroDirecta, aseguradoraId: a.id, periodicidad: 'Mensual' });
    const amer = polizaConPlan({ numero: numeroAmer, aseguradoraId: a.id, periodicidad: 'Mensual' });
    await entrarComo(page, 'cobros');
    await pagar(page, directa, 100_000, 'aseguradora');
    await pagar(page, amer, 50_000);

    await page.goto(`/cobros/por-pagar/${a.id}`);
    await expect(page.getByTestId('giro-cuota')).toHaveCount(1);
    await expect(page.getByTestId('giro-cuota-poliza')).toHaveText(numeroAmer);
    await expect(page.getByTestId('detalle-por-girar')).toHaveText('$ 50.000');
    expect(await saldoPorApi(page, a)).toBe('50000.00');
  });

  test('@regresion Pagado en el sistema anterior', async ({ page }) => {
    const a = aseguradoraParaGiros();
    const id = poliza(a);
    pagoDelSistemaAnterior(id, 300_000);
    await entrarComo(page, 'cobros');

    expect(await saldoPorApi(page, a)).toBeUndefined();
    await page.goto(`/cobros/por-pagar/${a.id}`);
    await expect(page.getByTestId('por-pagar-sin-cuotas')).toBeVisible();
    await expect(page.getByTestId('btn-girar-todo')).toBeDisabled();
  });
});

test.describe('Requirement · Registro de un giro', () => {
  test('@regresion Giro parcial de una cuota seleccionada', async ({ page }, testInfo) => {
    const a = aseguradoraParaGiros();
    const id = poliza(a);
    await entrarComo(page, 'cobros');
    await pagar(page, id, 100_000);

    await page.setViewportSize({ width: 1280, height: 900 });
    await page.goto(`/cobros/por-pagar/${a.id}`);
    const cuota = page.getByTestId('giro-cuota').first();
    await cuota.getByTestId('giro-casilla').check();
    await cuota.getByTestId('giro-cuota-valor').fill('40.000');
    await expect(page.getByTestId('giro-seleccion-total')).toHaveText('$ 40.000');
    await page.getByTestId('btn-registrar-giro').click();
    await expect(page.getByTestId('giro-modal-valor')).toHaveText('$ 40.000');
    await page.getByTestId('giro-referencia').fill('TRF-998877');
    await page.screenshot({ path: testInfo.outputPath('hu-035-ca3-modal.png'), fullPage: true });
    await page.getByTestId('btn-confirmar-giro').click();

    await expect(page).toHaveURL(/\/cobros\/giros\/\d+$/);
    await expect(page.getByTestId('giro-numero')).toHaveText(/^GA-\d{6}$/);
    await expect(page.getByTestId('giro-referencia')).toHaveText('TRF-998877');
    await expect(page.getByTestId('giro-total')).toHaveText('$ 40.000');
    await page.screenshot({ path: testInfo.outputPath('hu-035-ca3-comprobante.png'), fullPage: true });

    await page.getByTestId('btn-volver-giro').click();
    await expect(page.getByTestId('giro-cuota-girado').first()).toHaveText('$ 40.000');
    await expect(page.getByTestId('giro-cuota-pendiente').first()).toHaveText('$ 60.000');
  });

  test('@regresion Girar todo lo pendiente', async ({ page }) => {
    const a = aseguradoraParaGiros();
    const [una, otra] = [poliza(a), poliza(a)];
    await entrarComo(page, 'cobros');
    await pagar(page, una, 150_000);
    await pagar(page, otra, 100_000);

    await page.goto(`/cobros/por-pagar/${a.id}`);
    await expect(page.getByTestId('giro-cuota')).toHaveCount(3);
    await page.getByTestId('btn-girar-todo').click();
    await expect(page.getByTestId('giro-modal-valor')).toHaveText('$ 250.000');
    await page.getByTestId('giro-medio').selectOption('consignacion');
    await page.getByTestId('giro-referencia').fill('CONS-12345');
    await page.getByTestId('btn-confirmar-giro').click();

    await expect(page).toHaveURL(/\/cobros\/giros\/\d+$/);
    await expect(page.getByTestId('giro-cuota')).toHaveCount(3);
    await expect(page.getByTestId('giro-total')).toHaveText('$ 250.000');
    await page.goto('/cobros/por-pagar');
    await expect(filaDe(page, a).getByTestId('por-pagar-saldo')).toHaveText('$ 0');
    await expect(filaDe(page, a).getByTestId('por-pagar-cuotas')).toHaveText('0');
    await page.goto(`/cobros/por-pagar/${a.id}`);
    await expect(page.getByTestId('por-pagar-sin-cuotas')).toBeVisible();
  });
});

test.describe('Requirement · Giro neto de comisión', () => {
  test('@regresion Valor sugerido neto de comisión', async ({ page }, testInfo) => {
    const a = aseguradoraParaGiros(true);
    const id = poliza(a, 'Unica');
    fijarComisionNeta(id, 100_000);
    // La comisión sólo la ve quien tiene `comisiones.ver` (HU-020 RN-2): la administradora.
    await entrarComo(page, 'administradora');
    await pagar(page, id, 120_000);

    await page.goto(`/cobros/por-pagar/${a.id}`);
    await expect(page.getByTestId('detalle-gira-neto')).toBeVisible();
    await page.getByTestId('btn-girar-todo').click();
    await expect(page.getByTestId('giro-modal-seleccionado')).toHaveText('$ 120.000');
    await expect(page.getByTestId('giro-modal-comision')).toHaveText('−$ 10.000');
    await expect(page.getByTestId('giro-modal-valor')).toHaveText('$ 110.000');
    await page.screenshot({ path: testInfo.outputPath('hu-035-ca4-modal-neto.png'), fullPage: true });
    await page.getByTestId('giro-referencia').fill('TRF-NETO-1');
    await page.getByTestId('btn-confirmar-giro').click();

    await expect(page.getByTestId('giro-comision')).toHaveText('−$ 10.000');
    await expect(page.getByTestId('giro-cuota-comision')).toHaveText('−$ 10.000');
    await expect(page.getByTestId('giro-total')).toHaveText('$ 110.000');
  });
});

test.describe('Requirement · Saldo a favor por recibos anulados después de girar', () => {
  test('@regresion Saldo a favor descontado del giro siguiente', async ({ page }, testInfo) => {
    const a = aseguradoraParaGiros();
    const [anulada, nueva] = [poliza(a, 'Unica'), poliza(a, 'Unica')];
    await entrarComo(page, 'cobros');
    const pago = await pagar(page, anulada, 80_000);
    await girarTodo(page, a.id, 'TRF-PRIMERO');

    await cambiarA(page, 'administradora');
    const anular = await llamarApi(page, 'POST', `/cobros/recibos/${pago.recibo_id}/anular`, {
      motivo: 'Cheque devuelto por el banco',
    });
    expect(anular.estado).toBe(200);
    await cambiarA(page, 'cobros');
    await pagar(page, nueva, 200_000);

    await page.goto(`/cobros/por-pagar/${a.id}`);
    const aFavor = page.getByTestId('giro-cuota').filter({ has: page.getByTestId('giro-cuota-a-favor') });
    await expect(aFavor).toHaveCount(1);
    await expect(aFavor.getByTestId('giro-cuota-pendiente')).toHaveText('−$ 80.000');
    await expect(page.getByTestId('detalle-a-favor')).toHaveText('−$ 80.000');
    await expect(page.getByTestId('detalle-neto')).toHaveText('$ 120.000');
    await page.screenshot({ path: testInfo.outputPath('hu-035-saldo-a-favor.png'), fullPage: true });

    await page.getByTestId('btn-girar-todo').click();
    await expect(page.getByTestId('giro-modal-a-favor')).toHaveText('−$ 80.000');
    await expect(page.getByTestId('giro-modal-valor')).toHaveText('$ 120.000');
    await page.getByTestId('giro-referencia').fill('TRF-SEGUNDO');
    await page.getByTestId('btn-confirmar-giro').click();
    await expect(page.getByTestId('giro-total')).toHaveText('$ 120.000');
    expect(await saldoPorApi(page, a)).toBe('0.00');
  });
});

test.describe('Requirement · Comprobante e historial de giros', () => {
  test('@regresion Impresión del comprobante', async ({ page }, testInfo) => {
    const a = aseguradoraParaGiros();
    const id = poliza(a);
    await entrarComo(page, 'cobros');
    await pagar(page, id, 70_000);
    const giro = await girarTodo(page, a.id, 'TRF-IMPRIMIR');

    await page.goto('/cobros/por-pagar');
    await elegirEnFiltro(page, 'giros-filtro-aseguradora', [a.nombre]);
    await expect(page.getByTestId('giro-fila')).toHaveCount(1);
    await page.getByTestId('giro-fila').click();
    await expect(page.getByTestId('giro-numero')).toHaveText(giro.numero);
    await page.evaluate(() => {
      (window as unknown as { impresiones: number }).impresiones = 0;
      window.print = () => {
        (window as unknown as { impresiones: number }).impresiones += 1;
      };
    });
    await page.getByTestId('btn-imprimir-giro').click();
    expect(await page.evaluate(() => (window as unknown as { impresiones: number }).impresiones)).toBe(1);

    await page.emulateMedia({ media: 'print' });
    await expect(page.getByTestId('giro')).toBeVisible();
    await expect(page.getByTestId('menu-cobros')).toBeHidden();
    await expect(page.getByRole('banner')).toBeHidden();
    await expect(page.getByTestId('btn-imprimir-giro')).toBeHidden();
    await page.screenshot({ path: testInfo.outputPath('hu-035-impresion.png'), fullPage: true });
  });
});

test.describe('Requirement · Anulación de un giro', () => {
  test('@regresion Anular un giro registrado por error', async ({ page }, testInfo) => {
    const a = aseguradoraParaGiros();
    const id = poliza(a);
    await entrarComo(page, 'administradora');
    await pagar(page, id, 90_000);
    const giro = await girarTodo(page, a.id, 'TRF-DEVUELTA');
    expect(await saldoPorApi(page, a)).toBe('0.00');

    await page.goto(`/cobros/giros/${giro.id}`);
    await page.getByTestId('btn-anular-giro').click();
    await page.getByTestId('anular-giro-motivo').fill('Transferencia devuelta por el banco');
    await page.getByTestId('btn-confirmar-anular-giro').click();

    await expect(page.getByTestId('giro-anulado')).toContainText('Transferencia devuelta por el banco');
    await expect(page.getByTestId('giro-estado')).toHaveText('Anulado');
    await expect(page.getByTestId('btn-anular-giro')).toHaveCount(0);
    await page.screenshot({ path: testInfo.outputPath('hu-035-giro-anulado.png'), fullPage: true });
    await page.goto('/cobros/por-pagar');
    await expect(filaDe(page, a).getByTestId('por-pagar-saldo')).toHaveText('$ 90.000');
  });
});

test.describe('Requirement · Permisos de giros a aseguradoras', () => {
  test('@regresion Cobros gira pero no anula y el asesor no ve lo adeudado', async ({ page }) => {
    const a = aseguradoraParaGiros(true);
    const id = poliza(a, 'Unica');
    fijarComisionNeta(id, 100_000);
    await entrarComo(page, 'cobros');
    await pagar(page, id, 60_000);

    // Gira neto: Cobros ve el neto a girar ($ 60.000 − $ 5.000) pero no la comisión.
    await page.goto(`/cobros/por-pagar/${a.id}`);
    await expect(page.getByTestId('detalle-neto')).toHaveText('$ 55.000');
    await expect(page.getByTestId('detalle-comision')).toHaveCount(0);
    await expect(page.getByTestId('giro-cuota-comision')).toHaveCount(0);
    await page.getByTestId('btn-girar-todo').click();
    await expect(page.getByTestId('giro-modal-valor')).toHaveText('$ 55.000');
    await expect(page.getByTestId('giro-modal-comision')).toHaveCount(0);
    await page.getByRole('button', { name: 'Cancelar' }).click();
    const giro = await girarTodo(page, a.id, 'TRF-PERMISOS');

    await page.goto('/cobros');
    await expect(page.getByTestId('tab-por-pagar')).toBeVisible();
    await page.goto(`/cobros/giros/${giro.id}`);
    await expect(page.getByTestId('giro-numero')).toHaveText(giro.numero);
    await expect(page.getByTestId('btn-anular-giro')).toHaveCount(0);
    await expect(page.getByTestId('giro-total')).toHaveText('$ 55.000');
    await expect(page.getByTestId('giro-comision')).toHaveCount(0);
    const anular = await llamarApi(page, 'POST', `/cobros/giros/${giro.id}/anular`, { motivo: 'Intento sin permiso de anular' });
    expect(anular.estado).toBe(403);

    await cambiarA(page, 'asesor');
    await page.goto('/cobros');
    await expect(page.getByTestId('tab-recibos-caja')).toBeVisible();
    await expect(page.getByTestId('tab-por-pagar')).toHaveCount(0);
    await page.goto('/cobros/por-pagar');
    await expect(page.getByTestId('sin-permiso')).toContainText('No tienes permiso');
    expect((await llamarApi(page, 'GET', '/cobros/por-pagar')).estado).toBe(403);
    expect((await llamarApi(page, 'GET', `/cobros/giros/${giro.id}`)).estado).toBe(403);
  });
});

test.describe('Requirement · Opción de girar neto de comisión', () => {
  test('@regresion Marcar una aseguradora para girar neto', async ({ page }) => {
    const a = aseguradoraParaGiros();
    const id = poliza(a);
    await entrarComo(page, 'administradora');
    await pagar(page, id, 40_000);

    await page.goto(`/configuracion/aseguradoras/nueva?id=${a.id}`);
    const interruptor = page.getByTestId('switch-gira-neto');
    await expect(page.getByTestId('campo-nombre')).toHaveValue(a.nombre);
    await expect(interruptor).toHaveAttribute('aria-checked', 'false');
    await interruptor.click();
    await page.getByTestId('btn-guardar-aseguradora').click();
    await expect(page).toHaveURL(/\/configuracion\/aseguradoras$/);

    await page.goto(`/configuracion/aseguradoras/nueva?id=${a.id}`);
    await expect(page.getByTestId('campo-nombre')).toHaveValue(a.nombre);
    await expect(page.getByTestId('switch-gira-neto')).toHaveAttribute('aria-checked', 'true');
    await page.goto('/cobros/por-pagar');
    await expect(filaDe(page, a).getByTestId('por-pagar-gira-neto')).toHaveText('Gira neto');
  });
});
