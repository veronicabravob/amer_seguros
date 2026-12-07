/**
 * HU-051 — Fecha de expedición obligatoria al emitir y al renovar.
 *
 * Un `test()` por cada `#### Scenario` de
 * `openspec/changes/archive/2026-12-02-hu-051-fecha-expedicion-obligatoria/specs/` (sincronizados en
 * `openspec/specs/emision-polizas` y `openspec/specs/renovacion-polizas`).
 *
 * Usa la semilla: la 994-0024-14 es de Berkley · Cumplimiento, una línea sin documentos
 * obligatorios, así que el asistente llega al paso 4 sin cargar nada. Clientes y pólizas de cada
 * prueba son propios y ficticios.
 */

import { expect, test, type Page } from '@playwright/test';
import { entrarComo, llamarApi } from '../apoyo/catalogos';
import { masDias } from '../apoyo/expediente';
import { crearClientePorApi, idDePoliza, numeroUnico } from '../apoyo/polizas';

const CABECERAS = { 'X-AMER-Solicitud': '1' };
const MENSAJE = 'La fecha de expedición es obligatoria';

type DetalleApi = { id: number; numero: string; aseguradora_id: number; ramo_id: number; fecha_expedicion: string | null };

async function configCumplimiento(page: Page) {
  const { cuerpo } = await llamarApi<DetalleApi>(page, 'GET', `/polizas/${await idDePoliza(page, '994-0024-14')}`);
  return { aseguradora_id: cuerpo.aseguradora_id, ramo_id: cuerpo.ramo_id };
}

async function datosEmision(page: Page, extra: Record<string, unknown> = {}) {
  return {
    numero: numeroUnico('EXP51'),
    // HU-049: el Técnico no tiene vendedor enlazado; se asigna el primero que ofrece el API.
    vendedor_id: (await llamarApi<{ id: number }[]>(page, 'GET', '/polizas/vendedores')).cuerpo[0]?.id,
    cliente_id: await crearClientePorApi(page),
    ...(await configCumplimiento(page)),
    fecha_inicio: masDias(0),
    fecha_fin: masDias(365),
    riesgo: 'Contrato ficticio HU-051',
    prima_neta: '1000000',
    ...extra,
  };
}

/** Del paso 1 al 4 del asistente con una póliza de Cumplimiento; devuelve el número. */
async function hastaElPasoCuatro(page: Page, clienteId: number, inicio = masDias(0)): Promise<string> {
  const config = await configCumplimiento(page);
  await page.request.delete('/api/polizas/borrador', { headers: CABECERAS });
  await page.goto(`/polizas/nueva?cliente=${clienteId}`);
  await expect(page.getByTestId('campo-cliente_id')).toHaveValue(/^Tomador E2E/);
  const numero = numeroUnico('EXP51');
  await page.getByTestId('campo-numero').fill(numero);
  await page.getByTestId('campo-aseguradora_id').selectOption(String(config.aseguradora_id));
  await page.getByTestId('campo-ramo_id').selectOption(String(config.ramo_id));
  await page.getByTestId('btn-siguiente').click();
  await expect(page.getByTestId('paso-actual')).toHaveText('Paso 2 de 4');
  await page.getByTestId('campo-fecha_inicio').fill(inicio);
  await page.getByTestId('campo-fecha_fin').fill(masDias(365));
  await page.getByTestId('campo-riesgo').fill('Contrato ficticio HU-051');
  await page.getByTestId('btn-siguiente').click();
  await expect(page.getByTestId('paso-actual')).toHaveText('Paso 3 de 4');
  await page.getByTestId('campo-prima_neta').fill('1000000');
  await page.getByTestId('btn-siguiente').click();
  await expect(page.getByTestId('paso-actual')).toHaveText('Paso 4 de 4');
  return numero;
}

test.describe('Requirement · Fecha de expedición obligatoria', () => {
  test('@regresion CA-1 · el paso 4 pide la fecha sin proponerla y no crea la póliza sin ella', async ({ page }, testInfo) => {
    await entrarComo(page, 'tecnico');
    const numero = await hastaElPasoCuatro(page, await crearClientePorApi(page));

    const campo = page.getByTestId('campo-fecha_expedicion');
    await expect(campo).toHaveValue('');
    await expect(page.locator('label[for="fecha_expedicion"] .req')).toHaveText('*');
    await page.getByTestId('btn-confirmar-poliza').click();

    await expect(page.getByTestId('error-fecha_expedicion')).toHaveText(MENSAJE);
    await expect(page.getByTestId('paso-actual')).toHaveText('Paso 4 de 4');
    await page.screenshot({ path: testInfo.outputPath('hu-051-ca1-obligatoria.png'), fullPage: true });
    const { cuerpo: sinCrear } = await llamarApi<{ total: number }>(page, 'GET', `/polizas?q=${numero}`);
    expect(sinCrear.total).toBe(0);

    await campo.fill(masDias(-2));
    await page.getByTestId('btn-confirmar-poliza').click();
    await expect(page).toHaveURL(/\/polizas$/);
    const id = await idDePoliza(page, numero);
    const { cuerpo } = await llamarApi<DetalleApi>(page, 'GET', `/polizas/${id}`);
    expect(cuerpo.fecha_expedicion).toBe(masDias(-2));
  });

  test('@regresion CA-2 · el API rechaza la emisión sin fecha de expedición', async ({ page }) => {
    await entrarComo(page, 'tecnico');
    const datos = await datosEmision(page);

    const sinFecha = await llamarApi<{ campo: string; mensaje: string }>(page, 'POST', '/polizas', datos);

    expect(sinFecha.estado).toBe(422);
    expect(sinFecha.cuerpo).toMatchObject({ campo: 'fecha_expedicion', mensaje: MENSAJE });
    const { cuerpo } = await llamarApi<{ total: number }>(page, 'GET', `/polizas?q=${datos.numero}`);
    expect(cuerpo.total).toBe(0);
  });

  // Ajuste de AMER del 06-dic: la vigencia empieza el 30-nov y la póliza se expide el 5-dic.
  test('@regresion CA-3 · la expedición puede ser posterior al inicio', async ({ page }) => {
    await entrarComo(page, 'tecnico');
    const numero = await hastaElPasoCuatro(page, await crearClientePorApi(page), masDias(-5));

    await page.getByTestId('campo-fecha_expedicion').fill(masDias(0));
    await page.getByTestId('btn-confirmar-poliza').click();
    await expect(page).toHaveURL(/\/polizas$/);
    const { cuerpo: creada } = await llamarApi<DetalleApi>(page, 'GET', `/polizas/${await idDePoliza(page, numero)}`);
    expect(creada.fecha_expedicion).toBe(masDias(0));

    const posterior = await llamarApi<DetalleApi>(
      page,
      'POST',
      '/polizas',
      await datosEmision(page, { fecha_inicio: masDias(5), fecha_expedicion: masDias(6) }),
    );
    expect(posterior.estado).toBe(201);
    expect(posterior.cuerpo.fecha_expedicion).toBe(masDias(6));
  });
});

test.describe('Requirement · Renovación con datos heredados', () => {
  test('@regresion CA-4 · la renovación no hereda ni propone la expedición y la exige', async ({ page }, testInfo) => {
    await entrarComo(page, 'tecnico');
    const { estado, cuerpo: origen } = await llamarApi<DetalleApi>(
      page,
      'POST',
      '/polizas',
      await datosEmision(page, { fecha_inicio: masDias(-355), fecha_fin: masDias(10), fecha_expedicion: masDias(-360) }),
    );
    expect(estado).toBe(201);

    // Por el API: sin fecha → 422 y la anterior sigue vigente.
    const { cuerpo: propuesta } = await llamarApi<{ datos: Record<string, unknown> }>(page, 'GET', `/polizas/${origen.id}/renovacion`);
    expect(propuesta.datos).not.toHaveProperty('fecha_expedicion');
    const { cliente_nombre: _nombre, ...datos } = propuesta.datos;
    const sinFecha = await llamarApi<{ campo: string }>(page, 'POST', `/polizas/${origen.id}/renovar`, {
      ...datos,
      numero: numeroUnico('REN51'),
    });
    expect(sinFecha.estado).toBe(422);
    expect(sinFecha.cuerpo.campo).toBe('fecha_expedicion');

    // En el asistente: el paso 4 llega con la fecha vacía.
    await page.goto(`/polizas/${origen.id}/renovar`);
    await expect(page.getByTestId('renovacion-origen')).toContainText(origen.numero);
    const numero = numeroUnico('REN51');
    await page.getByTestId('campo-numero').fill(numero);
    await page.getByTestId('paso-4').click();
    await expect(page.getByTestId('campo-fecha_expedicion')).toHaveValue('');
    await page.getByTestId('btn-confirmar-poliza').click();
    await expect(page.getByTestId('error-fecha_expedicion')).toHaveText(MENSAJE);
    await page.screenshot({ path: testInfo.outputPath('hu-051-ca4-renovacion.png'), fullPage: true });

    await page.getByTestId('campo-fecha_expedicion').fill(masDias(0));
    await page.getByTestId('btn-confirmar-poliza').click();
    await expect(page.getByTestId('poliza-numero')).toHaveText(numero);
  });
});
