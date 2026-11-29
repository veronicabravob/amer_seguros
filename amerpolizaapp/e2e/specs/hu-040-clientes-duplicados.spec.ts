/**
 * HU-040 — Aviso de posibles duplicados al crear un cliente.
 *
 * Un `test()` por cada `#### Scenario` del requisito «Aviso de posibles duplicados en el alta» de
 * `openspec/specs/clientes/spec.md`. La unificación y la importación son comandos de servidor:
 * las cubre pytest.
 *
 * Cada prueba crea su cliente con un apellido, un documento y un teléfono únicos (datos
 * inventados), así que pueden correr en cualquier orden.
 */

import { expect, test, type Page } from '@playwright/test';
import { llamarApi } from '../apoyo/catalogos';
import { abrirClientes, cedulaNueva, sufijo } from '../apoyo/clientes';

type ClienteCreado = { id: number; nombre: string };

function telefonoNuevo(): string {
  return `+57 31${String(Math.floor(Math.random() * 1e8)).padStart(8, '0')}`;
}

async function crearPorApi(page: Page, datos: Record<string, string>): Promise<ClienteCreado> {
  const { estado, cuerpo } = await llamarApi<ClienteCreado>(page, 'POST', '/clientes', {
    tipo: 'Persona',
    tipo_documento: 'C.C.',
    nombres: 'Marina',
    borrador: false,
    ...datos,
  });
  expect(estado).toBe(201);
  return cuerpo;
}

async function abrirAltaPersona(page: Page) {
  await page.getByTestId('btn-crear-cliente').click();
  await page.getByTestId('tipo-cliente-persona').click();
  await expect(page).toHaveURL(/\/clientes\/nuevo\?tipo=Persona/);
}

test.describe('Requirement · Aviso de posibles duplicados en el alta', () => {
  test('@regresion Mismo nombre y teléfono', async ({ page }, testInfo) => {
    await abrirClientes(page);
    const apellidos = `Duplicada ${sufijo()}`;
    const telefono = telefonoNuevo();
    const existente = await crearPorApi(page, {
      apellidos,
      documento: cedulaNueva(),
      telefono,
    });

    await abrirAltaPersona(page);
    await page.getByTestId('campo-nombres').fill('MARINA');
    await page.getByTestId('campo-apellidos').fill(`- ${apellidos.toUpperCase()}`);
    await page.getByTestId('campo-telefono').fill(telefono);
    await page.getByTestId('campo-ciudad').click();

    const aviso = page.getByTestId('cliente-posibles-duplicados');
    await expect(aviso).toContainText('Este cliente podría estar ya registrado');
    await expect(aviso).toContainText('Mismo nombre, Mismo teléfono');
    const enlace = aviso.getByTestId('cliente-duplicado-link');
    await expect(enlace).toHaveText(existente.nombre);
    await expect(enlace).toHaveAttribute('href', `/clientes/${existente.id}`);
    await page.screenshot({ path: testInfo.outputPath('hu-040-aviso-duplicado.png'), fullPage: true });

    // Es un aviso: si es otra persona, el alta sigue siendo posible.
    await page.getByTestId('campo-documento').fill(cedulaNueva());
    const [respuesta] = await Promise.all([
      page.waitForResponse(
        (r) => new URL(r.url()).pathname === '/api/clientes' && r.request().method() === 'POST',
      ),
      page.getByTestId('btn-crear-cliente-form').click(),
    ]);
    expect(respuesta.status()).toBe(201);
  });

  test('@regresion Mismo número con otro tipo de documento', async ({ page }, testInfo) => {
    await abrirClientes(page);
    const numero = cedulaNueva().replace(/\./g, '');
    await crearPorApi(page, {
      apellidos: `Extranjera ${sufijo()}`,
      tipo_documento: 'C.E.',
      documento: numero,
      telefono: telefonoNuevo(),
    });

    await abrirAltaPersona(page);
    await page.getByTestId('campo-documento').fill(numero);
    await page.getByTestId('campo-ciudad').click();

    const aviso = page.getByTestId('cliente-posibles-duplicados');
    await expect(aviso).toContainText('Mismo número de documento con otro tipo (C.E.)');
    await page.screenshot({ path: testInfo.outputPath('hu-040-otro-tipo.png'), fullPage: true });
  });
});
