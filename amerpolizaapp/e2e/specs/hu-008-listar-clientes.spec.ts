/**
 * HU-008 — Listar y filtrar clientes.
 *
 * Un `test()` por cada `#### Scenario` de
 * `openspec/changes/archive/2026-11-27-hu-008-listar-clientes/specs/clientes/spec.md`
 * (sincronizado en `openspec/specs/clientes/spec.md`).
 *
 * La base E2E se siembra con los 12 clientes anonimizados del prototipo. Otras pruebas pueden
 * crear clientes, así que los conteos se comparan con lo que responde el API y no con números
 * fijos.
 */

import { expect, test } from '@playwright/test';
import {
  abrirClientes,
  borrarClientesDeCiudad,
  filaDe,
  listarPorApi,
  sembrarClientesEnCiudad,
  sufijo,
} from '../apoyo/clientes';
import { elegirEnFiltro } from '../apoyo/filtros';

test.describe('Requirement · Listado inicial de clientes', () => {
  test('@regresion CA-1 · apertura de /clientes', async ({ page }, testInfo) => {
    await abrirClientes(page);
    const api = await listarPorApi(page);

    await expect(page.getByTestId('cliente-fila')).toHaveCount(Math.min(api.total, 25));
    await expect(page.getByTestId('clientes-conteo')).toContainText(
      `${api.total} de ${api.total_agencia} clientes`,
    );
    await expect(filaDe(page, 'Andina Construcciones SAS')).toHaveCount(1);
    await page.screenshot({ path: testInfo.outputPath('hu-008-ca1-listado.png'), fullPage: true });
  });

  test('@regresion RN-2 · paginación del lado del servidor', async ({ page }) => {
    const ciudad = `Paginópolis ${sufijo()}`;
    sembrarClientesEnCiudad(27, ciudad);
    try {
      await abrirClientes(page);
      const api = await listarPorApi(page, `?ciudad=${encodeURIComponent(ciudad)}`);
      expect(api.total).toBe(27);
      expect(api.paginas).toBe(2);
      expect(api.resultados).toHaveLength(25);

      await elegirEnFiltro(page, 'cliente-filtro-ciudad', [ciudad]);
      await expect(page.getByTestId('cliente-fila')).toHaveCount(25);
      await expect(page.getByTestId('clientes-conteo')).toContainText('27 de');
      await page.getByTestId('clientes-pagina-siguiente').click();

      await expect(page.getByTestId('cliente-fila')).toHaveCount(2);
      await expect(page.getByTestId('clientes-pagina-siguiente')).toBeDisabled();
    } finally {
      borrarClientesDeCiudad(ciudad);
    }
  });
});

test.describe('Requirement · Filtro por estado', () => {
  test('@regresion CA-2 · chip "Prospectos"', async ({ page }, testInfo) => {
    await abrirClientes(page);
    const prospectos = await listarPorApi(page, '?estado=Prospecto');

    await page.getByTestId('chip-prospecto').click();

    await expect(page.getByTestId('cliente-fila')).toHaveCount(prospectos.total);
    for (const estado of await page.getByTestId('cliente-estado').all()) {
      await expect(estado).toHaveText('Prospecto');
    }
    await expect(page.getByTestId('clientes-conteo')).toContainText(
      `${prospectos.total} de ${prospectos.total_agencia} clientes`,
    );
    await expect(page.getByTestId('chip-prospecto')).toContainText(String(prospectos.total));
    await page.screenshot({ path: testInfo.outputPath('hu-008-ca2-prospectos.png'), fullPage: true });
  });
});

test.describe('Requirement · Búsqueda por nombre, documento o correo', () => {
  test('@regresion CA-3 · texto parcial sin distinguir mayúsculas', async ({ page }, testInfo) => {
    await abrirClientes(page);

    await page.getByTestId('cliente-buscador').fill('ALVARO SALG');

    await expect(page.getByTestId('cliente-fila')).toHaveCount(1);
    await expect(page.getByTestId('cliente-nombre')).toHaveText('Álvaro Salgado Guzmán');

    await page.getByTestId('cliente-buscador').fill('ANDINACONSTRUCCIONES.co');
    await expect(page.getByTestId('cliente-fila')).toHaveCount(1);
    await expect(page.getByTestId('cliente-nombre')).toHaveText('Andina Construcciones SAS');
    await page.screenshot({ path: testInfo.outputPath('hu-008-ca3-busqueda.png'), fullPage: true });
  });

  test('@regresion CA-3 · búsqueda por documento sin puntos', async ({ page }) => {
    await abrirClientes(page);

    await page.getByTestId('cliente-buscador').fill('79512334');

    await expect(page.getByTestId('cliente-fila')).toHaveCount(1);
    await expect(page.getByTestId('cliente-documento')).toHaveText('79.512.334');
    await expect(page.getByTestId('cliente-nombre')).toHaveText('Alberto Guzmán Latorre');
  });
});

test.describe('Requirement · Combinación de filtros', () => {
  test('@regresion CA-4 · chip "Clientes" más ciudad "Duitama"', async ({ page }, testInfo) => {
    await abrirClientes(page);
    const esperado = await listarPorApi(page, '?estado=Cliente&ciudad=Duitama');
    expect(esperado.total).toBeGreaterThan(0);

    await page.getByTestId('chip-cliente').click();
    await elegirEnFiltro(page, 'cliente-filtro-ciudad', ['Duitama']);

    await expect(page.getByTestId('cliente-fila')).toHaveCount(esperado.total);
    for (const fila of await page.getByTestId('cliente-fila').all()) {
      await expect(fila.getByTestId('cliente-estado')).toHaveText('Cliente');
      await expect(fila.getByTestId('cliente-ciudad')).toHaveText('Duitama');
    }
    // Amparo Gil es Cliente de Duitama; Adriana Rendón (Prospecto, Sogamoso) no aparece.
    await expect(filaDe(page, 'Amparo Gil Rojas')).toHaveCount(1);
    await expect(filaDe(page, 'Adriana Lucía Rendón Parra')).toHaveCount(0);
    await page.screenshot({ path: testInfo.outputPath('hu-008-ca4-combinados.png'), fullPage: true });
  });
});

test.describe('Requirement · Resultado vacío', () => {
  test('@regresion CA-5 · ningún cliente cumple los criterios', async ({ page }, testInfo) => {
    await abrirClientes(page);
    const todos = await listarPorApi(page);

    await page.getByTestId('chip-inactivo').click();
    await page.getByTestId('cliente-buscador').fill('no-existe-ningun-cliente');

    await expect(page.getByTestId('clientes-vacio')).toContainText('Ningún cliente cumple');
    await page.screenshot({ path: testInfo.outputPath('hu-008-ca5-vacio.png'), fullPage: true });
    await page.getByTestId('btn-limpiar-filtros').click();

    await expect(page.getByTestId('cliente-buscador')).toHaveValue('');
    await expect(page.getByTestId('chip-todos')).toHaveClass(/\bon\b/);
    await expect(page.getByTestId('cliente-fila')).toHaveCount(Math.min(todos.total, 25));
  });
});

test.describe('Requirement · Apertura del detalle', () => {
  test('@regresion CA-6 · clic en la fila o en el botón de ver', async ({ page }) => {
    await abrirClientes(page);
    const api = await listarPorApi(page, '?q=Andina%20Construcciones');
    const id = api.resultados[0].id;

    await filaDe(page, 'Andina Construcciones SAS').getByTestId('cliente-ciudad').click();
    await expect(page).toHaveURL(new RegExp(`/clientes/${id}$`));

    await page.goBack();
    await filaDe(page, 'Andina Construcciones SAS').getByTestId('cliente-ver').click();
    await expect(page).toHaveURL(new RegExp(`/clientes/${id}$`));
  });
});

test.describe('Requirement · Distintivo por tipo', () => {
  test('@regresion CA-7 · persona, empresa y consorcio con su etiqueta y avatar', async ({
    page,
  }, testInfo) => {
    await abrirClientes(page);

    const persona = filaDe(page, 'Alberto Guzmán Latorre');
    await expect(persona.getByTestId('cliente-tipo')).toHaveText('PERSONA');
    await expect(persona.getByTestId('cliente-avatar')).toHaveText('AG');

    const empresa = filaDe(page, 'Andina Construcciones SAS');
    await expect(empresa.getByTestId('cliente-tipo')).toHaveText('EMPRESA');
    await expect(empresa.getByTestId('cliente-avatar')).toHaveText('AC');

    const consorcio = filaDe(page, 'Consorcio Vía Andina');
    await expect(consorcio.getByTestId('cliente-tipo')).toHaveText('CONSORCIO');
    await expect(consorcio.getByTestId('cliente-avatar')).toHaveText('CV');
    await page.screenshot({ path: testInfo.outputPath('hu-008-ca7-tipos.png'), fullPage: true });
  });

  test('@regresion RN-3 · cliente inactivo atenuado y no seleccionable', async ({ page }) => {
    await abrirClientes(page);

    const inactiva = filaDe(page, 'Ana Carolina Herrera Vela');
    await expect(inactiva).toHaveClass(/\boff\b/);
    await expect(inactiva.getByTestId('cliente-ciudad')).toHaveCSS('opacity', /^0\.\d+$/);
    await expect(filaDe(page, 'Alberto Guzmán Latorre')).not.toHaveClass(/\boff\b/);

    const seleccionables = await listarPorApi(page, '?seleccionables=true&tam=100');
    const nombres = seleccionables.resultados.map((c) => c.nombre);
    expect(nombres).not.toContain('Ana Carolina Herrera Vela');
    expect(nombres).toContain('Alberto Guzmán Latorre');
    expect(seleccionables.resultados.every((c) => c.estado !== 'Inactivo')).toBe(true);
  });
});
