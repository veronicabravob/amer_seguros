/**
 * HU-049 — Perfil Técnico y nueva matriz de permisos.
 *
 * Un `test()` por cada `#### Scenario` visible en pantalla de
 * `openspec/changes/*hu-049-perfil-tecnico/specs/` (control-acceso, vendedores y ramos). Los
 * escenarios de alcance por perfil contra `/api/auth/me` están en `hu-020-roles-permisos.spec.ts`;
 * la migración Recepción → Técnico y el perfil heredado sin permisos, en pytest.
 *
 * Usa la cuenta Técnico activa de la semilla (`sofia.tellez`, sin vendedor enlazado). Los
 * catálogos, ramos y vendedores que crea cada prueba son ficticios y llevan un sufijo único.
 */

import { expect, test, type Page } from '@playwright/test';
import { entrarComo, llamarApi, nombreUnico } from '../apoyo/catalogos';

const MENSAJE = 'No tienes permiso para esta sección';
const CATALOGOS_DE_POLIZAS = [
  'Aseguradoras',
  'Ramos',
  'Ramos principales',
  'Coberturas',
  'Motivos de estado de póliza',
  'Estados de siniestros',
];

const menu = (page: Page) => page.getByRole('navigation', { name: 'Menú principal' });
const tarjetas = (page: Page) => page.getByTestId('cfg-tarjeta').locator('.cfg-t');
const documentoUnico = () => `1${String(Date.now()).slice(-8)}${Math.floor(Math.random() * 10)}`;

async function abrirConfiguracion(page: Page) {
  await page.goto('/configuracion');
  await expect(page.getByRole('heading', { level: 1, name: 'Configuración de la agencia' })).toBeVisible();
}

test.describe('Requirement · Configuración según las tarjetas del perfil', () => {
  test('@regresion CA-5 · Panel del Técnico', async ({ page }, testInfo) => {
    await entrarComo(page, 'tecnico');
    await expect(menu(page).getByRole('link')).toHaveText(['Inicio', 'Clientes', 'Pólizas', 'Cobros', 'Configuración']);

    await abrirConfiguracion(page);
    // HU-060: las plantillas de cobro en Comunicaciones.
    await expect(tarjetas(page)).toHaveText(['Vendedores', ...CATALOGOS_DE_POLIZAS, 'Plantillas de cobro']);
    await expect(page.getByTestId('cfg-grupo').locator('.cfg-glbl')).toHaveText([
      'Organización',
      'Catálogos de pólizas',
      'Comunicaciones',
    ]);
    await page.screenshot({ path: testInfo.outputPath('hu-049-panel-tecnico.png'), fullPage: true });

    // CA-6: por la URL directa, las tarjetas que no puede usar responden «No tienes permiso».
    for (const ruta of ['/configuracion/usuarios', '/configuracion/sedes', '/configuracion/afiliacion', '/configuracion/comisiones']) {
      await page.goto(ruta);
      await expect(page.getByTestId('sin-permiso')).toContainText(MENSAJE);
      await expect(page).toHaveURL(new RegExp(`${ruta}$`));
    }
    await page.screenshot({ path: testInfo.outputPath('hu-049-tecnico-sin-usuarios.png'), fullPage: true });
    expect((await llamarApi(page, 'GET', '/usuarios')).estado).toBe(403);
  });

  test('@regresion CA-5 · Panel de Cobros', async ({ page }, testInfo) => {
    await entrarComo(page, 'cobros');
    await expect(page.getByTestId('menu-configuracion')).toBeVisible();

    await abrirConfiguracion(page);
    await expect(tarjetas(page)).toHaveText(['Vendedores', 'Plantillas de cobro']);
    await page.screenshot({ path: testInfo.outputPath('hu-049-panel-cobros.png'), fullPage: true });
    await page.goto('/configuracion/aseguradoras');
    await expect(page.getByTestId('sin-permiso')).toContainText(MENSAJE);
  });
});

test.describe('Requirement · Alcance del perfil Técnico', () => {
  test('@regresion CA-4 · El Técnico gestiona un catálogo de pólizas', async ({ page }, testInfo) => {
    await entrarComo(page, 'tecnico');
    await abrirConfiguracion(page);
    await page.getByTestId('cfg-tarjeta').filter({ hasText: 'Coberturas' }).click();
    await expect(page).toHaveURL(/\/configuracion\/coberturas$/);
    await expect(page.getByTestId('cobertura-fila').first()).toBeVisible();
    const nombre = nombreUnico('Cobertura Técnico');

    await page.getByTestId('btn-crear-cobertura').click();
    await page.getByTestId('cobertura-nombre').fill(nombre);
    const [respuesta] = await Promise.all([
      page.waitForResponse(
        (r) => new URL(r.url()).pathname === '/api/parametros/coberturas' && r.request().method() === 'POST',
      ),
      page.getByTestId('btn-guardar-cobertura').click(),
    ]);

    expect(respuesta.status()).toBe(201);
    const fila = page.getByTestId('cobertura-fila').filter({
      has: page.getByTestId('cobertura-fila-nombre').getByText(nombre, { exact: true }),
    });
    await expect(fila).toHaveCount(1);
    await page.screenshot({ path: testInfo.outputPath('hu-049-tecnico-cobertura.png'), fullPage: true });
  });
});

test.describe('Requirement · Registro de vendedor natural', () => {
  test('@regresion Alta por un perfil sin comisiones', async ({ page }, testInfo) => {
    await entrarComo(page, 'tecnico');
    await page.goto('/configuracion/vendedores');
    await expect(page.getByTestId('vendedor-fila').first()).toBeVisible();
    // Sin `comisiones.ver` el listado no muestra el porcentaje ni la base.
    await expect(page.getByTestId('vendedor-comision')).toHaveCount(0);
    await page.getByTestId('btn-crear-vendedor').click();
    await expect(page).toHaveURL(/\/configuracion\/vendedores\/nuevo$/);

    await expect(page.getByTestId('campo-pct_comision')).toHaveCount(0);
    await expect(page.getByTestId('campo-base_comision')).toHaveCount(0);
    await expect(page.getByTestId('switch-comisiones-por-anio')).toHaveCount(0);
    const nombre = nombreUnico('Vendedor Técnico');
    await page.getByTestId('campo-nombre').fill(nombre);
    await page.getByTestId('campo-documento').fill(documentoUnico());
    await page.getByTestId('campo-sede_id').selectOption({ label: 'Tunja' });
    await page.screenshot({ path: testInfo.outputPath('hu-049-vendedor-formulario.png'), fullPage: true });
    await page.getByTestId('btn-guardar-vendedor').click();

    await expect(page).toHaveURL(/\/configuracion\/vendedores$/);
    await page.getByTestId('vendedor-buscador').fill(nombre);
    const fila = page.getByTestId('vendedor-fila').filter({
      has: page.getByTestId('vendedor-nombre').getByText(nombre, { exact: true }),
    });
    await expect(fila).toHaveCount(1);
    await expect(fila.getByTestId('vendedor-sede')).toHaveText('Tunja');

    // Queda con 0 % sobre la prima neta: lo confirma la administradora.
    await page.context().clearCookies();
    await entrarComo(page, 'administradora');
    const { cuerpo } = await llamarApi<{ resultados: { nombre: string; pct_comision: string; base_comision: string }[] }>(
      page,
      'GET',
      `/vendedores?q=${encodeURIComponent(nombre)}`,
    );
    expect(cuerpo.resultados.map((v) => [v.nombre, v.pct_comision, v.base_comision])).toEqual([
      [nombre, '0.00', 'prima_neta'],
    ]);
  });
});

test.describe('Requirement · Comisiones sólo para el Administrador', () => {
  test('@regresion El Técnico edita un ramo sin ver sus comisiones', async ({ page }, testInfo) => {
    // La administradora crea un ramo propio de la prueba con 12 % de comisión.
    await entrarComo(page, 'administradora');
    const { cuerpo: aseguradoras } = await llamarApi<{ id: number }[]>(page, 'GET', '/aseguradoras?activa=true');
    const subramo = nombreUnico('Ramo Técnico');
    const creado = await llamarApi<{ id: number }>(page, 'POST', '/ramos', {
      ramo_principal: 'Manejo',
      subramo,
      calcular_iva_gastos: false,
      aplica_iva: true,
      mostrar_mapa_oportunidad: true,
      comisiones: [{ aseguradora_id: aseguradoras[0].id, pct: '12', gastos_defecto: '30000' }],
    });
    expect(creado.estado).toBe(201);
    await page.context().clearCookies();

    await entrarComo(page, 'tecnico');
    await page.goto(`/configuracion/ramos/nuevo?id=${creado.cuerpo.id}`);
    await expect(page.getByTestId('campo-subramo')).toHaveValue(subramo);
    await expect(page.getByTestId('comision-fila')).toHaveCount(1);
    await expect(page.getByTestId('comision-pct')).toHaveCount(0);
    await expect(page.getByTestId('comision-gastos')).toHaveCount(0);
    await page.screenshot({ path: testInfo.outputPath('hu-049-ramo-sin-comisiones.png'), fullPage: true });
    await page.getByTestId('campo-subramo').fill(`${subramo} editado`);
    await page.getByTestId('btn-guardar-ramo').click();
    await expect(page).toHaveURL(/\/configuracion\/ramos$/);

    // La comisión y los gastos se conservan.
    await page.context().clearCookies();
    await entrarComo(page, 'administradora');
    const { cuerpo: ramo } = await llamarApi<{ subramo: string; comisiones: { pct: string; gastos_defecto: string }[] }>(
      page,
      'GET',
      `/ramos/${creado.cuerpo.id}`,
    );
    expect(ramo.subramo).toBe(`${subramo} editado`);
    expect(ramo.comisiones.map((c) => [c.pct, c.gastos_defecto])).toEqual([['12.00', '30000.00']]);
  });
});

test.describe('Requirement · Asesor comercial en modo consulta', () => {
  test('@regresion CA-2 · el asesor no ve «Crear póliza» ni «Crear cliente»', async ({ page }, testInfo) => {
    await entrarComo(page, 'asesor');

    await page.goto('/polizas');
    await expect(page.getByTestId('poliza-fila').first()).toBeVisible();
    await expect(page.getByTestId('btn-crear-poliza')).toHaveCount(0);
    await page.goto('/clientes');
    await expect(page.getByTestId('cliente-fila').first()).toBeVisible();
    await expect(page.getByTestId('btn-crear-cliente')).toHaveCount(0);
    await page.screenshot({ path: testInfo.outputPath('hu-049-asesor-clientes.png'), fullPage: true });

    for (const ruta of ['/polizas/nueva', '/clientes/nuevo']) {
      await page.goto(ruta);
      await expect(page.getByTestId('sin-permiso')).toContainText(MENSAJE);
    }
  });
});
