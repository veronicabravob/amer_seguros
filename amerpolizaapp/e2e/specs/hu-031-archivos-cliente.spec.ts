/**
 * HU-031 — Archivos del cliente.
 *
 * Un `test()` por cada `#### Scenario` de
 * `openspec/changes/archive/2026-11-28-hu-031-archivos-cliente/specs/archivos-cliente/spec.md`
 * (sincronizado en `openspec/specs/archivos-cliente/spec.md`).
 *
 * Los archivos son ficticios (`e2e/fixtures/`); el de más de 70 MB se genera en la carpeta de
 * resultados de la prueba y no se versiona. La cuenta de Recepción sembrada está inactiva
 * (HU-001), así que la prueba de Recepción crea la suya.
 */

import { readFileSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { expect, test, type Browser, type Page } from '@playwright/test';
import { entrarComo, llamarApi } from '../apoyo/catalogos';
import { URL_BASE } from '../apoyo/entorno';
import { crearClientePorApi } from '../apoyo/polizas';
import { CUENTAS, ingresar } from '../apoyo/sesion';

const FIXTURES = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', 'fixtures');
const PDF = path.join(FIXTURES, 'poliza-ficticia.pdf');
const EXE = path.join(FIXTURES, 'programa-ficticio.exe');
const CABECERAS = { 'X-AMER-Solicitud': '1' };

type ArchivoApi = { id: number; nombre: string; tipo_documento: string | null };

const sufijo = () => `${Date.now().toString(36)}${Math.floor(Math.random() * 1e4)}`;
const seccion = (page: Page) => page.getByTestId('cliente-archivos');

async function abrirFicha(page: Page, id: number) {
  await page.goto(`/clientes/${id}`);
  await expect(page.getByTestId('ficha-nombre')).toBeVisible();
  await expect(seccion(page)).toBeVisible();
}

/** Carga un archivo por el API (multipart) con la sesión de la página. */
async function cargarPorApi(page: Page, clienteId: number, ruta: string, tipo?: string): Promise<ArchivoApi> {
  const respuesta = await page.request.post(`/api/clientes/${clienteId}/archivos`, {
    headers: CABECERAS,
    multipart: {
      archivo: { name: path.basename(ruta), mimeType: 'application/pdf', buffer: readFileSync(ruta) },
      ...(tipo ? { tipo_documento: tipo } : {}),
    },
  });
  expect(respuesta.status()).toBe(201);
  return (await respuesta.json()) as ArchivoApi;
}

/** Crea una cuenta de Recepción activa con la sesión de la administradora, en otro contexto. */
async function crearRecepcion(browser: Browser): Promise<{ correo: string; clave: string }> {
  const clave = 'Clave2026segura';
  const contexto = await browser.newContext({ baseURL: URL_BASE });
  try {
    const pagina = await contexto.newPage();
    await entrarComo(pagina, 'administradora');
    const sedes = (await (await pagina.request.get('/api/sedes')).json()) as { id: number }[];
    const s = sufijo();
    const correo = `recepcion.archivos.${s}@amerseguros.com`;
    const alta = await pagina.request.post('/api/usuarios', {
      headers: CABECERAS,
      data: {
        nombre: `Recepción Archivos ${s}`,
        correo,
        nombre_usuario: `recepcion.archivos.${s}`,
        rol: 'Recepción',
        sede_id: sedes[0].id,
        password: clave,
        password_confirmacion: clave,
      },
    });
    expect(alta.status()).toBe(201);
    return { correo, clave };
  } finally {
    await contexto.close();
  }
}

test.describe('Requirement · Carga de archivo del cliente', () => {
  test('@regresion CA-1 · PDF o imagen dentro del límite en la ficha', async ({ page }, testInfo) => {
    await entrarComo(page, 'asesor');
    const clienteId = await crearClientePorApi(page);
    await abrirFicha(page, clienteId);
    await expect(seccion(page).getByTestId('archivos-vacio')).toBeVisible();
    await expect(seccion(page).getByTestId('archivos-contador')).toHaveText('0');

    await seccion(page).getByTestId('archivo-carga').setInputFiles(PDF);

    const fila = seccion(page).getByTestId('archivo-fila');
    await expect(fila).toHaveCount(1);
    await expect(fila.getByTestId('archivo-nombre')).toHaveText('poliza-ficticia.pdf');
    await expect(fila.getByTestId('archivo-tamano')).toHaveText(/^\d+([,.]\d)? (B|KB)$/);
    await expect(fila.getByTestId('archivo-autor')).toHaveText(CUENTAS.asesor.nombre);
    await expect(fila.getByTestId('archivo-fecha')).not.toBeEmpty();
    await expect(seccion(page).getByTestId('archivos-contador')).toHaveText('1');
    await expect(page.getByTestId('actividad-item').first()).toContainText('Cargó el archivo poliza-ficticia.pdf');
    await seccion(page).scrollIntoViewIfNeeded();
    await page.screenshot({ path: testInfo.outputPath('hu-031-ca1-carga.png'), fullPage: true });
  });
});

test.describe('Requirement · Tipo no permitido en archivos del cliente', () => {
  test('@regresion CA-2 · archivo con extensión no admitida en la ficha', async ({ page }, testInfo) => {
    await entrarComo(page, 'asesor');
    const clienteId = await crearClientePorApi(page);
    await abrirFicha(page, clienteId);

    await seccion(page).getByTestId('archivo-carga').setInputFiles(EXE);

    await expect(seccion(page).getByTestId('archivo-error')).toContainText('Los formatos válidos son PDF, JPG, PNG, DOCX o XLSX');
    await expect(seccion(page).getByTestId('archivos-vacio')).toBeVisible();
    await seccion(page).scrollIntoViewIfNeeded();
    await page.screenshot({ path: testInfo.outputPath('hu-031-ca2-tipo.png'), fullPage: true });

    // El backend también lo rechaza, aunque la pantalla se salte la validación.
    const respuesta = await page.request.post(`/api/clientes/${clienteId}/archivos`, {
      headers: CABECERAS,
      multipart: { archivo: { name: 'disfrazado.pdf', mimeType: 'application/pdf', buffer: readFileSync(EXE) } },
    });
    expect(respuesta.status()).toBe(422);
    const { cuerpo } = await llamarApi<ArchivoApi[]>(page, 'GET', `/clientes/${clienteId}/archivos`);
    expect(cuerpo).toEqual([]);
  });
});

test.describe('Requirement · Tamaño máximo de archivos del cliente', () => {
  test('@regresion CA-3 · archivo del cliente que supera el límite', async ({ page }, testInfo) => {
    await entrarComo(page, 'asesor');
    const clienteId = await crearClientePorApi(page);
    const grande = testInfo.outputPath('grande.pdf');
    writeFileSync(grande, Buffer.concat([readFileSync(PDF), Buffer.alloc(70 * 1024 * 1024)]));
    await abrirFicha(page, clienteId);

    await seccion(page).getByTestId('archivo-carga').setInputFiles(grande);

    await expect(seccion(page).getByTestId('archivo-error')).toHaveText(/tamaño máximo de 70 MB/);
    await seccion(page).scrollIntoViewIfNeeded();
    await page.screenshot({ path: testInfo.outputPath('hu-031-ca3-tamano.png'), fullPage: true });
    const respuesta = await page.request.post(`/api/clientes/${clienteId}/archivos`, {
      headers: CABECERAS,
      multipart: { archivo: { name: 'grande.pdf', mimeType: 'application/pdf', buffer: readFileSync(grande) } },
    });
    expect(respuesta.status()).toBe(422);
    expect(((await respuesta.json()) as { mensaje: string }).mensaje).toContain('70 MB');
  });
});

test.describe('Requirement · Descarga de archivos del cliente', () => {
  test('@regresion CA-4 · descarga del documento original del cliente', async ({ page }) => {
    await entrarComo(page, 'asesor');
    const clienteId = await crearClientePorApi(page);
    await cargarPorApi(page, clienteId, PDF);
    // Otro perfil que ve clientes (Cobros) descarga.
    await page.context().clearCookies();
    await entrarComo(page, 'cobros');
    await abrirFicha(page, clienteId);

    const [descarga] = await Promise.all([
      page.waitForEvent('download'),
      seccion(page).getByTestId('archivo-descargar').click(),
    ]);

    expect(descarga.suggestedFilename()).toBe('poliza-ficticia.pdf');
    expect(readFileSync(await descarga.path()).equals(readFileSync(PDF))).toBe(true);
  });
});

test.describe('Requirement · Eliminación de archivos del cliente sujeta a permiso', () => {
  test('@regresion CA-5 · Recepción intenta eliminar', async ({ page, browser }, testInfo) => {
    const recepcion = await crearRecepcion(browser);
    await entrarComo(page, 'asesor');
    const clienteId = await crearClientePorApi(page);
    const archivo = await cargarPorApi(page, clienteId, PDF, 'cedula');
    await page.context().clearCookies();
    await page.goto('/login');
    await ingresar(page, recepcion.correo, recepcion.clave);
    await expect(page).toHaveURL(/\/dashboard$/);
    await abrirFicha(page, clienteId);

    await expect(seccion(page).getByTestId('archivo-fila')).toHaveCount(1);
    await expect(seccion(page).getByTestId('archivo-descargar')).toHaveCount(1);
    await expect(seccion(page).getByTestId('archivo-eliminar')).toHaveCount(0);
    await expect(seccion(page).getByTestId('btn-cargar-archivo')).toHaveCount(0);
    await seccion(page).scrollIntoViewIfNeeded();
    await page.screenshot({ path: testInfo.outputPath('hu-031-ca5-recepcion.png'), fullPage: true });

    const borrar = await page.request.delete(`/api/clientes/${clienteId}/archivos/${archivo.id}`, {
      headers: CABECERAS,
    });
    expect(borrar.status()).toBe(403);
    const subir = await page.request.post(`/api/clientes/${clienteId}/archivos`, {
      headers: CABECERAS,
      multipart: { archivo: { name: 'otro.pdf', mimeType: 'application/pdf', buffer: readFileSync(PDF) } },
    });
    expect(subir.status()).toBe(403);
  });

  test('@regresion CA-5 · el asesor elimina un archivo del cliente', async ({ page }, testInfo) => {
    await entrarComo(page, 'asesor');
    const clienteId = await crearClientePorApi(page);
    await cargarPorApi(page, clienteId, PDF);
    await abrirFicha(page, clienteId);
    await expect(seccion(page).getByTestId('archivos-contador')).toHaveText('1');

    await seccion(page).getByTestId('archivo-eliminar').click();
    await page.getByTestId('btn-confirmar-eliminar-archivo').click();

    await expect(seccion(page).getByTestId('archivos-vacio')).toBeVisible();
    await expect(seccion(page).getByTestId('archivos-contador')).toHaveText('0');
    await expect(page.getByTestId('actividad-item').first()).toContainText('Eliminó el archivo poliza-ficticia.pdf');
    await seccion(page).scrollIntoViewIfNeeded();
    await page.screenshot({ path: testInfo.outputPath('hu-031-ca5-eliminar.png'), fullPage: true });
  });
});

test.describe('Requirement · Tipo de documento opcional', () => {
  test('@regresion CA-6 · carga con tipo de documento', async ({ page }, testInfo) => {
    await entrarComo(page, 'asesor');
    const clienteId = await crearClientePorApi(page);
    await abrirFicha(page, clienteId);

    await seccion(page).getByTestId('archivo-tipo').selectOption({ label: 'RUT' });
    await seccion(page).getByTestId('archivo-carga').setInputFiles(PDF);

    const fila = seccion(page).getByTestId('archivo-fila');
    await expect(fila).toHaveCount(1);
    await expect(fila.getByTestId('archivo-tipo-documento')).toHaveText('RUT');
    await seccion(page).scrollIntoViewIfNeeded();
    await page.screenshot({ path: testInfo.outputPath('hu-031-ca6-tipo.png'), fullPage: true });
    const { cuerpo } = await llamarApi<ArchivoApi[]>(page, 'GET', `/clientes/${clienteId}/archivos`);
    expect(cuerpo[0].tipo_documento).toBe('rut');
  });
});
