/**
 * HU-028 — Archivos adjuntos de la póliza.
 *
 * Un `test()` por cada `#### Scenario` de
 * `openspec/changes/archive/2026-11-27-hu-028-archivos/specs/archivos-poliza/spec.md`
 * (sincronizado en `openspec/specs/archivos-poliza/spec.md`).
 *
 * Los archivos son ficticios (`e2e/fixtures/`); el de más de 70 MB se genera en la carpeta de
 * resultados de la prueba y no se versiona.
 */

import { readFileSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { expect, test, type Page } from '@playwright/test';
import { entrarComo, llamarApi } from '../apoyo/catalogos';
import { abrirPestana, detallePorApi, emitirPolizaPropia } from '../apoyo/expediente';

const FIXTURES = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', 'fixtures');
const PDF = path.join(FIXTURES, 'poliza-ficticia.pdf');
const EXE = path.join(FIXTURES, 'programa-ficticio.exe');

type ArchivoApi = { id: number; nombre: string };

async function abrirArchivos(page: Page, id: number) {
  await page.goto(`/polizas/${id}`);
  await expect(page.getByTestId('poliza-numero')).toBeVisible();
  await abrirPestana(page, 'archivos');
}

/** Carga un archivo por el API (multipart) con la sesión de la página. */
async function cargarPorApi(page: Page, polizaId: number, ruta: string): Promise<ArchivoApi> {
  const respuesta = await page.request.post(`/api/polizas/${polizaId}/archivos`, {
    headers: { 'X-AMER-Solicitud': '1' },
    multipart: {
      archivo: { name: path.basename(ruta), mimeType: 'application/pdf', buffer: readFileSync(ruta) },
    },
  });
  expect(respuesta.status()).toBe(201);
  return (await respuesta.json()) as ArchivoApi;
}

test.describe('Requirement · Carga de archivo válido', () => {
  test('@regresion CA-1 · PDF o imagen dentro del límite', async ({ page }, testInfo) => {
    await entrarComo(page, 'tecnico');
    const poliza = await emitirPolizaPropia(page);
    await abrirArchivos(page, poliza.id);
    await expect(page.getByTestId('archivos-vacio')).toBeVisible();

    await page.getByTestId('archivo-carga').setInputFiles(PDF);

    const fila = page.getByTestId('archivo-fila');
    await expect(fila).toHaveCount(1);
    await expect(fila.getByTestId('archivo-nombre')).toHaveText('poliza-ficticia.pdf');
    await expect(fila.getByTestId('archivo-tamano')).toHaveText(/^\d+([,.]\d)? (B|KB)$/);
    await expect(fila.getByTestId('archivo-autor')).toHaveText('Sofía Téllez');
    await expect(fila.getByTestId('archivo-fecha')).not.toBeEmpty();
    await expect(page.getByTestId('tab-archivos')).toHaveText('Archivos1');
    await page.screenshot({ path: testInfo.outputPath('hu-028-ca1-carga.png'), fullPage: true });

    await abrirPestana(page, 'actividad');
    await expect(page.getByTestId('actividad-item').first()).toContainText('Cargó el archivo poliza-ficticia.pdf');
  });
});

test.describe('Requirement · Tipo no permitido', () => {
  test('@regresion CA-2 · archivo con extensión no admitida', async ({ page }, testInfo) => {
    await entrarComo(page, 'tecnico');
    const poliza = await emitirPolizaPropia(page);
    await abrirArchivos(page, poliza.id);

    await page.getByTestId('archivo-carga').setInputFiles(EXE);

    await expect(page.getByTestId('archivo-error')).toContainText('Los formatos válidos son PDF, JPG, PNG, DOCX o XLSX');
    await expect(page.getByTestId('archivos-vacio')).toBeVisible();
    await page.screenshot({ path: testInfo.outputPath('hu-028-ca2-tipo.png'), fullPage: true });

    // El backend también lo rechaza, aunque la pantalla se salte la validación.
    const respuesta = await page.request.post(`/api/polizas/${poliza.id}/archivos`, {
      headers: { 'X-AMER-Solicitud': '1' },
      multipart: { archivo: { name: 'disfrazado.pdf', mimeType: 'application/pdf', buffer: readFileSync(EXE) } },
    });
    expect(respuesta.status()).toBe(422);
    expect((await detallePorApi(page, poliza.id)).contadores.archivos).toBe(0);
  });
});

test.describe('Requirement · Tamaño máximo', () => {
  test('@regresion CA-3 · archivo que supera el límite', async ({ page }, testInfo) => {
    await entrarComo(page, 'tecnico');
    const poliza = await emitirPolizaPropia(page);
    const grande = testInfo.outputPath('grande.pdf');
    writeFileSync(grande, Buffer.concat([readFileSync(PDF), Buffer.alloc(70 * 1024 * 1024)]));
    await abrirArchivos(page, poliza.id);

    await page.getByTestId('archivo-carga').setInputFiles(grande);

    await expect(page.getByTestId('archivo-error')).toHaveText(/tamaño máximo de 70 MB/);
    await page.screenshot({ path: testInfo.outputPath('hu-028-ca3-tamano.png'), fullPage: true });
    const respuesta = await page.request.post(`/api/polizas/${poliza.id}/archivos`, {
      headers: { 'X-AMER-Solicitud': '1' },
      multipart: { archivo: { name: 'grande.pdf', mimeType: 'application/pdf', buffer: readFileSync(grande) } },
    });
    expect(respuesta.status()).toBe(422);
    expect(((await respuesta.json()) as { mensaje: string }).mensaje).toContain('70 MB');
  });
});

test.describe('Requirement · Descarga', () => {
  test('@regresion CA-4 · descarga del documento original', async ({ page }) => {
    await entrarComo(page, 'tecnico');
    const poliza = await emitirPolizaPropia(page);
    await cargarPorApi(page, poliza.id, PDF);
    // Otro perfil que ve la póliza (Cobros) descarga.
    await page.context().clearCookies();
    await entrarComo(page, 'cobros');
    await abrirArchivos(page, poliza.id);

    const [descarga] = await Promise.all([
      page.waitForEvent('download'),
      page.getByTestId('archivo-descargar').click(),
    ]);

    expect(descarga.suggestedFilename()).toBe('poliza-ficticia.pdf');
    const ruta = await descarga.path();
    expect(readFileSync(ruta).equals(readFileSync(PDF))).toBe(true);
  });
});

test.describe('Requirement · Eliminación sujeta a permiso', () => {
  test('@regresion CA-5 · usuario sin permiso intenta eliminar', async ({ page }, testInfo) => {
    await entrarComo(page, 'tecnico');
    const poliza = await emitirPolizaPropia(page);
    const archivo = await cargarPorApi(page, poliza.id, PDF);
    // HU-049: el asesor comercial sólo consulta el expediente (Cobros ya edita pólizas).
    await page.context().clearCookies();
    await entrarComo(page, 'asesor');
    await abrirArchivos(page, poliza.id);

    await expect(page.getByTestId('archivo-fila')).toHaveCount(1);
    await expect(page.getByTestId('archivo-eliminar')).toHaveCount(0);
    await expect(page.getByTestId('btn-cargar-archivo')).toHaveCount(0);
    await page.screenshot({ path: testInfo.outputPath('hu-028-ca5-asesor.png'), fullPage: true });
    const respuesta = await page.request.delete(`/api/archivos/${archivo.id}`, {
      headers: { 'X-AMER-Solicitud': '1' },
    });
    expect(respuesta.status()).toBe(403);

    // Quien sí puede (el Técnico) elimina: deja de listarse.
    await page.context().clearCookies();
    await entrarComo(page, 'tecnico');
    await abrirArchivos(page, poliza.id);
    await page.getByTestId('archivo-eliminar').click();
    await page.getByTestId('btn-confirmar-eliminar-archivo').click();
    await expect(page.getByTestId('archivos-vacio')).toBeVisible();
    await expect(page.getByTestId('tab-archivos')).toHaveText('Archivos0');
    const { cuerpo } = await llamarApi<ArchivoApi[]>(page, 'GET', `/polizas/${poliza.id}/archivos`);
    expect(cuerpo).toEqual([]);
  });
});
