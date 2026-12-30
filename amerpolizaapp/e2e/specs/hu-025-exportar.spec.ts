/**
 * HU-025 — Exportar listados.
 *
 * Un `test()` por cada `#### Scenario` de
 * `openspec/changes/hu-025-exportar/specs/exportaciones/spec.md` verificable en pantalla. La
 * descarga se espera con `page.waitForEvent('download')`; el contenido se revisa leyendo el CSV
 * descargado (el XLSX se valida en pytest). RN-2 (más de 5 000 registros) se cubre en pytest.
 */

import { readFile } from 'node:fs/promises';
import { expect, test, type Page } from '@playwright/test';
import { entrarComo } from '../apoyo/catalogos';
import { descargarDesdeDialogo, hoyEnColombia, leerCsv } from '../apoyo/exportar';
import { listarPolizasPorApi } from '../apoyo/polizas';
import { enLaBaseDePruebas } from '../apoyo/sesion';
import { elegirEnFiltro } from '../apoyo/filtros';

async function abrir(page: Page, cuenta: 'administradora' | 'asesor', ruta: string) {
  await entrarComo(page, cuenta);
  await page.goto(ruta);
  await expect(page.getByTestId(ruta.startsWith('/clientes') ? 'cliente-fila' : 'poliza-fila').first()).toBeVisible();
}

test.describe('Requirement · Exportación del listado filtrado', () => {
  test('@regresion CA-1 · filtros activos', async ({ page }, testInfo) => {
    await abrir(page, 'asesor', '/polizas?estado=por_vencer');
    const api = await listarPolizasPorApi(page, '?estado=por_vencer&tam=100');

    await page.getByTestId('btn-exportar').click();
    await expect(page.getByTestId('exportar-alcance')).toContainText(`${api.total}`);
    await expect(page.getByTestId('exportar-alcance')).toContainText('del filtro actual');
    await page.screenshot({ path: testInfo.outputPath('hu-025-ca1-dialogo.png'), fullPage: true });
    const descarga = await descargarDesdeDialogo(page, 'csv');

    const [encabezado, ...filas] = await leerCsv(descarga);
    expect(encabezado.slice(0, 3)).toEqual(['Nº de póliza', 'Tipo de registro', 'Riesgo']);
    expect(filas.map((f) => f[0]).sort()).toEqual(api.resultados.map((p) => p.numero).sort());
    expect(filas.every((f) => f[encabezado.indexOf('Estado de la póliza')] === 'Por vencer')).toBe(true);
  });
});

test.describe('Requirement · Exportación de la selección', () => {
  test('@regresion CA-2 · registros seleccionados', async ({ page }) => {
    await abrir(page, 'asesor', '/polizas');
    const casillas = page.getByTestId('poliza-casilla');
    await casillas.nth(0).check();
    await casillas.nth(1).check();
    const numeros = [
      await page.getByTestId('poliza-numero').nth(0).innerText(),
      await page.getByTestId('poliza-numero').nth(1).innerText(),
    ];

    await page.getByTestId('bulk-accion-exportar').click();
    await expect(page.getByTestId('exportar-alcance')).toHaveText('Se exportarán las 2 pólizas seleccionadas.');
    const descarga = await descargarDesdeDialogo(page, 'csv');

    const [, ...filas] = await leerCsv(descarga);
    expect(filas.map((f) => f[0]).sort()).toEqual(numeros.sort());
  });
});

test.describe('Requirement · Nombre del archivo', () => {
  test('@regresion CA-3 · descarga con módulo y fecha', async ({ page }) => {
    await abrir(page, 'asesor', '/polizas');
    await page.getByTestId('btn-exportar').click();
    const descarga = await descargarDesdeDialogo(page, 'xlsx');
    expect(descarga.suggestedFilename()).toBe(`polizas-${hoyEnColombia()}.xlsx`);

    await page.goto('/clientes');
    await expect(page.getByTestId('cliente-fila').first()).toBeVisible();
    await page.getByTestId('btn-exportar').click();
    const deClientes = await descargarDesdeDialogo(page, 'csv');
    expect(deClientes.suggestedFilename()).toBe(`clientes-${hoyEnColombia()}.csv`);
  });
});

test.describe('Requirement · Columnas sensibles según rol', () => {
  test('@regresion CA-4 · usuario sin permiso sobre comisiones', async ({ page, browser }) => {
    await abrir(page, 'asesor', '/polizas');
    await page.getByTestId('btn-exportar').click();
    const [encabezadoAsesor] = await leerCsv(await descargarDesdeDialogo(page, 'csv'));
    expect(encabezadoAsesor).not.toContain('% comisión');
    expect(encabezadoAsesor).not.toContain('Comisión');

    const contexto = await browser.newContext();
    try {
      const admin = await contexto.newPage();
      await abrir(admin, 'administradora', '/polizas');
      await admin.getByTestId('btn-exportar').click();
      const [encabezadoAdmin] = await leerCsv(await descargarDesdeDialogo(admin, 'csv'));
      expect(encabezadoAdmin.slice(-2)).toEqual(['% comisión', 'Comisión']);
    } finally {
      await contexto.close();
    }
  });
});

test.describe('Requirement · Exportación vacía', () => {
  test('@regresion CA-5 · ningún registro que exportar', async ({ page }, testInfo) => {
    await abrir(page, 'asesor', '/polizas');
    await page.getByTestId('chip-nueva').click();
    await elegirEnFiltro(page, 'poliza-filtro-ramo', ['Vida · Vida Grupo']);
    await expect(page.getByTestId('polizas-vacio')).toBeVisible();

    let descargas = 0;
    page.on('download', () => descargas++);
    await page.getByTestId('btn-exportar').click();

    await expect(page.getByTestId('exportar-aviso')).toHaveText('No hay registros para exportar');
    await expect(page.getByTestId('btn-descargar')).toHaveCount(0);
    await page.screenshot({ path: testInfo.outputPath('hu-025-ca5-vacia.png'), fullPage: true });
    expect(descargas).toBe(0);
  });
});

test.describe('Requirement · Formatos de archivo', () => {
  test('RN-1 · descarga en CSV UTF-8 separado por comas', async ({ page }) => {
    await abrir(page, 'asesor', '/clientes');
    await page.getByTestId('btn-exportar').click();
    const descarga = await descargarDesdeDialogo(page, 'csv');
    const crudo = await readFile(await descarga.path());
    expect([...crudo.subarray(0, 3)]).toEqual([0xef, 0xbb, 0xbf]);
    const [encabezado] = await leerCsv(descarga);
    expect(encabezado).toEqual(['Cliente', 'Tipo', 'Tipo de documento', 'Documento', 'Teléfono', 'Correo', 'Ciudad', 'Pólizas', 'Estado', 'Fecha de alta']);
  });
});

test.describe('Requirement · Auditoría de exportaciones', () => {
  test('RN-3 · registro de una exportación', async ({ page }) => {
    await abrir(page, 'asesor', '/polizas?estado=vencida');
    await page.getByTestId('btn-exportar').click();
    await descargarDesdeDialogo(page, 'xlsx');

    const evento = enLaBaseDePruebas(
      'import json;' +
        'from apps.core.models import Bitacora;' +
        'e = Bitacora.objects.filter(accion="exportar").order_by("-id").first();' +
        'print(json.dumps({"usuario": e.usuario.correo, "datos": e.datos}))',
    );
    const { usuario, datos } = JSON.parse(evento);
    expect(usuario).toBe('carlos.rincon@amerseguros.com');
    expect(datos.modulo).toBe('polizas');
    expect(datos.formato).toBe('xlsx');
    // HU-047: los filtros viajan como listas, igual que en el listado.
    expect(datos.filtros).toEqual({ estado: ['vencida'] });
    expect(datos.registros).toBeGreaterThan(0);
  });
});
