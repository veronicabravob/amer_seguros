/**
 * HU-005 — Gestionar ramos y subramos.
 *
 * Un `test()` por cada `#### Scenario` de
 * `openspec/changes/archive/2026-11-10-hu-005-ramos/specs/ramos/spec.md`
 * (sincronizado en `openspec/specs/ramos/spec.md`).
 */

import { expect, test, type Page } from '@playwright/test';
import {
  crearAseguradoraPorApi,
  entrarComo,
  llamarApi,
  nombreUnico,
  type AseguradoraApi,
} from '../apoyo/catalogos';

const LISTADO = '/configuracion/ramos';

type ComisionApi = { aseguradora_id: number; pct: string };
type RamoApi = {
  id: number;
  subramo: string;
  activo: boolean;
  calcular_iva_gastos: boolean;
  comisiones: ComisionApi[];
};

const MESES = ['Ene', 'Feb', 'Mar', 'Abr', 'May', 'Jun', 'Jul', 'Ago', 'Sep', 'Oct', 'Nov', 'Dic'];

function hoy(): string {
  const d = new Date();
  return `${String(d.getDate()).padStart(2, '0')} ${MESES[d.getMonth()]} ${d.getFullYear()}`;
}

async function abrirAlta(page: Page) {
  await page.goto(LISTADO);
  await page.getByTestId('btn-crear-ramo').click();
  await expect(page.getByText('Nuevo ramo')).toBeVisible();
}

async function llenarDatos(page: Page, principal: string, subramo: string) {
  await page.getByTestId('campo-ramo_principal').selectOption(principal);
  await page.getByTestId('campo-subramo').fill(subramo);
}

/** Agrega una fila de comisión y la llena. `n` es el índice de la fila (desde 0). */
async function agregarComision(page: Page, n: number, aseguradora: string, pct: string) {
  await page.getByTestId('btn-agregar-comision').click();
  await page.getByTestId('comision-aseguradora').nth(n).selectOption({ label: aseguradora });
  await page.getByTestId('comision-pct').nth(n).fill(pct);
}

async function guardar(page: Page) {
  const [respuesta] = await Promise.all([
    page.waitForResponse(
      (r) => new URL(r.url()).pathname.startsWith('/api/ramos') && r.request().method() !== 'GET',
    ),
    page.getByTestId('btn-guardar-ramo').click(),
  ]);
  return respuesta;
}

async function buscar(page: Page, texto: string) {
  await page.getByTestId('ramo-buscador').fill(texto);
}

async function crearRamoPorApi(page: Page, subramo: string, comisiones: ComisionApi[] = []) {
  const { estado, cuerpo } = await llamarApi<RamoApi>(page, 'POST', '/ramos', {
    ramo_principal: 'Transporte',
    subramo,
    comisiones,
  });
  expect(estado).toBe(201);
  return cuerpo;
}

test.beforeEach(async ({ page }) => {
  await entrarComo(page, 'administradora');
});

test.describe('Requirement · Registro de ramo con subramo', () => {
  test('@regresion CA-1 · alta con ramo principal y subramo', async ({ page }, testInfo) => {
    const subramo = nombreUnico('Mercancías');
    await abrirAlta(page);

    await llenarDatos(page, 'Transporte', subramo);
    const respuesta = await guardar(page);

    expect(respuesta.status()).toBe(201);
    await expect(page).toHaveURL(new RegExp(`${LISTADO}$`));
    await buscar(page, subramo);
    const fila = page.getByTestId('ramo-fila');
    await expect(fila).toHaveCount(1);
    await expect(fila.getByTestId('ramo-principal')).toHaveText('Transporte');
    await expect(fila.getByTestId('ramo-fecha')).toHaveText(hoy());
    await page.screenshot({ path: testInfo.outputPath('hu-005-ca1-alta.png'), fullPage: true });
  });

  test('CA-1 · ramo principal fuera de la lista', async ({ page }) => {
    const { estado, cuerpo } = await llamarApi<{ campo: string }>(page, 'POST', '/ramos', {
      ramo_principal: 'Mascotas',
      subramo: nombreUnico('Perros'),
    });

    expect(estado).toBe(422);
    expect(cuerpo.campo).toBe('ramo_principal');
  });
});

test.describe('Requirement · Comisión por aseguradora', () => {
  test('@regresion CA-2 · dos aseguradoras con porcentajes distintos', async ({ page }, testInfo) => {
    const subramo = nombreUnico('Livianos');
    await abrirAlta(page);

    await llenarDatos(page, 'Autos/Vehículos', subramo);
    await agregarComision(page, 0, 'AXA Colpatria Seguros', '15');
    await agregarComision(page, 1, 'HDI Seguros', '20,5');
    const respuesta = await guardar(page);

    expect(respuesta.status()).toBe(201);
    const creado = (await respuesta.json()) as RamoApi;
    await expect(page).toHaveURL(new RegExp(`${LISTADO}$`));
    await buscar(page, subramo);
    const fila = page.getByTestId('ramo-fila');
    await expect(fila.getByTestId('ramo-aseguradora')).toHaveText('AXA Colpatria Seguros');
    await expect(fila.getByTestId('ramo-mas')).toHaveText('+1');

    const { cuerpo } = await llamarApi<RamoApi>(page, 'GET', `/ramos/${creado.id}`);
    expect(cuerpo.comisiones.map((c) => c.pct)).toEqual(['15.00', '20.50']);
    await page.screenshot({ path: testInfo.outputPath('hu-005-ca2-mas-uno.png'), fullPage: true });
  });

  test('CA-2 · comisión fuera de 0–100', async ({ page }) => {
    await abrirAlta(page);

    await llenarDatos(page, 'Vida', nombreUnico('Grupo'));
    await agregarComision(page, 0, 'Allianz Seguros', '120');
    const respuesta = await guardar(page);

    expect(respuesta.status()).toBe(422);
    await expect(page.getByTestId('error-comisiones')).toHaveText(
      'El porcentaje debe estar entre 0 y 100',
    );
  });

  test('CA-2 · aseguradora repetida en el ramo', async ({ page }) => {
    await abrirAlta(page);

    await llenarDatos(page, 'Salud', nombreUnico('Colectivo'));
    await agregarComision(page, 0, 'Mapfre Seguros Generales', '10');
    await agregarComision(page, 1, 'Mapfre Seguros Generales', '12');
    const respuesta = await guardar(page);

    expect(respuesta.status()).toBe(409);
    expect((await respuesta.json()).codigo).toBe('aseguradora_repetida');
    await expect(page.getByTestId('error-comisiones')).toBeVisible();
  });
});

test.describe('Requirement · Unicidad de la combinación', () => {
  test('@regresion CA-3 · ramo principal + subramo repetido', async ({ page }) => {
    // "Pesados" en Autos/Vehículos viene de la semilla; se escribe con otras mayúsculas.
    await abrirAlta(page);

    await llenarDatos(page, 'Autos/Vehículos', '  PESADOS ');
    const respuesta = await guardar(page);

    expect(respuesta.status()).toBe(409);
    expect((await respuesta.json()).codigo).toBe('ramo_duplicado');
    await expect(page.getByTestId('error-subramo')).toHaveText(
      'Ya existe un ramo con este ramo principal y subramo',
    );
  });
});

test.describe('Requirement · IVA sobre gastos de expedición', () => {
  test('@regresion CA-4 · marca activada y pólizas nuevas del ramo', async ({ page }) => {
    const subramo = nombreUnico('Carga');
    await abrirAlta(page);

    await llenarDatos(page, 'Transporte', subramo);
    await page.getByTestId('switch-iva-gastos').getByRole('switch').click();
    const respuesta = await guardar(page);
    const creado = (await respuesta.json()) as RamoApi;

    await expect(page).toHaveURL(new RegExp(`${LISTADO}$`));
    await buscar(page, subramo);
    await expect(page.getByTestId('ramo-iva')).toHaveAttribute('data-activo', 'true');
    const { cuerpo } = await llamarApi<RamoApi>(page, 'GET', `/ramos/${creado.id}`);
    expect(cuerpo.calcular_iva_gastos).toBe(true);
  });
});

test.describe('Requirement · Búsqueda del listado', () => {
  test('@regresion CA-5 · texto de nombre de ramo o de aseguradora', async ({ page }, testInfo) => {
    await page.goto(LISTADO);
    await expect(page.getByTestId('ramo-fila').first()).toBeVisible();

    // Por nombre de ramo (semilla): sólo "Seriedad".
    await buscar(page, 'seried');
    await expect(page.getByTestId('ramo-fila')).toHaveCount(1);
    await expect(page.getByTestId('ramo-nombre')).toHaveText('Seriedad');

    // Por aseguradora: una creada en esta prueba, asociada a un único ramo.
    const aseguradora: AseguradoraApi = await crearAseguradoraPorApi(page, nombreUnico('Zeta'));
    const ramo = await crearRamoPorApi(page, nombreUnico('Fluvial'), [
      { aseguradora_id: aseguradora.id, pct: '9' },
    ]);
    await buscar(page, aseguradora.nombre);
    await expect(page.getByTestId('ramo-fila')).toHaveCount(1);
    await expect(page.getByTestId('ramo-nombre')).toHaveText(ramo.subramo);
    await page.screenshot({ path: testInfo.outputPath('hu-005-ca5-busqueda.png'), fullPage: true });
  });
});

test.describe('Requirement · Edición de un ramo', () => {
  test('@regresion cambio del porcentaje de comisión', async ({ page }) => {
    const aseguradora = await crearAseguradoraPorApi(page);
    const ramo = await crearRamoPorApi(page, nombreUnico('Terrestre'), [
      { aseguradora_id: aseguradora.id, pct: '10' },
    ]);
    await page.goto(LISTADO);
    await buscar(page, ramo.subramo);

    await page.getByTestId('ramo-editar').click();
    await expect(page.getByTestId('campo-subramo')).toHaveValue(ramo.subramo);
    await page.getByTestId('comision-pct').first().fill('13.75');
    const respuesta = await guardar(page);

    expect(respuesta.status()).toBe(200);
    const { cuerpo } = await llamarApi<RamoApi>(page, 'GET', `/ramos/${ramo.id}`);
    expect(cuerpo.comisiones[0].pct).toBe('13.75');
  });
});

test.describe('Requirement · Inactivación en lugar de borrado', () => {
  test('RN-3 · ramo con pólizas asociadas', async ({ page }, testInfo) => {
    // Las pólizas llegan con HU-014 (design.md D7): se simula el 409 del API para verificar lo
    // que ve la persona; la regla del backend la cubren las pruebas unitarias.
    const ramo = await crearRamoPorApi(page, nombreUnico('Con pólizas'));
    await page.route(`**/api/ramos/${ramo.id}`, (ruta) =>
      ruta.request().method() === 'DELETE'
        ? ruta.fulfill({
            status: 409,
            contentType: 'application/json',
            body: JSON.stringify({
              codigo: 'ramo_con_polizas',
              mensaje:
                'No se puede eliminar el ramo: tiene 2 pólizas asociadas. Inactívalo en su lugar.',
              campo: null,
            }),
          })
        : ruta.continue(),
    );
    await page.goto(`${LISTADO}/nuevo?id=${ramo.id}`);
    await expect(page.getByTestId('campo-subramo')).toHaveValue(ramo.subramo);

    await page.getByTestId('btn-eliminar-ramo').click();
    await page.getByTestId('btn-confirmar-eliminar').click();

    await expect(page.getByTestId('ramo-error')).toContainText('2 pólizas asociadas');
    await expect(page.getByTestId('ramo-error')).toContainText('Inactívalo');
    await page.screenshot({ path: testInfo.outputPath('hu-005-rn3-polizas.png'), fullPage: true });
  });

  test('@regresion RN-3 · ramo sin pólizas', async ({ page }) => {
    const ramo = await crearRamoPorApi(page, nombreUnico('Sin pólizas'));
    await page.goto(`${LISTADO}/nuevo?id=${ramo.id}`);
    await expect(page.getByTestId('campo-subramo')).toHaveValue(ramo.subramo);

    await page.getByTestId('btn-eliminar-ramo').click();
    await page.getByTestId('btn-confirmar-eliminar').click();

    await expect(page).toHaveURL(new RegExp(`${LISTADO}$`));
    await buscar(page, ramo.subramo);
    await expect(page.getByTestId('ramos-vacio')).toBeVisible();
    expect((await llamarApi(page, 'GET', `/ramos/${ramo.id}`)).estado).toBe(404);
  });

  test('@regresion RN-3 · inactivar un ramo', async ({ page }) => {
    const ramo = await crearRamoPorApi(page, nombreUnico('A inactivar'));
    await page.goto(`${LISTADO}/nuevo?id=${ramo.id}`);
    await expect(page.getByTestId('campo-subramo')).toHaveValue(ramo.subramo);

    await page.getByTestId('btn-estado-ramo').click();
    await expect(page.getByTestId('btn-estado-ramo')).toHaveText('Activar');

    await page.goto(LISTADO);
    await buscar(page, ramo.subramo);
    await page.getByTestId('tab-inactivos').click();
    await expect(page.getByTestId('ramo-nombre')).toHaveText(ramo.subramo);
    const { cuerpo } = await llamarApi<RamoApi[]>(
      page,
      'GET',
      `/ramos?activo=true&q=${encodeURIComponent(ramo.subramo)}`,
    );
    expect(cuerpo).toEqual([]);
  });
});

test.describe('Requirement · Sólo el administrador modifica los ramos', () => {
  test('@regresion usuario sin rol administrador intenta crear un ramo', async ({ page }) => {
    await page.context().clearCookies();
    await entrarComo(page, 'asesor');
    const subramo = nombreUnico('No autorizado');

    const { estado, cuerpo } = await llamarApi<{ codigo: string }>(page, 'POST', '/ramos', {
      ramo_principal: 'Vida',
      subramo,
    });

    expect(estado).toBe(403);
    expect(cuerpo.codigo).toBe('sin_permiso');
    const busqueda = await llamarApi<RamoApi[]>(
      page,
      'GET',
      `/ramos?q=${encodeURIComponent(subramo)}`,
    );
    expect(busqueda.cuerpo).toEqual([]);
  });
});
