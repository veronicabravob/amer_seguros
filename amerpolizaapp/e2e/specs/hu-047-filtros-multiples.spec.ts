/**
 * HU-047 — Filtros múltiples, con búsqueda y exclusión, iguales en toda la aplicación.
 *
 * Un `test()` por cada `#### Scenario` de
 * `openspec/specs/filtros-multiples/spec.md`. Las expectativas se
 * calculan con el API sobre la base E2E (datos sintéticos de la semilla), así no dependen de lo
 * que hayan creado otras pruebas de la corrida.
 */

import { expect, test, type Page } from '@playwright/test';
import { entrarComo, llamarApi } from '../apoyo/catalogos';
import { abrirClientes, listarPorApi } from '../apoyo/clientes';
import { descargarDesdeDialogo, leerCsv } from '../apoyo/exportar';
import { elegirEnFiltro } from '../apoyo/filtros';
import { listarPolizasPorApi } from '../apoyo/polizas';

type PaginaCobrosApi = {
  total: number;
  aseguradoras: { id: number; nombre: string }[];
};

const sinTildes = (t: string) =>
  t
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '')
    .toLowerCase();

const filasPoliza = (page: Page) => page.getByTestId('poliza-fila');

async function abrirPolizas(page: Page) {
  await entrarComo(page, 'administradora');
  await page.goto('/polizas');
  await expect(filasPoliza(page).first()).toBeVisible();
}

async function abrirPorCobrar(page: Page) {
  await entrarComo(page, 'cobros');
  await page.goto('/cobros');
  await expect(page.getByTestId('cobro-fila').first()).toBeVisible();
}

test.describe('Requirement · Filtro de selección múltiple común', () => {
  test('@regresion Elegir varias aseguradoras', async ({ page }, testInfo) => {
    await abrirPorCobrar(page);
    const { cuerpo } = await llamarApi<PaginaCobrosApi>(page, 'GET', '/cobros/por-cobrar');
    expect(cuerpo.aseguradoras.length).toBeGreaterThanOrEqual(2);
    const [a, b] = cuerpo.aseguradoras;

    await elegirEnFiltro(page, 'por-cobrar-filtro-aseguradora', [a.nombre, b.nombre]);

    await expect(page.getByTestId('por-cobrar-filtro-aseguradora')).toHaveText('2 aseguradoras');
    await expect(page).toHaveURL(new RegExp(`aseguradora=${a.id}&aseguradora=${b.id}`));
    const esperado = await llamarApi<PaginaCobrosApi>(
      page,
      'GET',
      `/cobros/por-cobrar?aseguradora=${a.id}&aseguradora=${b.id}`,
    );
    await expect(page.getByTestId('cobro-fila')).toHaveCount(Math.min(esperado.cuerpo.total, 25));
    for (const nombre of await page.getByTestId('cobro-aseguradora').allTextContents()) {
      expect([a.nombre, b.nombre]).toContain(nombre);
    }
    await page.screenshot({ path: testInfo.outputPath('hu-047-varias-aseguradoras.png'), fullPage: true });
  });

  test('@regresion Buscar sin tildes', async ({ page }, testInfo) => {
    await abrirClientes(page);
    const { ciudades } = await listarPorApi(page);
    const ciudad = ciudades.find((c) => sinTildes(c) !== c.toLowerCase()) ?? ciudades[0];
    const buscado = sinTildes(ciudad);

    await page.getByTestId('cliente-filtro-ciudad').click();
    const panel = page.getByTestId('cliente-filtro-ciudad-panel');
    await panel.getByTestId('cliente-filtro-ciudad-buscar').fill(buscado);

    const opciones = panel.getByRole('option');
    await expect(panel.getByRole('option', { name: ciudad, exact: true })).toBeVisible();
    const visibles = await opciones.allTextContents();
    expect(visibles.every((t) => sinTildes(t).includes(buscado))).toBe(true);
    await page.screenshot({ path: testInfo.outputPath('hu-047-buscar-sin-tildes.png') });

    await panel.getByTestId('cliente-filtro-ciudad-todo').click();
    for (const opcion of await opciones.all()) await expect(opcion).toHaveAttribute('aria-selected', 'true');
    const marcadas = await opciones.allTextContents();
    await panel.getByTestId('cliente-filtro-ciudad-aplicar').click();

    // Se espera a que la tabla muestre lo que responde el API con esas ciudades.
    await expect(page).toHaveURL(/ciudad=/);
    const query = marcadas.map((c) => `ciudad=${encodeURIComponent(c)}`).join('&');
    const esperado = await listarPorApi(page, `?${query}`);
    await expect(page.getByTestId('clientes-conteo')).toContainText(`${esperado.total} de`);
    for (const c of await page.getByTestId('cliente-ciudad').allTextContents()) {
      expect(sinTildes(c)).toContain(buscado);
    }
  });

  test('@regresion Excluir', async ({ page }, testInfo) => {
    await abrirPolizas(page);
    const { aseguradoras } = await listarPolizasPorApi(page);
    const excluida = aseguradoras[0];

    await elegirEnFiltro(page, 'poliza-filtro-aseguradora', [excluida.nombre], { excluir: true });

    await expect(page.getByTestId('poliza-filtro-aseguradora')).toHaveText(`Todas menos ${excluida.nombre}`);
    await expect(page).toHaveURL(new RegExp(`aseguradora_excluir=${excluida.id}`));
    const esperado = await listarPolizasPorApi(page, `?aseguradora_excluir=${excluida.id}`);
    await expect(page.getByTestId('polizas-conteo')).toContainText(`${esperado.total} de`);
    expect(await page.getByTestId('poliza-aseguradora').allTextContents()).not.toContain(excluida.nombre);
    await page.screenshot({ path: testInfo.outputPath('hu-047-excluir.png'), fullPage: true });
  });

  test('@regresion Teclado', async ({ page }) => {
    await abrirClientes(page);
    const boton = page.getByTestId('cliente-filtro-tipo');
    await boton.focus();

    await page.keyboard.press('ArrowDown');
    await expect(page.getByTestId('cliente-filtro-tipo-buscar')).toBeFocused();
    await page.keyboard.press('ArrowDown');
    await expect(page.getByRole('listbox', { name: 'Tipo de cliente' })).toBeFocused();
    await page.keyboard.press('Space');
    await expect(page.getByRole('option', { name: 'Persona', exact: true })).toHaveAttribute('aria-selected', 'true');
    // Tab no sale del panel.
    for (let i = 0; i < 8; i++) await page.keyboard.press('Tab');
    expect(
      await page.getByTestId('cliente-filtro-tipo-panel').evaluate((p) => p.contains(document.activeElement)),
    ).toBe(true);
    await page.keyboard.press('Escape');

    await expect(page.getByTestId('cliente-filtro-tipo-panel')).toHaveCount(0);
    await expect(boton).toBeFocused();
    await expect(boton).toHaveText('Persona');
    await expect(page).toHaveURL(/tipo=Persona/);
  });
});

test.describe('Requirement · Chips de estado de varios a la vez', () => {
  test('@regresion Dos estados a la vez', async ({ page }, testInfo) => {
    await abrirPorCobrar(page);

    await page.getByTestId('chip-cobro-vencida').click();
    await page.getByTestId('chip-cobro-pendiente').click();

    await expect(page).toHaveURL(/estado=vencida&estado=pendiente/);
    await expect(page.getByTestId('chip-cobro-vencida')).toHaveAttribute('aria-pressed', 'true');
    await expect(page.getByTestId('chip-cobro-pendiente')).toHaveAttribute('aria-pressed', 'true');
    await expect(page.getByTestId('chip-cobro-todas')).toHaveAttribute('aria-pressed', 'false');
    const esperado = await llamarApi<PaginaCobrosApi>(page, 'GET', '/cobros/por-cobrar?estado=vencida&estado=pendiente');
    await expect(page.getByTestId('cobro-fila')).toHaveCount(Math.min(esperado.cuerpo.total, 25));
    for (const estado of await page.getByTestId('cobro-estado').allTextContents()) {
      expect(['Vencida', 'Pendiente']).toContain(estado.trim());
    }
    await page.screenshot({ path: testInfo.outputPath('hu-047-dos-estados.png'), fullPage: true });
  });
});

test.describe('Requirement · Limpiar filtros y filtros activos', () => {
  test('@regresion Limpiar', async ({ page }) => {
    await abrirPorCobrar(page);
    const { cuerpo } = await llamarApi<PaginaCobrosApi>(page, 'GET', '/cobros/por-cobrar');
    await page.getByTestId('chip-cobro-vencida').click();
    await elegirEnFiltro(page, 'por-cobrar-filtro-aseguradora', [cuerpo.aseguradoras[0].nombre]);
    await expect(page.getByTestId('filtros-activos')).toHaveText('2 filtros activos');

    await page.getByTestId('filtros-limpiar').click();

    await expect(page).toHaveURL(/\/cobros$/);
    await expect(page.getByTestId('filtros-limpiar')).toHaveCount(0);
    await expect(page.getByTestId('por-cobrar-filtro-aseguradora')).toHaveText('Todas las aseguradoras');
    await expect(page.getByTestId('chip-cobro-todas')).toHaveAttribute('aria-pressed', 'true');
  });
});

test.describe('Requirement · Filtros en la URL', () => {
  test('@regresion Recargar', async ({ page }) => {
    await abrirPolizas(page);
    const { aseguradoras } = await listarPolizasPorApi(page);
    const [a, b] = aseguradoras;
    await elegirEnFiltro(page, 'poliza-filtro-aseguradora', [a.nombre, b.nombre]);
    await expect(page).toHaveURL(new RegExp(`aseguradora=${a.id}&aseguradora=${b.id}`));

    await page.reload();

    await expect(page.getByTestId('poliza-filtro-aseguradora')).toHaveText('2 aseguradoras');
    const esperado = await listarPolizasPorApi(page, `?aseguradora=${a.id}&aseguradora=${b.id}`);
    await expect(page.getByTestId('polizas-conteo')).toContainText(`${esperado.total} de`);
    for (const nombre of await page.getByTestId('poliza-aseguradora').allTextContents()) {
      expect([a.nombre, b.nombre]).toContain(nombre);
    }
  });
});

test.describe('Requirement · Convención de parámetros del API', () => {
  test('@regresion Compatibilidad con un valor', async ({ page }) => {
    await entrarComo(page, 'administradora');
    const { ramos } = await listarPolizasPorApi(page);
    const ramo = ramos[0];
    const uno = await listarPolizasPorApi(page, `?ramo=${ramo.id}&tam=100`);
    const repetido = await listarPolizasPorApi(page, `?ramo=${ramo.id},${ramo.id}&tam=100`);
    expect(uno.total).toBeGreaterThan(0);
    expect(repetido.resultados.map((p) => p.id)).toEqual(uno.resultados.map((p) => p.id));
    expect(uno.resultados.every((p) => p.ramo_id === ramo.id)).toBe(true);
  });

  test('@regresion Demasiados valores', async ({ page }) => {
    await entrarComo(page, 'administradora');
    const muchos = Array.from({ length: 101 }, (_, i) => i + 1).join(',');
    const { estado } = await llamarApi(page, 'GET', `/polizas?aseguradora=${muchos}`);
    expect(estado).toBe(422);
  });

  test('@regresion Exportar lo filtrado', async ({ page }, testInfo) => {
    await abrirPolizas(page);
    const { aseguradoras, ramos } = await listarPolizasPorApi(page);
    const excluida = aseguradoras[0];
    // Dos ramos que tengan pólizas de otras aseguradoras, para que el archivo no salga vacío.
    const conPolizas = [];
    for (const ramo of ramos) {
      const { total } = await listarPolizasPorApi(page, `?ramo=${ramo.id}&aseguradora_excluir=${excluida.id}`);
      if (total > 0) conPolizas.push(ramo);
      if (conPolizas.length === 2) break;
    }
    expect(conPolizas).toHaveLength(2);
    await elegirEnFiltro(page, 'poliza-filtro-ramo', conPolizas.map((r) => r.nombre));
    await elegirEnFiltro(page, 'poliza-filtro-aseguradora', [excluida.nombre], { excluir: true });
    const query = new URL(page.url()).search;
    const esperado = await listarPolizasPorApi(page, `${query}&tam=100`);
    expect(esperado.total).toBeLessThanOrEqual(100);

    await page.getByTestId('btn-exportar').click();
    const filas = await leerCsv(await descargarDesdeDialogo(page, 'csv'));

    expect(new Set(filas.slice(1).map((f) => f[0]))).toEqual(new Set(esperado.resultados.map((p) => p.numero)));
    await page.screenshot({ path: testInfo.outputPath('hu-047-exportar.png'), fullPage: true });
  });
});

test.describe('Requirement · Filtros del tablero', () => {
  test('@regresion Tablero de una aseguradora', async ({ page }, testInfo) => {
    await entrarComo(page, 'administradora');
    const { cuerpo: opciones } = await llamarApi<{ aseguradoras: { id: number; nombre: string }[] }>(
      page,
      'GET',
      '/dashboard/opciones',
    );
    const aseguradora = opciones.aseguradoras[0];
    await expect(page.getByTestId('kpi-vigentes-valor')).toBeVisible();

    await elegirEnFiltro(page, 'tablero-filtro-aseguradora', [aseguradora.nombre]);

    await expect(page).toHaveURL(new RegExp(`aseguradora=${aseguradora.id}`));
    const { cuerpo } = await llamarApi<{
      indicadores: { polizas_vigentes: { valor: number } };
      composicion: { aseguradoras: { nombre: string }[] };
    }>(page, 'GET', `/dashboard/resumen?aseguradora=${aseguradora.id}`);
    await expect(page.getByTestId('kpi-vigentes-valor')).toHaveText(
      new Intl.NumberFormat('es-CO').format(cuerpo.indicadores.polizas_vigentes.valor),
    );
    expect(cuerpo.composicion.aseguradoras.every((g) => g.nombre === aseguradora.nombre)).toBe(true);
    await page.screenshot({ path: testInfo.outputPath('hu-047-tablero.png'), fullPage: true });
  });
});

test.describe('Corrección · El panel del filtro se ve completo en todas las pantallas', () => {
  // Bug reportado el 01-dic: en el tablero el panel de «Aseguradoras» se abría alineado a la
  // derecha del botón y quedaba cortado debajo del menú lateral.
  const PANTALLAS = [
    '/dashboard',
    '/polizas',
    '/clientes',
    '/cobros',
    '/cobros/recibos',
    '/cobros/por-pagar',
    '/cobros/comisiones',
    '/configuracion/usuarios',
  ];

  for (const ruta of PANTALLAS) {
    test(`@regresion ${ruta}: cada panel queda dentro de la ventana y fuera del menú`, async ({ page }, testInfo) => {
      await entrarComo(page, 'administradora');
      await page.goto(ruta);
      const botones = page.locator('.fm-btn');
      await expect(botones.first()).toBeVisible();
      const menu = await page.locator('.side').boundingBox();
      const ventana = page.viewportSize()!;
      const n = await botones.count();
      for (let i = 0; i < n; i++) {
        await botones.nth(i).click();
        const panel = page.locator('.fm-panel');
        await expect(panel).toBeVisible();
        const caja = (await panel.boundingBox())!;
        expect(caja.x, `panel ${i + 1} de ${ruta} bajo el menú`).toBeGreaterThanOrEqual(menu!.x + menu!.width);
        expect(caja.x + caja.width).toBeLessThanOrEqual(ventana.width);
        expect(caja.y + caja.height).toBeLessThanOrEqual(ventana.height);
        // El botón «Aplicar» se puede pulsar (no queda tapado).
        await expect(panel.getByRole('button', { name: 'Aplicar' })).toBeInViewport();
        if (i === 0) await page.screenshot({ path: testInfo.outputPath(`panel-${ruta.replaceAll('/', '_')}.png`) });
        await page.keyboard.press('Escape');
        await expect(panel).toHaveCount(0);
      }
    });
  }
});
