/**
 * HU-044 — Emisión de póliza: contrato, número único, cliente nuevo y observaciones.
 *
 * Un `test()` por cada `#### Scenario` nuevo o modificado de
 * `openspec/changes/archive/2026-11-30-hu-044-emision-mejoras/specs/` (sincronizados en
 * `openspec/specs/`). El escenario «Número repetido en la misma aseguradora» lo cubre
 * `hu-014-crear-poliza.spec.ts` (CA-5) con el mensaje nuevo; la deducción del tipo Contrato al
 * importar es de consola y la cubre pytest (`apps/importacion/tests/test_archivos.py`).
 *
 * Usa la semilla: la 994-0024-14 es de Berkley · Cumplimiento, una línea sin documentos
 * obligatorios, así que el asistente llega al paso 4 sin cargar nada. Clientes, pólizas, líneas y
 * archivos de cada prueba son propios y ficticios.
 */

import { expect, test, type Page } from '@playwright/test';
import { entrarComo, llamarApi, nombreUnico } from '../apoyo/catalogos';
import { cedulaNueva, sufijo } from '../apoyo/clientes';
import { emitirConDocumentosPorApi, pdfComo } from '../apoyo/documentos';
import { abrirPestana, emitirPolizaPropia, masDias } from '../apoyo/expediente';
import { crearClientePorApi, crearPolizaEnBase, idDePoliza, numeroUnico } from '../apoyo/polizas';

const CABECERAS = { 'X-AMER-Solicitud': '1' };

type DetalleApi = {
  id: number;
  numero: string;
  cliente: string;
  aseguradora: string;
  aseguradora_id: number;
  ramo_id: number;
  observaciones: string;
};
type ArchivoApi = { nombre: string; tipo_documento_texto: string | null };

/** Aseguradora y ramo de la 994-0024-14 (Berkley · Cumplimiento, sin documentos obligatorios). */
async function configCumplimiento(page: Page) {
  const { cuerpo } = await llamarApi<DetalleApi>(page, 'GET', `/polizas/${await idDePoliza(page, '994-0024-14')}`);
  return { aseguradora_id: cuerpo.aseguradora_id, ramo_id: cuerpo.ramo_id };
}

async function abrirAsistente(page: Page, query = '') {
  await page.request.delete('/api/polizas/borrador', { headers: CABECERAS });
  await page.goto(`/polizas/nueva${query}`);
  await expect(page.getByTestId('paso-actual')).toHaveText('Paso 1 de 4');
}

/** Del paso 1 al 4 con una póliza de Cumplimiento para `clienteId`; devuelve el número. */
async function hastaElPasoCuatro(page: Page, clienteId: number, observaciones = ''): Promise<string> {
  const config = await configCumplimiento(page);
  await abrirAsistente(page, `?cliente=${clienteId}`);
  await expect(page.getByTestId('campo-cliente_id')).toHaveValue(/^Tomador E2E/);
  const numero = numeroUnico('HU44');
  await page.getByTestId('campo-numero').fill(numero);
  await page.getByTestId('campo-aseguradora_id').selectOption(String(config.aseguradora_id));
  await page.getByTestId('campo-ramo_id').selectOption(String(config.ramo_id));
  await page.getByTestId('btn-siguiente').click();
  await expect(page.getByTestId('paso-actual')).toHaveText('Paso 2 de 4');
  await page.getByTestId('campo-fecha_inicio').fill(masDias(0));
  await page.getByTestId('campo-fecha_fin').fill(masDias(365));
  await page.getByTestId('campo-riesgo').fill('Contrato de obra ficticio');
  if (observaciones) await page.getByTestId('campo-observaciones').fill(observaciones);
  await page.getByTestId('btn-siguiente').click();
  await expect(page.getByTestId('paso-actual')).toHaveText('Paso 3 de 4');
  await page.getByTestId('campo-prima_neta').fill('1000000');
  await page.getByTestId('btn-siguiente').click();
  await expect(page.getByTestId('paso-actual')).toHaveText('Paso 4 de 4');
  await page.getByTestId('campo-fecha_expedicion').fill(masDias(0)); // HU-051: obligatoria
  return numero;
}

async function confirmarYObtenerId(page: Page, numero: string): Promise<number> {
  await page.getByTestId('btn-confirmar-poliza').click();
  await expect(page).toHaveURL(/\/polizas$/);
  return idDePoliza(page, numero);
}

async function archivosDe(page: Page, polizaId: number): Promise<ArchivoApi[]> {
  const { estado, cuerpo } = await llamarApi<ArchivoApi[]>(page, 'GET', `/polizas/${polizaId}/archivos`);
  expect(estado).toBe(200);
  return cuerpo;
}

// --- emision-polizas · Número de póliza único ---------------------------------------------------

test.describe('Requirement · Número de póliza único', () => {
  test('@regresion Número repetido en otra aseguradora', async ({ page }, testInfo) => {
    await entrarComo(page);
    const existente = (await emitirPolizaPropia(page)) as unknown as DetalleApi;
    const aseguradoras = await llamarApi<{ id: number; nombre: string }[]>(page, 'GET', '/aseguradoras?activa=true');
    const ramos = await llamarApi<{ id: number; subramo: string }[]>(page, 'GET', '/ramos?activo=true');
    const otra = aseguradoras.cuerpo.find((a) => a.nombre === 'Allianz Seguros')!;
    expect(otra.id).not.toBe(existente.aseguradora_id);
    await abrirAsistente(page);

    await page.getByTestId('campo-numero').fill(existente.numero.toLowerCase());
    await page.getByTestId('campo-aseguradora_id').selectOption(String(otra.id));

    const aviso = page.getByTestId('numero-existente');
    await expect(aviso).toContainText(
      `Ya existe la póliza Nº ${existente.numero} (${existente.aseguradora}, ${existente.cliente}) en otra aseguradora`,
    );
    await expect(aviso).toHaveAttribute('data-bloquea', 'no');
    await expect(aviso.getByTestId('link-poliza-existente')).toHaveText('Ir a la póliza para subir los anexos');
    await page.screenshot({ path: testInfo.outputPath('hu-044-numero-otra-aseguradora.png'), fullPage: true });
    await page.getByTestId('campo-cliente_id').fill('Andina');
    await page.getByTestId('cliente-opcion').filter({ hasText: 'Andina Construcciones SAS' }).first().click();
    await page.getByTestId('campo-ramo_id').selectOption({ label: 'Autos/Vehículos · Vehículos livianos' });
    await page.getByTestId('btn-siguiente').click();
    await expect(page.getByTestId('paso-actual')).toHaveText('Paso 2 de 4');

    // El backend también la acepta en otra aseguradora (Allianz · Autos, con sus documentos).
    const alta = await emitirConDocumentosPorApi<{ numero: string }>(page, {
      tipo: 'Individual',
      numero: existente.numero,
      cliente_id: await crearClientePorApi(page),
      aseguradora_id: otra.id,
      ramo_id: ramos.cuerpo.find((r) => r.subramo === 'Vehículos livianos')!.id,
      fecha_inicio: masDias(0),
      fecha_expedicion: masDias(0), // HU-051: obligatoria
      fecha_fin: masDias(365),
      riesgo: 'Placa FIC-044',
      prima_neta: '1000000',
    });
    expect(alta.estado).toBe(201);
  });

  test('@regresion Número escrito antes de elegir la aseguradora', async ({ page }, testInfo) => {
    await entrarComo(page);
    const existente = (await emitirPolizaPropia(page)) as unknown as DetalleApi;
    await abrirAsistente(page);

    await page.getByTestId('campo-numero').fill(existente.numero);
    const aviso = page.getByTestId('numero-existente');
    await expect(aviso).toContainText(`Ya existe la póliza Nº ${existente.numero}`);
    await expect(aviso).toHaveAttribute('data-bloquea', 'no');

    await page.getByTestId('campo-aseguradora_id').selectOption(String(existente.aseguradora_id));
    await expect(aviso).toHaveAttribute('data-bloquea', 'si');
    await expect(aviso).toContainText(
      `Ya existe la póliza Nº ${existente.numero} (${existente.aseguradora}, ${existente.cliente})`,
    );
    await page.screenshot({ path: testInfo.outputPath('hu-044-numero-misma-aseguradora.png'), fullPage: true });
    await page.getByTestId('btn-siguiente').click();
    await expect(page.getByTestId('paso-actual')).toHaveText('Paso 1 de 4');
  });

  test('@regresion Ir a la póliza existente', async ({ page }, testInfo) => {
    await entrarComo(page);
    const existente = await emitirPolizaPropia(page);
    await abrirAsistente(page);
    await page.getByTestId('campo-numero').fill(existente.numero);

    await page.getByTestId('link-poliza-existente').click();

    await expect(page).toHaveURL(new RegExp(`/polizas/${existente.id}\\?tab=archivos$`));
    await expect(page.getByTestId('poliza-numero')).toHaveText(existente.numero);
    await expect(page.getByTestId('tab-archivos')).toHaveClass(/\bon\b/);
    await page.screenshot({ path: testInfo.outputPath('hu-044-ir-a-la-poliza.png'), fullPage: true });
  });
});

// --- emision-polizas · Crear el cliente desde el asistente --------------------------------------

test.describe('Requirement · Crear el cliente desde el asistente', () => {
  test('@regresion Cliente nuevo desde el asistente', async ({ page }, testInfo) => {
    await entrarComo(page, 'tecnico');
    await abrirAsistente(page);
    const apellidos = `Rapida ${sufijo()}`;
    await page.getByTestId('campo-cliente_id').fill(`Nora ${apellidos}`);

    await page.getByTestId('btn-crear-cliente-rapido').click();
    await expect(page.getByTestId('rapido-nombres')).toHaveValue(`Nora ${apellidos}`);
    await page.getByTestId('rapido-nombres').fill('Nora');
    await page.getByTestId('rapido-apellidos').fill(apellidos);
    await page.getByTestId('rapido-documento').fill(cedulaNueva().replace(/\./g, ''));
    await page.getByTestId('rapido-telefono').fill(`31${String(Math.floor(Math.random() * 1e8)).padStart(8, '0')}`);
    await page.getByTestId('rapido-correo').fill(`nora.${sufijo()}@ejemplo.test`);
    await page.getByTestId('rapido-ciudad').fill('Sogamoso');
    await page.screenshot({ path: testInfo.outputPath('hu-044-cliente-rapido.png'), fullPage: true });
    const [respuesta] = await Promise.all([
      page.waitForResponse((r) => new URL(r.url()).pathname === '/api/clientes' && r.request().method() === 'POST'),
      page.getByTestId('btn-guardar-cliente-rapido').click(),
    ]);

    expect(respuesta.status()).toBe(201);
    const creado = (await respuesta.json()) as { id: number; nombre: string; estado: string };
    expect(creado.estado).toBe('Prospecto');
    await expect(page.getByTestId('cliente-rapido')).toHaveCount(0);
    await expect(page.getByTestId('campo-cliente_id')).toHaveValue(creado.nombre);
    await expect(page.getByTestId('btn-crear-cliente-rapido')).toHaveCount(0);
  });

  test('@regresion Posible duplicado en el diálogo', async ({ page }, testInfo) => {
    await entrarComo(page, 'tecnico');
    const apellidos = `Repetida ${sufijo()}`;
    const telefono = `+57 31${String(Math.floor(Math.random() * 1e8)).padStart(8, '0')}`;
    const { estado, cuerpo: existente } = await llamarApi<{ id: number; nombre: string }>(page, 'POST', '/clientes', {
      tipo: 'Persona',
      tipo_documento: 'C.C.',
      documento: cedulaNueva(),
      nombres: 'Marta',
      apellidos,
      telefono,
    });
    expect(estado).toBe(201);
    await abrirAsistente(page);

    await page.getByTestId('btn-crear-cliente-rapido').click();
    await page.getByTestId('rapido-nombres').fill('Marta');
    await page.getByTestId('rapido-apellidos').fill(apellidos);
    await page.getByTestId('rapido-telefono').fill(telefono);
    await page.getByTestId('rapido-ciudad').click();

    const aviso = page.getByTestId('cliente-posibles-duplicados');
    await expect(aviso).toContainText('Este cliente podría estar ya registrado');
    await expect(aviso.getByTestId('cliente-duplicado-link')).toHaveText(existente.nombre);
    await page.screenshot({ path: testInfo.outputPath('hu-044-cliente-rapido-duplicado.png'), fullPage: true });
    await aviso.getByTestId('btn-usar-duplicado').click();

    await expect(page.getByTestId('cliente-rapido')).toHaveCount(0);
    await expect(page.getByTestId('campo-cliente_id')).toHaveValue(existente.nombre);
  });

  test('@regresion Sin permiso de crear clientes', async ({ page }) => {
    // HU-049: el asesor comercial no crea clientes ni pólizas (Cobros ya hace las dos cosas).
    await entrarComo(page, 'asesor');
    await page.goto('/polizas/nueva');

    await expect(page.getByText('No tienes permiso').first()).toBeVisible();
    await expect(page.getByTestId('btn-crear-cliente-rapido')).toHaveCount(0);
  });
});

// --- emision-polizas · Observaciones al emitir --------------------------------------------------

test.describe('Requirement · Observaciones al emitir', () => {
  test('@regresion Observaciones en el resumen y en la póliza', async ({ page }, testInfo) => {
    await entrarComo(page, 'tecnico');
    const clienteId = await crearClientePorApi(page);
    const nota = 'Entregar el original firmado en la sede de Duitama';
    const numero = await hastaElPasoCuatro(page, clienteId, nota);

    await expect(page.getByTestId('resumen-observaciones')).toHaveText(nota);
    await page.screenshot({ path: testInfo.outputPath('hu-044-observaciones-resumen.png'), fullPage: true });
    const id = await confirmarYObtenerId(page, numero);

    const { cuerpo } = await llamarApi<DetalleApi>(page, 'GET', `/polizas/${id}`);
    expect(cuerpo.observaciones).toBe(nota);
    await page.goto(`/polizas/${id}`);
    await expect(page.getByTestId('poliza-observaciones-texto')).toHaveText(nota);
  });
});

// --- polizas · Observaciones de la póliza -------------------------------------------------------

test.describe('Requirement · Observaciones de la póliza', () => {
  test('@regresion Editar las observaciones', async ({ page }, testInfo) => {
    await entrarComo(page, 'tecnico');
    const poliza = await emitirPolizaPropia(page, { observaciones: 'Nota inicial' });
    await page.goto(`/polizas/${poliza.id}`);
    await expect(page.getByTestId('poliza-observaciones-texto')).toHaveText('Nota inicial');

    await page.getByTestId('btn-editar-observaciones').click();
    await page.getByTestId('campo-observaciones-poliza').fill('El cliente pide renovar con el mismo valor');
    await page.getByTestId('btn-guardar-observaciones').click();

    await expect(page.getByTestId('poliza-observaciones-texto')).toHaveText('El cliente pide renovar con el mismo valor');
    await abrirPestana(page, 'bitacora');
    const edicion = page.getByTestId('historial-item').filter({ hasText: 'Editó las observaciones' });
    await expect(edicion).toHaveCount(1);
    await expect(edicion.getByTestId('historial-cambio')).toContainText('Nota inicial');
    await expect(edicion.getByTestId('historial-cambio')).toContainText('El cliente pide renovar con el mismo valor');
    await page.screenshot({ path: testInfo.outputPath('hu-044-observaciones-historial.png'), fullPage: true });
  });

  test('@regresion Sin permiso de edición', async ({ page }) => {
    await entrarComo(page, 'tecnico');
    const clienteId = await crearClientePorApi(page);
    // HU-049: el asesor comercial consulta pólizas (aun las suyas) pero no las edita.
    const id = crearPolizaEnBase({ numero: numeroUnico('AJE'), clienteId, correoAsesor: 'carlos.rincon@amerseguros.com' });
    await page.context().clearCookies();
    await entrarComo(page, 'asesor');

    await page.goto(`/polizas/${id}`);
    await expect(page.getByTestId('poliza-observaciones-texto')).toHaveText('Sin observaciones');
    await expect(page.getByTestId('btn-editar-observaciones')).toHaveCount(0);
    const { estado } = await llamarApi(page, 'PATCH', `/polizas/${id}/observaciones`, { observaciones: 'Ajena' });
    expect(estado).toBe(403);
  });
});

// --- archivos-poliza · Tipo de documento del archivo de la póliza -------------------------------

test.describe('Requirement · Tipo de documento del archivo de la póliza', () => {
  test('@regresion Carga de un contrato', async ({ page }, testInfo) => {
    await entrarComo(page);
    const poliza = await emitirPolizaPropia(page);
    await page.goto(`/polizas/${poliza.id}`);
    await abrirPestana(page, 'archivos');

    await page.getByTestId('archivo-tipo').selectOption('contrato');
    await page.getByTestId('archivo-carga').setInputFiles(pdfComo('contrato-de-obra.pdf'));

    const fila = page.getByTestId('archivo-fila').filter({ hasText: 'contrato-de-obra.pdf' });
    await expect(fila).toHaveCount(1);
    await expect(fila.getByTestId('archivo-tipo-documento')).toHaveText('Contrato');
    await page.screenshot({ path: testInfo.outputPath('hu-044-carga-contrato.png'), fullPage: true });
  });
});

// --- documentos-obligatorios --------------------------------------------------------------------

test.describe('Requirement · Documentos obligatorios configurables por ramo principal', () => {
  test('@regresion Una línea exige el contrato', async ({ page }) => {
    await entrarComo(page);
    const { aseguradora_id } = await configCumplimiento(page);
    const linea = await llamarApi<{ id: number; documentos_obligatorios: string[] }>(
      page,
      'POST',
      '/parametros/ramos-principales',
      { nombre: nombreUnico('Cumplimiento Contrato'), documentos_obligatorios: ['contrato'] },
    );
    expect(linea.estado).toBe(201);
    expect(linea.cuerpo.documentos_obligatorios).toEqual(['contrato']);
    const ramo = await llamarApi<{ id: number }>(page, 'POST', '/ramos', {
      ramo_principal_id: linea.cuerpo.id,
      subramo: `Obra ${sufijo()}`,
      comisiones: [{ aseguradora_id, pct: '15', gastos_defecto: '0' }],
    });
    expect(ramo.estado).toBe(201);
    const datos = {
      tipo: 'Individual',
      numero: numeroUnico('CON'),
      cliente_id: await crearClientePorApi(page),
      aseguradora_id,
      ramo_id: ramo.cuerpo.id,
      fecha_inicio: masDias(0),
      fecha_expedicion: masDias(0), // HU-051: obligatoria
      fecha_fin: masDias(365),
      riesgo: 'Contrato de obra ficticio',
      prima_neta: '1000000',
    };

    const sinContrato = await emitirConDocumentosPorApi<{ campo: string }>(page, datos, []);
    expect(sinContrato.estado).toBe(422);
    expect(sinContrato.cuerpo.campo).toBe('documento_contrato');
    const respuesta = await page.request.post('/api/polizas/con-documentos', {
      headers: CABECERAS,
      multipart: { datos: JSON.stringify(datos), documento_contrato: pdfComo('contrato.pdf') },
    });
    expect(respuesta.status()).toBe(201);
  });
});

test.describe('Requirement · Contrato como documento adicional al emitir', () => {
  test('@regresion Contrato opcional al emitir', async ({ page }, testInfo) => {
    await entrarComo(page);
    const clienteId = await crearClientePorApi(page);
    const numero = await hastaElPasoCuatro(page, clienteId);

    await expect(page.getByTestId('documentos-obligatorios')).toHaveCount(0);
    const adicionales = page.getByTestId('documentos-adicionales');
    await expect(adicionales).toContainText('Contrato');
    await page.getByTestId('documento-contrato-archivo').setInputFiles(pdfComo('contrato-firmado.pdf'));
    await expect(page.getByTestId('documento-contrato-nombre')).toHaveText('contrato-firmado.pdf');
    await page.screenshot({ path: testInfo.outputPath('hu-044-contrato-adicional.png'), fullPage: true });
    const id = await confirmarYObtenerId(page, numero);

    const archivos = await archivosDe(page, id);
    expect(archivos.map((a) => [a.nombre, a.tipo_documento_texto])).toEqual([['contrato-firmado.pdf', 'Contrato']]);
  });
});
