/**
 * HU-013 — Ver detalle de póliza.
 *
 * Un `test()` por cada `#### Scenario` de
 * `openspec/changes/archive/2026-11-27-hu-013-detalle-poliza/specs/polizas/spec.md`
 * (sincronizado en `openspec/specs/polizas/spec.md`).
 *
 * Se apoya en las pólizas de la semilla (HU-012 design D8): 994-0024-14 (Cumplimiento, con
 * beneficiario oneroso), VID-2210-33 (Vida Grupo, asegurado distinto del tomador) y 100-0575-31
 * (Por vencer, sede Tunja, asesor Carlos Rincón).
 */

import { expect, test, type Page } from '@playwright/test';
import { entrarComo } from '../apoyo/catalogos';
import { crearClientePorApi, crearPolizaEnBase, idDePoliza, numeroUnico } from '../apoyo/polizas';

/** "$ 14.880.000" → 14880000 */
const pesos = (texto: string) => Number(texto.replace(/[^\d]/g, ''));

async function abrirDetalle(page: Page, numero: string, cuenta: 'administradora' | 'asesor' | 'cobros' = 'administradora') {
  await entrarComo(page, cuenta);
  const id = await idDePoliza(page, numero);
  await page.goto(`/polizas/${id}`);
  await expect(page.getByTestId('poliza-numero')).toHaveText(numero);
  return id;
}

test.describe('Requirement · Resumen de la póliza', () => {
  test('@regresion CA-1 · apertura de /polizas/{id}', async ({ page }, testInfo) => {
    // Carlos Rincón (asesor, sede Tunja) abre una póliza (todo perfil ve todas las sedes).
    await abrirDetalle(page, '100-0575-31', 'asesor');

    const dato = (campo: string) => page.getByTestId(`poliza-dato-${campo}`);
    await expect(page.getByTestId('poliza-estado')).toHaveText('Por vencer');
    await expect(dato('cliente')).toHaveText('Estructuras Livianas SAS');
    await expect(dato('documento')).toHaveText('901.222.334-6');
    await expect(dato('aseguradora')).toHaveText('Allianz Seguros');
    await expect(dato('ramo')).toHaveText('Cumplimiento · Seriedad');
    await expect(dato('riesgo')).toHaveText('Orden de compra 118');
    for (const campo of ['expedicion', 'inicio', 'fin']) {
      await expect(dato(campo)).toHaveText(/^\d{2} [A-Z][a-z]{2} \d{4}$/);
    }
    await expect(dato('renovable')).toHaveText('Sí');
    await expect(dato('forma-pago')).toHaveText('Contado');
    await expect(dato('asesor')).toHaveText('Carlos Rincón');
    await page.screenshot({ path: testInfo.outputPath('hu-013-ca1-resumen.png'), fullPage: true });
  });
});

test.describe('Requirement · Valores liquidados', () => {
  test('@regresion CA-2 · tarjeta lateral coherente', async ({ page }, testInfo) => {
    await abrirDetalle(page, '994-0024-14');
    const valor = async (id: string) =>
      pesos((await page.getByTestId(id).locator('.v').textContent()) ?? '');

    const anual = pesos((await page.getByTestId('poliza-prima-anual').textContent()) ?? '');
    const neta = await valor('poliza-prima-neta');
    const gastos = await valor('poliza-gastos');
    const iva = await valor('poliza-iva');
    const total = await valor('poliza-total');
    expect(anual).toBe(14_880_000);
    await expect(page.getByTestId('poliza-comision')).toContainText('Comisión (');
    // HU-015 CA-5: retenciones de la aseguradora (Berkley) y comisión neta.
    const comision = await valor('poliza-comision');
    const retenciones = await valor('poliza-retenciones');
    expect(retenciones).toBeGreaterThan(0);
    expect(await valor('poliza-comision-neta')).toBe(comision - retenciones);
    await expect(page.getByTestId('poliza-valor-asegurado')).toContainText('$ ');
    // Neta + IVA de la prima = prima anual; total = neta + gastos + IVA (con el IVA de gastos).
    const ivaPrima = anual - neta;
    expect(ivaPrima).toBeGreaterThan(0);
    expect(iva).toBeGreaterThanOrEqual(ivaPrima);
    expect(total).toBe(neta + gastos + iva);
    await page.screenshot({ path: testInfo.outputPath('hu-013-ca2-valores.png'), fullPage: true });
  });

  test('@regresion RN-2 · sin permiso de comisiones', async ({ page }) => {
    const id = await abrirDetalle(page, '994-0024-14', 'cobros');

    await expect(page.getByTestId('poliza-prima-neta')).toBeVisible();
    await expect(page.getByTestId('poliza-comision')).toHaveCount(0);
    await expect(page.getByTestId('poliza-retenciones')).toHaveCount(0);
    await expect(page.getByTestId('poliza-comision-neta')).toHaveCount(0);
    const cuerpo = await (await page.request.get(`/api/polizas/${id}`)).json();
    expect(cuerpo.liquidacion.pct_comision).toBeNull();
    expect(cuerpo.liquidacion.valor_comision).toBeNull();
    expect(cuerpo.liquidacion.valor_retencion).toBeNull();
    expect(cuerpo.liquidacion.comision_neta).toBeNull();
  });
});

test.describe('Requirement · Tomador y asegurado', () => {
  test('@regresion CA-3 · pestaña con ambos y su relación', async ({ page }, testInfo) => {
    await abrirDetalle(page, 'VID-2210-33');
    await page.getByTestId('tab-tomador').click();

    const dato = (campo: string) => page.getByTestId(`poliza-dato-${campo}`);
    await expect(dato('tomador-nombre')).toHaveText('AMER Consultoría de Seguros SAS');
    await expect(dato('tomador-documento')).toHaveText('NIT 901.900.100-9');
    await expect(dato('relacion')).toHaveText('Laboral');
    await expect(dato('asegurado-nombre')).toHaveText('Álvaro Salgado Guzmán');
    await expect(dato('asegurado-documento')).toHaveText('C.C. 19.334.556');
    await page.screenshot({ path: testInfo.outputPath('hu-013-ca3-tomador.png'), fullPage: true });

    // Con un ramo que lo exige (Cumplimiento) se ven los datos del beneficiario oneroso.
    await page.goto(`/polizas/${await idDePoliza(page, '994-0024-14')}`);
    await page.getByTestId('tab-tomador').click();
    await expect(page.getByTestId('beneficiario-nombre')).toHaveText('Fiduciaria del Llano S.A.');
    await expect(page.getByTestId('beneficiario-documento')).toHaveText('900.410.220-1');
    await expect(page.getByTestId('beneficiario-remision')).toHaveText('Sí');
  });
});

test.describe('Requirement · Beneficiario oneroso no aplicable', () => {
  test('@regresion CA-4 · ramo que no lo exige', async ({ page }, testInfo) => {
    await abrirDetalle(page, 'VID-2210-33');
    await page.getByTestId('tab-tomador').click();

    await expect(page.getByTestId('beneficiario-no-aplica')).toHaveText('No aplica');
    await expect(page.getByTestId('beneficiario-nombre')).toHaveCount(0);
    await page.screenshot({ path: testInfo.outputPath('hu-013-ca4-no-aplica.png'), fullPage: true });
  });
});

test.describe('Requirement · Navegación entre pestañas', () => {
  test('@regresion CA-5 · cambio de pestaña sin recargar', async ({ page }) => {
    await abrirDetalle(page, '994-0024-14');
    // Una marca en la ventana: si la página se recargara, desaparecería.
    await page.evaluate(() => ((window as unknown as { marca: number }).marca = 13));
    await expect(page.getByTestId('tab-resumen')).toHaveClass(/\bon\b/);
    await expect(page.getByTestId('tab-anexos')).toContainText('0');
    await expect(page.getByTestId('tab-siniestros')).toContainText('0');

    await page.getByTestId('tab-tomador').click();
    await expect(page.getByTestId('tab-tomador')).toHaveClass(/\bon\b/);
    await expect(page.getByTestId('tab-resumen')).not.toHaveClass(/\bon\b/);
    await expect(page.getByTestId('poliza-dato-tomador-nombre')).toBeVisible();
    await expect(page.getByTestId('poliza-valores')).toHaveCount(0);

    await page.getByTestId('tab-actividad').click();
    await expect(page.getByTestId('tab-actividad')).toHaveClass(/\bon\b/);
    await expect(page.getByTestId('actividad-item').first()).toContainText('Registró la póliza 994-0024-14');

    expect(await page.evaluate(() => (window as unknown as { marca?: number }).marca)).toBe(13);
  });
});

test.describe('Requirement · Retorno al listado', () => {
  test('@regresion CA-6 · volver al listado conservando filtros', async ({ page }, testInfo) => {
    await entrarComo(page, 'administradora');
    await page.goto('/polizas');
    await page.getByTestId('chip-por_vencer').click();
    await expect(page).toHaveURL(/\/polizas\?estado=por_vencer$/);
    const filas = page.getByTestId('poliza-fila');
    await expect(filas.first()).toBeVisible();
    const antes = await filas.getByTestId('poliza-numero').allTextContents();

    await filas.first().click();
    await expect(page).toHaveURL(/\/polizas\/\d+$/);
    await page.getByTestId('btn-volver-polizas').click();

    await expect(page).toHaveURL(/\/polizas\?estado=por_vencer$/);
    await expect(page.getByTestId('chip-por_vencer')).toHaveClass(/\bon\b/);
    await expect(filas).toHaveCount(antes.length);
    expect(await filas.getByTestId('poliza-numero').allTextContents()).toEqual(antes);
    await page.screenshot({ path: testInfo.outputPath('hu-013-ca6-volver.png'), fullPage: true });
  });
});

test.describe('Requirement · Póliza inexistente', () => {
  test('@regresion CA-7 · identificador que no existe', async ({ page }, testInfo) => {
    await entrarComo(page, 'asesor');

    await page.goto('/polizas/987654321');

    await expect(page.getByTestId('poliza-no-encontrada')).toContainText('Póliza no encontrada');
    await page.screenshot({ path: testInfo.outputPath('hu-013-ca7-no-encontrada.png'), fullPage: true });
    await page.getByTestId('link-volver-polizas').click();
    await expect(page).toHaveURL(/\/polizas$/);
    await expect(page.getByTestId('poliza-fila').first()).toBeVisible();
  });
});

test.describe('Requirement · Edición limitada a las pólizas propias', () => {
  test('@regresion HU-049 · Asesor con una póliza propia y una ajena', async ({ page }, testInfo) => {
    await entrarComo(page, 'tecnico');
    const clienteId = await crearClientePorApi(page);
    const propia = crearPolizaEnBase({
      numero: numeroUnico('PROPIA'),
      clienteId,
      sede: 'Tunja',
      correoAsesor: 'carlos.rincon@amerseguros.com',
    });
    const ajena = crearPolizaEnBase({
      numero: numeroUnico('AJENA'),
      clienteId,
      sede: 'Tunja',
      correoAsesor: 'laura.gomez@amerseguros.com',
    });

    // HU-049: el Técnico edita y renueva cualquiera.
    for (const id of [propia, ajena]) {
      await page.goto(`/polizas/${id}`);
      await expect(page.getByTestId('btn-editar-poliza')).toBeVisible();
      await expect(page.getByTestId('btn-renovar-poliza')).toBeVisible();
    }

    // El asesor comercial sólo consulta, aun la póliza donde figura como asesor.
    await page.context().clearCookies();
    await entrarComo(page, 'asesor');
    for (const id of [propia, ajena]) {
      await page.goto(`/polizas/${id}`);
      await expect(page.getByTestId('poliza-numero')).toBeVisible();
      await expect(page.getByTestId('btn-editar-poliza')).toHaveCount(0);
      await expect(page.getByTestId('btn-renovar-poliza')).toHaveCount(0);
    }
    await page.screenshot({ path: testInfo.outputPath('hu-013-hu049-asesor.png'), fullPage: true });
  });
});
