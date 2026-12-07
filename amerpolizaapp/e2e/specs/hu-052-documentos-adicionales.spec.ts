/**
 * HU-052 — Documentos adicionales con nombre (asistente y pestaña Archivos).
 *
 * Un `test()` por cada `#### Scenario` de
 * `openspec/changes/archive/2026-12-02-hu-052-documentos-adicionales-con-nombre/specs/` (sincronizados
 * en `openspec/specs/archivos-poliza` y `openspec/specs/documentos-obligatorios`).
 *
 * Usa la semilla: la 994-0024-14 es de Berkley · Cumplimiento, una línea sin documentos
 * obligatorios. Clientes, pólizas y archivos (PDF ficticio de `e2e/fixtures/`) son propios.
 */

import { expect, test, type Page } from '@playwright/test';
import { entrarComo, llamarApi } from '../apoyo/catalogos';
import { pdfComo } from '../apoyo/documentos';
import { abrirPestana, emitirPolizaPropia, masDias } from '../apoyo/expediente';
import { crearClientePorApi, idDePoliza, numeroUnico } from '../apoyo/polizas';

const CABECERAS = { 'X-AMER-Solicitud': '1' };

type ArchivoApi = { id: number; nombre: string; descripcion: string | null; tipo_documento: string | null };

async function abrirArchivos(page: Page, id: number) {
  await page.goto(`/polizas/${id}`);
  await expect(page.getByTestId('poliza-numero')).toBeVisible();
  await abrirPestana(page, 'archivos');
}

async function archivosDe(page: Page, polizaId: number): Promise<ArchivoApi[]> {
  const { cuerpo } = await llamarApi<ArchivoApi[]>(page, 'GET', `/polizas/${polizaId}/archivos`);
  return cuerpo;
}

/** Del paso 1 al 4 con una póliza de Cumplimiento (sin documentos obligatorios); devuelve el número. */
async function hastaElPasoCuatro(page: Page): Promise<string> {
  const { cuerpo } = await llamarApi<{ aseguradora_id: number; ramo_id: number }>(
    page,
    'GET',
    `/polizas/${await idDePoliza(page, '994-0024-14')}`,
  );
  const clienteId = await crearClientePorApi(page);
  await page.request.delete('/api/polizas/borrador', { headers: CABECERAS });
  await page.goto(`/polizas/nueva?cliente=${clienteId}`);
  await expect(page.getByTestId('campo-cliente_id')).toHaveValue(/^Tomador E2E/);
  const numero = numeroUnico('DOC52');
  await page.getByTestId('campo-numero').fill(numero);
  await page.getByTestId('campo-aseguradora_id').selectOption(String(cuerpo.aseguradora_id));
  await page.getByTestId('campo-ramo_id').selectOption(String(cuerpo.ramo_id));
  await page.getByTestId('btn-siguiente').click();
  await expect(page.getByTestId('paso-actual')).toHaveText('Paso 2 de 4');
  await page.getByTestId('campo-fecha_inicio').fill(masDias(0));
  await page.getByTestId('campo-fecha_fin').fill(masDias(365));
  await page.getByTestId('campo-riesgo').fill('Contrato ficticio HU-052');
  await page.getByTestId('btn-siguiente').click();
  await expect(page.getByTestId('paso-actual')).toHaveText('Paso 3 de 4');
  await page.getByTestId('campo-prima_neta').fill('1000000');
  await page.getByTestId('btn-siguiente').click();
  await expect(page.getByTestId('paso-actual')).toHaveText('Paso 4 de 4');
  await page.getByTestId('campo-fecha_expedicion').fill(masDias(0));
  return numero;
}

test.describe('Requirement · Nombre del documento del archivo de la póliza', () => {
  test('@regresion CA-3 · carga de un documento «Otro» con su nombre', async ({ page }, testInfo) => {
    await entrarComo(page, 'tecnico');
    const poliza = await emitirPolizaPropia(page);
    await abrirArchivos(page, poliza.id);

    await page.getByTestId('archivo-tipo').selectOption('otro');
    await page.getByTestId('archivo-descripcion').fill('Cámara de comercio');
    await page.getByTestId('archivo-carga').setInputFiles(pdfComo('scan001.pdf'));

    const fila = page.getByTestId('archivo-fila');
    await expect(fila).toHaveCount(1);
    await expect(fila.getByTestId('archivo-nombre')).toHaveText('Cámara de comercio');
    await expect(fila.getByTestId('archivo-original')).toContainText('scan001.pdf');
    await expect(fila.getByTestId('archivo-tipo-documento')).toHaveText('Otro');
    await expect(fila.getByTestId('archivo-descargar')).toHaveAttribute('download', 'Cámara de comercio.pdf');
    await page.screenshot({ path: testInfo.outputPath('hu-052-ca3-archivo-con-nombre.png'), fullPage: true });

    const [archivo] = await archivosDe(page, poliza.id);
    const descarga = await page.request.get(`/api/archivos/${archivo.id}/descarga`);
    expect(descarga.status()).toBe(200);
    expect(descarga.headers()['content-disposition']).toContain('C%C3%A1mara%20de%20comercio.pdf');
  });

  test('@regresion CA-3 · «Otro» sin nombre no se carga', async ({ page }) => {
    await entrarComo(page, 'tecnico');
    const poliza = await emitirPolizaPropia(page);
    await abrirArchivos(page, poliza.id);

    await page.getByTestId('archivo-tipo').selectOption('otro');
    await page.getByTestId('archivo-carga').setInputFiles(pdfComo('scan002.pdf'));

    await expect(page.getByTestId('archivo-error')).toContainText('Escribe el nombre del documento');
    await expect(page.getByTestId('archivos-vacio')).toBeVisible();
    const respuesta = await page.request.post(`/api/polizas/${poliza.id}/archivos`, {
      headers: CABECERAS,
      multipart: { archivo: pdfComo('scan002.pdf'), tipo_documento: 'otro' },
    });
    expect(respuesta.status()).toBe(422);
    expect((await respuesta.json()).campo).toBe('descripcion');
  });

  test('@regresion CA-4 · cambiar el nombre de un archivo cargado', async ({ page }, testInfo) => {
    await entrarComo(page, 'tecnico');
    const poliza = await emitirPolizaPropia(page);
    const carga = await page.request.post(`/api/polizas/${poliza.id}/archivos`, {
      headers: CABECERAS,
      multipart: { archivo: pdfComo('IMG_2041.pdf') },
    });
    expect(carga.status()).toBe(201);
    await abrirArchivos(page, poliza.id);
    await expect(page.getByTestId('archivo-nombre')).toHaveText('IMG_2041.pdf');

    await page.getByTestId('archivo-renombrar').click();
    await page.getByTestId('archivo-descripcion-editar').fill('Pagaré');
    await page.getByTestId('btn-guardar-descripcion').click();

    await expect(page.getByTestId('archivo-nombre')).toHaveText('Pagaré');
    await expect(page.getByTestId('archivo-original')).toContainText('IMG_2041.pdf');
    await page.screenshot({ path: testInfo.outputPath('hu-052-ca4-renombrar.png'), fullPage: true });
    await abrirPestana(page, 'bitacora');
    await expect(page.getByTestId('historial-cambio').first()).toContainText('nombre del documento');
    await expect(page.getByTestId('historial-cambio').first()).toContainText('Pagaré');
  });
});

test.describe('Requirement · Otros documentos con nombre al emitir', () => {
  test('@regresion CA-1 · varios documentos adicionales con nombre', async ({ page }, testInfo) => {
    await entrarComo(page, 'tecnico');
    const numero = await hastaElPasoCuatro(page);

    await page.getByTestId('otro-documento-archivo').setInputFiles(pdfComo('scan-camara.pdf'));
    await page.getByTestId('otro-documento-archivo').setInputFiles(pdfComo('scan-pagare.pdf'));
    await page.getByTestId('otro-documento-archivo').setInputFiles(pdfComo('sobra.pdf'));
    const nombres = page.getByTestId('otro-documento-nombre');
    await expect(nombres).toHaveCount(3);
    await nombres.nth(0).fill('Cámara de comercio');
    await nombres.nth(1).fill('Pagaré');
    await page.getByTestId('otro-documento-quitar').nth(2).click();
    await expect(nombres).toHaveCount(2);
    await page.screenshot({ path: testInfo.outputPath('hu-052-ca1-paso4.png'), fullPage: true });
    await page.getByTestId('btn-confirmar-poliza').click();

    await expect(page).toHaveURL(/\/polizas$/);
    const id = await idDePoliza(page, numero);
    const archivos = await archivosDe(page, id);
    expect(archivos.map((a) => [a.descripcion, a.nombre, a.tipo_documento]).sort()).toEqual([
      ['Cámara de comercio', 'scan-camara.pdf', 'otro'],
      ['Pagaré', 'scan-pagare.pdf', 'otro'],
    ]);
    await abrirArchivos(page, id);
    // Se cargan en la misma transacción: se comprueba el conjunto, no el orden.
    await expect(page.getByTestId('archivo-nombre')).toHaveCount(2);
    const textos = (await page.getByTestId('archivo-nombre').allTextContents()).sort();
    expect(textos).toEqual(['Cámara de comercio', 'Pagaré']);
  });

  test('@regresion CA-2 · documento adicional sin nombre', async ({ page }) => {
    await entrarComo(page, 'tecnico');
    const numero = await hastaElPasoCuatro(page);

    await page.getByTestId('otro-documento-archivo').setInputFiles(pdfComo('factura.pdf'));
    await page.getByTestId('btn-confirmar-poliza').click();

    await expect(page.getByTestId('error-otro-documento-fila')).toContainText('Escribe el nombre del documento');
    await expect(page.getByTestId('paso-actual')).toHaveText('Paso 4 de 4');
    const { cuerpo } = await llamarApi<{ total: number }>(page, 'GET', `/polizas?q=${numero}`);
    expect(cuerpo.total).toBe(0);
  });
});
