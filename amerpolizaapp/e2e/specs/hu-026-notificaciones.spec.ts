/**
 * HU-026 — Notificaciones automáticas al cliente.
 *
 * Un `test()` por cada `#### Scenario` de
 * `openspec/changes/hu-026-notificaciones/specs/notificaciones-cliente/spec.md`. El proceso diario
 * se ejecuta con `manage.py enviar_avisos --cliente <id>` (sólo los avisos del cliente de la prueba,
 * para no tocar los datos de la semilla). En E2E el API usa el backend de correo de consola: nada
 * sale a un buzón real; el envío se verifica en la actividad y en el registro de notificaciones.
 *
 * Incluye CA-4 y CA-5 de HU-024 (confirmación y resultado parcial) con la acción "Enviar aviso".
 */

import { expect, test, type Page } from '@playwright/test';
import { entrarComo } from '../apoyo/catalogos';
import { crearPolizaEnBase, numeroUnico } from '../apoyo/polizas';
import {
  clienteNotificable,
  correrAvisos,
  estadoDeAvisos,
  fijarCorreoDelCliente,
} from '../apoyo/notificaciones';

async function abrirActividadDePoliza(page: Page, polizaId: number) {
  await page.goto(`/polizas/${polizaId}`);
  await page.getByTestId('tab-actividad').click();
  await expect(page.getByTestId('actividad')).toBeVisible();
}

const avisosEnActividad = (page: Page) =>
  page.getByTestId('actividad-item').filter({ hasText: 'Aviso de póliza por vencer' });

test.describe('Requirement · Aviso de vencimiento', () => {
  test('@regresion CA-1 · póliza entra en los 30 días previos con aviso activo', async ({ page }, testInfo) => {
    await entrarComo(page, 'tecnico');
    const cliente = await clienteNotificable(page);
    const poliza = crearPolizaEnBase({ numero: numeroUnico('AV30'), clienteId: cliente.id, fin: 20 });

    const salida = correrAvisos(cliente.id);
    expect(salida).toContain('1 enviados');

    await abrirActividadDePoliza(page, poliza);
    await expect(avisosEnActividad(page)).toHaveCount(1);
    await expect(avisosEnActividad(page)).toContainText(`30 días enviado a ${cliente.correo}`);
    await page.screenshot({ path: testInfo.outputPath('hu-026-ca1-actividad.png'), fullPage: true });

    await page.goto(`/clientes/${cliente.id}`);
    await expect(page.getByTestId('actividad-item').filter({ hasText: 'Aviso de póliza por vencer' })).toHaveCount(1);
  });
});

test.describe('Requirement · Respeto de la autorización de datos', () => {
  test('@regresion CA-2 · cliente sin autorización con interruptores activos', async ({ page }) => {
    await entrarComo(page, 'tecnico');
    const cliente = await clienteNotificable(page, { autoriza_datos: false });
    const poliza = crearPolizaEnBase({ numero: numeroUnico('SINAUT'), clienteId: cliente.id, fin: 10 });

    await page.goto(`/clientes/${cliente.id}`);
    await expect(page.getByTestId('notif-sin-autorizacion')).toBeVisible();
    await expect(page.getByTestId('notif-notif_poliza_por_vencer')).toHaveAttribute('aria-checked', 'true');

    expect(correrAvisos(cliente.id)).toContain('1 sin autorización de datos');
    expect(estadoDeAvisos(cliente.id)).toEqual([]);
    await abrirActividadDePoliza(page, poliza);
    await expect(avisosEnActividad(page)).toHaveCount(0);
  });
});

test.describe('Requirement · Sin duplicados', () => {
  test('@regresion CA-3 · aviso ya enviado por el mismo hecho', async ({ page }) => {
    await entrarComo(page, 'tecnico');
    const cliente = await clienteNotificable(page);
    const poliza = crearPolizaEnBase({ numero: numeroUnico('DUP'), clienteId: cliente.id, fin: 25 });

    correrAvisos(cliente.id);
    expect(correrAvisos(cliente.id)).toContain('1 ya registrados');

    expect(estadoDeAvisos(cliente.id)).toEqual(['enviada']);
    await abrirActividadDePoliza(page, poliza);
    await expect(avisosEnActividad(page)).toHaveCount(1);
  });
});

test.describe('Requirement · Fallo de envío', () => {
  test('@regresion CA-4 · correo inválido o servicio caído', async ({ page }, testInfo) => {
    await entrarComo(page, 'tecnico');
    const cliente = await clienteNotificable(page);
    const poliza = crearPolizaEnBase({
      numero: numeroUnico('FALLA'),
      clienteId: cliente.id,
      fin: 15,
      correoAsesor: 'carlos.rincon@amerseguros.com',
    });
    // Después de emitir: la emisión valida al cliente y rechazaría un correo inválido.
    fijarCorreoDelCliente(cliente.id, 'correo-sin-arroba');

    expect(correrAvisos(cliente.id)).toContain('1 fallidos');

    expect(estadoDeAvisos(cliente.id)).toEqual(['agotada']);
    await abrirActividadDePoliza(page, poliza);
    await expect(avisosEnActividad(page)).toContainText('no entregado (El correo del cliente no es válido); se avisó al asesor');
    await page.screenshot({ path: testInfo.outputPath('hu-026-ca4-fallo.png'), fullPage: true });
  });
});

test.describe('Requirement · Preferencias por tipo de aviso', () => {
  test('@regresion CA-5 · desactivación de "cobros por vencer"', async ({ page }, testInfo) => {
    await entrarComo(page, 'tecnico');
    const cliente = await clienteNotificable(page);
    const poliza = crearPolizaEnBase({ numero: numeroUnico('PREF'), clienteId: cliente.id, fin: 18 });

    // El Técnico apaga "cobros por vencer" en la ficha (HU-049: el asesor comercial no edita clientes).
    await page.goto(`/clientes/${cliente.id}`);
    const cobros = page.getByTestId('notif-notif_cobros_por_vencer');
    await expect(cobros).toHaveAttribute('aria-checked', 'true');
    await cobros.click();
    await expect(cobros).toHaveAttribute('aria-checked', 'false');
    await page.screenshot({ path: testInfo.outputPath('hu-026-ca5-preferencias.png'), fullPage: true });

    expect(correrAvisos(cliente.id)).toContain('1 enviados');
    await abrirActividadDePoliza(page, poliza);
    await expect(avisosEnActividad(page)).toHaveCount(1);
  });

  test('CA-5 · desactivar "póliza por vencer" deja de enviar ese aviso', async ({ page }) => {
    await entrarComo(page, 'tecnico');
    const cliente = await clienteNotificable(page);
    crearPolizaEnBase({ numero: numeroUnico('NOPOL'), clienteId: cliente.id, fin: 18 });

    await page.goto(`/clientes/${cliente.id}`);
    await page.getByTestId('notif-notif_poliza_por_vencer').click();
    await expect(page.getByTestId('notif-notif_poliza_por_vencer')).toHaveAttribute('aria-checked', 'false');

    expect(correrAvisos(cliente.id)).toContain('1 con el aviso desactivado');
    expect(estadoDeAvisos(cliente.id)).toEqual([]);
  });
});

test.describe('Requirement · Proceso programado', () => {
  test('RN-2 · ejecución diaria con simulación', async ({ page }) => {
    await entrarComo(page, 'tecnico');
    const cliente = await clienteNotificable(page);
    crearPolizaEnBase({ numero: numeroUnico('SIM'), clienteId: cliente.id, fin: 5 });

    expect(correrAvisos(cliente.id, ['--simular'])).toContain('[simulación]');
    expect(estadoDeAvisos(cliente.id)).toEqual([]);
    expect(correrAvisos(cliente.id)).toMatch(/Avisos del \d{4}-\d{2}-\d{2}: 1 enviados/);
  });
});

test.describe('Requirement · Envío manual desde la selección', () => {
  test('@regresion HU-024 CA-4 y CA-5 · envío a una selección con un cliente sin autorización', async ({ page }, testInfo) => {
    await entrarComo(page, 'tecnico');
    const conAutorizacion = await clienteNotificable(page);
    const sinAutorizacion = await clienteNotificable(page, { autoriza_datos: false });
    const prefijo = numeroUnico('LOTE');
    crearPolizaEnBase({ numero: `${prefijo}-A`, clienteId: conAutorizacion.id, fin: 40 });
    crearPolizaEnBase({ numero: `${prefijo}-B`, clienteId: sinAutorizacion.id, fin: 40 });

    await page.goto('/polizas');
    await page.getByTestId('busqueda-global').fill(prefijo);
    await expect(page.getByTestId('poliza-fila')).toHaveCount(2);
    await page.getByTestId('sel-todas').check();
    await page.getByTestId('bulk-accion-enviar_aviso').click();

    // CA-4: confirmación con el número de registros; cancelar no envía nada.
    await expect(page.getByTestId('confirmar-lote-texto')).toContainText('a 2 pólizas');
    await page.getByTestId('btn-cancelar-lote').click();
    await expect(page.getByTestId('confirmar-lote')).toHaveCount(0);
    expect(estadoDeAvisos(conAutorizacion.id)).toEqual([]);

    await page.getByTestId('bulk-accion-enviar_aviso').click();
    await page.screenshot({ path: testInfo.outputPath('hu-024-ca4-confirmacion.png'), fullPage: true });
    await page.getByTestId('btn-confirmar-lote').click();

    // CA-5: resultado parcial con el motivo.
    await expect(page.getByTestId('resultado-resumen')).toHaveText('1 procesada · 1 no procesada');
    await expect(page.getByTestId('resultado-fallo')).toHaveText(
      `${prefijo}-B: El cliente no autorizó el tratamiento de datos`,
    );
    await page.screenshot({ path: testInfo.outputPath('hu-024-ca5-resultado-parcial.png'), fullPage: true });
    await page.getByTestId('btn-cerrar-resultado').click();
    await expect(page.getByTestId('bulkbar')).toHaveCount(0);
    expect(estadoDeAvisos(conAutorizacion.id)).toEqual(['enviada']);
    expect(estadoDeAvisos(sinAutorizacion.id)).toEqual([]);
  });

  test('HU-024 RN-2 · Cobros no ve la acción "Enviar aviso"', async ({ page }) => {
    await entrarComo(page, 'cobros');
    await page.goto('/polizas');
    await page.getByTestId('poliza-casilla').first().check();
    await expect(page.getByTestId('bulkbar')).toBeVisible();
    await expect(page.getByTestId('bulk-accion-enviar_aviso')).toHaveCount(0);
  });
});

test.describe('Requirement · Registro de cada envío', () => {
  test('RN-3 · historial de un cliente', async ({ page }) => {
    await entrarComo(page, 'tecnico');
    const cliente = await clienteNotificable(page);
    const numero = numeroUnico('HIST');
    crearPolizaEnBase({ numero, clienteId: cliente.id, fin: 3 });
    correrAvisos(cliente.id);

    const respuesta = await page.request.get(`/api/notificaciones?cliente=${cliente.id}`);
    expect(respuesta.status()).toBe(200);
    const [aviso] = await respuesta.json();
    expect(aviso).toMatchObject({
      canal: 'correo',
      destinatario: cliente.correo,
      estado: 'enviada',
      poliza_numero: numero,
      ventana: 7,
      origen: 'automatica',
    });
    expect(aviso.enviada_en).toBeTruthy();
  });
});
