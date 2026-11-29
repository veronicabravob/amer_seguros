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
import { sufijo } from '../apoyo/clientes';
import { abrirPestana, emitirPolizaPropia, masDias, pesos, valor } from '../apoyo/expediente';
import { numeroUnico } from '../apoyo/polizas';
import { enLaBaseDePruebas, PASSWORD } from '../apoyo/sesion';
import { crearAsesorEnBase, entrarCon, polizaDe } from '../apoyo/tablero';

type Atencion = {
  por_tipo: Record<string, number>;
  elementos: { poliza_id: number; tipo: string; accion: string }[];
};

/** Una cuenta de Recepción activa (sin `cobros.ver`) en la base E2E. */
function crearRecepcionEnBase(): string {
  const correo = `recepcion.${sufijo()}@amerseguros.com`.toLowerCase();
  enLaBaseDePruebas(
    [
      'from apps.sedes.models import Sede',
      'from apps.usuarios.models import Usuario',
      `Usuario.objects.create_user(correo="${correo}", password="${PASSWORD}",`,
      '    nombre="Recepción E2E", rol=Usuario.Rol.RECEPCION,',
      '    sede=Sede.objects.get(nombre="Duitama"), estado=Usuario.Estado.ACTIVO)',
      'print("ok")',
    ].join('\n'),
  );
  return correo;
}

type Bitacora = { saldo: string; total_pagar: string; estado: string; pendiente: boolean };

const fechaPantalla = (iso: string) => iso.split('-').reverse().join('/');

/** Emite una póliza como asesor y deja la sesión de Cobros en su bitácora. */
async function polizaEnCobros(page: Page) {
  await entrarComo(page, 'asesor');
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
    await page.getByRole('button', { name: 'Cancelar' }).click();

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
    // Un asesor nuevo con una sola póliza vigente (sin vencidas ni por vencer): su bandeja sólo
    // puede traer la fila de cobro.
    const asesor = crearAsesorEnBase();
    const numero = numeroUnico('COB');
    const id = polizaDe(asesor, { numero, inicio: -30, fin: 335 });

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
    const filas = page.getByTestId('atencion-fila');
    await expect(filas).toHaveCount(1);
    const fila = filas.first();
    await expect(fila).toHaveAttribute('data-tipo', 'cobro');
    await expect(fila).toContainText(numero);
    await expect(fila).toContainText('saldo $ 1.190.000');
    await expect(fila.getByTestId('atencion-tipo')).toHaveText('Cobro');
    await expect(fila.getByTestId('atencion-tipo')).toHaveClass(/amb/);
    await page.screenshot({ path: testInfo.outputPath('hu-029-ca5-bandeja.png'), fullPage: true });

    // "Recordar" abre la bitácora de cobro de la póliza.
    await fila.getByTestId('atencion-accion').filter({ hasText: 'Recordar' }).click();
    await expect(page).toHaveURL(new RegExp(`/polizas/${id}\\?tab=cobros$`));
    await expect(page.getByTestId('tab-cobros')).toHaveClass(/on/);
    await expect(page.getByTestId('cobro-pendiente')).toHaveText('Pendiente hoy');

    // HU-029 CA-4: sin `cobros.ver` (Recepción) la bandeja no trae filas de cobro.
    await page.context().clearCookies();
    await entrarCon(page, crearRecepcionEnBase());
    const { cuerpo } = await llamarApi<Atencion>(page, 'GET', '/dashboard/atencion');
    expect(cuerpo.por_tipo.cobro).toBe(0);
    expect(cuerpo.elementos.some((e) => e.tipo === 'cobro')).toBe(false);
    await expect(page.locator('[data-testid="atencion-fila"][data-tipo="cobro"]')).toHaveCount(0);
  });
});
