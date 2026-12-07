/**
 * HU-053 — Siniestros: número de radicado y observación de la gestión.
 *
 * Un `test()` por cada `#### Scenario` de
 * `openspec/changes/archive/2026-12-02-hu-053-siniestros-radicado-observacion/specs/siniestros/spec.md`
 * (sincronizado en `openspec/specs/siniestros/spec.md`). Pólizas y siniestros propios y ficticios.
 */

import { expect, test, type Page } from '@playwright/test';
import { entrarComo, llamarApi } from '../apoyo/catalogos';
import { abrirPestana, emitirPolizaPropia, masDias } from '../apoyo/expediente';

type SiniestroApi = { id: number; numero_radicado: string; observacion: string };

async function abrirSiniestros(page: Page, id: number) {
  await page.goto(`/polizas/${id}`);
  await expect(page.getByTestId('poliza-numero')).toBeVisible();
  await abrirPestana(page, 'siniestros');
}

async function registrarPorApi(page: Page, polizaId: number, extra: Record<string, unknown> = {}) {
  const { estado, cuerpo } = await llamarApi<SiniestroApi>(page, 'POST', `/polizas/${polizaId}/siniestros`, {
    fecha_ocurrencia: masDias(-1),
    descripcion: 'Choque simple ficticio',
    valor_reclamado: '800000',
    ...extra,
  });
  expect(estado, JSON.stringify(cuerpo)).toBe(201);
  return cuerpo;
}

test.describe('Requirement · Número de radicado y observación de la gestión', () => {
  test('@regresion CA-1 · registrar con número de radicado', async ({ page }, testInfo) => {
    await entrarComo(page, 'tecnico');
    const poliza = await emitirPolizaPropia(page);
    await abrirSiniestros(page, poliza.id);

    await page.getByTestId('btn-registrar-siniestro').click();
    await page.getByTestId('siniestro-fecha').fill(masDias(-2));
    await page.getByTestId('siniestro-descripcion').fill('Choque en la autopista');
    await page.getByTestId('siniestro-valor').fill('3.500.000');
    await page.getByTestId('siniestro-radicado-nuevo').fill('RAD-2026-0042');
    await page.getByTestId('btn-guardar-siniestro').click();

    const fila = page.getByTestId('siniestro-fila');
    await expect(fila).toHaveCount(1);
    await expect(fila.getByTestId('siniestro-radicado')).toHaveText('RAD-2026-0042');
    await expect(fila.getByTestId('siniestro-observacion')).toHaveText('—');
    await expect(page.getByRole('columnheader', { name: 'N.º radicado' })).toBeVisible();
    await expect(page.getByRole('columnheader', { name: 'Observación' })).toBeVisible();
    await page.screenshot({ path: testInfo.outputPath('hu-053-ca1-radicado.png'), fullPage: true });
  });

  test('@regresion CA-2 · actualizar la gestión con su historial', async ({ page }, testInfo) => {
    await entrarComo(page, 'tecnico');
    const poliza = await emitirPolizaPropia(page);
    await registrarPorApi(page, poliza.id);
    await abrirSiniestros(page, poliza.id);

    await page.getByTestId('siniestro-gestion').click();
    await page.getByTestId('gestion-radicado').fill('RAD-77');
    await page.getByTestId('gestion-observacion').fill('Se enviaron fotos y el informe de tránsito.');
    await page.getByTestId('btn-guardar-gestion').click();
    const fila = page.getByTestId('siniestro-fila');
    await expect(fila.getByTestId('siniestro-radicado')).toHaveText('RAD-77');
    await expect(fila.getByTestId('siniestro-observacion')).toHaveText('Se enviaron fotos y el informe de tránsito.');

    const larga =
      'La aseguradora asignó perito; visita programada para el jueves. El cliente debe llevar el vehículo al taller aliado.';
    await page.getByTestId('siniestro-gestion').click();
    await page.getByTestId('gestion-observacion').fill(larga);
    await page.getByTestId('btn-guardar-gestion').click();
    await expect(fila.getByTestId('siniestro-observacion')).toHaveAttribute('title', larga);
    await page.getByTestId('siniestro-observacion-ver').click();
    await expect(fila.getByTestId('siniestro-observacion')).toHaveText(larga);

    await page.getByTestId('siniestro-gestion').click();
    const ediciones = page.getByTestId('gestion-edicion');
    await expect(ediciones).toHaveCount(3);
    await expect(ediciones.first()).toContainText(larga);
    await expect(ediciones.first()).toContainText('Antes: Se enviaron fotos');
    await expect(ediciones.first()).toContainText('Sofía Téllez');
    await page.screenshot({ path: testInfo.outputPath('hu-053-ca2-historial-gestion.png'), fullPage: true });
    await page.getByTestId('siniestros').getByRole('button', { name: 'Cancelar' }).click();
    await expect(page.getByTestId('gestion-historial')).toHaveCount(0);

    await abrirPestana(page, 'bitacora');
    await expect(page.getByTestId('historial-item').first()).toContainText('Siniestro N.º 1: actualizó observación');
  });

  test('@regresion CA-3 · sin permiso de edición', async ({ page }, testInfo) => {
    await entrarComo(page, 'tecnico');
    const poliza = await emitirPolizaPropia(page);
    const siniestro = await registrarPorApi(page, poliza.id, { numero_radicado: 'RAD-5', observacion: 'Pendiente de respuesta' });

    await page.context().clearCookies();
    await entrarComo(page, 'asesor');
    await abrirSiniestros(page, poliza.id);
    await expect(page.getByTestId('siniestro-radicado')).toHaveText('RAD-5');
    await page.getByTestId('siniestro-gestion').click();
    await expect(page.getByTestId('gestion-observacion')).toHaveValue('Pendiente de respuesta');
    await expect(page.getByTestId('gestion-observacion')).toBeDisabled();
    await expect(page.getByTestId('btn-guardar-gestion')).toHaveCount(0);
    await page.screenshot({ path: testInfo.outputPath('hu-053-ca3-consulta.png'), fullPage: true });

    const intento = await llamarApi(page, 'PATCH', `/siniestros/${siniestro.id}`, { observacion: 'No debería' });
    expect(intento.estado).toBe(403);
  });
});
