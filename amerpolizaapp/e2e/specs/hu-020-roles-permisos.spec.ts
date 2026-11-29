/**
 * HU-020 — Control de acceso por rol.
 *
 * Un `test()` por cada `#### Scenario` de
 * `openspec/changes/archive/2026-11-27-hu-020-roles-permisos/specs/control-acceso/spec.md`
 * (sincronizado en `openspec/specs/control-acceso/spec.md`). Los escenarios modificados de
 * `navegacion` los cubre `hu-002-navegacion.spec.ts`.
 *
 * Un caso por perfil verificando menú, botones visibles y respuesta 403 del API. La cuenta de
 * Recepción sembrada está inactiva (HU-001), así que la prueba de Recepción crea la suya.
 */

import { readFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { expect, test, type Browser, type Page } from '@playwright/test';
import { URL_BASE } from '../apoyo/entorno';
import { cedulaNueva } from '../apoyo/clientes';
import { crearClientePorApi, crearPolizaEnBase, listarPolizasPorApi, numeroUnico } from '../apoyo/polizas';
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

const CLAVE = 'Clave2026segura';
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

/** Crea una cuenta de Recepción activa con la sesión de la administradora, en otro contexto. */
async function crearRecepcion(browser: Browser): Promise<string> {
  const contexto = await browser.newContext({ baseURL: URL_BASE });
  try {
    const pagina = await contexto.newPage();
    await entrarComo(pagina, CUENTAS.administradora.correo);
    const sedes = (await (await pagina.request.get('/api/sedes')).json()) as { id: number }[];
    const s = sufijo();
    const correo = `recepcion.${s}@amerseguros.com`;
    const alta = await pagina.request.post('/api/usuarios', {
      headers: CABECERAS,
      data: {
        nombre: `Recepción Ficticia ${s}`,
        correo,
        nombre_usuario: `recepcion.${s}`,
        rol: 'Recepción',
        sede_id: sedes[0].id,
        password: CLAVE,
        password_confirmacion: CLAVE,
      },
    });
    expect(alta.status()).toBe(201);
    return correo;
  } finally {
    await contexto.close();
  }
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

test.describe('Requirement · Alcance del perfil Asesor comercial', () => {
  test('@regresion CA-2 · asesor sin Configuración y con edición limitada a sus pólizas', async ({ page }, testInfo) => {
    await entrarComo(page, CUENTAS.asesor.correo);

    await expect(menu(page).getByRole('link')).toHaveText(['Inicio', 'Clientes', 'Pólizas', 'Cobros']);
    await page.goto('/polizas');
    await expect(page.getByTestId('btn-crear-poliza')).toBeVisible();
    const lista = await acciones(page);
    expect(lista).toContain('polizas.editar');
    expect(lista).not.toContain('configuracion.ver');

    // "Sus pólizas": el asesor asignado (design.md D2), con pólizas reales (HU-013).
    const clienteId = await crearClientePorApi(page);
    const comun = { clienteId, sede: 'Tunja' };
    const propia = crearPolizaEnBase({ ...comun, numero: numeroUnico('MIA'), correoAsesor: CUENTAS.asesor.correo });
    const ajena = crearPolizaEnBase({ ...comun, numero: numeroUnico('OTRA'), correoAsesor: CUENTAS.administradora.correo });
    const puedeEditar = async (id: number) =>
      (await (await page.request.get(`/api/polizas/${id}`)).json()).puede_editar;
    expect(await puedeEditar(propia)).toBe(true);
    expect(await puedeEditar(ajena)).toBe(false);
    await page.screenshot({ path: testInfo.outputPath('hu-020-ca2-asesor.png'), fullPage: true });
  });
});

test.describe('Requirement · Alcance del perfil Cobros', () => {
  test('@regresion CA-3 · lectura de pólizas y registro de gestiones de cobro', async ({ page }, testInfo) => {
    await entrarComo(page, CUENTAS.cobros.correo);

    const lista = await acciones(page);
    expect(lista).toEqual(expect.arrayContaining(['polizas.ver', 'cobros.ver', 'cobros.registrar']));
    expect(lista).not.toContain('polizas.crear');
    expect(lista).not.toContain('polizas.editar');
    // HU-033: el perfil Cobros ve la sección Cobros.
    await expect(page.getByTestId('menu-cobros')).toBeVisible();

    await page.goto('/polizas');
    await expect(page.getByRole('heading', { level: 1, name: 'Listado de pólizas' })).toBeVisible();
    await expect(page.getByTestId('btn-crear-poliza')).toHaveCount(0);
    await page.goto(`/polizas/${(await listarPolizasPorApi(page)).resultados[0].id}`);
    await expect(page.getByTestId('btn-descargar-poliza')).toBeVisible();
    await expect(page.getByTestId('btn-editar-poliza')).toHaveCount(0);
    await expect(page.getByTestId('btn-renovar-poliza')).toHaveCount(0);

    await page.goto('/polizas/nueva');
    await expect(page.getByTestId('sin-permiso')).toContainText(MENSAJE);
    await page.screenshot({ path: testInfo.outputPath('hu-020-ca3-cobros.png'), fullPage: true });
  });
});

test.describe('Requirement · Alcance del perfil Recepción', () => {
  test('@regresion CA-4 · clientes y consulta de pólizas sin ver comisiones', async ({ page, browser }, testInfo) => {
    const correo = await crearRecepcion(browser);
    await entrarComo(page, correo, CLAVE);

    await page.goto('/clientes');
    await expect(page.getByTestId('btn-crear-cliente')).toBeVisible();

    // Crea y consulta clientes, pero no los edita (`clientes.editar`): ni datos, ni estado, ni
    // preferencias de notificación. El API lo niega y deja el intento en la bitácora.
    const alta = await page.request.post('/api/clientes', {
      headers: CABECERAS,
      data: {
        tipo: 'Persona',
        documento: cedulaNueva(),
        nombres: 'Recepción',
        apellidos: `E2E ${sufijo()}`,
        telefono: '+57 311 000 0020',
      },
    });
    expect(alta.status()).toBe(201);
    const { id } = (await alta.json()) as { id: number };
    await page.goto(`/clientes/${id}`);
    await expect(page.getByTestId('ficha-nombre')).toContainText('Recepción');
    await expect(page.getByTestId('btn-editar-cliente')).toHaveCount(0);
    await expect(page.getByTestId('btn-cambiar-estado')).toHaveCount(0);
    await expect(page.getByTestId('notif-notif_cumpleanos')).toHaveAttribute('aria-disabled', 'true');
    const preferencia = await page.request.patch(`/api/clientes/${id}/notificaciones`, {
      headers: CABECERAS,
      data: { notif_cumpleanos: true },
    });
    expect(preferencia.status()).toBe(403);
    expect((await preferencia.json()).codigo).toBe('sin_permiso');
    const denegaciones = enLaBaseDePruebas(
      'from apps.core.models import Bitacora;' +
        'print(Bitacora.objects.filter(accion="acceso_denegado", ' +
        `usuario__correo="${correo}", entidad_id="clientes.editar").count())`,
    );
    expect(denegaciones).toBe('1');
    await page.goto(`/clientes/${id}/editar`);
    await expect(page.getByTestId('sin-permiso')).toContainText(MENSAJE);

    await page.goto('/polizas');
    await expect(page.getByRole('heading', { level: 1, name: 'Listado de pólizas' })).toBeVisible();
    await expect(page.getByTestId('btn-crear-poliza')).toHaveCount(0);
    await page.goto(`/polizas/${(await listarPolizasPorApi(page)).resultados[0].id}`);
    await expect(page.getByTestId('poliza-prima-neta')).toBeVisible();
    await expect(page.getByTestId('poliza-comision')).toHaveCount(0);

    const comisiones = await comisionesDeRamos(page);
    expect(comisiones.length).toBeGreaterThan(0);
    for (const c of comisiones) {
      expect(c.pct).toBeNull();
      expect(c.gastos_defecto).toBeNull();
    }
    await page.screenshot({ path: testInfo.outputPath('hu-020-ca4-recepcion.png'), fullPage: true });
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
