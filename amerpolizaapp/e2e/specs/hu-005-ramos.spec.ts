/**
 * HU-005 — Gestionar ramos y subramos.
 *
 * Un `test()` por cada `#### Scenario` de
 * `openspec/changes/archive/2026-11-10-hu-005-ramos/specs/ramos/spec.md` y de
 * `openspec/changes/archive/2026-11-28-hu-005-ramo-principal-catalogo/specs/ramos/spec.md`
 * (sincronizados en `openspec/specs/ramos/spec.md`). Desde D13 el ramo principal es un catálogo
 * configurable: el `<select>` lista los activos por nombre y envía el id.
 */

import { expect, test, type Page } from '@playwright/test';
import { crearClientePorApi, crearPolizaEnBase, numeroUnico } from '../apoyo/polizas';
import {
  crearAseguradoraPorApi,
  entrarComo,
  llamarApi,
  nombreUnico,
  type AseguradoraApi,
} from '../apoyo/catalogos';

const LISTADO = '/configuracion/ramos';

type ComisionApi = { aseguradora_id: number; pct: string };
type RamoPrincipalApi = {
  id: number;
  nombre: string;
  activo: boolean;
  admite_beneficiario_oneroso: boolean;
  ramos: number;
};
const PRINCIPALES = '/configuracion/ramos-principales';
type RamoApi = {
  id: number;
  ramo_principal_id: number;
  ramo_principal: string;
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

async function crearRamoPorApi(
  page: Page,
  subramo: string,
  comisiones: ComisionApi[] = [],
  principal: { ramo_principal_id: number } | { ramo_principal: string } = {
    ramo_principal: 'Transporte',
  },
) {
  const { estado, cuerpo } = await llamarApi<RamoApi>(page, 'POST', '/ramos', {
    ...principal,
    subramo,
    comisiones,
  });
  expect(estado).toBe(201);
  return cuerpo;
}

async function crearRamoPrincipalPorApi(page: Page, nombre: string, oneroso = false) {
  const { estado, cuerpo } = await llamarApi<RamoPrincipalApi>(
    page,
    'POST',
    '/parametros/ramos-principales',
    { nombre, admite_beneficiario_oneroso: oneroso },
  );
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

  test('CA-1 · ramo principal fuera de la lista (no existe en el catálogo)', async ({ page }) => {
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
  test('@regresion RN-3 · ramo con pólizas asociadas', async ({ page }, testInfo) => {
    // Dos pólizas del ramo (una vencida: cuenta igual) registradas en la base E2E.
    const ramo = await crearRamoPorApi(page, nombreUnico('Con pólizas'));
    const clienteId = await crearClientePorApi(page);
    crearPolizaEnBase({ numero: numeroUnico('RAM'), clienteId, ramoId: ramo.id });
    crearPolizaEnBase({ numero: numeroUnico('RAM'), clienteId, ramoId: ramo.id, inicio: -400, fin: -3 });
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

test.describe('Requirement · Ramo principal configurable', () => {
  test('@regresion D13 · crear un ramo principal y usarlo en un ramo nuevo', async ({ page }, testInfo) => {
    const nombre = nombreUnico('Hogar');
    const subramo = nombreUnico('Vivienda');
    await page.goto(PRINCIPALES);
    await expect(page.getByTestId('ramo-principal-fila').first()).toBeVisible();

    await page.getByTestId('btn-crear-ramo-principal').click();
    await page.getByTestId('ramo-principal-nombre').fill(nombre);
    await page.getByTestId('ramo-principal-switch-oneroso').getByRole('switch').click();
    const [alta] = await Promise.all([
      page.waitForResponse(
        (r) =>
          new URL(r.url()).pathname === '/api/parametros/ramos-principales' &&
          r.request().method() === 'POST',
      ),
      page.getByTestId('btn-guardar-ramo-principal').click(),
    ]);
    expect(alta.status()).toBe(201);
    const linea = (await alta.json()) as RamoPrincipalApi;
    expect(linea.admite_beneficiario_oneroso).toBe(true);
    await page.getByTestId('ramo-principal-buscador').fill(nombre);
    const filaLinea = page.getByTestId('ramo-principal-fila');
    await expect(filaLinea).toHaveCount(1);
    await expect(filaLinea.getByTestId('ramo-principal-oneroso')).toHaveAttribute('data-activa', 'true');
    await page.screenshot({ path: testInfo.outputPath('hu-005-d13-ramo-principal.png'), fullPage: true });

    await abrirAlta(page);
    await llenarDatos(page, nombre, subramo);
    const respuesta = await guardar(page);

    expect(respuesta.status()).toBe(201);
    const creado = (await respuesta.json()) as RamoApi;
    expect(creado.ramo_principal_id).toBe(linea.id);
    await expect(page).toHaveURL(new RegExp(`${LISTADO}$`));
    await buscar(page, subramo);
    await expect(page.getByTestId('ramo-fila').getByTestId('ramo-principal')).toHaveText(nombre);
    await page.screenshot({ path: testInfo.outputPath('hu-005-d13-ramo-con-linea.png'), fullPage: true });
  });

  test('D13 · un ramo principal inactivo no se ofrece en ramos nuevos', async ({ page }) => {
    const linea = await crearRamoPrincipalPorApi(page, nombreUnico('Mascotas'));
    const { estado } = await llamarApi(
      page,
      'PATCH',
      `/parametros/ramos-principales/${linea.id}/estado`,
      { activo: false },
    );
    expect(estado).toBe(200);

    await abrirAlta(page);

    const select = page.getByTestId('campo-ramo_principal');
    await expect(select.locator('option', { hasText: 'Transporte' })).toHaveCount(1);
    await expect(select.locator('option', { hasText: linea.nombre })).toHaveCount(0);
  });

  test('D13 · un ramo principal con ramos no se elimina: se inactiva', async ({ page }) => {
    const linea = await crearRamoPrincipalPorApi(page, nombreUnico('Copropiedades'));
    await crearRamoPorApi(page, nombreUnico('Edificios'), [], { ramo_principal_id: linea.id });
    await page.goto(PRINCIPALES);
    await page.getByTestId('ramo-principal-buscador').fill(linea.nombre);
    await expect(page.getByTestId('ramo-principal-fila')).toHaveCount(1);
    await expect(page.getByTestId('ramo-principal-ramos')).toHaveText('1');

    await page.getByTestId('ramo-principal-eliminar').click();
    await page.getByTestId('btn-confirmar-eliminar-ramo-principal').click();
    await expect(page.getByTestId('ramo-principal-eliminar-error')).toContainText('Inactívalo');
    await page.getByRole('button', { name: 'Cancelar' }).click();

    await page.getByTestId('ramo-principal-editar').click();
    await page.getByRole('switch').last().click();
    await expect(page.getByTestId('ramo-principal-aviso-inactivar')).toContainText('1 ramo la usa');
    await page.getByTestId('btn-guardar-ramo-principal').click();
    await expect(page.getByTestId('ramo-principal-inactivo')).toBeVisible();
  });

  test('D13 · la marca de beneficiario oneroso del ramo principal decide la póliza', async ({ page }) => {
    const linea = await crearRamoPrincipalPorApi(page, nombreUnico('Leasing'), true);
    const ramo = await crearRamoPorApi(page, nombreUnico('Equipos'), [], {
      ramo_principal_id: linea.id,
    });
    const clienteId = await crearClientePorApi(page);
    const polizaId = crearPolizaEnBase({ numero: numeroUnico('ONE'), clienteId, ramoId: ramo.id });

    await page.goto(`/polizas/${polizaId}`);
    await page.getByTestId('tab-tomador').click();
    await expect(page.getByTestId('beneficiario-nombre')).toBeVisible();
    await expect(page.getByTestId('beneficiario-no-aplica')).toHaveCount(0);

    const { estado } = await llamarApi(page, 'PUT', `/parametros/ramos-principales/${linea.id}`, {
      nombre: linea.nombre,
      admite_beneficiario_oneroso: false,
    });
    expect(estado).toBe(200);
    await page.reload();
    await page.getByTestId('tab-tomador').click();
    await expect(page.getByTestId('beneficiario-no-aplica')).toHaveText('No aplica');
  });
});
