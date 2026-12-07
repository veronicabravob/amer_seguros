/**
 * HU-030 — Siniestros e historial de la póliza.
 *
 * Un `test()` por cada `#### Scenario` de
 * `openspec/changes/archive/2026-11-27-hu-030-siniestros-historial/specs/siniestros/spec.md` y
 * `specs/historial-poliza/spec.md` (sincronizados en `openspec/specs/`).
 */

import { readFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { expect, test, type Page } from '@playwright/test';
import { entrarComo, llamarApi } from '../apoyo/catalogos';
import { abrirPestana, detallePorApi, emitirPolizaPropia, masDias } from '../apoyo/expediente';
import { numeroUnico } from '../apoyo/polizas';

const PDF = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', 'fixtures', 'poliza-ficticia.pdf');

type EstadoApi = { id: number; nombre: string; color: string };

async function abrirSiniestros(page: Page, id: number) {
  await page.goto(`/polizas/${id}`);
  await expect(page.getByTestId('poliza-numero')).toBeVisible();
  await abrirPestana(page, 'siniestros');
}

async function llenarSiniestro(page: Page, fecha: string, descripcion: string, valor: string) {
  await page.getByTestId('btn-registrar-siniestro').click();
  await page.getByTestId('siniestro-fecha').fill(fecha);
  await page.getByTestId('siniestro-descripcion').fill(descripcion);
  await page.getByTestId('siniestro-valor').fill(valor);
  await page.getByTestId('btn-guardar-siniestro').click();
}

async function estados(page: Page): Promise<EstadoApi[]> {
  const { cuerpo } = await llamarApi<EstadoApi[]>(page, 'GET', '/parametros/estados-siniestro?activo=true');
  return cuerpo;
}

test.describe('Requirement · Registro de siniestro', () => {
  test('@regresion CA-1 · siniestro con fecha, descripción y valor reclamado', async ({ page }, testInfo) => {
    await entrarComo(page, 'tecnico');
    const poliza = await emitirPolizaPropia(page);
    await abrirSiniestros(page, poliza.id);
    await expect(page.getByTestId('siniestros-vacio')).toBeVisible();

    await llenarSiniestro(page, masDias(-2), 'Choque en la autopista', '3.500.000');

    const fila = page.getByTestId('siniestro-fila');
    await expect(fila).toHaveCount(1);
    await expect(fila.getByTestId('siniestro-estado')).toHaveText('Solicitado');
    await expect(fila).toContainText('Choque en la autopista');
    await expect(fila).toContainText('$ 3.500.000');
    await expect(page.getByTestId('tab-siniestros')).toHaveText('Siniestros1');
    await page.screenshot({ path: testInfo.outputPath('hu-030-ca1-siniestro.png'), fullPage: true });
  });
});

test.describe('Requirement · Cambio de estado', () => {
  test('@regresion CA-2 · estado nuevo con autor, fecha y color del catálogo', async ({ page }, testInfo) => {
    await entrarComo(page, 'tecnico');
    const poliza = await emitirPolizaPropia(page);
    await abrirSiniestros(page, poliza.id);
    await llenarSiniestro(page, masDias(-1), 'Hurto parcial', '900.000');
    const enProceso = (await estados(page)).find((e) => e.nombre === 'En proceso')!;

    await page.getByTestId('siniestro-cambiar-estado').selectOption({ label: 'En proceso' });

    const etiqueta = page.getByTestId('siniestro-estado');
    await expect(etiqueta).toHaveText('En proceso');
    await expect(etiqueta).toHaveAttribute('data-color', enProceso.color);
    const [r, g, b] = [1, 3, 5].map((i) => parseInt(enProceso.color.slice(i, i + 2), 16));
    await expect(etiqueta).toHaveCSS('color', `rgb(${r}, ${g}, ${b})`);
    await expect(page.getByTestId('siniestro-ultimo-cambio')).toContainText('Sofía Téllez');
    await expect(page.getByTestId('siniestro-ultimo-cambio')).toContainText(/ahora|hace/i);
    await page.screenshot({ path: testInfo.outputPath('hu-030-ca2-estado.png'), fullPage: true });
  });
});

test.describe('Requirement · Ocurrencia fuera de la vigencia', () => {
  test('@regresion CA-3 · fecha fuera del periodo con confirmación explícita', async ({ page }, testInfo) => {
    await entrarComo(page, 'tecnico');
    const poliza = await emitirPolizaPropia(page);
    await abrirSiniestros(page, poliza.id);

    await llenarSiniestro(page, masDias(-60), 'Daño anterior a la vigencia', '1.000.000');

    await expect(page.getByTestId('siniestro-advertencia')).toContainText('fuera de la vigencia');
    await page.screenshot({ path: testInfo.outputPath('hu-030-ca3-advertencia.png'), fullPage: true });
    expect((await detallePorApi(page, poliza.id)).contadores.siniestros).toBe(0);

    await page.getByTestId('btn-confirmar-siniestro').click();
    await expect(page.getByTestId('siniestro-fila')).toHaveCount(1);
    await expect(page.getByTestId('siniestro-fuera-vigencia')).toHaveText('Fuera de la vigencia');
  });
});

test.describe('Requirement · Historial completo', () => {
  test('@regresion CA-4 · pestaña Historial con todos los tipos de evento', async ({ page }, testInfo) => {
    // La administradora puede editar la póliza y registrar cobros.
    await entrarComo(page, 'administradora');
    const poliza = await emitirPolizaPropia(page);
    const base = `/polizas/${poliza.id}`;
    const { cuerpo: motivos } = await llamarApi<{ id: number }[]>(page, 'GET', '/parametros/motivos?accion=anexo');
    expect((await llamarApi(page, 'POST', `${base}/anexos`, { motivo_id: motivos[0].id, fecha_inicio: masDias(0), fecha_expedicion: masDias(0), descripcion: 'Anexo del historial', prima_neta: '100000' })).estado).toBe(201);
    const carga = await page.request.post(`/api${base}/archivos`, {
      headers: { 'X-AMER-Solicitud': '1' },
      multipart: { archivo: { name: 'poliza-ficticia.pdf', mimeType: 'application/pdf', buffer: readFileSync(PDF) } },
    });
    expect(carga.status()).toBe(201);
    expect((await llamarApi(page, 'POST', `${base}/cobros`, { canal: 'llamada', resultado: 'volver_a_llamar', observacion: 'Gestión del historial' })).estado).toBe(201);
    expect((await llamarApi(page, 'POST', `${base}/siniestros`, { fecha_ocurrencia: masDias(-1), descripcion: 'Siniestro del historial', valor_reclamado: '500000' })).estado).toBe(201);
    const { cuerpo: propuesta } = await llamarApi<{ datos: Record<string, unknown> }>(page, 'GET', `${base}/renovacion`);
    const { cliente_nombre: _n, ...datosRenovacion } = propuesta.datos;
    const numeroRenovacion = numeroUnico('REN');
    expect((await llamarApi(page, 'POST', `${base}/renovar`, { ...datosRenovacion, numero: numeroRenovacion, fecha_expedicion: masDias(0) })).estado).toBe(201);

    await page.goto(`/polizas/${poliza.id}`);
    await abrirPestana(page, 'bitacora');

    const items = page.getByTestId('historial-item');
    await expect(items.first()).toBeVisible();
    const tipos = await items.evaluateAll((els) => els.map((e) => e.getAttribute('data-tipo')));
    // Del más reciente al más antiguo: la renovación (alta de la nueva y cierre de ésta) y luego lo demás.
    expect(tipos.slice(0, 2).sort()).toEqual(['renovacion', 'renovacion']);
    expect(tipos.slice(2)).toEqual(['siniestro', 'cobro', 'archivo', 'anexo', 'creacion']);
    await expect(items.first()).toContainText(/Administrador|Laura Gómez/);
    for (const autor of await page.getByTestId('historial-autor').allTextContents()) {
      expect(autor).toMatch(/^\d{2} [A-Z][a-z]{2} \d{4} · \d{2}:\d{2} · Laura Gómez$/);
    }
    await expect(page.getByText(numeroRenovacion).first()).toBeVisible();
    await expect(page.getByTestId('historial-cambio').first()).toBeVisible();
    await page.screenshot({ path: testInfo.outputPath('hu-030-ca4-historial.png'), fullPage: true });
  });
});

test.describe('Requirement · Historial inalterable', () => {
  test('@regresion CA-5 · consulta del historial por cualquier usuario', async ({ page }, testInfo) => {
    await entrarComo(page, 'tecnico');
    const poliza = await emitirPolizaPropia(page);
    await page.context().clearCookies();
    await entrarComo(page, 'cobros');
    await page.goto(`/polizas/${poliza.id}`);
    await abrirPestana(page, 'bitacora');

    const historial = page.getByTestId('historial');
    await expect(page.getByTestId('historial-item')).toHaveCount(1);
    await expect(historial.getByRole('button')).toHaveCount(0);
    await expect(historial.locator('input, select, textarea')).toHaveCount(0);
    await page.screenshot({ path: testInfo.outputPath('hu-030-ca5-inalterable.png'), fullPage: true });
    for (const method of ['PUT', 'PATCH', 'DELETE']) {
      const r = await page.request.fetch(`/api/polizas/${poliza.id}/historial`, {
        method,
        headers: { 'X-AMER-Solicitud': '1', 'Content-Type': 'application/json' },
        data: '{}',
      });
      expect(r.status(), method).toBe(405);
    }
  });
});
