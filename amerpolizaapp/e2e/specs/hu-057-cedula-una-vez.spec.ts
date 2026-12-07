/**
 * HU-057 — La cédula del cliente se pide una sola vez.
 *
 * Un `test()` por cada `#### Scenario` nuevo de
 * `openspec/changes/archive/2026-12-07-hu-057-cedula-una-vez/specs/documentos-obligatorios/spec.md`
 * (sincronizado en `openspec/specs/documentos-obligatorios/`). Los escenarios que ya existían los
 * cubre `hu-032-documentos-obligatorios.spec.ts`; los del comando `copiar_cedulas_a_ficha`, las
 * pruebas de pytest (`apps/polizas/tests/test_cedula_una_vez.py`).
 *
 * Usa la semilla: la línea Autos/Vehículos exige póliza, tarjeta de propiedad y cédula. La cédula
 * «anterior a HU-057» (sólo en una póliza, no en la ficha) se registra directo en la base E2E.
 * Clientes, pólizas y archivos ficticios.
 */

import { expect, test, type Page } from '@playwright/test';
import { entrarComo, llamarApi } from '../apoyo/catalogos';
import { cargarDocumentosEnAsistente, emitirConDocumentosPorApi } from '../apoyo/documentos';
import { masDias } from '../apoyo/expediente';
import { crearClientePorApi, crearPolizaEnBase, numeroUnico } from '../apoyo/polizas';
import { enLaBaseDePruebas } from '../apoyo/sesion';

const ASEGURADORA = 'Allianz Seguros';
const RAMO = 'Autos/Vehículos · Vehículos livianos';
const CABECERAS = { 'X-AMER-Solicitud': '1' };

type ArchivoApi = { nombre: string; tipo_documento: string | null };
type DetalleApi = { id: number; numero: string; documentos: { pendientes: { tipo: string }[] } };

test.describe.configure({ timeout: 90_000 });

async function datosAutos(page: Page, clienteId: number) {
  const aseguradoras = await llamarApi<{ id: number; nombre: string }[]>(page, 'GET', '/aseguradoras?activa=true');
  const ramos = await llamarApi<{ id: number; subramo: string }[]>(page, 'GET', '/ramos?activo=true');
  return {
    tipo: 'Individual',
    numero: numeroUnico('AUT57'),
    cliente_id: clienteId,
    aseguradora_id: aseguradoras.cuerpo.find((a) => a.nombre === ASEGURADORA)!.id,
    ramo_id: ramos.cuerpo.find((r) => r.subramo === 'Vehículos livianos')!.id,
    fecha_expedicion: masDias(0),
    fecha_inicio: masDias(0),
    fecha_fin: masDias(365),
    riesgo: 'Placa FIC-057',
    prima_neta: '1000000',
  };
}

/** Una cédula cargada sólo en la póliza, como quedaban antes de HU-057 (sin copia en la ficha). */
function cedulaSoloEnLaPoliza(polizaId: number): void {
  enLaBaseDePruebas(
    [
      'from django.core.files.uploadedfile import SimpleUploadedFile',
      'from apps.core import adjuntos',
      'from apps.polizas.models import ArchivoPoliza, Poliza',
      `poliza = Poliza.objects.get(pk=${polizaId})`,
      'pdf = SimpleUploadedFile("cedula-anterior.pdf", b"%PDF-1.4\\n% ficticio\\n%%EOF\\n", content_type="application/pdf")',
      'registro = adjuntos.preparar(ArchivoPoliza(poliza=poliza, tipo_documento="cedula"), pdf)',
      'registro.save()',
      'print(registro.pk)',
    ].join('\n'),
  );
}

/** Abre el asistente sin borrador y llega al paso 4 con una póliza de autos para `clienteId`. */
async function asistenteHastaElPasoCuatro(page: Page, clienteId: number): Promise<string> {
  await page.request.delete('/api/polizas/borrador', { headers: CABECERAS });
  await page.goto(`/polizas/nueva?cliente=${clienteId}`);
  await expect(page.getByTestId('campo-cliente_id')).toHaveValue(/^Tomador E2E/);
  const numero = numeroUnico('AUT57');
  await page.getByTestId('campo-numero').fill(numero);
  await page.getByTestId('campo-aseguradora_id').selectOption({ label: ASEGURADORA });
  await page.getByTestId('campo-ramo_id').selectOption({ label: RAMO });
  await page.getByTestId('btn-siguiente').click();
  await expect(page.getByTestId('paso-actual')).toHaveText('Paso 2 de 4');
  const expedicion = page.getByTestId('campo-fecha_expedicion');
  if ((await expedicion.count()) > 0 && (await expedicion.inputValue()) === '') await expedicion.fill(masDias(0));
  await page.getByTestId('campo-fecha_inicio').fill(masDias(0));
  await page.getByTestId('campo-fecha_fin').fill(masDias(365));
  await page.getByTestId('campo-riesgo').fill('Placa FIC-057');
  await page.getByTestId('btn-siguiente').click();
  await expect(page.getByTestId('paso-actual')).toHaveText('Paso 3 de 4');
  await page.getByTestId('campo-prima_neta').fill('1000000');
  await page.getByTestId('btn-siguiente').click();
  await expect(page.getByTestId('paso-actual')).toHaveText('Paso 4 de 4');
  await expect(page.getByTestId('documentos-obligatorios')).toBeVisible();
  return numero;
}

async function cedulasDeLaFicha(page: Page, clienteId: number): Promise<ArchivoApi[]> {
  const { estado, cuerpo } = await llamarApi<ArchivoApi[]>(page, 'GET', `/clientes/${clienteId}/archivos`);
  expect(estado).toBe(200);
  return cuerpo.filter((a) => a.tipo_documento === 'cedula');
}

async function pendientesDe(page: Page, polizaId: number): Promise<string[]> {
  const { cuerpo } = await llamarApi<DetalleApi>(page, 'GET', `/polizas/${polizaId}`);
  return cuerpo.documentos.pendientes.map((p) => p.tipo);
}

test.beforeEach(async ({ page }) => {
  await entrarComo(page);
});

test.describe('Requirement · La cédula del cliente cumple el requisito', () => {
  test('@regresion Cédula entregada con otra póliza del mismo cliente', async ({ page }, testInfo) => {
    const clienteId = await crearClientePorApi(page);
    const anterior = crearPolizaEnBase({ numero: numeroUnico('LEG57'), clienteId });
    cedulaSoloEnLaPoliza(anterior);
    expect(await cedulasDeLaFicha(page, clienteId)).toHaveLength(0);

    const numero = await asistenteHastaElPasoCuatro(page, clienteId);

    await expect(page.getByTestId('documento-cedula-cumplido')).toHaveText('Ya está en otra póliza del cliente');
    await expect(page.getByTestId('documento-cedula-cargar')).toHaveCount(0);
    await cargarDocumentosEnAsistente(page, ['poliza', 'tarjeta_propiedad']);
    await page.screenshot({ path: testInfo.outputPath('hu-057-cedula-otra-poliza.png'), fullPage: true });
    await page.getByTestId('btn-confirmar-poliza').click();

    await expect(page).toHaveURL(/\/polizas$/);
    const fila = page.getByTestId('poliza-fila').filter({ hasText: numero });
    await expect(fila).toHaveCount(1);
    await expect(fila.getByTestId('poliza-tag-documentos')).toHaveCount(0);
  });

  test('@regresion La cédula cargada con la póliza queda en la ficha', async ({ page }, testInfo) => {
    const clienteId = await crearClientePorApi(page);

    const { estado, cuerpo } = await emitirConDocumentosPorApi<DetalleApi>(page, await datosAutos(page, clienteId));

    expect(estado, JSON.stringify(cuerpo)).toBe(201);
    const { cuerpo: archivos } = await llamarApi<ArchivoApi[]>(page, 'GET', `/polizas/${cuerpo.id}/archivos`);
    expect(archivos.filter((a) => a.tipo_documento === 'cedula')).toHaveLength(1);
    expect(await cedulasDeLaFicha(page, clienteId)).toHaveLength(1);
    // La póliza siguiente del mismo cliente ya no la pide.
    await asistenteHastaElPasoCuatro(page, clienteId);
    await expect(page.getByTestId('documento-cedula-cumplido')).toHaveText('Ya está en la ficha del cliente');
    await page.screenshot({ path: testInfo.outputPath('hu-057-cedula-en-ficha.png'), fullPage: true });
    await page.goto(`/clientes/${clienteId}`);
    await expect(page.getByTestId('cliente-archivos').getByTestId('archivo-fila')).toHaveCount(1);
  });
});

test.describe('Requirement · Indicador de documentos pendientes', () => {
  test('@regresion La cédula de otra póliza del cliente ya no es pendiente', async ({ page }, testInfo) => {
    const clienteId = await crearClientePorApi(page);
    const sinCedula = crearPolizaEnBase({ numero: numeroUnico('LEG57'), clienteId });
    const conCedula = crearPolizaEnBase({ numero: numeroUnico('LEG57'), clienteId });
    expect(await pendientesDe(page, sinCedula)).toContain('cedula');

    cedulaSoloEnLaPoliza(conCedula);

    expect(await pendientesDe(page, sinCedula)).toEqual(['poliza', 'tarjeta_propiedad']);
    expect(await pendientesDe(page, conCedula)).toEqual(['poliza', 'tarjeta_propiedad']);
    await page.goto(`/polizas/${sinCedula}`);
    await expect(page.getByTestId('poliza-documentos-pendientes-lista')).toHaveText('Póliza y Tarjeta de propiedad');
    await page.screenshot({ path: testInfo.outputPath('hu-057-pendientes.png'), fullPage: true });
  });
});
