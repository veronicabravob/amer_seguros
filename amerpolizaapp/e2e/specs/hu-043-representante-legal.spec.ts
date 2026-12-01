/**
 * HU-043 — Representante legal de la empresa.
 *
 * Un `test()` por cada `#### Scenario` del requisito «Representante legal de la empresa» y por el
 * escenario nuevo de «Búsqueda por nombre, documento o correo» de
 * `openspec/specs/clientes/spec.md`.
 *
 * Cada prueba crea su empresa con una razón social, un NIT y una cédula de representante únicos
 * (datos inventados), así que pueden correr en cualquier orden.
 */

import { expect, test, type Page } from '@playwright/test';
import { llamarApi, nitNuevo, nombreUnico } from '../apoyo/catalogos';
import { abrirClientes, cedulaNueva } from '../apoyo/clientes';

type ClienteCreado = { id: number; nombre: string };

/** Una fecha ISO de hace `anios` años más `dias` días (en la hora local). */
function haceAnios(anios: number, dias = 0): string {
  const f = new Date();
  f.setFullYear(f.getFullYear() - anios);
  f.setDate(f.getDate() + dias);
  return `${f.getFullYear()}-${String(f.getMonth() + 1).padStart(2, '0')}-${String(f.getDate()).padStart(2, '0')}`;
}

async function crearEmpresaPorApi(page: Page, datos: Record<string, unknown> = {}): Promise<ClienteCreado> {
  const { estado, cuerpo } = await llamarApi<ClienteCreado>(page, 'POST', '/clientes', {
    tipo: 'Empresa',
    tipo_documento: 'NIT',
    documento: nitNuevo().formateado,
    razon_social: nombreUnico('Ficticia Representada SAS'),
    telefono: '+57 608 000 0043',
    borrador: false,
    ...datos,
  });
  expect(estado).toBe(201);
  return cuerpo;
}

async function abrirAltaEmpresa(page: Page) {
  await page.getByTestId('btn-crear-cliente').click();
  await page.getByTestId('tipo-cliente-empresa').click();
  await expect(page).toHaveURL(/\/clientes\/nuevo\?tipo=Empresa/);
}

async function llenarEmpresa(page: Page): Promise<string> {
  const razon = nombreUnico('Ficticia Constructora SAS');
  await page.getByTestId('campo-razon_social').fill(razon);
  await page.getByTestId('campo-documento').fill(nitNuevo().formateado);
  await page.getByTestId('campo-telefono').fill('+57 608 000 0043');
  return razon;
}

/** Pulsa «Crear cliente» y devuelve la respuesta del POST. */
async function crear(page: Page) {
  const [respuesta] = await Promise.all([
    page.waitForResponse((r) => new URL(r.url()).pathname === '/api/clientes' && r.request().method() === 'POST'),
    page.getByTestId('btn-crear-cliente-form').click(),
  ]);
  return respuesta;
}

test.describe('Requirement · Representante legal de la empresa', () => {
  test('@regresion Crear una empresa con su representante legal', async ({ page }, testInfo) => {
    await abrirClientes(page);
    await abrirAltaEmpresa(page);
    await llenarEmpresa(page);
    const cedula = cedulaNueva();

    const seccion = page.getByTestId('seccion-representante');
    await expect(seccion).toBeVisible();
    await expect(page.getByTestId('campo-representante_tipo_documento')).toHaveValue('C.C.');
    await page.getByTestId('campo-representante_nombre').fill('Laura Inventada Gómez');
    await page.getByTestId('campo-representante_documento').fill(cedula.replace(/\./g, ''));
    await page.getByTestId('campo-representante_fecha_nacimiento').fill('1980-05-17');
    await page.screenshot({ path: testInfo.outputPath('hu-043-alta-empresa.png'), fullPage: true });

    const respuesta = await crear(page);
    expect(respuesta.status()).toBe(201);
    const { id } = (await respuesta.json()) as ClienteCreado;

    await page.goto(`/clientes/${id}`);
    const bloque = page.getByTestId('bloque-representante');
    await expect(bloque).toContainText('Representante legal');
    await expect(page.getByTestId('ficha-representante-nombre')).toContainText('Laura Inventada Gómez');
    await expect(page.getByTestId('ficha-representante-documento')).toContainText(`C.C. ${cedula}`);
    await expect(page.getByTestId('ficha-representante-nacimiento')).toContainText('17/05/1980');
    await page.screenshot({ path: testInfo.outputPath('hu-043-ficha-representante.png'), fullPage: true });
  });

  test('@regresion Empresa sin representante', async ({ page }) => {
    await abrirClientes(page);
    await abrirAltaEmpresa(page);
    await llenarEmpresa(page);

    const respuesta = await crear(page);
    expect(respuesta.status()).toBe(201);
    const { id } = (await respuesta.json()) as ClienteCreado;

    await page.goto(`/clientes/${id}`);
    await expect(page.getByTestId('representante-vacio')).toHaveText('Sin representante legal registrado');
  });

  test('@regresion Persona sin representante', async ({ page }) => {
    await abrirClientes(page);
    await page.getByTestId('btn-crear-cliente').click();
    await page.getByTestId('tipo-cliente-persona').click();
    await expect(page.getByTestId('campo-nombres')).toBeVisible();
    await expect(page.getByTestId('seccion-representante')).toHaveCount(0);

    // Aunque la entrada traiga un representante, a una persona no se le guarda.
    const { estado, cuerpo } = await llamarApi<Record<string, unknown>>(page, 'POST', '/clientes', {
      tipo: 'Persona',
      tipo_documento: 'C.C.',
      documento: cedulaNueva(),
      nombres: 'Marina',
      apellidos: nombreUnico('Sin Representante'),
      telefono: '+57 311 000 0043',
      representante_nombre: 'Laura Inventada',
      representante_documento: '52111222',
      borrador: false,
    });
    expect(estado).toBe(201);
    expect(cuerpo.representante_nombre).toBe('');
    expect(cuerpo.representante_documento).toBe('');

    await page.goto(`/clientes/${cuerpo.id as number}/editar`);
    await expect(page.getByTestId('campo-nombres')).toBeVisible();
    await expect(page.getByTestId('seccion-representante')).toHaveCount(0);
  });

  test('@regresion Representante menor de edad o con fecha futura', async ({ page }, testInfo) => {
    await abrirClientes(page);
    await abrirAltaEmpresa(page);
    await llenarEmpresa(page);
    await page.getByTestId('campo-representante_nombre').fill('Tomás Inventado');

    await page.getByTestId('campo-representante_fecha_nacimiento').fill(haceAnios(17));
    await page.getByTestId('btn-crear-cliente-form').click();
    await expect(page.getByTestId('error-representante_fecha_nacimiento')).toHaveText(
      'El representante legal debe ser mayor de edad',
    );
    await page.screenshot({ path: testInfo.outputPath('hu-043-menor-de-edad.png'), fullPage: true });

    await page.getByTestId('campo-representante_fecha_nacimiento').fill(haceAnios(0, 2));
    await page.getByTestId('btn-crear-cliente-form').click();
    await expect(page.getByTestId('error-representante_fecha_nacimiento')).toHaveText(
      'La fecha de nacimiento no puede ser futura',
    );
    await expect(page).toHaveURL(/\/clientes\/nuevo/);

    // El backend aplica la misma regla.
    const { estado, cuerpo } = await llamarApi<{ campo: string }>(page, 'POST', '/clientes', {
      tipo: 'Empresa',
      documento: nitNuevo().formateado,
      razon_social: nombreUnico('Ficticia Menor SAS'),
      telefono: '+57 608 000 0043',
      representante_nombre: 'Tomás Inventado',
      representante_fecha_nacimiento: haceAnios(17),
    });
    expect(estado).toBe(422);
    expect(cuerpo.campo).toBe('representante_fecha_nacimiento');
  });

  test('@regresion Documento del representante con formato no válido', async ({ page }, testInfo) => {
    await abrirClientes(page);
    await abrirAltaEmpresa(page);
    await llenarEmpresa(page);
    await page.getByTestId('campo-representante_nombre').fill('Laura Inventada');
    await page.getByTestId('campo-representante_documento').fill('52A1');

    const respuesta = await crear(page);
    expect(respuesta.status()).toBe(422);
    await expect(page.getByTestId('error-representante_documento')).toHaveText(
      'La cédula debe tener entre 5 y 10 dígitos',
    );
    await expect(page).toHaveURL(/\/clientes\/nuevo/);
    await page.screenshot({ path: testInfo.outputPath('hu-043-documento-invalido.png'), fullPage: true });
  });

  test('@regresion Documento sin nombre', async ({ page }) => {
    await abrirClientes(page);
    await abrirAltaEmpresa(page);
    await llenarEmpresa(page);
    await page.getByTestId('campo-representante_documento').fill('52111222');

    await page.getByTestId('btn-crear-cliente-form').click();

    await expect(page.getByTestId('error-representante_nombre')).toHaveText(
      'Escribe el nombre del representante legal',
    );
    await expect(page).toHaveURL(/\/clientes\/nuevo/);
  });

  test('@regresion Cambiar el representante queda en la actividad', async ({ page }, testInfo) => {
    await abrirClientes(page);
    const empresa = await crearEmpresaPorApi(page, {
      representante_nombre: 'Laura Inventada',
      representante_documento: cedulaNueva(),
    });

    await page.goto(`/clientes/${empresa.id}/editar`);
    await expect(page.getByTestId('campo-representante_nombre')).toHaveValue('Laura Inventada');
    await page.getByTestId('campo-representante_nombre').fill('Mario Ficticio');
    await page.getByTestId('btn-guardar-cliente').click();

    await expect(page).toHaveURL(new RegExp(`/clientes/${empresa.id}$`));
    await expect(page.getByTestId('ficha-representante-nombre')).toContainText('Mario Ficticio');
    const item = page.getByTestId('actividad-item').first();
    await expect(item).toContainText('Editó nombre del representante legal');
    await expect(item).toContainText('Representante legal: Laura Inventada → Mario Ficticio');
    await page.screenshot({ path: testInfo.outputPath('hu-043-actividad.png'), fullPage: true });
  });
});

test.describe('Requirement · Búsqueda por nombre, documento o correo', () => {
  test('@regresion Búsqueda por la cédula del representante legal', async ({ page }, testInfo) => {
    await abrirClientes(page);
    const cedula = cedulaNueva();
    const empresa = await crearEmpresaPorApi(page, {
      representante_nombre: 'Laura Inventada',
      representante_documento: cedula,
    });

    await page.getByTestId('cliente-buscador').fill(cedula.replace(/\./g, ''));

    await expect(page.getByTestId('cliente-fila')).toHaveCount(1);
    await expect(page.getByTestId('cliente-nombre')).toHaveText(empresa.nombre);
    await page.screenshot({ path: testInfo.outputPath('hu-043-busqueda.png'), fullPage: true });
  });
});
