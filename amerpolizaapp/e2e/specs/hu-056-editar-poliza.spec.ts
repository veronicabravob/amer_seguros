/**
 * HU-056 — Editar una póliza emitida.
 *
 * Un `test()` por cada `#### Scenario` de
 * `openspec/changes/archive/2026-12-07-hu-056-editar-poliza/specs/edicion-polizas/spec.md`
 * (sincronizado en `openspec/specs/edicion-polizas/`). «Aseguradora con giros», «Vendedor que el
 * usuario no puede asignar» y «Póliza ajena con alcance propias» (tras HU-049 ningún perfil tiene
 * ese alcance) los cubren las pruebas de pytest (`apps/polizas/tests/test_edicion.py`). Cada prueba crea sus propias pólizas (datos
 * sintéticos).
 */

import { expect, test, type Page } from '@playwright/test';
import { entrarComo, llamarApi } from '../apoyo/catalogos';
import { polizaConPlan } from '../apoyo/cobros';
import { abrirPestana, detallePorApi, emitirPolizaPropia, masDias, valor } from '../apoyo/expediente';
import { crearClientePorApi, crearPolizaEnBase, numeroUnico } from '../apoyo/polizas';

type EdicionApi = {
  valores: { vendedor_id: number | null; numero: string; aseguradora_id: number };
  vendedor: string | null;
  opciones: { vendedores: { id: number; nombre: string; activo: boolean }[] };
  bloqueos: Record<string, string>;
};
type ErrorApi = { codigo: string; campo: string | null; mensaje: string };
type CarteraApi = { cuotas: { valor: string; pagado: string; estado: string }[]; total_pagar?: string };

// Las pólizas se crean pasando por Django: más que el tiempo por omisión.
test.describe.configure({ timeout: 90_000 });

async function edicionPorApi(page: Page, id: number): Promise<EdicionApi> {
  const { estado, cuerpo } = await llamarApi<EdicionApi>(page, 'GET', `/polizas/${id}/edicion`);
  expect(estado, JSON.stringify(cuerpo)).toBe(200);
  return cuerpo;
}

function editarPorApi<T = ErrorApi>(page: Page, id: number, cambios: Record<string, unknown>) {
  return llamarApi<T>(page, 'PATCH', `/polizas/${id}`, cambios);
}

/** Otro vendedor activo, distinto del que tiene la póliza. */
async function otroVendedor(page: Page, id: number) {
  const edicion = await edicionPorApi(page, id);
  const otro = edicion.opciones.vendedores.find((v) => v.activo && v.id !== edicion.valores.vendedor_id);
  expect(otro, 'la semilla debe tener al menos dos vendedores activos').toBeDefined();
  return { anterior: edicion.vendedor, otro: otro! };
}

async function motivoDeAnexo(page: Page): Promise<number> {
  const { cuerpo } = await llamarApi<{ id: number; nombre: string }[]>(page, 'GET', '/parametros/motivos?accion=anexo&activo=true');
  return (cuerpo.find((m) => m.nombre === 'Cambio valor asegurado') ?? cuerpo[0]).id;
}

async function anexoPorApi(page: Page, polizaId: number, datos: Record<string, unknown>) {
  const respuesta = await llamarApi(page, 'POST', `/polizas/${polizaId}/anexos`, {
    motivo_id: await motivoDeAnexo(page),
    fecha_expedicion: masDias(0),
    fecha_inicio: masDias(0),
    descripcion: 'Anexo E2E HU-056',
    ...datos,
  });
  expect(respuesta.estado, JSON.stringify(respuesta.cuerpo)).toBe(201);
}

test.beforeEach(async ({ page }) => {
  await entrarComo(page);
});

test.describe('Requirement · Editar una póliza emitida', () => {
  test('@regresion Corregir el vendedor', async ({ page }, testInfo) => {
    const poliza = await emitirPolizaPropia(page);
    const { otro } = await otroVendedor(page, poliza.id);

    await page.goto(`/polizas/${poliza.id}`);
    await page.getByTestId('btn-editar-poliza').click();
    await expect(page).toHaveURL(new RegExp(`/polizas/${poliza.id}/editar$`));
    await expect(page.getByTestId('campo-numero')).toHaveValue(poliza.numero);
    await page.getByTestId('campo-vendedor_id').selectOption(String(otro.id));
    await page.screenshot({ path: testInfo.outputPath('hu-056-editar-vendedor.png'), fullPage: true });
    const [respuesta] = await Promise.all([
      page.waitForResponse((r) => new URL(r.url()).pathname === `/api/polizas/${poliza.id}` && r.request().method() === 'PATCH'),
      page.getByTestId('btn-guardar-edicion').click(),
    ]);

    expect(respuesta.status()).toBe(200);
    await expect(page).toHaveURL(new RegExp(`/polizas/${poliza.id}$`));
    await expect(page.getByTestId('comision-vendedor-nombre')).toContainText(otro.nombre);
    expect((await edicionPorApi(page, poliza.id)).valores.vendedor_id).toBe(otro.id);
    await page.screenshot({ path: testInfo.outputPath('hu-056-detalle-vendedor.png'), fullPage: true });
  });

  test('@regresion Corregir el número', async ({ page }) => {
    const poliza = await emitirPolizaPropia(page);
    const nuevo = numeroUnico('EDT');

    const { estado } = await editarPorApi(page, poliza.id, { numero: nuevo });

    expect(estado).toBe(200);
    expect((await detallePorApi(page, poliza.id)).numero).toBe(nuevo);
  });
});

test.describe('Requirement · Validaciones de la emisión al editar', () => {
  test('@regresion Número de otra póliza de la misma aseguradora', async ({ page }, testInfo) => {
    const primera = await emitirPolizaPropia(page);
    const segunda = await emitirPolizaPropia(page);

    await page.goto(`/polizas/${segunda.id}/editar`);
    await page.getByTestId('campo-numero').fill(primera.numero);
    await page.getByTestId('btn-guardar-edicion').click();

    await expect(page.getByTestId('error-numero')).toBeVisible();
    await expect(page.getByTestId('edicion-error')).toBeVisible();
    await page.screenshot({ path: testInfo.outputPath('hu-056-numero-duplicado.png'), fullPage: true });
    const { estado, cuerpo } = await editarPorApi(page, segunda.id, { numero: primera.numero });
    expect(estado).toBe(409);
    expect(cuerpo.codigo).toBe('numero_duplicado');
    expect((await detallePorApi(page, segunda.id)).numero).toBe(segunda.numero);
  });

  test('@regresion Expedición vacía o posterior al inicio', async ({ page }) => {
    const poliza = await emitirPolizaPropia(page);

    const vacia = await editarPorApi(page, poliza.id, { fecha_expedicion: null });
    expect(vacia.estado).toBe(422);
    expect(vacia.cuerpo.campo).toBe('fecha_expedicion');

    const posterior = await editarPorApi(page, poliza.id, { fecha_expedicion: masDias(5) });
    expect(posterior.estado, JSON.stringify(posterior.cuerpo)).toBe(200);
  });

  test('@regresion Prima en cero', async ({ page }) => {
    const poliza = await emitirPolizaPropia(page);

    await page.goto(`/polizas/${poliza.id}/editar`);
    await page.getByTestId('campo-prima_neta').fill('0');
    await page.getByTestId('btn-guardar-edicion').click();
    await expect(page.getByTestId('error-prima_neta')).toBeVisible();

    const { estado, cuerpo } = await editarPorApi(page, poliza.id, { prima_neta: '0' });
    expect(estado).toBe(422);
    expect(cuerpo.campo).toBe('prima_neta');
  });
});

test.describe('Requirement · Re-liquidación con anexos y cuotas', () => {
  test('@regresion Prima corregida en una póliza con anexo', async ({ page }, testInfo) => {
    const poliza = await emitirPolizaPropia(page, { pct_iva: '19', gastos_expedicion: '0' });
    await anexoPorApi(page, poliza.id, { prima_neta: '200000' });

    await page.goto(`/polizas/${poliza.id}/editar`);
    await expect(page.getByTestId('edicion-anexos')).toContainText('1 anexo');
    await expect(page.getByTestId('campo-prima_neta')).toHaveValue('1.000.000');
    await page.getByTestId('campo-prima_neta').fill('1500000');
    await page.getByTestId('btn-guardar-edicion').click();

    await expect(page).toHaveURL(new RegExp(`/polizas/${poliza.id}$`));
    await expect(page.getByTestId('poliza-prima-inicial')).toContainText('$ 1.500.000');
    await expect(page.getByTestId('poliza-prima-neta')).toContainText('$ 1.700.000');
    expect(valor((await detallePorApi(page, poliza.id)).liquidacion.prima_neta)).toBe(1_700_000);
    await page.screenshot({ path: testInfo.outputPath('hu-056-prima-con-anexo.png'), fullPage: true });
  });

  test('@regresion Prima corregida con una cuota pagada', async ({ page }) => {
    const id = polizaConPlan({ numero: numeroUnico('EDC'), periodicidad: 'Mensual', total: 1_200_000, inicio: -5, fin: 360 });
    const { cuerpo: antes } = await llamarApi<CarteraApi>(page, 'GET', `/polizas/${id}/cobros`);
    const primera = antes.cuotas[0].valor;
    const pago = await llamarApi(page, 'POST', `/polizas/${id}/pagos`, {
      recibido_por: 'amer',
      medio: 'transferencia',
      fecha: masDias(0),
      valor: primera,
    });
    expect(pago.estado, JSON.stringify(pago.cuerpo)).toBe(201);

    const { estado, cuerpo } = await editarPorApi<{ liquidacion: Record<string, string> }>(page, id, { prima_neta: '2400000' });

    expect(estado, JSON.stringify(cuerpo)).toBe(200);
    const { cuerpo: despues } = await llamarApi<CarteraApi>(page, 'GET', `/polizas/${id}/cobros`);
    expect(despues.cuotas[0].valor).toBe(primera);
    expect(valor(despues.cuotas[0].pagado)).toBe(valor(primera));
    expect(despues.cuotas[0].estado).toBe('Pagada');
    const suma = despues.cuotas.reduce((total, c) => total + valor(c.valor), 0);
    expect(suma).toBe(valor(cuerpo.liquidacion.total_pagar));
  });
});

test.describe('Requirement · Bloqueos de la edición', () => {
  test('@regresion Póliza cancelada', async ({ page }, testInfo) => {
    const id = crearPolizaEnBase({ numero: numeroUnico('EDX'), clienteId: await crearClientePorApi(page), estado: 'Cancelada' });

    await page.goto(`/polizas/${id}/editar`);
    await expect(page.getByTestId('edicion-bloqueos')).toBeVisible();
    await expect(page.getByTestId('campo-prima_neta')).toBeDisabled();
    await expect(page.getByTestId('campo-vendedor_id')).toBeEnabled();
    await page.screenshot({ path: testInfo.outputPath('hu-056-cancelada.png'), fullPage: true });

    const prima = await editarPorApi(page, id, { prima_neta: '2000000' });
    expect(prima.estado).toBe(409);
    expect(prima.cuerpo.codigo).toBe('poliza_cancelada');
    const { otro } = await otroVendedor(page, id);
    const vendedor = await editarPorApi(page, id, { vendedor_id: otro.id });
    expect(vendedor.estado, JSON.stringify(vendedor.cuerpo)).toBe(200);
  });

  test('@regresion Vigencia que deja un anexo por fuera', async ({ page }) => {
    const poliza = await emitirPolizaPropia(page);
    await anexoPorApi(page, poliza.id, { prima_neta: '100000' });

    const { estado, cuerpo } = await editarPorApi(page, poliza.id, { fecha_inicio: masDias(5) });

    expect(estado).toBe(409);
    expect(cuerpo.codigo).toBe('fechas_fuera_de_anexos');
    expect((await detallePorApi(page, poliza.id)).fecha_inicio).toBe(poliza.fecha_inicio);
  });
});

test.describe('Requirement · Rastro de la edición', () => {
  test('@regresion Historial de la corrección del vendedor', async ({ page }, testInfo) => {
    const poliza = await emitirPolizaPropia(page);
    const { anterior, otro } = await otroVendedor(page, poliza.id);
    const { estado } = await editarPorApi(page, poliza.id, { vendedor_id: otro.id, prima_neta: '1500000' });
    expect(estado).toBe(200);

    await page.goto(`/polizas/${poliza.id}`);
    await abrirPestana(page, 'bitacora');

    const entrada = page.getByTestId('historial-item').first();
    await expect(entrada.getByTestId('historial-tipo')).toHaveText('Edición');
    const cambios = entrada.getByTestId('historial-cambio');
    await expect(cambios.filter({ hasText: 'Vendedor:' })).toHaveText(`Vendedor: ${anterior ?? '—'} → ${otro.nombre}`);
    await expect(cambios.filter({ hasText: 'Prima neta:' })).toHaveText('Prima neta: $ 1.000.000 → $ 1.500.000');
    await page.screenshot({ path: testInfo.outputPath('hu-056-historial.png'), fullPage: true });
  });
});

test.describe('Requirement · Permiso para editar', () => {
  // HU-049: el Asesor comercial no tiene `polizas.editar`; Administrador, Cobros y Técnico sí (todas).
  test('@regresion Sin permiso', async ({ page, browser }) => {
    const poliza = await emitirPolizaPropia(page);
    const contexto = await browser.newContext();
    const otra = await contexto.newPage();
    await entrarComo(otra, 'asesor');

    const { estado } = await editarPorApi(otra, poliza.id, { numero: numeroUnico('NOP') });

    expect(estado).toBe(403);
    expect((await detallePorApi(page, poliza.id)).numero).toBe(poliza.numero);
    await otra.goto(`/polizas/${poliza.id}`);
    await expect(otra.getByTestId('poliza-numero')).toHaveText(poliza.numero);
    await expect(otra.getByTestId('btn-editar-poliza')).toHaveCount(0);
    await otra.goto(`/polizas/${poliza.id}/editar`);
    await expect(otra.getByTestId('campo-numero')).toHaveCount(0);
    await contexto.close();
  });

  test('@regresion El Técnico edita una póliza de otra cuenta', async ({ page, browser }, testInfo) => {
    const poliza = await emitirPolizaPropia(page);
    const contexto = await browser.newContext();
    const tecnico = await contexto.newPage();
    await entrarComo(tecnico, 'tecnico');

    await tecnico.goto(`/polizas/${poliza.id}`);
    await tecnico.getByTestId('btn-editar-poliza').click();
    await tecnico.getByTestId('campo-riesgo').fill('Contrato corregido por el técnico');
    await tecnico.getByTestId('btn-guardar-edicion').click();

    await expect(tecnico).toHaveURL(new RegExp(`/polizas/${poliza.id}$`));
    await expect(tecnico.getByTestId('poliza-dato-riesgo')).toHaveText('Contrato corregido por el técnico');
    await tecnico.screenshot({ path: testInfo.outputPath('hu-056-tecnico.png'), fullPage: true });
    await contexto.close();
  });
});
