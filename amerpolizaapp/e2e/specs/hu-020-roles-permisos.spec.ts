/**
 * HU-020 — Control de acceso por rol.
 *
 * Un `test()` por cada `#### Scenario` de
 * `openspec/changes/archive/2026-11-27-hu-020-roles-permisos/specs/control-acceso/spec.md`
 * (sincronizado en `openspec/specs/control-acceso/spec.md`). Los escenarios modificados de
 * `navegacion` los cubre `hu-002-navegacion.spec.ts`.
 *
 * Un caso por perfil verificando menú, botones visibles y respuesta 403 del API. HU-049 cambió la
 * matriz: el asesor comercial sólo consulta, Cobros opera pólizas y clientes y Recepción pasó a
 * llamarse Técnico (escenarios de `openspec/changes/*hu-049-perfil-tecnico/specs/control-acceso`).
 * El Técnico usa la cuenta activa de la semilla (`sofia.tellez`).
 */

import { readFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { expect, test, type Page } from '@playwright/test';
import { cedulaNueva } from '../apoyo/clientes';
import { listarPolizasPorApi } from '../apoyo/polizas';
import { CUENTAS, enLaBaseDePruebas, ingresar } from '../apoyo/sesion';

const CABECERAS = { 'X-AMER-Solicitud': '1' };
const RAIZ = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');

/** Claves de `MATRIZ` en `api/apps/usuarios/permisos.py`, en el orden en que salen en `/me`. */
function accionesDeLaMatriz(): string[] {
  const fuente = readFileSync(path.join(RAIZ, 'api', 'apps', 'usuarios', 'permisos.py'), 'utf-8');
  const matriz = fuente.split(/^MATRIZ: .*$/m)[1].split(/^\}$/m)[0];
  const claves = [...matriz.matchAll(/^\s+"([a-z_]+\.[a-z_]+)":/gm)].map((m) => m[1]);
  expect(claves.length).toBeGreaterThan(0);
  return claves;
}

const MENSAJE = 'No tienes permiso para esta sección';

const sufijo = () => `${Date.now().toString(36)}${Math.floor(Math.random() * 1e4)}`;

async function entrarComo(page: Page, correo: string, password?: string) {
  await page.goto('/login');
  await ingresar(page, correo, password);
  await expect(page).toHaveURL(/\/dashboard$/);
}

const menu = (page: Page) => page.getByRole('navigation', { name: 'Menú principal' });

async function acciones(page: Page): Promise<string[]> {
  const respuesta = await page.request.get('/api/auth/me');
  expect(respuesta.status()).toBe(200);
  return (await respuesta.json()).acciones;
}

/** Comisiones de todos los ramos tal como las entrega el API a la sesión de la página. */
async function comisionesDeRamos(page: Page) {
  const respuesta = await page.request.get('/api/ramos');
  expect(respuesta.status()).toBe(200);
  const ramos = (await respuesta.json()) as { comisiones: { pct: string | null; gastos_defecto: string | null }[] }[];
  return ramos.flatMap((r) => r.comisiones);
}

test.describe('Requirement · Alcance del perfil Administrador', () => {
  test('@regresion CA-1 · ingreso de un administrador', async ({ page }, testInfo) => {
    await entrarComo(page, CUENTAS.administradora.correo);

    const lista = await acciones(page);
    expect(lista).toContain('configuracion.ver');
    expect(lista).toContain('comisiones.ver');
    expect(lista).toContain('usuarios.gestionar');
    expect(lista).toContain('notificaciones.procesar');
    expect(lista).toContain('vendedores.gestionar');
    // El Administrador tiene todas las acciones de la matriz, en su orden: el total sale de la
    // matriz (api/apps/usuarios/permisos.py) y no de un número fijo que cada HU tenga que tocar.
    expect(lista).toEqual(accionesDeLaMatriz());
    await expect(menu(page).getByRole('link')).toHaveText([
      'Inicio',
      'Clientes',
      'Pólizas',
      'Cobros',
      'Configuración',
    ]);

    const alta = await page.request.post('/api/parametros/coberturas', {
      headers: CABECERAS,
      data: { nombre: `Cobertura ${sufijo()}` },
    });
    expect(alta.status()).toBe(201);
    await page.screenshot({ path: testInfo.outputPath('hu-020-ca1-administrador.png'), fullPage: true });
  });
});

test.describe('Requirement · Asesor comercial en modo consulta', () => {
  test('@regresion CA-2 · Asesor sólo consulta', async ({ page }, testInfo) => {
    await entrarComo(page, CUENTAS.asesor.correo);

    await expect(menu(page).getByRole('link')).toHaveText(['Inicio', 'Clientes', 'Pólizas', 'Cobros']);
    const lista = await acciones(page);
    expect(lista).toEqual(expect.arrayContaining(['cobros.ver', 'notificaciones.enviar']));
    for (const accion of [
      'cobros.registrar',
      'polizas.crear',
      'polizas.editar',
      'clientes.crear',
      'clientes.editar',
      'configuracion.ver',
    ]) {
      expect(lista).not.toContain(accion);
    }

    await page.goto('/polizas');
    await expect(page.getByRole('heading', { level: 1, name: 'Listado de pólizas' })).toBeVisible();
    await expect(page.getByTestId('btn-crear-poliza')).toHaveCount(0);
    await page.goto('/clientes');
    await expect(page.getByTestId('cliente-fila').first()).toBeVisible();
    await expect(page.getByTestId('btn-crear-cliente')).toHaveCount(0);

    // HU-049: tampoco edita las pólizas donde figura como asesor.
    const propia = (await listarPolizasPorApi(page)).resultados[0].id;
    expect((await (await page.request.get(`/api/polizas/${propia}`)).json()).puede_editar).toBe(false);

    // El API lo niega aunque se llame directo.
    const alta = await page.request.post('/api/clientes', {
      headers: CABECERAS,
      data: {
        tipo: 'Persona',
        documento: cedulaNueva(),
        nombres: 'Intruso',
        apellidos: `E2E ${sufijo()}`,
        telefono: '+57 311 000 0021',
      },
    });
    expect(alta.status()).toBe(403);
    expect((await alta.json()).codigo).toBe('sin_permiso');
    expect((await page.request.get('/api/polizas/vendedores')).status()).toBe(403);

    await page.goto('/polizas/nueva');
    await expect(page.getByTestId('sin-permiso')).toContainText(MENSAJE);
    await page.screenshot({ path: testInfo.outputPath('hu-020-ca2-asesor.png'), fullPage: true });
  });
});

test.describe('Requirement · Cobros opera pólizas, clientes y caja', () => {
  test('@regresion CA-3 · Cobros opera pólizas y clientes', async ({ page }, testInfo) => {
    await entrarComo(page, CUENTAS.cobros.correo);

    const lista = await acciones(page);
    expect(lista).toEqual(
      expect.arrayContaining([
        'polizas.crear',
        'polizas.editar',
        'polizas.cancelar',
        'clientes.editar',
        'cobros.registrar',
        'caja.anular',
        'vendedores.gestionar',
      ]),
    );
    for (const accion of ['giros.anular', 'notificaciones.enviar', 'comisiones.ver', 'usuarios.ver', 'sedes.gestionar']) {
      expect(lista).not.toContain(accion);
    }
    await expect(page.getByTestId('menu-cobros')).toBeVisible();

    await page.goto('/polizas');
    await expect(page.getByTestId('btn-crear-poliza')).toBeVisible();
    await page.goto(`/polizas/${(await listarPolizasPorApi(page)).resultados[0].id}`);
    await expect(page.getByTestId('btn-descargar-poliza')).toBeVisible();
    await expect(page.getByTestId('poliza-comision')).toHaveCount(0);

    await page.goto('/polizas/nueva');
    await expect(page.getByRole('heading', { name: 'Identificación' })).toBeVisible();
    await expect(page.getByTestId('sin-permiso')).toHaveCount(0);
    await page.screenshot({ path: testInfo.outputPath('hu-020-ca3-cobros.png'), fullPage: true });
  });
});

test.describe('Requirement · Alcance del perfil Técnico', () => {
  test('@regresion CA-4 · El Técnico gestiona catálogos de pólizas y vendedores', async ({ page }, testInfo) => {
    await entrarComo(page, CUENTAS.tecnico.correo);

    const me = await (await page.request.get('/api/auth/me')).json();
    expect(me.rol).toBe('Técnico');
    expect(me.acciones).toEqual(
      expect.arrayContaining([
        'aseguradoras.gestionar',
        'ramos.gestionar',
        'parametros.gestionar',
        'vendedores.gestionar',
        'polizas.crear',
        'cobros.registrar',
      ]),
    );
    for (const accion of [
      'usuarios.ver',
      'sedes.gestionar',
      'afiliacion.gestionar',
      'caja.cuadrar',
      'giros.registrar',
      'comisiones.ver',
    ]) {
      expect(me.acciones).not.toContain(accion);
    }

    const sede = await page.request.post('/api/sedes', {
      headers: CABECERAS,
      data: {
        nombre: `Intrusa ${sufijo()}`,
        correo: 'intrusa@amerseguros.com',
        telefono: '1',
        direccion: 'x',
        ciudad: 'Paipa',
        es_principal: false,
      },
    });
    expect(sede.status()).toBe(403);
    const cobertura = await page.request.post('/api/parametros/coberturas', {
      headers: CABECERAS,
      data: { nombre: `Cobertura Técnico ${sufijo()}` },
    });
    expect(cobertura.status()).toBe(201);

    // Opera clientes y pólizas, sin ver comisiones (HU-020 RN-2).
    await page.goto('/clientes');
    await expect(page.getByTestId('btn-crear-cliente')).toBeVisible();
    await page.goto('/polizas');
    await expect(page.getByTestId('btn-crear-poliza')).toBeVisible();
    await page.goto(`/polizas/${(await listarPolizasPorApi(page)).resultados[0].id}`);
    await expect(page.getByTestId('poliza-prima-neta')).toBeVisible();
    await expect(page.getByTestId('btn-editar-poliza')).toBeVisible();
    await expect(page.getByTestId('poliza-comision')).toHaveCount(0);
    const comisiones = await comisionesDeRamos(page);
    expect(comisiones.length).toBeGreaterThan(0);
    for (const c of comisiones) {
      expect(c.pct).toBeNull();
      expect(c.gastos_defecto).toBeNull();
    }
    await page.screenshot({ path: testInfo.outputPath('hu-020-ca4-tecnico.png'), fullPage: true });
  });
});

test.describe('Requirement · Denegación de acceso directo', () => {
  test('@regresion CA-5 · ruta o endpoint sin permiso responde 403', async ({ page }, testInfo) => {
    await entrarComo(page, CUENTAS.asesor.correo);

    await page.goto('/configuracion/aseguradoras');
    await expect(page.getByTestId('sin-permiso')).toContainText(MENSAJE);
    await expect(page.getByTestId('btn-crear-aseguradora')).toHaveCount(0);
    await page.screenshot({ path: testInfo.outputPath('hu-020-ca5-ruta.png'), fullPage: true });

    const nombre = `Intrusa ${sufijo()}`;
    const respuesta = await page.request.post('/api/aseguradoras', {
      headers: CABECERAS,
      data: { nombre, nit: '900.123.456-7' },
    });
    expect(respuesta.status()).toBe(403);
    expect((await respuesta.json()).codigo).toBe('sin_permiso');
    const busqueda = await page.request.get('/api/aseguradoras', { params: { q: nombre } });
    // La búsqueda de aseguradoras también compara los dígitos con el NIT: los dígitos al azar del
    // sufijo pueden traer otra aseguradora. Lo que importa es que la intrusa no exista.
    const encontradas = (await busqueda.json()) as { nombre: string }[];
    expect(encontradas.map((a) => a.nombre)).not.toContain(nombre);
  });
});

test.describe('Requirement · Auditoría de intentos denegados', () => {
  test('@regresion RN-3 · un intento denegado queda en la bitácora', async ({ page }) => {
    await entrarComo(page, CUENTAS.asesor.correo);
    const contar = () =>
      Number(
        enLaBaseDePruebas(
          'from apps.core.models import Bitacora;' +
            'print(Bitacora.objects.filter(accion="acceso_denegado", ' +
            `usuario__correo="${CUENTAS.asesor.correo}", entidad_id="sedes.gestionar").count())`,
        ),
      );
    const antes = contar();

    const respuesta = await page.request.post('/api/sedes', {
      headers: CABECERAS,
      data: {
        nombre: `Intrusa ${sufijo()}`,
        correo: 'intrusa@amerseguros.com',
        telefono: '1',
        direccion: 'x',
        ciudad: 'Paipa',
        es_principal: false,
      },
    });

    expect(respuesta.status()).toBe(403);
    expect(contar()).toBe(antes + 1);
  });
});

test.describe('Requirement · Comisiones sólo para el Administrador', () => {
  test('@regresion RN-2 · el administrador ve las comisiones', async ({ page }, testInfo) => {
    await entrarComo(page, CUENTAS.administradora.correo);

    const comisiones = await comisionesDeRamos(page);
    expect(comisiones.length).toBeGreaterThan(0);
    for (const c of comisiones) {
      expect(c.pct).not.toBeNull();
      expect(c.gastos_defecto).not.toBeNull();
    }
    await page.goto(`/polizas/${(await listarPolizasPorApi(page)).resultados[0].id}`);
    await expect(page.getByTestId('poliza-comision')).toBeVisible();
    await expect(page.getByTestId('btn-editar-poliza')).toBeVisible();
    await page.screenshot({ path: testInfo.outputPath('hu-020-rn2-comisiones.png'), fullPage: true });
  });
});
