/**
 * HU-032 — Documentos obligatorios por ramo principal.
 *
 * Un `test()` por cada `#### Scenario` de
 * `openspec/changes/archive/2026-11-28-hu-032-documentos-obligatorios/specs/documentos-obligatorios/spec.md`
 * y de su delta de `archivos-poliza` (sincronizados en `openspec/specs/`). Los dos escenarios de la
 * importación (`manage.py importar_archivos`) son de consola y los cubren las pruebas de pytest
 * (`apps/importacion/tests/test_archivos.py`).
 *
 * Usa la semilla: Allianz Seguros está asociada al ramo "Autos/Vehículos · Vehículos livianos" y la
 * línea Autos/Vehículos exige póliza, tarjeta de propiedad y cédula (migración 0008). Los clientes
 * y las pólizas de cada prueba son propios; los archivos, ficticios (`e2e/fixtures/`).
 */

import { expect, test, type Page } from '@playwright/test';
import { entrarComo, llamarApi, nombreUnico } from '../apoyo/catalogos';
import {
  cargarDocumentosEnAsistente,
  emitirConDocumentosPorApi,
  pdfComo,
  TRES_DOCUMENTOS,
} from '../apoyo/documentos';
import { abrirPestana, masDias } from '../apoyo/expediente';
import { crearClientePorApi, crearPolizaEnBase, numeroUnico } from '../apoyo/polizas';

const ASEGURADORA = 'Allianz Seguros';
const RAMO = 'Autos/Vehículos · Vehículos livianos';
const PRINCIPALES = '/configuracion/ramos-principales';
const CABECERAS = { 'X-AMER-Solicitud': '1' };

type RamoPrincipalApi = { id: number; nombre: string; documentos_obligatorios: string[] };
type DetalleApi = {
  id: number;
  numero: string;
  contadores: { archivos: number };
  documentos: { pendientes: { tipo: string }[] };
};
type ArchivoApi = { nombre: string; tipo_documento: string | null; tipo_documento_texto: string | null };

/** Ids de Allianz y de Autos · Vehículos livianos (semilla). */
async function configAutos(page: Page) {
  const aseguradoras = await llamarApi<{ id: number; nombre: string }[]>(page, 'GET', '/aseguradoras?activa=true');
  const ramos = await llamarApi<{ id: number; subramo: string }[]>(page, 'GET', '/ramos?activo=true');
  return {
    aseguradora_id: aseguradoras.cuerpo.find((a) => a.nombre === ASEGURADORA)!.id,
    ramo_id: ramos.cuerpo.find((r) => r.subramo === 'Vehículos livianos')!.id,
  };
}

async function datosAutos(page: Page, extra: Record<string, unknown> = {}) {
  return {
    tipo: 'Individual',
    numero: numeroUnico('AUT32'),
    cliente_id: await crearClientePorApi(page),
    ...(await configAutos(page)),
    fecha_inicio: masDias(0),
    fecha_expedicion: (extra.fecha_inicio as string | undefined) ?? masDias(0), // HU-051: obligatoria
    fecha_fin: masDias(365),
    riesgo: 'Placa FIC-032',
    prima_neta: '1000000',
    ...extra,
  };
}

/** Abre el asistente sin borrador y llega al paso 4 con una póliza de autos para `clienteId`. */
async function asistenteHastaElPasoCuatro(page: Page, clienteId: number): Promise<string> {
  await page.request.delete('/api/polizas/borrador', { headers: CABECERAS });
  await page.goto(`/polizas/nueva?cliente=${clienteId}`);
  await expect(page.getByTestId('campo-cliente_id')).toHaveValue(/^Tomador E2E/);
  const numero = numeroUnico('AUT32');
  await page.getByTestId('campo-numero').fill(numero);
  await page.getByTestId('campo-aseguradora_id').selectOption({ label: ASEGURADORA });
  await page.getByTestId('campo-ramo_id').selectOption({ label: RAMO });
  await page.getByTestId('btn-siguiente').click();
  await expect(page.getByTestId('paso-actual')).toHaveText('Paso 2 de 4');
  await page.getByTestId('campo-fecha_inicio').fill(masDias(0));
  await page.getByTestId('campo-fecha_fin').fill(masDias(365));
  await page.getByTestId('campo-riesgo').fill('Placa FIC-032');
  await page.getByTestId('btn-siguiente').click();
  await expect(page.getByTestId('paso-actual')).toHaveText('Paso 3 de 4');
  await page.getByTestId('campo-prima_neta').fill('1000000');
  await page.getByTestId('btn-siguiente').click();
  await expect(page.getByTestId('paso-actual')).toHaveText('Paso 4 de 4');
  await page.getByTestId('campo-fecha_expedicion').fill(masDias(0)); // HU-051: obligatoria
  await expect(page.getByTestId('documentos-obligatorios')).toBeVisible();
  return numero;
}

async function archivosDe(page: Page, polizaId: number): Promise<ArchivoApi[]> {
  const { estado, cuerpo } = await llamarApi<ArchivoApi[]>(page, 'GET', `/polizas/${polizaId}/archivos`);
  expect(estado).toBe(200);
  return cuerpo;
}

async function totalPorNumero(page: Page, numero: string, filtro = '') {
  const { cuerpo } = await llamarApi<{ total: number }>(page, 'GET', `/polizas?q=${encodeURIComponent(numero)}${filtro}`);
  return cuerpo.total;
}

test.beforeEach(async ({ page }) => {
  await entrarComo(page);
});

test.describe('Requirement · Documentos obligatorios configurables por ramo principal', () => {
  test('@regresion El administrador configura los documentos de una línea', async ({ page }, testInfo) => {
    const nombre = nombreUnico('Hogar Docs');
    await page.goto(PRINCIPALES);
    await expect(page.getByTestId('ramo-principal-fila').first()).toBeVisible();

    await page.getByTestId('btn-crear-ramo-principal').click();
    await page.getByTestId('ramo-principal-nombre').fill(nombre);
    await page.getByTestId('ramo-principal-documento-poliza').getByRole('switch').click();
    await page.getByTestId('ramo-principal-documento-tarjeta_propiedad').getByRole('switch').click();
    await page.screenshot({ path: testInfo.outputPath('hu-032-configurar-modal.png'), fullPage: true });
    const [alta] = await Promise.all([
      page.waitForResponse(
        (r) => new URL(r.url()).pathname === '/api/parametros/ramos-principales' && r.request().method() === 'POST',
      ),
      page.getByTestId('btn-guardar-ramo-principal').click(),
    ]);

    expect(alta.status()).toBe(201);
    expect(((await alta.json()) as RamoPrincipalApi).documentos_obligatorios).toEqual(['poliza', 'tarjeta_propiedad']);
    await page.getByTestId('ramo-principal-buscador').fill(nombre);
    const fila = page.getByTestId('ramo-principal-fila');
    await expect(fila).toHaveCount(1);
    await expect(fila.getByTestId('ramo-principal-documentos')).toHaveText('PólizaTarjeta de propiedad');
    await page.screenshot({ path: testInfo.outputPath('hu-032-configurar-listado.png'), fullPage: true });
  });

  test('@regresion Tipo de documento desconocido', async ({ page }) => {
    const nombre = nombreUnico('Linea Docs');
    const { cuerpo: linea } = await llamarApi<RamoPrincipalApi>(page, 'POST', '/parametros/ramos-principales', {
      nombre,
      documentos_obligatorios: ['poliza'],
    });

    const { estado } = await llamarApi(page, 'PUT', `/parametros/ramos-principales/${linea.id}`, {
      nombre,
      documentos_obligatorios: ['pasaporte'],
    });

    expect(estado).toBe(422);
    const { cuerpo } = await llamarApi<RamoPrincipalApi[]>(
      page,
      'GET',
      `/parametros/ramos-principales?q=${encodeURIComponent(nombre)}`,
    );
    expect(cuerpo[0].documentos_obligatorios).toEqual(['poliza']);
  });

  test('@regresion Autos/Vehículos viene configurada', async ({ page }, testInfo) => {
    await page.goto(PRINCIPALES);
    await page.getByTestId('ramo-principal-buscador').fill('Autos');
    const fila = page.getByTestId('ramo-principal-fila').filter({ hasText: 'Autos/Vehículos' });
    await expect(fila).toHaveCount(1);
    await expect(fila.getByTestId('ramo-principal-documentos')).toHaveText('PólizaTarjeta de propiedadCédula');
    await page.screenshot({ path: testInfo.outputPath('hu-032-autos-configurada.png'), fullPage: true });

    const { cuerpo } = await llamarApi<RamoPrincipalApi[]>(page, 'GET', '/parametros/ramos-principales?q=Cumplimiento');
    expect(cuerpo.find((l) => l.nombre === 'Cumplimiento')!.documentos_obligatorios).toEqual([]);
  });
});

test.describe('Requirement · La emisión exige los documentos de la línea', () => {
  test('@regresion Póliza de autos sin documentos', async ({ page }, testInfo) => {
    const clienteId = await crearClientePorApi(page);
    const numero = await asistenteHastaElPasoCuatro(page, clienteId);

    await page.getByTestId('btn-confirmar-poliza').click();

    await expect(page.getByTestId('paso-actual')).toHaveText('Paso 4 de 4');
    for (const tipo of TRES_DOCUMENTOS) {
      await expect(page.getByTestId(`error-documento_${tipo}`)).toContainText('es obligatorio');
    }
    await page.screenshot({ path: testInfo.outputPath('hu-032-sin-documentos.png'), fullPage: true });
    // El servidor tampoco la acepta sin ellos, ni por el endpoint JSON.
    const json = await llamarApi<{ campo: string }>(page, 'POST', '/polizas', await datosAutos(page, { numero }));
    expect(json.estado).toBe(422);
    expect(json.cuerpo.campo).toMatch(/^documento_/);
    expect(await totalPorNumero(page, numero)).toBe(0);
  });

  test('@regresion Póliza de autos con sus documentos', async ({ page }, testInfo) => {
    const clienteId = await crearClientePorApi(page);
    const numero = await asistenteHastaElPasoCuatro(page, clienteId);

    await cargarDocumentosEnAsistente(page);
    await page.screenshot({ path: testInfo.outputPath('hu-032-con-documentos-paso4.png'), fullPage: true });
    await page.getByTestId('btn-confirmar-poliza').click();

    await expect(page).toHaveURL(/\/polizas$/);
    const fila = page.getByTestId('poliza-fila').filter({ hasText: numero });
    await expect(fila).toHaveCount(1);
    await expect(fila.getByTestId('poliza-tag-documentos')).toHaveCount(0);
    await fila.click();
    await expect(page.getByTestId('poliza-numero')).toHaveText(numero);
    await expect(page.getByTestId('poliza-documentos-pendientes')).toHaveCount(0);
    await abrirPestana(page, 'archivos');
    await expect(page.getByTestId('archivo-fila')).toHaveCount(3);
    const tipos = (await page.getByTestId('archivo-tipo-documento').allTextContents()).sort();
    expect(tipos).toEqual(['Cédula', 'Póliza', 'Tarjeta de propiedad']);
    await page.screenshot({ path: testInfo.outputPath('hu-032-con-documentos-archivos.png'), fullPage: true });
  });

  test('@regresion Un documento inválido no deja nada guardado', async ({ page }) => {
    const datos = await datosAutos(page);
    const respuesta = await page.request.post('/api/polizas/con-documentos', {
      headers: CABECERAS,
      multipart: {
        datos: JSON.stringify(datos),
        documento_poliza: pdfComo('poliza.pdf'),
        documento_tarjeta_propiedad: { name: 'tarjeta.exe', mimeType: 'application/octet-stream', buffer: Buffer.from('MZ') },
        documento_cedula: pdfComo('cedula.pdf'),
      },
    });

    expect(respuesta.status()).toBe(422);
    expect(((await respuesta.json()) as { campo: string }).campo).toBe('documento_tarjeta_propiedad');
    expect(await totalPorNumero(page, String(datos.numero))).toBe(0);
  });

  test('@regresion Línea sin documentos obligatorios', async ({ page }) => {
    const { cuerpo: lineas } = await llamarApi<RamoPrincipalApi[]>(page, 'GET', '/parametros/ramos-principales?q=Cumplimiento');
    expect(lineas.find((l) => l.nombre === 'Cumplimiento')!.documentos_obligatorios).toEqual([]);
    const ramos = await llamarApi<{ id: number; subramo: string; comisiones: { aseguradora_id: number }[] }[]>(
      page,
      'GET',
      '/ramos?activo=true',
    );
    const cumplimiento = ramos.cuerpo.find((r) => r.subramo === 'Cumplimiento')!;

    const { estado, cuerpo } = await llamarApi<DetalleApi>(page, 'POST', '/polizas', {
      numero: numeroUnico('CUM32'),
      cliente_id: await crearClientePorApi(page),
      aseguradora_id: cumplimiento.comisiones[0].aseguradora_id,
      ramo_id: cumplimiento.id,
      fecha_inicio: masDias(0),
      fecha_expedicion: masDias(0), // HU-051: obligatoria
      fecha_fin: masDias(365),
      riesgo: 'Contrato ficticio',
      prima_neta: '1000000',
    });

    expect(estado, JSON.stringify(cuerpo)).toBe(201);
    expect(cuerpo.documentos.pendientes).toEqual([]);
  });
});

test.describe('Requirement · La cédula del cliente cumple el requisito', () => {
  test('@regresion Cédula ya registrada en el cliente', async ({ page }, testInfo) => {
    const clienteId = await crearClientePorApi(page);
    const cedula = await page.request.post(`/api/clientes/${clienteId}/archivos`, {
      headers: CABECERAS,
      multipart: { archivo: pdfComo('cedula-tomador.pdf'), tipo_documento: 'cedula' },
    });
    expect(cedula.status()).toBe(201);
    const numero = await asistenteHastaElPasoCuatro(page, clienteId);

    await expect(page.getByTestId('documento-cedula-cumplido')).toHaveText('Ya está en la ficha del cliente');
    await expect(page.getByTestId('documento-cedula-cargar')).toHaveCount(0);
    await cargarDocumentosEnAsistente(page, ['poliza', 'tarjeta_propiedad']);
    await page.screenshot({ path: testInfo.outputPath('hu-032-cedula-del-cliente.png'), fullPage: true });
    await page.getByTestId('btn-confirmar-poliza').click();

    await expect(page).toHaveURL(/\/polizas$/);
    const { cuerpo } = await llamarApi<{ resultados: { id: number; numero: string; documentos_pendientes: unknown[] }[] }>(
      page,
      'GET',
      `/polizas?q=${numero}`,
    );
    expect(cuerpo.resultados).toHaveLength(1);
    expect(cuerpo.resultados[0].documentos_pendientes).toEqual([]);
    const tipos = (await archivosDe(page, cuerpo.resultados[0].id)).map((a) => a.tipo_documento).sort();
    expect(tipos).toEqual(['poliza', 'tarjeta_propiedad']);
  });
});

test.describe('Requirement · La renovación exige los documentos y hereda los del vehículo y el tomador', () => {
  async function autosPorVencer(page: Page) {
    const { estado, cuerpo } = await emitirConDocumentosPorApi<DetalleApi>(
      page,
      await datosAutos(page, { fecha_inicio: masDias(-355), fecha_fin: masDias(10) }),
    );
    expect(estado, JSON.stringify(cuerpo)).toBe(201);
    return cuerpo;
  }

  test('@regresion Renovación con los documentos de la anterior', async ({ page }, testInfo) => {
    const origen = await autosPorVencer(page);
    await page.goto(`/polizas/${origen.id}/renovar`);
    await expect(page.getByTestId('campo-cliente_id')).toHaveValue(/^Tomador E2E/);
    const numero = numeroUnico('REN32');
    await page.getByTestId('campo-numero').fill(numero);
    await page.getByTestId('paso-4').click();
    await page.getByTestId('campo-fecha_expedicion').fill(masDias(0)); // HU-051: obligatoria

    await expect(page.getByTestId('documento-tarjeta_propiedad-cumplido')).toHaveText('Se toma de la póliza anterior');
    // HU-057: la emisión de la anterior dejó la cédula en la ficha, que tiene prioridad (HU-032 D5).
    await expect(page.getByTestId('documento-cedula-cumplido')).toHaveText('Ya está en la ficha del cliente');
    await cargarDocumentosEnAsistente(page, ['poliza']);
    await page.screenshot({ path: testInfo.outputPath('hu-032-renovacion-paso4.png'), fullPage: true });
    await page.getByTestId('btn-confirmar-poliza').click();

    await expect(page.getByTestId('poliza-numero')).toHaveText(numero);
    await expect(page.getByTestId('poliza-documentos-pendientes')).toHaveCount(0);
    await abrirPestana(page, 'archivos');
    await expect(page.getByTestId('archivo-fila')).toHaveCount(2);
    const nombres = (await page.getByTestId('archivo-nombre').allTextContents()).sort();
    expect(nombres).toEqual(['poliza-ficticio.pdf', 'tarjeta_propiedad-ficticio.pdf']);
    await page.screenshot({ path: testInfo.outputPath('hu-032-renovacion-archivos.png'), fullPage: true });
  });

  test('@regresion Renovación sin la póliza nueva', async ({ page }) => {
    const origen = await autosPorVencer(page);
    const { cuerpo: propuesta } = await llamarApi<{ datos: Record<string, unknown> }>(
      page,
      'GET',
      `/polizas/${origen.id}/renovacion`,
    );
    const datos = { ...propuesta.datos };
    delete datos.cliente_nombre;

    const { estado, cuerpo } = await emitirConDocumentosPorApi<{ campo: string }>(
      page,
      { ...datos, numero: numeroUnico('REN32'), fecha_expedicion: masDias(0) },
      [],
      `/polizas/${origen.id}/renovar/con-documentos`,
    );

    expect(estado).toBe(422);
    expect(cuerpo.campo).toBe('documento_poliza');
    const { cuerpo: anterior } = await llamarApi<{ estado: string }>(page, 'GET', `/polizas/${origen.id}`);
    expect(anterior.estado).toBe('Vigente');
  });
});

test.describe('Requirement · Indicador de documentos pendientes', () => {
  /** Una póliza de autos registrada como las importadas: directo en la base, sin archivos. */
  async function polizaAnterior(page: Page) {
    const numero = numeroUnico('LEG32');
    const id = crearPolizaEnBase({ numero, clienteId: await crearClientePorApi(page) });
    return { id, numero };
  }

  test('@regresion Póliza anterior sin documentos', async ({ page }, testInfo) => {
    const { id } = await polizaAnterior(page);

    await page.goto(`/polizas/${id}`);

    const aviso = page.getByTestId('poliza-documentos-pendientes');
    await expect(aviso).toBeVisible();
    await expect(page.getByTestId('poliza-documentos-pendientes-lista')).toHaveText(
      'Póliza, Tarjeta de propiedad y Cédula',
    );
    await page.screenshot({ path: testInfo.outputPath('hu-032-pendientes-detalle.png'), fullPage: true });
  });

  test('@regresion Marca y filtro en el listado', async ({ page }, testInfo) => {
    const anterior = await polizaAnterior(page);
    const completa = await emitirConDocumentosPorApi(page, await datosAutos(page));
    expect(completa.estado).toBe(201);
    expect(await totalPorNumero(page, anterior.numero, '&documentos=pendientes')).toBe(1);
    expect(await totalPorNumero(page, completa.cuerpo.numero, '&documentos=pendientes')).toBe(0);

    await page.goto('/polizas');
    await expect(page.getByTestId('poliza-fila').first()).toBeVisible();
    // Se cuenta después de la respuesta filtrada: antes la tabla todavía es la de sin filtro.
    const [filtrada] = await Promise.all([
      page.waitForResponse(
        (r) => new URL(r.url()).pathname === '/api/polizas' && new URL(r.url()).searchParams.get('documentos') === 'pendientes',
      ),
      page.getByTestId('poliza-filtro-documentos').selectOption('pendientes'),
    ]);

    await expect(page).toHaveURL(/documentos=pendientes/);
    const { resultados } = (await filtrada.json()) as { resultados: unknown[] };
    const filas = page.getByTestId('poliza-fila');
    await expect(filas).toHaveCount(resultados.length);
    const cantidad = await filas.count();
    for (let i = 0; i < cantidad; i += 1) {
      await expect(filas.nth(i).getByTestId('poliza-tag-documentos')).toHaveText('DOCS');
    }
    await expect(filas.first().getByTestId('poliza-tag-documentos')).toHaveAttribute('title', /^Documentos pendientes: /);
    await page.screenshot({ path: testInfo.outputPath('hu-032-pendientes-listado.png'), fullPage: true });
  });

  test('@regresion Cargar el documento que faltaba', async ({ page }, testInfo) => {
    const { id } = await polizaAnterior(page);
    await page.goto(`/polizas/${id}`);
    await expect(page.getByTestId('poliza-documentos-pendientes')).toBeVisible();

    await page.getByTestId('btn-ir-archivos').click();
    await page.getByTestId('archivo-tipo').selectOption('tarjeta_propiedad');
    await page.getByTestId('archivo-carga').setInputFiles(pdfComo('tarjeta-propiedad.pdf'));

    await expect(page.getByTestId('archivo-fila')).toHaveCount(1);
    await expect(page.getByTestId('poliza-documentos-pendientes-lista')).toHaveText('Póliza y Cédula');
    await page.screenshot({ path: testInfo.outputPath('hu-032-pendiente-cargado.png'), fullPage: true });
  });
});

test.describe('Requirement · Tipo de documento del archivo de la póliza', () => {
  test('@regresion Carga con tipo de documento', async ({ page }, testInfo) => {
    const { estado, cuerpo } = await emitirConDocumentosPorApi<DetalleApi>(page, await datosAutos(page));
    expect(estado).toBe(201);
    await page.goto(`/polizas/${cuerpo.id}`);
    await abrirPestana(page, 'archivos');

    await page.getByTestId('archivo-tipo').selectOption('tarjeta_propiedad');
    await page.getByTestId('archivo-carga').setInputFiles(pdfComo('tarjeta-actualizada.pdf'));

    const fila = page.getByTestId('archivo-fila').filter({ hasText: 'tarjeta-actualizada.pdf' });
    await expect(fila).toHaveCount(1);
    await expect(fila.getByTestId('archivo-tipo-documento')).toHaveText('Tarjeta de propiedad');
    await page.screenshot({ path: testInfo.outputPath('hu-032-carga-con-tipo.png'), fullPage: true });
  });

  test('@regresion Tipo desconocido', async ({ page }) => {
    const { cuerpo } = await emitirConDocumentosPorApi<DetalleApi>(page, await datosAutos(page));
    const respuesta = await page.request.post(`/api/polizas/${cuerpo.id}/archivos`, {
      headers: CABECERAS,
      multipart: { archivo: pdfComo('otro.pdf'), tipo_documento: 'pasaporte' },
    });

    expect(respuesta.status()).toBe(422);
    expect(((await respuesta.json()) as { campo: string }).campo).toBe('tipo_documento');
    expect(await archivosDe(page, cuerpo.id)).toHaveLength(3);
  });
});
