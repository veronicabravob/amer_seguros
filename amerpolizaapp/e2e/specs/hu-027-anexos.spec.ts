/**
 * HU-027 — Anexos de póliza.
 *
 * Un `test()` por cada `#### Scenario` de
 * `openspec/changes/archive/2026-11-27-hu-027-anexos/specs/anexos-poliza/spec.md` y de
 * `specs/liquidacion-polizas/spec.md` (sincronizados en `openspec/specs/`).
 *
 * Cada prueba emite por el API su propia póliza (Técnico Sofía Téllez, HU-049: el asesor comercial
 * ya no opera el expediente), así no depende del orden
 * ni toca las sembradas.
 *
 * HU-054: la prima del anexo es adicional y el anexo lleva fecha de expedición y de inicio.
 */

import { expect, test, type Page } from '@playwright/test';
import { entrarComo, llamarApi } from '../apoyo/catalogos';
import { abrirPestana, detallePorApi, emitirPolizaPropia, masDias, pesos, valor } from '../apoyo/expediente';
import { crearClientePorApi, crearPolizaEnBase, numeroUnico } from '../apoyo/polizas';

type MotivoApi = { id: number; nombre: string; anexo: boolean };

async function abrirAnexos(page: Page, id: number) {
  await page.goto(`/polizas/${id}`);
  await expect(page.getByTestId('poliza-numero')).toBeVisible();
  await abrirPestana(page, 'anexos');
}

async function llenarAnexo(page: Page, motivo: string, fecha: string, descripcion: string) {
  await page.getByTestId('btn-crear-anexo').click();
  await expect(page.getByTestId('anexo-motivo').locator('option', { hasText: motivo })).toHaveCount(1);
  await page.getByTestId('anexo-motivo').selectOption({ label: motivo });
  await page.getByTestId('anexo-fecha-expedicion').fill(fecha);
  await page.getByTestId('anexo-fecha-inicio').fill(fecha);
  await page.getByTestId('anexo-descripcion').fill(descripcion);
}

test.describe('Requirement · Registro de anexo', () => {
  test('@regresion CA-1 · anexo con motivo, fecha y descripción', async ({ page }, testInfo) => {
    await entrarComo(page, 'tecnico');
    const poliza = await emitirPolizaPropia(page);
    await abrirAnexos(page, poliza.id);
    await expect(page.getByTestId('tab-anexos')).toContainText('0');
    await expect(page.getByTestId('anexos-vacio')).toBeVisible();

    await llenarAnexo(page, 'Prórroga', masDias(0), 'Prórroga acordada con la aseguradora');
    await page.getByTestId('btn-guardar-anexo').click();

    const fila = page.getByTestId('anexo-fila');
    await expect(fila).toHaveCount(1);
    await expect(fila.getByTestId('anexo-numero')).toHaveText('1');
    await expect(fila.getByTestId('anexo-motivo')).toHaveText('Prórroga');
    await expect(fila).toContainText('Prórroga acordada con la aseguradora');
    await expect(fila.getByTestId('anexo-valores')).toHaveText('Sin cambio de valores');
    await expect(page.getByTestId('tab-anexos')).toHaveText('Anexos1');
    await page.screenshot({ path: testInfo.outputPath('hu-027-ca1-anexo.png'), fullPage: true });

    await abrirPestana(page, 'actividad');
    await expect(page.getByTestId('actividad-item').first()).toContainText('Registró el anexo N.º 1 (Prórroga)');
    expect((await detallePorApi(page, poliza.id)).numero).toBe(poliza.numero);
  });
});

test.describe('Requirement · Motivos válidos', () => {
  test('@regresion CA-2 · selector limitado a motivos de anexo', async ({ page }) => {
    await entrarComo(page, 'tecnico');
    const poliza = await emitirPolizaPropia(page);
    await abrirAnexos(page, poliza.id);
    await page.getByTestId('btn-crear-anexo').click();
    const selector = page.getByTestId('anexo-motivo');
    await expect(selector.locator('option', { hasText: 'Cambio valor asegurado' })).toHaveCount(1);

    const { cuerpo: motivos } = await llamarApi<MotivoApi[]>(page, 'GET', '/parametros/motivos?activo=true');
    const deAnexo = motivos.filter((m) => m.anexo).map((m) => m.nombre);
    const opciones = (await selector.locator('option').allTextContents()).slice(1);
    expect(opciones.sort()).toEqual(deAnexo.sort());
    await expect(selector.locator('option', { hasText: 'Vendió el objeto' })).toHaveCount(0);
    await expect(selector.locator('option', { hasText: 'Vigencia finalizada' })).toHaveCount(0);

    // El API tampoco acepta un motivo de cancelación.
    const cancelacion = motivos.find((m) => m.nombre === 'Vendió el objeto')!;
    const { estado } = await llamarApi(page, 'POST', `/polizas/${poliza.id}/anexos`, {
      motivo_id: cancelacion.id,
      fecha: masDias(0),
      descripcion: 'No debería pasar',
    });
    expect(estado).toBe(422);
  });
});

test.describe('Requirement · Anexo que modifica valores', () => {
  test('@regresion CA-3 · cambio de prima o valor asegurado', async ({ page }, testInfo) => {
    await entrarComo(page, 'tecnico');
    const poliza = await emitirPolizaPropia(page);
    const anterior = valor(poliza.liquidacion.prima_total);
    await abrirAnexos(page, poliza.id);

    await llenarAnexo(page, 'Cambio valor asegurado', masDias(0), 'Sube la prima y el valor asegurado');
    // HU-054: la prima del anexo se suma a la de la póliza (1.000.000 + 2.000.000).
    await page.getByTestId('anexo-prima').fill('2.000.000');
    await page.getByTestId('anexo-valor-asegurado').fill('80.000.000');
    await page.getByTestId('btn-guardar-anexo').click();

    const valores = page.getByTestId('anexo-fila').getByTestId('anexo-valores');
    await expect(valores).toContainText('Prima anual');
    await expect(valores).toContainText('Valor asegurado: $ 50.000.000 → $ 80.000.000');
    const nuevo = await detallePorApi(page, poliza.id);
    expect(valor(nuevo.liquidacion.prima_total)).toBeGreaterThan(anterior);
    await expect(valores).toContainText(`$ ${anterior.toLocaleString('es-CO')}`);
    await page.screenshot({ path: testInfo.outputPath('hu-027-ca3-valores.png'), fullPage: true });

    await abrirPestana(page, 'resumen');
    await expect(page.getByTestId('poliza-prima-neta')).toContainText('$ 3.000.000');
    await expect(page.getByTestId('poliza-prima-anexos')).toContainText('+$ 2.000.000');
    await expect(page.getByTestId('poliza-valor-asegurado')).toContainText('$ 80.000.000');
    expect(pesos(await page.getByTestId('poliza-prima-anual').textContent())).toBe(valor(nuevo.liquidacion.prima_total));
    expect(pesos(await page.getByTestId('poliza-total').locator('.v').textContent())).toBe(valor(nuevo.liquidacion.total_pagar));
  });

  test('@regresion Liquidación · anexo que sube la prima neta', async ({ page }) => {
    await entrarComo(page, 'tecnico');
    const poliza = await emitirPolizaPropia(page, { pct_iva: '19', gastos_expedicion: '0' });
    const { estado, cuerpo } = await llamarApi<{ anterior: Record<string, string>; nueva: Record<string, string> }>(
      page,
      'POST',
      `/polizas/${poliza.id}/anexos`,
      {
        motivo_id: (await llamarApi<MotivoApi[]>(page, 'GET', '/parametros/motivos?accion=anexo')).cuerpo[0].id,
        fecha_inicio: masDias(0),
        fecha_expedicion: masDias(0),
        descripcion: 'Sube la prima neta',
        prima_neta: '200000',
      },
    );
    expect(estado, JSON.stringify(cuerpo)).toBe(201);
    expect(valor(cuerpo.anterior.prima_neta)).toBe(1_000_000);
    const nuevo = await detallePorApi(page, poliza.id);
    expect(valor(nuevo.liquidacion.prima_neta)).toBe(1_200_000);
    expect(valor(nuevo.liquidacion.valor_iva)).toBe(228_000);
    expect(valor(nuevo.liquidacion.prima_total)).toBe(1_428_000);
  });
});

test.describe('Requirement · Póliza no vigente', () => {
  test('@regresion CA-4 · póliza vencida o cancelada', async ({ page }, testInfo) => {
    await entrarComo(page, 'tecnico');
    const clienteId = await crearClientePorApi(page);
    const correoAsesor = 'carlos.rincon@amerseguros.com';
    const vencida = crearPolizaEnBase({ numero: numeroUnico('VEN'), clienteId, inicio: -400, fin: -5, correoAsesor });
    const cancelada = crearPolizaEnBase({ numero: numeroUnico('CAN'), clienteId, estado: 'Cancelada', correoAsesor });

    for (const [id, texto] of [
      [vencida, 'La póliza está vencida'],
      [cancelada, 'La póliza está cancelada'],
    ] as const) {
      await abrirAnexos(page, id);
      await expect(page.getByTestId('btn-crear-anexo')).toBeDisabled();
      await expect(page.getByTestId('anexos-no-disponible')).toContainText(texto);
      const { cuerpo: motivos } = await llamarApi<MotivoApi[]>(page, 'GET', '/parametros/motivos?accion=anexo');
      const detalle = await detallePorApi(page, id);
      const { estado, cuerpo } = await llamarApi<{ codigo: string }>(page, 'POST', `/polizas/${id}/anexos`, {
        motivo_id: motivos[0].id,
        fecha: detalle.fecha_inicio,
        descripcion: 'No debería pasar',
      });
      expect(estado).toBe(409);
      expect(cuerpo.codigo).toBe('poliza_no_vigente');
    }
    await page.screenshot({ path: testInfo.outputPath('hu-027-ca4-cancelada.png'), fullPage: true });
  });
});

test.describe('Requirement · Fecha fuera de la vigencia', () => {
  test('@regresion CA-5 · fecha anterior al inicio o posterior al fin', async ({ page }, testInfo) => {
    await entrarComo(page, 'tecnico');
    const poliza = await emitirPolizaPropia(page);
    await abrirAnexos(page, poliza.id);

    await llenarAnexo(page, 'Prórroga', masDias(-31), 'Fecha antes del inicio');
    await page.getByTestId('btn-guardar-anexo').click();

    await expect(page.getByTestId('anexo-fecha-inicio-error')).toContainText(
      'La fecha de inicio del anexo debe estar dentro de la vigencia',
    );
    await expect(page.getByTestId('anexo-fecha-inicio')).toHaveAttribute('aria-invalid', 'true');
    await page.screenshot({ path: testInfo.outputPath('hu-027-ca5-fecha.png'), fullPage: true });
    expect((await detallePorApi(page, poliza.id)).contadores.anexos).toBe(0);
  });
});
