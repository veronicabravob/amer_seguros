/**
 * HU-029 — Bitácora de cobro.
 *
 * Un `test()` por cada `#### Scenario` de
 * `openspec/changes/archive/2026-11-27-hu-029-bitacora-cobro/specs/bitacora-cobro/spec.md`
 * (sincronizado en `openspec/specs/bitacora-cobro/spec.md`).
 *
 * Cada prueba emite su propia póliza como asesor y luego entra como Julián Castro (Cobros).
 */

import { expect, test, type Page } from '@playwright/test';
import { entrarComo, llamarApi } from '../apoyo/catalogos';
import { abrirPestana, emitirPolizaPropia, masDias, pesos, valor } from '../apoyo/expediente';
import { numeroUnico } from '../apoyo/polizas';
import { crearAsesorEnBase, crearTecnicoEnBase, entrarCon, polizaDe, resumenPorApi } from '../apoyo/tablero';

type Bitacora = { saldo: string; total_pagar: string; estado: string; pendiente: boolean };

const fechaPantalla = (iso: string) => iso.split('-').reverse().join('/');

/** Emite una póliza como Técnico (HU-049) y deja la sesión de Cobros en su bitácora. */
async function polizaEnCobros(page: Page) {
  await entrarComo(page, 'tecnico');
  const poliza = await emitirPolizaPropia(page);
  await page.context().clearCookies();
  await entrarComo(page, 'cobros');
  await abrirBitacora(page, poliza.id);
  return poliza;
}

async function abrirBitacora(page: Page, id: number) {
  await page.goto(`/polizas/${id}`);
  await expect(page.getByTestId('poliza-numero')).toBeVisible();
  await abrirPestana(page, 'cobros');
  await expect(page.getByTestId('cobro-estado-card')).toBeVisible();
}

async function registrarGestion(
  page: Page,
  { canal, resultado, observacion, compromiso, proximo }: { canal: string; resultado: string; observacion: string; compromiso?: string; proximo?: string },
) {
  await page.getByTestId('btn-registrar-gestion').click();
  await page.getByTestId('gestion-canal').selectOption({ label: canal });
  await page.getByTestId('gestion-resultado').selectOption({ label: resultado });
  await page.getByTestId('gestion-observacion').fill(observacion);
  if (compromiso) await page.getByTestId('gestion-compromiso').fill(compromiso);
  if (proximo) await page.getByTestId('gestion-proximo').fill(proximo);
  await page.getByTestId('btn-guardar-gestion').click();
  await expect(page.getByTestId('btn-guardar-gestion')).toHaveCount(0);
}

test.describe('Requirement · Registro de gestión', () => {
  test('@regresion CA-1 · gestión con canal, resultado y próximo contacto', async ({ page }, testInfo) => {
    await polizaEnCobros(page);
    await expect(page.getByTestId('cobros-vacio')).toBeVisible();

    await registrarGestion(page, { canal: 'Llamada', resultado: 'No contesta', observacion: 'Buzón de voz' });
    await registrarGestion(page, {
      canal: 'WhatsApp',
      resultado: 'Volver a llamar',
      observacion: 'Pide que lo llamen el lunes',
      proximo: masDias(4),
    });

    const entradas = page.getByTestId('cobro-entrada');
    await expect(entradas).toHaveCount(2);
    await expect(entradas.first()).toContainText('WhatsApp');
    await expect(entradas.first().getByTestId('cobro-resultado')).toHaveText('Volver a llamar');
    await expect(entradas.first()).toContainText('Pide que lo llamen el lunes');
    await expect(entradas.first()).toContainText(`Próximo contacto: ${fechaPantalla(masDias(4))}`);
    await expect(entradas.first()).toContainText('Julián Castro');
    await expect(entradas.nth(1)).toContainText('Buzón de voz');
    await page.screenshot({ path: testInfo.outputPath('hu-029-ca1-bitacora.png'), fullPage: true });
  });
});

test.describe('Requirement · Estado de cobro de la póliza', () => {
  test('@regresion CA-2 · resultado "Pago comprometido"', async ({ page }, testInfo) => {
    await polizaEnCobros(page);
    await expect(page.getByTestId('cobro-estado')).toHaveText('Pendiente');

    await registrarGestion(page, {
      canal: 'Llamada',
      resultado: 'Pago comprometido',
      observacion: 'Paga el viernes',
      compromiso: masDias(3),
    });

    await expect(page.getByTestId('cobro-estado')).toHaveText('Pago comprometido');
    await expect(page.getByTestId('cobro-fecha-compromiso')).toContainText(fechaPantalla(masDias(3)));
    await page.screenshot({ path: testInfo.outputPath('hu-029-ca2-compromiso.png'), fullPage: true });
  });
});

test.describe('Requirement · Registro de pago', () => {
  test('@regresion CA-3 · pago con valor y fecha', async ({ page }, testInfo) => {
    const poliza = await polizaEnCobros(page);
    const { cuerpo: antes } = await llamarApi<Bitacora>(page, 'GET', `/polizas/${poliza.id}/cobros`);
    const total = valor(antes.saldo);
    expect(pesos(await page.getByTestId('cobro-saldo').textContent())).toBe(total);

    await page.getByTestId('btn-registrar-pago').click();
    await page.getByTestId('pago-valor').fill('300.000');
    await page.getByTestId('pago-fecha').fill(masDias(0));
    await page.getByTestId('btn-guardar-pago').click();
    // HU-034: recibido por AMER (por omisión), el modal ofrece el recibo emitido antes de cerrarse.
    await expect(page.getByTestId('pago-recibo-numero')).toHaveText(/^RC\d{2}-\d{6}$/);
    await page.getByTestId('pago-recibo-cerrar').click();

    await expect(page.getByTestId('cobro-saldo')).toHaveText(`$ ${(total - 300_000).toLocaleString('es-CO')}`);
    await expect(page.getByTestId('cobro-entrada').first()).toContainText('Pago de $ 300.000');
    await page.screenshot({ path: testInfo.outputPath('hu-029-ca3-pago.png'), fullPage: true });

    // RN-3: un pago mayor que el saldo se rechaza.
    await page.getByTestId('btn-registrar-pago').click();
    await page.getByTestId('pago-valor').fill(String(total));
    await page.getByTestId('btn-guardar-pago').click();
    await expect(page.getByTestId('pago-valor-error')).toContainText('no puede exceder el saldo pendiente');
    await page.getByTestId('cobros').getByRole('button', { name: 'Cancelar', exact: true }).click();

    await abrirPestana(page, 'actividad');
    await expect(page.getByTestId('actividad-item').first()).toContainText('Registró un pago de $ 300.000');
  });
});

test.describe('Requirement · Permisos de la bitácora', () => {
  test('@regresion CA-4 · asesor comercial en modo lectura', async ({ page }, testInfo) => {
    const poliza = await polizaEnCobros(page);
    await registrarGestion(page, { canal: 'Correo', resultado: 'Información enviada', observacion: 'Envió el estado de cuenta' });
    await page.context().clearCookies();
    await entrarComo(page, 'asesor');
    await abrirBitacora(page, poliza.id);

    await expect(page.getByTestId('cobro-entrada')).toHaveCount(1);
    await expect(page.getByTestId('cobros-solo-lectura')).toBeVisible();
    await expect(page.getByTestId('btn-registrar-gestion')).toHaveCount(0);
    await expect(page.getByTestId('btn-registrar-pago')).toHaveCount(0);
    await page.screenshot({ path: testInfo.outputPath('hu-029-ca4-asesor.png'), fullPage: true });
    const { estado } = await llamarApi(page, 'POST', `/polizas/${poliza.id}/cobros`, {
      canal: 'llamada',
      resultado: 'no_contesta',
      observacion: 'No debería pasar',
    });
    expect(estado).toBe(403);
  });
});

test.describe('Requirement · Próximo contacto en la bandeja', () => {
  test('@regresion CA-5 · llega la fecha comprometida', async ({ page }, testInfo) => {
    const poliza = await polizaEnCobros(page);
    await registrarGestion(page, {
      canal: 'Visita',
      resultado: 'Pago comprometido',
      observacion: 'Paga hoy en la oficina',
      compromiso: masDias(0),
    });

    await expect(page.getByTestId('cobro-pendiente')).toHaveText('Pendiente hoy');
    await page.screenshot({ path: testInfo.outputPath('hu-029-ca5-pendiente.png'), fullPage: true });
    const { cuerpo } = await llamarApi<Bitacora>(page, 'GET', `/polizas/${poliza.id}/cobros`);
    expect(cuerpo.pendiente).toBe(true);

    // Al saldar deja de estar pendiente.
    const { estado } = await llamarApi(page, 'POST', `/polizas/${poliza.id}/pagos`, { valor: cuerpo.saldo, fecha: masDias(0) });
    expect(estado).toBe(201);
    await abrirBitacora(page, poliza.id);
    await expect(page.getByTestId('cobro-estado')).toHaveText('Pagada');
    await expect(page.getByTestId('cobro-pendiente')).toHaveCount(0);
  });

  test('@regresion CA-5 · cobro pendiente en la bandeja del tablero', async ({ page }, testInfo) => {
    // HU-038: el cobro pendiente aparece en «Para hoy» como compromiso de cobro de la póliza.
    const asesor = crearAsesorEnBase();
    const numero = numeroUnico('COB');
    const id = polizaDe(asesor, { numero, inicio: -10, fin: 355 });

    await entrarComo(page, 'cobros');
    const gestion = await llamarApi(page, 'POST', `/polizas/${id}/cobros`, {
      canal: 'llamada',
      resultado: 'volver_a_llamar',
      observacion: 'Pide que lo llamen hoy',
      proximo_contacto: masDias(0),
    });
    expect(gestion.estado).toBe(201);

    await page.context().clearCookies();
    await entrarCon(page, asesor);
    await expect(page.getByTestId('hoy-compromisos-valor')).toHaveText('1');
    const compromiso = page.getByTestId('hoy-compromiso');
    await expect(compromiso).toHaveCount(1);
    await expect(compromiso).toContainText(numero);
    await expect(compromiso).toContainText('$1,2M');
    await expect(compromiso).toHaveAttribute('title', /saldo \$ 1\.190\.000$/);
    await page.screenshot({ path: testInfo.outputPath('hu-029-ca5-para-hoy.png'), fullPage: true });

    // Abre la bitácora de cobro de la póliza.
    await compromiso.click();
    await expect(page).toHaveURL(new RegExp(`/polizas/${id}\\?tab=cobros$`));
    await expect(page.getByTestId('tab-cobros')).toHaveClass(/on/);
    await expect(page.getByTestId('cobro-pendiente')).toHaveText('Pendiente hoy');

    // HU-049: el Técnico (antes Recepción) tiene `cobros.ver` y ve los compromisos de la agencia.
    await page.context().clearCookies();
    await entrarCon(page, crearTecnicoEnBase());
    const { para_hoy } = await resumenPorApi(page);
    expect(para_hoy.compromisos).not.toBeNull();
    expect(para_hoy.compromisos!.total).toBeGreaterThanOrEqual(1);
    await expect(page.getByTestId('hoy-compromisos')).toBeVisible();
  });
});
