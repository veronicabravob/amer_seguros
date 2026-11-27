/**
 * HU-011 — Editar cliente y cambiar su estado.
 *
 * Un `test()` por cada `#### Scenario` de
 * `openspec/changes/archive/2026-11-27-hu-011-editar-cliente/specs/clientes/spec.md`
 * (sincronizado en `openspec/specs/clientes/spec.md`).
 *
 * Cada prueba crea su propio cliente por el API. Las pólizas llegan con E4/E5: los escenarios que
 * dependen de pólizas emitidas o vigentes (CA-2, CA-4) interceptan la respuesta del API con el
 * caso de ejemplo para verificar la pantalla; la regla del backend la cubren las pruebas de
 * pytest con los puntos de extensión sustituidos (design D1, D2).
 */

import { expect, test, type Page } from '@playwright/test';
import { llamarApi } from '../apoyo/catalogos';
import { abrirClientes, cedulaNueva, listarPorApi, sufijo } from '../apoyo/clientes';
import { CUENTAS } from '../apoyo/sesion';

type ClienteCreado = { id: number; nombre: string; documento: string };

async function crearCliente(page: Page, estado?: 'Cliente'): Promise<ClienteCreado> {
  const { estado: http, cuerpo } = await llamarApi<ClienteCreado>(page, 'POST', '/clientes', {
    tipo: 'Persona',
    documento: cedulaNueva(),
    nombres: 'Edición',
    apellidos: `E2E ${sufijo()}`,
    telefono: '+57 311 000 0004',
    correo: 'edicion.e2e@correo.co',
    ciudad: 'Sogamoso',
  });
  expect(http).toBe(201);
  if (estado === 'Cliente') {
    const r = await llamarApi(page, 'PATCH', `/clientes/${cuerpo.id}/estado`, { estado: 'Cliente' });
    expect(r.estado).toBe(200);
  }
  return cuerpo;
}

async function abrirFicha(page: Page, id: number) {
  await page.goto(`/clientes/${id}`);
  await expect(page.getByTestId('ficha-nombre')).toBeVisible();
}

test.describe('Requirement · Edición de datos del cliente', () => {
  test('@regresion CA-1 · cambio de teléfono o correo', async ({ page }, testInfo) => {
    await abrirClientes(page);
    const cliente = await crearCliente(page);
    await abrirFicha(page, cliente.id);

    await page.getByTestId('btn-editar-cliente').click();
    await expect(page).toHaveURL(new RegExp(`/clientes/${cliente.id}/editar$`));
    await expect(page.getByTestId('campo-telefono')).toHaveValue('+57 311 000 0004');
    await page.getByTestId('campo-telefono').fill('+57 320 555 0101');
    await page.getByTestId('campo-correo').fill('nuevo.correo@correo.co');
    const [respuesta] = await Promise.all([
      page.waitForResponse(
        (r) => r.url().endsWith(`/api/clientes/${cliente.id}`) && r.request().method() === 'PUT',
      ),
      page.getByTestId('btn-guardar-cliente').click(),
    ]);

    expect(respuesta.status()).toBe(200);
    await expect(page).toHaveURL(new RegExp(`/clientes/${cliente.id}$`));
    await expect(page.getByTestId('ficha-telefono')).toHaveText('+57 320 555 0101');
    await expect(page.getByTestId('ficha-correo')).toHaveText('nuevo.correo@correo.co');
    await expect(page.getByTestId('actividad-item').first()).toContainText('Editó correo, teléfono');
    await page.screenshot({ path: testInfo.outputPath('hu-011-ca1-edicion.png'), fullPage: true });
  });
});

test.describe('Requirement · Documento no editable con pólizas', () => {
  test('@regresion CA-2 · intento de cambiar el documento', async ({ page }, testInfo) => {
    await abrirClientes(page);
    const cliente = await crearCliente(page);
    // Hasta E4/E5 ningún cliente tiene pólizas: la ficha se sirve con 2 pólizas emitidas.
    await page.route(`**/api/clientes/${cliente.id}`, async (ruta) => {
      if (ruta.request().method() !== 'GET') return ruta.continue();
      const respuesta = await ruta.fetch();
      return ruta.fulfill({ response: respuesta, json: { ...(await respuesta.json()), polizas: 2 } });
    });

    await page.goto(`/clientes/${cliente.id}/editar`);

    await expect(page.getByTestId('campo-documento')).toBeDisabled();
    await expect(page.getByTestId('documento-bloqueado')).toContainText('corrección administrativa');
    await page.screenshot({ path: testInfo.outputPath('hu-011-ca2-documento.png'), fullPage: true });
  });
});

test.describe('Requirement · Ciclo de estado del cliente', () => {
  test('@regresion CA-3 · cambio de estado a Inactivo', async ({ page }, testInfo) => {
    await abrirClientes(page);
    const cliente = await crearCliente(page, 'Cliente');
    const antes = await listarPorApi(page, '?seleccionables=true&tam=100&q=' + encodeURIComponent(cliente.nombre));
    expect(antes.resultados.map((c) => c.id)).toContain(cliente.id);
    await abrirFicha(page, cliente.id);

    await expect(page.getByTestId('btn-cambiar-estado')).toHaveText('Inactivar');
    await page.getByTestId('btn-cambiar-estado').click();
    await expect(page.getByTestId('modal-estado')).toBeVisible();
    await page.getByTestId('btn-confirmar-estado').click();

    await expect(page.getByTestId('ficha-estado')).toHaveText('Inactivo');
    await expect(page.getByTestId('btn-cambiar-estado')).toHaveText('Reactivar');
    await page.screenshot({ path: testInfo.outputPath('hu-011-ca3-inactivo.png'), fullPage: true });
    const despues = await listarPorApi(page, '?seleccionables=true&tam=100&q=' + encodeURIComponent(cliente.nombre));
    expect(despues.resultados.map((c) => c.id)).not.toContain(cliente.id);
    const inactivos = await listarPorApi(page, '?estado=Inactivo&q=' + encodeURIComponent(cliente.nombre));
    expect(inactivos.resultados.map((c) => c.id)).toContain(cliente.id);
  });

  test('@regresion RN-1 · transición no permitida', async ({ page }) => {
    await abrirClientes(page);
    const cliente = await crearCliente(page);

    const { estado, cuerpo } = await llamarApi<{ codigo: string }>(
      page,
      'PATCH',
      `/clientes/${cliente.id}/estado`,
      { estado: 'Inactivo' },
    );

    expect(estado).toBe(409);
    expect(cuerpo.codigo).toBe('transicion_no_permitida');
    await abrirFicha(page, cliente.id);
    await expect(page.getByTestId('ficha-estado')).toHaveText('Prospecto');
    await expect(page.getByTestId('btn-cambiar-estado')).toHaveText('Marcar como cliente');
  });
});

test.describe('Requirement · Inactivación bloqueada', () => {
  test('@regresion CA-4 · cliente con pólizas vigentes', async ({ page }, testInfo) => {
    await abrirClientes(page);
    const cliente = await crearCliente(page, 'Cliente');
    // Hasta E4/E5 no hay pólizas vigentes: se sirve la respuesta 409 que da el backend en ese caso.
    await page.route(`**/api/clientes/${cliente.id}/estado`, (ruta) =>
      ruta.fulfill({
        status: 409,
        json: {
          codigo: 'cliente_con_polizas_vigentes',
          mensaje: 'No se puede inactivar el cliente: tiene 2 pólizas vigentes',
          campo: 'estado',
        },
      }),
    );
    await abrirFicha(page, cliente.id);

    await page.getByTestId('btn-cambiar-estado').click();
    await page.getByTestId('btn-confirmar-estado').click();

    await expect(page.getByTestId('estado-error')).toHaveText(
      'No se puede inactivar el cliente: tiene 2 pólizas vigentes',
    );
    await page.screenshot({ path: testInfo.outputPath('hu-011-ca4-bloqueo.png'), fullPage: true });
    await page.getByRole('button', { name: 'Cancelar' }).click();
    await expect(page.getByTestId('ficha-estado')).toHaveText('Cliente');
  });
});

test.describe('Requirement · Trazabilidad del cambio', () => {
  test('@regresion CA-5 · cualquier guardado registra autor, fecha y campos', async ({ page }) => {
    await abrirClientes(page);
    const cliente = await crearCliente(page);
    await page.goto(`/clientes/${cliente.id}/editar`);
    await page.getByTestId('campo-direccion').fill('Cra 10 # 20-30');
    await page.getByTestId('btn-guardar-cliente').click();
    await expect(page).toHaveURL(new RegExp(`/clientes/${cliente.id}$`));

    const { cuerpo } = await llamarApi<
      { accion: string; usuario: string; fecha: string; cambios: { campo: string; antes: string; despues: string }[] }[]
    >(page, 'GET', `/clientes/${cliente.id}/actividad`);
    const edicion = cuerpo[0];
    expect(edicion.accion).toBe('editar');
    expect(edicion.usuario).toBe(CUENTAS.asesor.nombre);
    expect(Date.now() - Date.parse(edicion.fecha)).toBeLessThan(5 * 60_000);
    expect(edicion.cambios).toEqual([{ campo: 'direccion', antes: '', despues: 'Cra 10 # 20-30' }]);
    const item = page.getByTestId('actividad-item').first();
    await expect(item).toContainText('Dirección: — → Cra 10 # 20-30');
    await expect(item).toContainText(CUENTAS.asesor.nombre);
  });
});
