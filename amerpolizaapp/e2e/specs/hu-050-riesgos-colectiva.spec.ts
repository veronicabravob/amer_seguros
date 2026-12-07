/**
 * HU-050 — Riesgos de la póliza colectiva.
 *
 * Un `test()` por cada `#### Scenario` de
 * `openspec/changes/archive/2026-12-02-hu-050-riesgos-colectiva/specs/` (sincronizados en
 * `openspec/specs/`): `riesgos-poliza-colectiva` y el escenario «Tipo de colectivo Empresarial» de
 * `emision-polizas`.
 *
 * Usa la semilla: Allianz Seguros con «Autos/Vehículos · Vehículos livianos» (la línea exige la
 * póliza, la tarjeta de propiedad y la cédula; en la colectiva la tarjeta va por riesgo). Cada prueba
 * crea su tomador y su póliza. Placas, nombres e identificaciones son ficticios.
 */

import { expect, test, type Page } from '@playwright/test';
import { entrarComo, llamarApi } from '../apoyo/catalogos';
import { cargarDocumentosEnAsistente, emitirConDocumentosPorApi, pdfComo } from '../apoyo/documentos';
import { abrirPestana, masDias } from '../apoyo/expediente';
import { crearClientePorApi, idDePoliza, numeroUnico } from '../apoyo/polizas';
import { enLaBaseDePruebas } from '../apoyo/sesion';

const ASEGURADORA = 'Allianz Seguros';
const RAMO = 'Autos/Vehículos · Vehículos livianos';
const SIN_TARJETA: ('poliza' | 'cedula')[] = ['poliza', 'cedula'];

type Ramo = { id: number; ramo_principal: string; subramo: string; riesgos_con_placa: boolean };
type Aseguradora = { id: number; nombre: string };
type Detalle = {
  id: number;
  numero: string;
  liquidacion: { prima_neta: string };
  contadores: { riesgos: number };
  campo?: string;
  codigo?: string;
};
type Riesgo = { id: number; placa: string; estado: string };

/** Placa ficticia única en la corrida: `T` + 5 caracteres. */
const placaUnica = () => `T${Math.random().toString(36).slice(2, 7).toUpperCase().padEnd(5, '0')}`;

async function configuracion(page: Page) {
  const { cuerpo: ramos } = await llamarApi<Ramo[]>(page, 'GET', '/ramos?activo=true');
  const ramo = ramos.find((r) => `${r.ramo_principal} · ${r.subramo}` === RAMO)!;
  const { cuerpo: aseguradoras } = await llamarApi<Aseguradora[]>(page, 'GET', '/aseguradoras?activa=true');
  const aseguradora = aseguradoras.find((a) => a.nombre === ASEGURADORA)!;
  return { ramoId: ramo.id, aseguradoraId: aseguradora.id, conPlaca: ramo.riesgos_con_placa };
}

const riesgo = (placa: string, prima: string, fecha = masDias(0), n = 1) => ({
  fecha_ingreso: fecha,
  placa,
  nombre_asegurado: `Empleado Ficticio ${n}`,
  numero_identificacion: `10000000${n}`,
  prima_neta: prima,
});

/** Emite por el API una colectiva de autos con sus riesgos (y la póliza y la cédula). */
async function emitirColectiva(page: Page, riesgos: ReturnType<typeof riesgo>[], extra: Record<string, unknown> = {}) {
  const { ramoId, aseguradoraId } = await configuracion(page);
  const datos = {
    tipo: 'Colectiva',
    tipo_colectivo: 'Empresarial',
    numero: numeroUnico('COL'),
    cliente_id: await crearClientePorApi(page),
    aseguradora_id: aseguradoraId,
    ramo_id: ramoId,
    fecha_inicio: masDias(0),
    fecha_fin: masDias(365),
    fecha_expedicion: masDias(0),
    prima_neta: '1',
    riesgos,
    ...extra,
  };
  const r = await emitirConDocumentosPorApi<Detalle>(page, datos, SIN_TARJETA);
  expect(r.estado, JSON.stringify(r.cuerpo)).toBe(201);
  return r.cuerpo;
}

async function riesgosPorApi(page: Page, id: number, estado = 'todos') {
  const { cuerpo } = await llamarApi<{ resultados: Riesgo[] }>(page, 'GET', `/polizas/${id}/riesgos?estado=${estado}`);
  return cuerpo.resultados;
}

/** Abre el asistente sin borrador, con un tomador nuevo preseleccionado. */
async function abrirAsistente(page: Page) {
  await page.request.delete('/api/polizas/borrador', { headers: { 'X-AMER-Solicitud': '1' } });
  const cliente = await crearClientePorApi(page);
  await page.goto(`/polizas/nueva?cliente=${cliente}`);
  await expect(page.getByTestId('paso-actual')).toHaveText('Paso 1 de 4');
  await expect(page.getByTestId('campo-cliente_id')).not.toHaveValue('');
}

async function pasoUnoColectiva(page: Page, numero: string) {
  await page.getByTestId('poliza-tipo-Colectiva').click();
  await page.getByTestId('campo-numero').fill(numero);
  await page.getByTestId('campo-aseguradora_id').selectOption({ label: ASEGURADORA });
  await page.getByTestId('campo-ramo_id').selectOption({ label: RAMO });
  await page.getByTestId('campo-tipo_colectivo').selectOption('Empresarial');
}

async function siguiente(page: Page, paso: number) {
  await page.getByTestId('btn-siguiente').click();
  await expect(page.getByTestId('paso-actual')).toHaveText(`Paso ${paso} de 4`);
}

async function fechasPasoDos(page: Page) {
  await page.getByTestId('campo-fecha_inicio').fill(masDias(0));
  await page.getByTestId('campo-fecha_fin').fill(masDias(365));
}

async function agregarFila(page: Page, i: number, placa: string, prima: string) {
  await page.getByTestId('btn-agregar-riesgo').click();
  const fila = page.getByTestId('riesgo-fila').nth(i);
  await fila.getByTestId('riesgo-placa').fill(placa);
  await fila.getByTestId('riesgo-nombre_asegurado').fill(`Empleado Ficticio ${i + 1}`);
  await fila.getByTestId('riesgo-numero_identificacion').fill(`10000000${i + 1}`);
  await fila.getByTestId('riesgo-prima_neta').fill(prima);
}

test.describe('Requirement · Campos según el tipo de póliza', () => {
  test('@regresion Tipo de colectivo Empresarial', async ({ page }) => {
    await entrarComo(page);
    await abrirAsistente(page);
    await page.getByTestId('poliza-tipo-Colectiva').click();
    await page.getByTestId('campo-tipo_colectivo').selectOption('Empresarial');
    await expect(page.getByTestId('campo-tipo_colectivo')).toHaveValue('Empresarial');
    // La ayuda ya no menciona una pestaña «Asegurados» que no existe.
    await expect(page.getByTestId('colectiva-ayuda')).not.toContainText('«Asegurados»');

    const poliza = await emitirColectiva(page, [riesgo(placaUnica(), '400000')]);
    const tipo = enLaBaseDePruebas(
      `from apps.polizas.models import Poliza; print(Poliza.objects.get(pk=${poliza.id}).tipo_colectivo)`,
    );
    expect(tipo).toBe('Empresarial');
  });
});

test.describe('Requirement · Riesgos de la colectiva en el asistente', () => {
  test('@regresion Colectiva de autos con tres riesgos', async ({ page }, testInfo) => {
    await entrarComo(page);
    await abrirAsistente(page);
    const numero = numeroUnico('COL');
    await pasoUnoColectiva(page, numero);
    await expect(page.getByTestId('campo-numero_asegurados')).toHaveAttribute('readonly', '');
    await siguiente(page, 2);
    await fechasPasoDos(page);
    const placas = [placaUnica(), placaUnica(), placaUnica()];
    await agregarFila(page, 0, placas[0], '500000');
    await agregarFila(page, 1, placas[1], '700000');
    await agregarFila(page, 2, placas[2], '300000');
    await expect(page.getByTestId('riesgos-conteo')).toHaveText('3 riesgos');
    await expect(page.getByTestId('riesgos-total')).toHaveText('$ 1.500.000');
    await page.screenshot({ path: testInfo.outputPath('hu-050-paso-2.png'), fullPage: true });

    await siguiente(page, 3);
    await expect(page.getByTestId('campo-prima_neta')).toHaveValue('1.500.000');
    await expect(page.getByTestId('prima-riesgos')).toHaveText('Suma de 3 riesgos del paso 2');
    await page.screenshot({ path: testInfo.outputPath('hu-050-paso-3.png'), fullPage: true });
    await siguiente(page, 4);
    await expect(page.getByTestId('resumen-riesgos')).toHaveText('3 riesgos · $ 1.500.000');
    await page.getByTestId('campo-fecha_expedicion').fill(masDias(0));
    await cargarDocumentosEnAsistente(page, SIN_TARJETA);
    await expect(page.getByTestId('documento-tarjeta_propiedad-archivo')).toHaveCount(0);
    await page.getByTestId('btn-confirmar-poliza').click();
    await expect(page).toHaveURL(/\/polizas$/);

    const id = await idDePoliza(page, numero);
    const { cuerpo } = await llamarApi<Detalle>(page, 'GET', `/polizas/${id}`);
    expect(Number(cuerpo.liquidacion.prima_neta)).toBe(1500000);
    expect(cuerpo.contadores.riesgos).toBe(3);
    await page.goto(`/polizas/${id}`);
    await expect(page.getByTestId('tab-riesgos')).toContainText('3');
    await abrirPestana(page, 'riesgos');
    await expect(page.getByTestId('riesgo-registro')).toHaveCount(3);
    await expect(page.getByTestId('riesgo-registro-placa')).toHaveText(placas);
  });

  test('@regresion Riesgo incompleto o repetido', async ({ page }) => {
    await entrarComo(page);
    await abrirAsistente(page);
    await pasoUnoColectiva(page, numeroUnico('COL'));
    await siguiente(page, 2);
    await fechasPasoDos(page);
    const placa = placaUnica();
    await agregarFila(page, 0, placa, '500000');
    await agregarFila(page, 1, placa.toLowerCase(), '0');
    await page.getByTestId('btn-siguiente').click();
    await expect(page.getByTestId('paso-actual')).toHaveText('Paso 2 de 4');
    const segunda = page.getByTestId('riesgo-fila').nth(1);
    await expect(segunda.getByTestId('error-riesgo-placa')).toHaveText(`La placa ${placa} ya está en otro riesgo de la póliza`);
    await expect(segunda.getByTestId('error-riesgo-prima_neta')).toHaveText('La prima debe ser mayor que cero');

    // El API rechaza lo mismo con la ruta del campo.
    const { ramoId, aseguradoraId } = await configuracion(page);
    const r = await emitirConDocumentosPorApi<Detalle>(
      page,
      {
        tipo: 'Colectiva',
        tipo_colectivo: 'Empleados',
        numero: numeroUnico('COL'),
        cliente_id: await crearClientePorApi(page),
        aseguradora_id: aseguradoraId,
        ramo_id: ramoId,
        fecha_inicio: masDias(0),
        fecha_fin: masDias(365),
        fecha_expedicion: masDias(0),
        riesgos: [riesgo(placa, '500000'), riesgo(placa, '100000', masDias(0), 2), riesgo(placaUnica(), '100000', masDias(400), 3)],
      },
      SIN_TARJETA,
    );
    expect(r.estado).toBe(422);
    expect(r.cuerpo.campo).toBe('riesgos[1].placa');
    expect(Object.keys((r.cuerpo as unknown as { detalle: Record<string, string[]> }).detalle)).toContain('riesgos[2].fecha_ingreso');
  });

  test('@regresion Colectiva de vehículos sin riesgos', async ({ page }) => {
    await entrarComo(page);
    await abrirAsistente(page);
    await pasoUnoColectiva(page, numeroUnico('COL'));
    await siguiente(page, 2);
    await fechasPasoDos(page);
    await page.getByTestId('btn-siguiente').click();
    await expect(page.getByTestId('paso-actual')).toHaveText('Paso 2 de 4');
    await expect(page.getByTestId('error-riesgos')).toHaveText('Agrega al menos un riesgo (vehículo) a la póliza colectiva');

    const { ramoId, aseguradoraId } = await configuracion(page);
    const r = await emitirConDocumentosPorApi<Detalle>(
      page,
      {
        tipo: 'Colectiva',
        tipo_colectivo: 'Empleados',
        numero: numeroUnico('COL'),
        cliente_id: await crearClientePorApi(page),
        aseguradora_id: aseguradoraId,
        ramo_id: ramoId,
        fecha_inicio: masDias(0),
        fecha_fin: masDias(365),
        fecha_expedicion: masDias(0),
        prima_neta: '1000000',
        riesgos: [],
      },
      SIN_TARJETA,
    );
    expect(r.estado).toBe(422);
    expect(r.cuerpo.campo).toBe('riesgos');
  });
});

test.describe('Requirement · El borrador conserva los riesgos', () => {
  test('@regresion Retomar un borrador con riesgos', async ({ page }) => {
    await entrarComo(page);
    await abrirAsistente(page);
    await pasoUnoColectiva(page, numeroUnico('COL'));
    await siguiente(page, 2);
    await fechasPasoDos(page);
    const placa = placaUnica();
    await agregarFila(page, 0, placa, '650000');
    await expect(page.getByTestId('borrador-estado')).toHaveText('Borrador guardado');

    await page.goto('/polizas');
    await page.goto('/polizas/nueva');
    await page.getByTestId('btn-retomar-borrador').click();
    await expect(page.getByTestId('paso-actual')).toHaveText('Paso 2 de 4');
    await expect(page.getByTestId('riesgo-placa')).toHaveValue(placa);
    await expect(page.getByTestId('riesgo-prima_neta')).toHaveValue('650.000');
    await expect(page.getByTestId('riesgos-total')).toHaveText('$ 650.000');
    await page.request.delete('/api/polizas/borrador', { headers: { 'X-AMER-Solicitud': '1' } });
  });
});

test.describe('Requirement · Pestaña Riesgos de la póliza colectiva', () => {
  test('@regresion Ver los riesgos de la póliza', async ({ page }, testInfo) => {
    await entrarComo(page);
    const placas = [placaUnica(), placaUnica(), placaUnica()];
    const poliza = await emitirColectiva(page, placas.map((p, i) => riesgo(p, '400000', masDias(0), i + 1)));
    const [primero] = await riesgosPorApi(page, poliza.id);
    expect((await llamarApi(page, 'POST', `/riesgos/${primero.id}/retirar`, { fecha_retiro: masDias(1) })).estado).toBe(200);

    await page.goto(`/polizas/${poliza.id}`);
    await abrirPestana(page, 'riesgos');
    await expect(page.getByTestId('riesgos-chip-activos')).toContainText('2');
    await expect(page.getByTestId('riesgos-chip-retirados')).toContainText('1');
    await expect(page.getByTestId('riesgo-registro-placa')).toHaveText(placas.slice(1));
    await page.getByTestId('riesgos-chip-retirados').click();
    await expect(page.getByTestId('riesgo-registro-placa')).toHaveText([placas[0]]);
    await page.getByTestId('riesgos-chip-todos').click();
    await expect(page.getByTestId('riesgo-registro')).toHaveCount(3);
    await page.getByTestId('riesgos-buscador').fill(placas[2].toLowerCase());
    await expect(page.getByTestId('riesgo-registro-placa')).toHaveText([placas[2]]);
    await page.screenshot({ path: testInfo.outputPath('hu-050-pestana.png'), fullPage: true });

    // Una póliza que no es colectiva no tiene la pestaña.
    const individual = await idDePoliza(page, '994-0024-14');
    await page.goto(`/polizas/${individual}`);
    await expect(page.getByTestId('tab-anexos')).toBeVisible();
    await expect(page.getByTestId('tab-riesgos')).toHaveCount(0);
  });
});

test.describe('Requirement · Agregar y retirar riesgos después de emitir', () => {
  test('@regresion Agregar un riesgo después de emitir', async ({ page }) => {
    await entrarComo(page);
    const poliza = await emitirColectiva(page, [riesgo(placaUnica(), '400000')]);
    await page.goto(`/polizas/${poliza.id}`);
    await abrirPestana(page, 'riesgos');

    const placa = placaUnica();
    await page.getByTestId('btn-nuevo-riesgo').click();
    await page.getByTestId('nuevo-riesgo-placa').fill(placa);
    await page.getByTestId('nuevo-riesgo-nombre_asegurado').fill('Empleada Ficticia Dos');
    await page.getByTestId('nuevo-riesgo-numero_identificacion').fill('100000002');
    await page.getByTestId('nuevo-riesgo-prima_neta').fill('900000');
    await page.getByTestId('btn-guardar-riesgo').click();

    await expect(page.getByTestId('riesgo-registro')).toHaveCount(2);
    await expect(page.getByTestId('tab-riesgos')).toContainText('2');
    await expect(page.getByTestId('riesgos-aviso-anexo')).toContainText('Si este movimiento cambia el valor de la póliza, registra un anexo');
    const { cuerpo } = await llamarApi<Detalle>(page, 'GET', `/polizas/${poliza.id}`);
    expect(Number(cuerpo.liquidacion.prima_neta)).toBe(400000);

    await page.getByTestId('btn-riesgos-registrar-anexo').click();
    await expect(page.getByTestId('tab-anexos')).toHaveClass(/\bon\b/);
    await expect(page.getByTestId('anexo-motivo')).toBeVisible();

    await page.goto(`/polizas/${poliza.id}`);
    await abrirPestana(page, 'bitacora');
    await expect(page.getByTestId('historial-item').filter({ hasText: `Ingresó el riesgo de la placa ${placa}` })).toHaveCount(1);
  });

  test('@regresion Retirar un riesgo', async ({ page }) => {
    await entrarComo(page);
    const placa = placaUnica();
    const poliza = await emitirColectiva(page, [riesgo(placa, '400000'), riesgo(placaUnica(), '300000', masDias(0), 2)]);
    await page.goto(`/polizas/${poliza.id}`);
    await abrirPestana(page, 'riesgos');

    await page.getByTestId('riesgo-registro').filter({ hasText: placa }).getByTestId('btn-retirar-riesgo').click();
    await page.getByTestId('retirar-riesgo-fecha').fill(masDias(2));
    await page.getByTestId('retirar-riesgo-observacion').fill('Vendió el vehículo');
    await page.getByTestId('btn-confirmar-retiro').click();

    await expect(page.getByTestId('riesgo-registro')).toHaveCount(1);
    await expect(page.getByTestId('tab-riesgos')).toContainText('1');
    await page.getByTestId('riesgos-chip-retirados').click();
    const retirado = page.getByTestId('riesgo-registro');
    await expect(retirado.getByTestId('riesgo-registro-estado')).toHaveText('Retirado');
    await expect(retirado.getByTestId('riesgo-registro-retiro')).toContainText('Vendió el vehículo');

    await abrirPestana(page, 'bitacora');
    const evento = page.getByTestId('historial-item').filter({ hasText: `Retiró el riesgo de la placa ${placa}` });
    await expect(evento).toHaveCount(1);
    await expect(evento.getByTestId('historial-tipo')).toHaveText('Riesgo');
  });

  test('@regresion Sin permiso de edición', async ({ browser, page: admin }) => {
    await entrarComo(admin);
    const poliza = await emitirColectiva(admin, [riesgo(placaUnica(), '400000')]);
    const [uno] = await riesgosPorApi(admin, poliza.id);

    // El asesor comercial no puede editar una póliza de la administradora (alcance Propias).
    const contexto = await browser.newContext();
    const page = await contexto.newPage();
    await entrarComo(page, 'asesor');
    const agregar = await llamarApi(page, 'POST', `/polizas/${poliza.id}/riesgos`, riesgo(placaUnica(), '100000'));
    expect(agregar.estado).toBe(403);
    expect((await llamarApi(page, 'POST', `/riesgos/${uno.id}/retirar`, { fecha_retiro: masDias(1) })).estado).toBe(403);
    await page.goto(`/polizas/${poliza.id}`);
    await abrirPestana(page, 'riesgos');
    await expect(page.getByTestId('riesgo-registro')).toHaveCount(1);
    await expect(page.getByTestId('btn-nuevo-riesgo')).toHaveCount(0);
    await expect(page.getByTestId('btn-retirar-riesgo')).toHaveCount(0);
    await expect(page.getByTestId('btn-cargar-tarjeta')).toHaveCount(0);
    await expect(page.getByTestId('btn-descargar-riesgos')).toBeVisible();
    await contexto.close();
  });
});

test.describe('Requirement · Tarjeta de propiedad por riesgo', () => {
  test('@regresion Cargar la tarjeta de una placa', async ({ page }) => {
    await entrarComo(page);
    const placa = placaUnica();
    const poliza = await emitirColectiva(page, [riesgo(placa, '400000')]);
    await page.goto(`/polizas/${poliza.id}`);
    await abrirPestana(page, 'riesgos');

    await expect(page.getByTestId('riesgo-tarjeta-sin')).toBeVisible();
    await page.getByTestId('riesgo-tarjeta-archivo').setInputFiles(pdfComo(`tarjeta-${placa}.pdf`));
    await expect(page.getByTestId('riesgo-tarjeta-descargar')).toHaveText(`tarjeta-${placa}.pdf`);

    await abrirPestana(page, 'archivos');
    const fila = page.getByTestId('archivo-fila').filter({ hasText: `tarjeta-${placa}.pdf` });
    await expect(fila).toHaveCount(1);
    await expect(fila).toContainText('Tarjeta de propiedad');
  });
});

test.describe('Requirement · Descargar los riesgos', () => {
  test('@regresion Descargar riesgos en Excel', async ({ page }, testInfo) => {
    await entrarComo(page);
    const placas = [placaUnica(), placaUnica()];
    const poliza = await emitirColectiva(page, placas.map((p, i) => riesgo(p, '400000', masDias(0), i + 1)));
    const [primero] = await riesgosPorApi(page, poliza.id);
    await llamarApi(page, 'POST', `/riesgos/${primero.id}/retirar`, { fecha_retiro: masDias(1) });

    await page.goto(`/polizas/${poliza.id}`);
    await abrirPestana(page, 'riesgos');
    await page.getByTestId('riesgos-chip-todos').click();
    await expect(page.getByTestId('riesgo-registro')).toHaveCount(2);
    const [descarga] = await Promise.all([page.waitForEvent('download'), page.getByTestId('btn-descargar-riesgos').click()]);
    expect(descarga.suggestedFilename()).toMatch(/^riesgos-COL-.+\.xlsx$/);
    const ruta = testInfo.outputPath('riesgos.xlsx');
    await descarga.saveAs(ruta);

    const filas = JSON.parse(
      enLaBaseDePruebas(
        'import json; from openpyxl import load_workbook;' +
          `hoja = load_workbook(${JSON.stringify(ruta)}).active;` +
          'print(json.dumps([[str(c) if c is not None else None for c in f] for f in hoja.iter_rows(values_only=True)]))',
      ),
    ) as (string | null)[][];
    expect(filas[0]).toEqual([
      'Placa',
      'Asegurado',
      'Identificación',
      'Fecha de ingreso',
      'Fecha de retiro',
      'Estado',
      'Prima neta',
      'Tiene tarjeta',
    ]);
    expect(filas.slice(1).map((f) => [f[0], f[5], f[7]])).toEqual([
      [placas[0], 'Retirado', 'No'],
      [placas[1], 'Activo', 'No'],
    ]);
  });
});

test.describe('Requirement · Renovar una colectiva con riesgos', () => {
  test('@regresion Renovar una colectiva con riesgos', async ({ page }) => {
    await entrarComo(page);
    const placas = [placaUnica(), placaUnica(), placaUnica()];
    const inicio = masDias(-355);
    const poliza = await emitirColectiva(
      page,
      placas.map((p, i) => riesgo(p, String(300000 + i * 100000), inicio, i + 1)),
      { fecha_inicio: inicio, fecha_fin: masDias(10) },
    );
    const lista = await riesgosPorApi(page, poliza.id);
    // El primero con tarjeta; el tercero retirado.
    const tarjeta = await page.request.post(`/api/riesgos/${lista[0].id}/tarjeta`, {
      headers: { 'X-AMER-Solicitud': '1' },
      multipart: { archivo: pdfComo('tarjeta-renovacion.pdf') },
    });
    expect(tarjeta.status()).toBe(201);
    await llamarApi(page, 'POST', `/riesgos/${lista[2].id}/retirar`, { fecha_retiro: masDias(0) });

    await page.goto(`/polizas/${poliza.id}/renovar`);
    await expect(page.getByTestId('paso-actual')).toHaveText('Paso 1 de 4');
    const numero = numeroUnico('REN');
    await page.getByTestId('campo-numero').fill(numero);
    await siguiente(page, 2);
    await expect(page.getByTestId('riesgo-placa')).toHaveCount(2);
    await expect(page.getByTestId('riesgo-placa').nth(0)).toHaveValue(placas[0]);
    await expect(page.getByTestId('riesgo-placa').nth(1)).toHaveValue(placas[1]);
    await expect(page.getByTestId('riesgo-fecha_ingreso').nth(1)).toHaveValue(masDias(11));
    await siguiente(page, 3);
    await expect(page.getByTestId('campo-prima_neta')).toHaveValue('700.000');
    await siguiente(page, 4);
    // La cédula se toma de la póliza anterior; la póliza nueva se carga.
    await page.getByTestId('campo-fecha_expedicion').fill(masDias(0));
    await cargarDocumentosEnAsistente(page, ['poliza']);
    await page.getByTestId('btn-confirmar-poliza').click();
    await expect(page).toHaveURL(/\/polizas\/\d+$/);
    await expect(page.getByTestId('poliza-numero')).toHaveText(numero);

    await abrirPestana(page, 'riesgos');
    await expect(page.getByTestId('riesgo-registro-placa')).toHaveText([placas[0], placas[1]]);
    await expect(page.getByTestId('riesgo-tarjeta-descargar')).toHaveText('tarjeta-renovacion.pdf');
  });
});
