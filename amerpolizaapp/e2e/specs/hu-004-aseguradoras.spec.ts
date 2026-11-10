/**
 * HU-004 — Gestionar aseguradoras.
 *
 * Un `test()` por cada `#### Scenario` de
 * `openspec/changes/archive/2026-11-10-hu-004-aseguradoras/specs/aseguradoras/spec.md`
 * (sincronizado en `openspec/specs/aseguradoras/spec.md`).
 */

import { expect, test, type Page } from '@playwright/test';
import {
  crearAseguradoraPorApi,
  entrarComo,
  llamarApi,
  nitNuevo,
  nombreUnico,
  type AseguradoraApi,
} from '../apoyo/catalogos';

const LISTADO = '/configuracion/aseguradoras';

async function abrirAlta(page: Page) {
  await page.goto(LISTADO);
  await page.getByTestId('btn-crear-aseguradora').click();
  await expect(page.getByText('Nueva aseguradora')).toBeVisible();
}

async function buscar(page: Page, texto: string) {
  await page.getByTestId('aseguradora-buscador').fill(texto);
}

test.beforeEach(async ({ page }) => {
  await entrarComo(page, 'administradora');
});

test.describe('Requirement · Registro de una aseguradora', () => {
  test('@regresion CA-1 · alta con nombre y NIT válidos', async ({ page }, testInfo) => {
    const nombre = nombreUnico('Seguros Andinos');
    const nit = nitNuevo();
    await abrirAlta(page);

    await page.getByTestId('campo-nombre').fill(nombre);
    await page.getByTestId('campo-nit').fill(nit.formateado);
    await page.getByTestId('campo-email').fill('contacto@andinos.example');
    const [respuesta] = await Promise.all([
      page.waitForResponse((r) => r.url().endsWith('/api/aseguradoras') && r.request().method() === 'POST'),
      page.getByTestId('btn-guardar-aseguradora').click(),
    ]);

    expect(respuesta.status()).toBe(201);
    await expect(page).toHaveURL(new RegExp(`${LISTADO}$`));
    await buscar(page, nombre);
    const fila = page.getByTestId('aseguradora-fila');
    await expect(fila).toHaveCount(1);
    await expect(fila.getByTestId('aseguradora-ramos')).toHaveText('0');
    await expect(page.getByTestId('tab-activas')).toHaveClass(/on/);
    await page.screenshot({ path: testInfo.outputPath('hu-004-ca1-alta.png'), fullPage: true });
  });

  test('CA-1 · el NIT se guarda normalizado', async ({ page }) => {
    const nombre = nombreUnico('Seguros Normalizados');
    const nit = nitNuevo();
    await abrirAlta(page);

    await page.getByTestId('campo-nombre').fill(nombre);
    await page.getByTestId('campo-nit').fill(nit.digitos);
    await page.getByTestId('btn-guardar-aseguradora').click();

    await expect(page).toHaveURL(new RegExp(`${LISTADO}$`));
    await buscar(page, nombre);
    await expect(page.getByTestId('aseguradora-nit')).toHaveText(nit.formateado);
  });

  test('CA-1 · NIT con dígito de verificación incorrecto', async ({ page }) => {
    const nit = nitNuevo();
    await abrirAlta(page);

    await page.getByTestId('campo-nombre').fill(nombreUnico('Seguros DV'));
    await page.getByTestId('campo-nit').fill(`${nit.base}-${(nit.dv + 1) % 10}`);
    await page.getByTestId('btn-guardar-aseguradora').click();

    await expect(page.getByTestId('error-nit')).toHaveText(
      'El dígito de verificación del NIT no es válido',
    );
    await expect(page).toHaveURL(/\/nueva$/);
  });
});

test.describe('Requirement · Unicidad del NIT', () => {
  test('@regresion CA-2 · NIT ya registrado en la agencia', async ({ page }, testInfo) => {
    await abrirAlta(page);

    // 860.026.182-5 es Allianz, de la semilla; se escribe sin puntos a propósito.
    await page.getByTestId('campo-nombre').fill(nombreUnico('Duplicada'));
    await page.getByTestId('campo-nit').fill('8600261825');
    const [respuesta] = await Promise.all([
      page.waitForResponse((r) => r.url().endsWith('/api/aseguradoras') && r.request().method() === 'POST'),
      page.getByTestId('btn-guardar-aseguradora').click(),
    ]);

    expect(respuesta.status()).toBe(409);
    expect((await respuesta.json()).codigo).toBe('nit_duplicado');
    await expect(page.getByTestId('error-nit')).toHaveText('Ya existe una aseguradora con este NIT');
    await page.screenshot({ path: testInfo.outputPath('hu-004-ca2-duplicado.png'), fullPage: true });
  });
});

test.describe('Requirement · Campos obligatorios', () => {
  test('@regresion CA-3 · guardado sin nombre o sin NIT', async ({ page }) => {
    await abrirAlta(page);
    const altas: string[] = [];
    page.on('request', (r) => {
      if (r.url().includes('/api/aseguradoras') && r.method() !== 'GET') altas.push(r.url());
    });

    await page.getByTestId('btn-guardar-aseguradora').click();

    await expect(page.getByTestId('error-nombre')).toHaveText('Este campo es obligatorio');
    await expect(page.getByTestId('error-nit')).toHaveText('Este campo es obligatorio');

    await page.getByTestId('campo-nombre').fill('Sólo nombre');
    await page.getByTestId('btn-guardar-aseguradora').click();

    await expect(page.getByTestId('error-nit')).toHaveText('Este campo es obligatorio');
    await expect(page.getByTestId('error-nombre')).toHaveCount(0);
    expect(altas).toEqual([]);
  });
});

test.describe('Requirement · Rango de los porcentajes', () => {
  test('@regresion CA-4 · porcentaje fuera de 0–100', async ({ page }) => {
    await abrirAlta(page);

    await page.getByTestId('campo-nombre').fill(nombreUnico('Seguros Porcentaje'));
    await page.getByTestId('campo-nit').fill(nitNuevo().formateado);
    await page.getByTestId('campo-pct_retencion').fill('150');
    const [respuesta] = await Promise.all([
      page.waitForResponse((r) => r.url().endsWith('/api/aseguradoras') && r.request().method() === 'POST'),
      page.getByTestId('btn-guardar-aseguradora').click(),
    ]);

    expect(respuesta.status()).toBe(422);
    await expect(page.getByTestId('error-pct_retencion')).toHaveText(
      'El porcentaje debe estar entre 0 y 100',
    );
  });
});

test.describe('Requirement · Búsqueda en el listado', () => {
  test('@regresion CA-5 · texto parcial de nombre o NIT', async ({ page }, testInfo) => {
    await page.goto(LISTADO);
    await expect(page.getByTestId('aseguradora-fila').first()).toBeVisible();

    await buscar(page, 'mapfre');
    await expect(page.getByTestId('aseguradora-fila')).toHaveCount(1);
    await expect(page.getByTestId('aseguradora-nombre')).toHaveText('Mapfre Seguros Generales');

    // 860.002 → AXA, La Previsora, Nacional y Bolívar (semilla); sin puntos también.
    for (const texto of ['860.002', '860002']) {
      await buscar(page, texto);
      await expect(page.getByTestId('aseguradora-fila')).toHaveCount(4);
      for (const nit of await page.getByTestId('aseguradora-nit').allTextContents()) {
        expect(nit).toContain('860.002');
      }
    }
    await page.screenshot({ path: testInfo.outputPath('hu-004-ca5-busqueda.png'), fullPage: true });
  });

  test('CA-5 · pestañas de activas e inactivas', async ({ page }) => {
    const inactiva = await crearAseguradoraPorApi(page);
    await llamarApi(page, 'PATCH', `/aseguradoras/${inactiva.id}/estado`, { activa: false });
    await page.goto(LISTADO);
    await buscar(page, inactiva.nombre);
    await expect(page.getByTestId('aseguradoras-vacio')).toBeVisible();

    await page.getByTestId('tab-inactivas').click();

    await expect(page.getByTestId('aseguradora-fila')).toHaveCount(1);
    await expect(page.getByTestId('aseguradora-nombre')).toHaveText(inactiva.nombre);
    await expect(page.getByTestId('tab-inactivas')).toContainText('1');
    await expect(page.getByTestId('tab-activas')).toContainText('0');
  });
});

test.describe('Requirement · Edición de una aseguradora', () => {
  test('@regresion edición de datos de contacto', async ({ page }) => {
    const aseguradora = await crearAseguradoraPorApi(page);
    await page.goto(LISTADO);
    await buscar(page, aseguradora.nombre);
    await expect(page.getByTestId('aseguradora-fila')).toHaveCount(1);

    await page.getByTestId('aseguradora-editar').click();
    await expect(page.getByTestId('campo-nombre')).toHaveValue(aseguradora.nombre);
    await page.getByTestId('campo-telefono').fill('+57 601 555 0101');
    await page.getByTestId('btn-guardar-aseguradora').click();

    await expect(page).toHaveURL(new RegExp(`${LISTADO}$`));
    await buscar(page, aseguradora.nombre);
    await expect(page.getByTestId('aseguradora-fila')).toHaveCount(1);
    await expect(page.getByTestId('aseguradora-telefono')).toHaveText('+57 601 555 0101');
  });
});

test.describe('Requirement · Inactivación protegida', () => {
  test('CA-6 · aseguradora con pólizas vigentes', async ({ page }, testInfo) => {
    // Las pólizas llegan con HU-014: hasta entonces el conteo del backend es 0 (design.md D6),
    // así que aquí se simula la respuesta 409 del API para verificar lo que ve la persona. La
    // regla del backend la cubren las pruebas unitarias con el conteo sustituido.
    const aseguradora = await crearAseguradoraPorApi(page);
    await page.route(`**/api/aseguradoras/${aseguradora.id}/estado`, (ruta) =>
      ruta.fulfill({
        status: 409,
        contentType: 'application/json',
        body: JSON.stringify({
          codigo: 'aseguradora_con_polizas_vigentes',
          mensaje: 'No se puede inactivar la aseguradora: 3 pólizas vigentes la referencian',
          campo: 'activa',
        }),
      }),
    );
    await page.goto(`${LISTADO}/nueva?id=${aseguradora.id}`);
    await expect(page.getByTestId('campo-nombre')).toHaveValue(aseguradora.nombre);

    await page.getByTestId('btn-estado-aseguradora').click();

    await expect(page.getByTestId('aseguradora-error')).toContainText('3 pólizas vigentes');
    await expect(page.getByTestId('btn-estado-aseguradora')).toHaveText('Inactivar');
    await page.screenshot({ path: testInfo.outputPath('hu-004-ca6-polizas.png'), fullPage: true });
  });

  test('@regresion CA-6 · aseguradora sin pólizas vigentes', async ({ page }) => {
    const aseguradora = await crearAseguradoraPorApi(page);
    await page.goto(`${LISTADO}/nueva?id=${aseguradora.id}`);
    await expect(page.getByTestId('campo-nombre')).toHaveValue(aseguradora.nombre);

    await page.getByTestId('btn-estado-aseguradora').click();
    await expect(page.getByTestId('btn-estado-aseguradora')).toHaveText('Activar');

    await page.goto(LISTADO);
    await buscar(page, aseguradora.nombre);
    await page.getByTestId('tab-inactivas').click();
    await expect(page.getByTestId('aseguradora-nombre')).toHaveText(aseguradora.nombre);
    const { cuerpo } = await llamarApi<AseguradoraApi[]>(
      page,
      'GET',
      `/aseguradoras?activa=true&q=${encodeURIComponent(aseguradora.nombre)}`,
    );
    expect(cuerpo).toEqual([]);
  });
});

test.describe('Requirement · Sólo el administrador modifica el catálogo', () => {
  test('@regresion usuario sin rol administrador intenta crear', async ({ page }) => {
    await page.context().clearCookies();
    await entrarComo(page, 'asesor');
    const nombre = nombreUnico('No autorizada');

    const { estado, cuerpo } = await llamarApi<{ codigo: string }>(page, 'POST', '/aseguradoras', {
      nombre,
      nit: nitNuevo().formateado,
    });

    expect(estado).toBe(403);
    expect(cuerpo.codigo).toBe('sin_permiso');
    const busqueda = await llamarApi<AseguradoraApi[]>(
      page,
      'GET',
      `/aseguradoras?q=${encodeURIComponent(nombre)}`,
    );
    expect(busqueda.cuerpo).toEqual([]);
  });
});
