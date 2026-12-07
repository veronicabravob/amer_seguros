/**
 * HU-014 — Crear póliza (asistente de 4 pasos). Es la demo de la épica E5.
 *
 * Un `test()` por cada `#### Scenario` de
 * `openspec/changes/archive/2026-11-27-hu-014-crear-poliza/specs/emision-polizas/spec.md`.
 *
 * Usa la semilla: Allianz Seguros está asociada al ramo "Autos/Vehículos · Vehículos livianos"
 * (20 % de comisión, gastos $ 38.000, IVA a gastos) y Andina Construcciones SAS es un cliente.
 * Desde HU-032 la línea Autos/Vehículos exige la póliza, la tarjeta de propiedad y la cédula: las
 * emisiones de estas pruebas los cargan (PDF ficticio de `e2e/fixtures/`).
 */

import { expect, test, type Page } from '@playwright/test';
import { entrarComo, llamarApi } from '../apoyo/catalogos';
import { cargarDocumentosEnAsistente, emitirConDocumentosPorApi } from '../apoyo/documentos';
import { crearClientePorApi, numeroUnico } from '../apoyo/polizas';

const ASEGURADORA = 'Allianz Seguros';
const RAMO = 'Autos/Vehículos · Vehículos livianos';

/** Fecha ISO a `dias` de hoy (hora local del navegador de pruebas). */
function fecha(dias: number): string {
  const d = new Date();
  d.setDate(d.getDate() + dias);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}

/** Abre el asistente sin borrador previo de la cuenta (cada prueba es independiente). */
async function abrirAsistente(page: Page, query = '') {
  await page.request.delete('/api/polizas/borrador', { headers: { 'X-AMER-Solicitud': '1' } });
  await page.goto(`/polizas/nueva${query}`);
  await expect(page.getByTestId('paso-actual')).toHaveText('Paso 1 de 4');
}

async function elegirCatalogos(page: Page) {
  await page.getByTestId('campo-aseguradora_id').selectOption({ label: ASEGURADORA });
  await page.getByTestId('campo-ramo_id').selectOption({ label: RAMO });
}

async function buscarCliente(page: Page, texto: string, nombre: string) {
  await page.getByTestId('campo-cliente_id').fill(texto);
  await page.getByTestId('cliente-opcion').filter({ hasText: nombre }).first().click();
  await expect(page.getByTestId('campo-cliente_id')).toHaveValue(nombre);
}

async function pasoUno(page: Page, numero: string) {
  await page.getByTestId('campo-numero').fill(numero);
  await buscarCliente(page, 'Andina', 'Andina Construcciones SAS');
  await elegirCatalogos(page);
}

async function pasoDos(page: Page) {
  await page.getByTestId('campo-fecha_inicio').fill(fecha(0));
  await page.getByTestId('campo-fecha_fin').fill(fecha(365));
  await page.getByTestId('campo-riesgo').fill('Placa E2E-014');
}

async function siguiente(page: Page, paso: number) {
  await page.getByTestId('btn-siguiente').click();
  await expect(page.getByTestId('paso-actual')).toHaveText(`Paso ${paso} de 4`);
}

test.describe('Requirement · Avance secuencial del asistente', () => {
  test('@regresion CA-1 · paso 1 completo y "Siguiente sección"', async ({ page }, testInfo) => {
    await entrarComo(page, 'tecnico');
    await abrirAsistente(page);
    await pasoUno(page, numeroUnico('HU14'));

    await siguiente(page, 2);

    await expect(page.getByTestId('paso-1')).toHaveAttribute('data-estado', 'done');
    await expect(page.getByTestId('paso-2')).toHaveAttribute('data-estado', 'on');
    await expect(page.getByTestId('paso-4')).toHaveAttribute('data-estado', 'pendiente');
    await page.screenshot({ path: testInfo.outputPath('hu-014-ca1-paso-2.png'), fullPage: true });
  });
});

test.describe('Requirement · Bloqueo por campos obligatorios', () => {
  test('@regresion CA-2 · intento de avanzar sin datos', async ({ page }, testInfo) => {
    await entrarComo(page, 'tecnico');
    await abrirAsistente(page);

    await page.getByTestId('btn-siguiente').click();

    await expect(page.getByTestId('paso-actual')).toHaveText('Paso 1 de 4');
    for (const campo of ['numero', 'cliente_id', 'aseguradora_id', 'ramo_id']) {
      await expect(page.getByTestId(`error-${campo}`)).toHaveText('Este campo es obligatorio');
    }
    await expect(page.getByTestId('campo-numero')).toHaveClass(/err/);
    // Un paso todavía no alcanzado no se puede abrir desde el índice.
    await page.getByTestId('paso-3').click();
    await expect(page.getByTestId('paso-actual')).toHaveText('Paso 1 de 4');
    await page.screenshot({ path: testInfo.outputPath('hu-014-ca2-obligatorios.png'), fullPage: true });
  });
});

test.describe('Requirement · Campos según el tipo de póliza', () => {
  test('@regresion CA-3 · Individual, Colectiva y Agrupadora', async ({ page }, testInfo) => {
    await entrarComo(page, 'tecnico');
    await abrirAsistente(page);

    await page.getByTestId('poliza-tipo-Colectiva').click();
    await expect(page.getByLabel('Tipo de colectivo')).toBeVisible();
    await expect(page.getByLabel('Número de asegurados')).toBeVisible();
    await page.screenshot({ path: testInfo.outputPath('hu-014-ca3-colectiva.png'), fullPage: true });

    await page.getByTestId('poliza-tipo-Agrupadora').click();
    await expect(page.getByLabel('Criterio de agrupación')).toBeVisible();
    await expect(page.getByLabel('Nº de pólizas a agrupar')).toBeVisible();
    await expect(page.getByLabel('Tipo de colectivo')).toHaveCount(0);

    await page.getByTestId('poliza-tipo-Individual').click();
    await expect(page.getByLabel('Criterio de agrupación')).toHaveCount(0);
    await pasoUno(page, numeroUnico('HU14'));
    await siguiente(page, 2);
    await expect(page.getByLabel(/Riesgo \(placa, dirección, contrato…\)/)).toBeVisible();
    // Individual exige el riesgo.
    await page.getByTestId('campo-fecha_inicio').fill(fecha(0));
    await page.getByTestId('campo-fecha_fin').fill(fecha(365));
    await page.getByTestId('btn-siguiente').click();
    await expect(page.getByTestId('error-riesgo')).toHaveText('Este campo es obligatorio');
  });
});

test.describe('Requirement · Vigencia coherente', () => {
  test('@regresion CA-4 · fecha de fin anterior o igual al inicio', async ({ page }, testInfo) => {
    await entrarComo(page, 'tecnico');
    await abrirAsistente(page);
    await pasoUno(page, numeroUnico('HU14'));
    await siguiente(page, 2);

    await page.getByTestId('campo-fecha_inicio').fill(fecha(10));
    await page.getByTestId('campo-fecha_fin').fill(fecha(10));
    await page.getByTestId('campo-riesgo').fill('Placa E2E-014');
    await page.getByTestId('btn-siguiente').click();

    await expect(page.getByTestId('error-fecha_fin')).toHaveText('La fecha de fin debe ser posterior al inicio');
    await expect(page.getByTestId('paso-actual')).toHaveText('Paso 2 de 4');
    await page.getByTestId('campo-fecha_fin').fill(fecha(9));
    await page.getByTestId('btn-siguiente').click();
    await expect(page.getByTestId('error-fecha_fin')).toHaveText('La fecha de fin debe ser posterior al inicio');
    await page.screenshot({ path: testInfo.outputPath('hu-014-ca4-vigencia.png'), fullPage: true });
  });
});

test.describe('Requirement · Número de póliza único', () => {
  test('@regresion CA-5 · número repetido en la misma aseguradora', async ({ page }, testInfo) => {
    await entrarComo(page);
    await abrirAsistente(page);
    const numero = numeroUnico('DUP');
    await pasoUno(page, numero);
    await siguiente(page, 2);
    await pasoDos(page);
    await siguiente(page, 3);
    await page.getByTestId('campo-prima_neta').fill('1000000');
    await siguiente(page, 4);

    // Mientras tanto otra persona registra el mismo número en la misma aseguradora.
    const aseguradoras = await llamarApi<{ id: number; nombre: string }[]>(page, 'GET', '/aseguradoras?activa=true');
    const ramos = await llamarApi<{ id: number; subramo: string }[]>(page, 'GET', '/ramos?activo=true');
    const clientes = await llamarApi<{ resultados: { id: number; nombre: string }[] }>(page, 'GET', '/clientes?q=Andina');
    const primera = {
      aseguradora_id: aseguradoras.cuerpo.find((a) => a.nombre === ASEGURADORA)!.id,
      ramo_id: ramos.cuerpo.find((r) => r.subramo === 'Vehículos livianos')!.id,
      cliente_id: clientes.cuerpo.resultados.find((c) => c.nombre === 'Andina Construcciones SAS')!.id,
    };
    const alta = await emitirConDocumentosPorApi(page, {
      tipo: 'Individual',
      numero,
      ...primera,
      fecha_inicio: fecha(0),
      fecha_expedicion: fecha(0), // HU-051: obligatoria
      fecha_fin: fecha(365),
      riesgo: 'Otra persona',
      prima_neta: '500000',
    });
    expect(alta.estado).toBe(201);

    await page.getByTestId('campo-fecha_expedicion').fill(fecha(0)); // HU-051: obligatoria
    await cargarDocumentosEnAsistente(page);
    await page.getByTestId('btn-confirmar-poliza').click();

    // HU-044: el mensaje nombra la póliza existente (número, aseguradora y cliente).
    const mensaje = `Ya existe la póliza Nº ${numero} (${ASEGURADORA}, Andina Construcciones SAS)`;
    await expect(page.getByTestId('paso-actual')).toHaveText('Paso 1 de 4');
    await expect(page.getByTestId('error-numero')).toHaveText(mensaje);
    const { cuerpo } = await llamarApi<{ total: number }>(page, 'GET', `/polizas?q=${numero}`);
    expect(cuerpo.total).toBe(1);
    await page.screenshot({ path: testInfo.outputPath('hu-014-ca5-duplicado.png'), fullPage: true });

    // Y el aviso temprano mientras se escribe un número ya usado (HU-044 D2): no deja avanzar.
    await page.getByTestId('campo-numero').fill(numero.toLowerCase());
    await expect(page.getByTestId('numero-existente')).toContainText(mensaje);
    await page.getByTestId('btn-siguiente').click();
    await expect(page.getByTestId('paso-actual')).toHaveText('Paso 1 de 4');
  });
});

test.describe('Requirement · Total estimado en vivo', () => {
  test('@regresion CA-6 · captura de la prima neta en el paso 3', async ({ page }, testInfo) => {
    await entrarComo(page);
    await abrirAsistente(page);
    await pasoUno(page, numeroUnico('HU14'));
    await siguiente(page, 2);
    await pasoDos(page);
    await siguiente(page, 3);

    await expect(page.getByTestId('total-estimado')).toHaveText('$ 0');
    const respuesta = page.waitForResponse((r) => r.url().endsWith('/api/polizas/liquidar') && r.status() === 200);
    await page.getByTestId('campo-prima_neta').fill('1000000');
    const liquidacion = (await (await respuesta).json()) as { total_pagar: string };
    // Allianz · Vehículos livianos: 1.000.000 + gastos 38.000 + IVA 190.000 + IVA de gastos 7.220.
    expect(Number(liquidacion.total_pagar)).toBe(1_235_220);
    await expect(page.getByTestId('total-estimado')).toHaveText('$ 1.235.220');
    await expect(page.getByTestId('campo-prima_neta')).toHaveValue('1.000.000');
    await expect(page.getByTestId('campo-pct_iva')).toHaveValue('19');
    await expect(page.getByTestId('campo-pct_comision')).toHaveValue('20');

    await page.getByTestId('campo-prima_neta').fill('2000000');
    await expect(page.getByTestId('total-estimado')).toHaveText('$ 2.425.220');
    await page.screenshot({ path: testInfo.outputPath('hu-014-ca6-total.png'), fullPage: true });
  });
});

test.describe('Requirement · Emisión de la póliza', () => {
  test('@regresion CA-7 · confirmación en el paso 4', async ({ page }, testInfo) => {
    await entrarComo(page, 'tecnico');
    const clienteId = await crearClientePorApi(page);
    await abrirAsistente(page, `?cliente=${clienteId}`);
    await expect(page.getByTestId('campo-cliente_id')).toHaveValue(/^Tomador E2E/);
    const numero = numeroUnico('EMI');

    await page.getByTestId('campo-numero').fill(numero);
    await elegirCatalogos(page);
    await siguiente(page, 2);
    await pasoDos(page);
    await siguiente(page, 3);
    await page.getByTestId('campo-prima_neta').fill('1000000');
    await page.getByTestId('campo-valor_asegurado').fill('40000000');
    await expect(page.getByTestId('total-estimado')).toHaveText('$ 1.235.220');
    // HU-049: emite el Técnico, que no ve la comisión (HU-020 RN-2).
    await expect(page.getByTestId('poliza-campo-comision')).toHaveCount(0);
    await siguiente(page, 4);

    // Sin vendedor propio, el Técnico elige cualquier vendedor activo (HU-049 D6).
    const vendedor = page.getByTestId('campo-vendedor_id');
    expect(await vendedor.locator('option').count()).toBeGreaterThan(1);
    const carlos = await vendedor.locator('option', { hasText: 'Carlos Rincón' }).first().getAttribute('value');
    await vendedor.selectOption(carlos!);
    await expect(vendedor.locator('option:checked')).toContainText('Carlos Rincón');
    await expect(page.getByTestId('resumen-numero')).toHaveText(numero);
    await expect(page.getByTestId('resumen-total')).toHaveText('$ 1.235.220');
    await expect(page.getByTestId('resumen-comision')).toHaveCount(0);
    await page.getByTestId('campo-fecha_expedicion').fill(fecha(0)); // HU-051: obligatoria
    await cargarDocumentosEnAsistente(page);
    await page.screenshot({ path: testInfo.outputPath('hu-014-ca7-resumen.png'), fullPage: true });
    await page.getByTestId('btn-confirmar-poliza').click();

    await expect(page).toHaveURL(/\/polizas$/);
    const fila = page.getByTestId('poliza-fila').filter({ hasText: numero });
    await expect(fila).toHaveCount(1);
    await expect(fila.getByTestId('poliza-tag-nueva')).toHaveText('NUEVA');
    await expect(fila.getByTestId('poliza-estado')).toHaveText('Vigente');
    await page.screenshot({ path: testInfo.outputPath('hu-014-ca7-listado.png'), fullPage: true });

    // El Prospecto pasó a Cliente con su primera póliza vigente (HU-009 RN-2).
    const { cuerpo } = await llamarApi<{ estado: string }>(page, 'GET', `/clientes/${clienteId}`);
    expect(cuerpo.estado).toBe('Cliente');
  });
});

test.describe('Requirement · Borrador del asistente', () => {
  test('@regresion CA-8 · abandono a medio camino', async ({ page }, testInfo) => {
    await entrarComo(page, 'tecnico');
    await abrirAsistente(page);
    const numero = numeroUnico('BOR');
    await pasoUno(page, numero);
    await siguiente(page, 2);
    await page.getByTestId('campo-riesgo').fill('Bodega 12');
    await expect(page.getByTestId('borrador-estado')).toHaveText('Borrador guardado');

    await page.getByText('Volver al listado').click();
    await expect(page).toHaveURL(/\/polizas$/);
    await page.goto('/polizas/nueva');

    await expect(page.getByTestId('borrador-aviso')).toContainText(numero);
    await page.screenshot({ path: testInfo.outputPath('hu-014-ca8-aviso.png'), fullPage: true });
    await page.getByTestId('btn-retomar-borrador').click();
    await expect(page.getByTestId('paso-actual')).toHaveText('Paso 2 de 4');
    await expect(page.getByTestId('campo-riesgo')).toHaveValue('Bodega 12');
    await page.getByTestId('paso-1').click();
    await expect(page.getByTestId('campo-numero')).toHaveValue(numero);
    await expect(page.getByTestId('campo-cliente_id')).toHaveValue('Andina Construcciones SAS');

    // Descartarlo lo borra: al volver ya no se ofrece.
    await page.goto('/polizas');
    await page.goto('/polizas/nueva');
    await page.getByTestId('btn-descartar-borrador').click();
    await expect(page.getByTestId('borrador-aviso')).toHaveCount(0);
    await page.goto('/polizas');
    const consulta = page.waitForResponse((r) => r.url().endsWith('/api/polizas/borrador') && r.request().method() === 'GET');
    await page.goto('/polizas/nueva');
    expect((await consulta).status()).toBe(404);
    await expect(page.getByTestId('paso-actual')).toHaveText('Paso 1 de 4');
    await expect(page.getByTestId('borrador-aviso')).toHaveCount(0);
  });
});
