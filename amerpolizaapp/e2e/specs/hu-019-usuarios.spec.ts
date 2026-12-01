/**
 * HU-019 — Gestionar usuarios de la agencia.
 *
 * Un `test()` por cada `#### Scenario` de
 * `openspec/changes/archive/2026-11-27-hu-019-usuarios/specs/usuarios/spec.md` y del escenario
 * modificado de `specs/autenticacion/spec.md` (sincronizados en `openspec/specs/`).
 *
 * Cada prueba crea sus propias cuentas (y sedes, cuando cuenta usuarios) con un sufijo único,
 * para poder correr en cualquier orden sin tocar las cuentas sembradas.
 */

import { expect, test, type APIRequestContext, type Browser, type Page } from '@playwright/test';
import { URL_BASE } from '../apoyo/entorno';
import { CUENTAS, enLaBaseDePruebas, esRespuestaDeMe, ingresar } from '../apoyo/sesion';
import { elegirEnFiltro, limpiarFiltro } from '../apoyo/filtros';

const CABECERAS = { 'X-AMER-Solicitud': '1' };
const CLAVE = 'Clave2026segura';

const sufijo = () => `${Date.now().toString(36)}${Math.floor(Math.random() * 1e4)}`;
/** HU-041: documento sintético y único para el vendedor de un Asesor comercial. */
const documentoFicticio = () => `9${Date.now().toString().slice(-7)}${Math.floor(Math.random() * 100)}`;

async function entrarComo(page: Page, correo: string = CUENTAS.administradora.correo) {
  await page.goto('/login');
  await ingresar(page, correo);
  await expect(page).toHaveURL(/\/dashboard$/);
}

async function abrirUsuarios(page: Page) {
  await entrarComo(page);
  await page.goto('/configuracion/usuarios');
  await expect(page.getByTestId('usuario-fila').first()).toBeVisible();
}

function fila(page: Page, nombre: string) {
  return page.getByTestId('usuario-fila').filter({
    has: page.getByTestId('usuario-nombre').getByText(nombre, { exact: true }),
  });
}

async function idDeSede(request: APIRequestContext, nombre: string): Promise<number> {
  const respuesta = await request.get('/api/sedes', { params: { q: nombre } });
  const sedes = (await respuesta.json()) as { id: number; nombre: string }[];
  const sede = sedes.find((s) => s.nombre === nombre);
  if (!sede) throw new Error(`No existe la sede ${nombre}`);
  return sede.id;
}

async function crearSede(request: APIRequestContext, nombre: string): Promise<number> {
  const respuesta = await request.post('/api/sedes', {
    headers: CABECERAS,
    data: {
      nombre,
      correo: 'sede.e2e@amerseguros.com',
      telefono: '+57 (608) 700 1999',
      direccion: 'Cll 1 # 2-3',
      ciudad: 'Paipa',
      es_principal: false,
    },
  });
  expect(respuesta.status()).toBe(201);
  return ((await respuesta.json()) as { id: number }).id;
}

type Cuenta = { id: number; nombre: string; correo: string; nombre_usuario: string };

/** Alta directa por el API con la sesión de la página (la de la administradora). */
async function crearCuenta(
  request: APIRequestContext,
  datos: { rol?: string; sede_id: number; nombre?: string },
): Promise<Cuenta> {
  const s = sufijo();
  const respuesta = await request.post('/api/usuarios', {
    headers: CABECERAS,
    data: {
      nombre: datos.nombre ?? `Persona Ficticia ${s}`,
      correo: `e2e.${s}@amerseguros.com`,
      nombre_usuario: `e2e.${s}`,
      telefono: '',
      rol: datos.rol ?? 'Cobros',
      sede_id: datos.sede_id,
      password: CLAVE,
      password_confirmacion: CLAVE,
      // HU-041: el Asesor comercial se crea con el documento de su vendedor.
      vendedor_documento: datos.rol === 'Asesor comercial' ? documentoFicticio() : null,
    },
  });
  expect(respuesta.status()).toBe(201);
  return (await respuesta.json()) as Cuenta;
}

async function guardarFormulario(page: Page, metodo: 'POST' | 'PUT') {
  const [respuesta] = await Promise.all([
    page.waitForResponse(
      (r) =>
        new URL(r.url()).pathname.startsWith('/api/usuarios') && r.request().method() === metodo,
    ),
    page.getByTestId('btn-guardar-usuario').click(),
  ]);
  return respuesta;
}

type DatosAlta = {
  nombre: string;
  correo: string;
  nombre_usuario: string;
  rol?: string;
  sede?: string;
  password?: string;
  confirmacion?: string;
};

async function llenarAlta(page: Page, datos: DatosAlta) {
  await page.getByTestId('campo-nombre').fill(datos.nombre);
  await page.getByTestId('campo-correo').fill(datos.correo);
  await page.getByTestId('campo-rol').selectOption(datos.rol ?? 'Asesor comercial');
  await expect(page.getByTestId('campo-sede_id').getByRole('option', { name: 'Tunja' })).toHaveCount(1);
  await page.getByTestId('campo-sede_id').selectOption({ label: datos.sede ?? 'Tunja' });
  await page.getByTestId('campo-nombre_usuario').fill(datos.nombre_usuario);
  await page.getByTestId('campo-password').fill(datos.password ?? CLAVE);
  await page.getByTestId('campo-password_confirmacion').fill(datos.confirmacion ?? datos.password ?? CLAVE);
  if ((datos.rol ?? 'Asesor comercial') === 'Asesor comercial') {
    await page.getByTestId('campo-vendedor_documento').fill(documentoFicticio());
  }
}

/** Una página nueva, con su propio navegador sin sesión. */
async function otraPersona(browser: Browser) {
  const contexto = await browser.newContext({ baseURL: URL_BASE });
  return { contexto, pagina: await contexto.newPage() };
}

test.describe('Requirement · Creación de una cuenta', () => {
  test('@regresion CA-1 · alta con perfil y sede válidos', async ({ page, browser }, testInfo) => {
    await abrirUsuarios(page);
    const s = sufijo();
    const nombre = `Mónica Duarte ${s}`;
    const correo = `monica.${s}@amerseguros.com`;

    await page.getByTestId('btn-crear-usuario').click();
    await llenarAlta(page, { nombre, correo, nombre_usuario: `mduarte.${s}`, rol: 'Cobros' });
    const respuesta = await guardarFormulario(page, 'POST');

    expect(respuesta.status()).toBe(201);
    const cuerpo = await respuesta.json();
    expect(cuerpo.estado).toBe('Activo');
    expect(JSON.stringify(cuerpo)).not.toMatch(/password/i);
    await expect(page).toHaveURL(/\/configuracion\/usuarios$/);
    await expect(fila(page, nombre).getByTestId('usuario-rol')).toHaveText('Cobros');
    await expect(fila(page, nombre).getByTestId('usuario-sede')).toHaveText('Tunja');
    await expect(fila(page, nombre).getByTestId('usuario-estado')).toHaveText('Activo');
    await page.screenshot({ path: testInfo.outputPath('hu-019-ca1-alta.png'), fullPage: true });

    // La persona ya puede ingresar con su correo y esa contraseña.
    const { contexto, pagina } = await otraPersona(browser);
    try {
      await pagina.goto('/login');
      const ingreso = await ingresar(pagina, correo, CLAVE);
      expect(ingreso.status()).toBe(200);
      await expect(pagina).toHaveURL(/\/dashboard$/);
    } finally {
      await contexto.close();
    }
  });

  test('@regresion RN · un perfil distinto de Administrador no gestiona cuentas', async ({ page }) => {
    await entrarComo(page, CUENTAS.asesor.correo);
    await page.goto('/configuracion/usuarios');
    await expect(page.getByTestId('sin-permiso')).toBeVisible();
    await expect(page.getByTestId('btn-crear-usuario')).toHaveCount(0);

    const consulta = await page.request.get('/api/usuarios');
    expect(consulta.status()).toBe(403);
    expect((await consulta.json()).codigo).toBe('sin_permiso');

    const s = sufijo();
    const alta = await page.request.post('/api/usuarios', {
      headers: CABECERAS,
      data: {
        nombre: 'Intento Asesor',
        correo: `asesor.${s}@amerseguros.com`,
        nombre_usuario: `asesor.${s}`,
        rol: 'Administrador',
        sede_id: 1,
        password: CLAVE,
        password_confirmacion: CLAVE,
      },
    });
    expect(alta.status()).toBe(403);
  });
});

test.describe('Requirement · Política y confirmación de contraseña', () => {
  test('@regresion CA-2 · contraseña y confirmación distintas', async ({ page }, testInfo) => {
    await abrirUsuarios(page);
    const s = sufijo();
    let llamoAlApi = false;
    page.on('request', (r) => {
      if (new URL(r.url()).pathname === '/api/usuarios' && r.method() === 'POST') llamoAlApi = true;
    });

    await page.getByTestId('btn-crear-usuario').click();
    await llenarAlta(page, {
      nombre: `Distinta ${s}`,
      correo: `distinta.${s}@amerseguros.com`,
      nombre_usuario: `distinta.${s}`,
      confirmacion: 'OtraClave2026',
    });
    await page.getByTestId('btn-guardar-usuario').click();

    await expect(page.getByTestId('error-password_confirmacion')).toHaveText(
      'La confirmación no coincide con la contraseña',
    );
    await expect(page.getByTestId('campo-password_confirmacion')).toHaveAttribute('aria-invalid', 'true');
    expect(llamoAlApi).toBe(false);
    await page.screenshot({ path: testInfo.outputPath('hu-019-ca2-confirmacion.png'), fullPage: true });

    // El API tampoco la acepta si se le envía directamente.
    const directa = await page.request.post('/api/usuarios', {
      headers: CABECERAS,
      data: {
        nombre: `Distinta ${s}`,
        correo: `distinta.${s}@amerseguros.com`,
        nombre_usuario: `distinta.${s}`,
        rol: 'Cobros',
        sede_id: await idDeSede(page.request, 'Tunja'),
        password: CLAVE,
        password_confirmacion: 'OtraClave2026',
      },
    });
    expect(directa.status()).toBe(422);
    expect((await directa.json()).campo).toBe('password_confirmacion');

    await page.goto('/configuracion/usuarios');
    await expect(fila(page, `Distinta ${s}`)).toHaveCount(0);
  });

  test('@regresion RN-2 · contraseña sin números', async ({ page }) => {
    await abrirUsuarios(page);
    const s = sufijo();
    const nombre = `Sin Numeros ${s}`;

    await page.getByTestId('btn-crear-usuario').click();
    await llenarAlta(page, {
      nombre,
      correo: `sinnum.${s}@amerseguros.com`,
      nombre_usuario: `sinnum.${s}`,
      password: 'SoloLetrasLargas',
    });
    const respuesta = await guardarFormulario(page, 'POST');

    expect(respuesta.status()).toBe(422);
    expect((await respuesta.json()).campo).toBe('password');
    await expect(page.getByTestId('error-password')).toBeVisible();
    await expect(page).toHaveURL(/\/usuarios\/nuevo$/);

    await page.goto('/configuracion/usuarios');
    await expect(fila(page, nombre)).toHaveCount(0);
  });
});

test.describe('Requirement · Unicidad de correo y nombre de usuario', () => {
  test('@regresion CA-4 · correo o nombre de usuario repetido', async ({ page }, testInfo) => {
    await abrirUsuarios(page);
    const existente = await crearCuenta(page.request, {
      sede_id: await idDeSede(page.request, 'Tunja'),
    });
    const s = sufijo();

    // Correo repetido (sin distinguir mayúsculas).
    await page.getByTestId('btn-crear-usuario').click();
    await llenarAlta(page, {
      nombre: `Repetido ${s}`,
      correo: existente.correo.toUpperCase(),
      nombre_usuario: `repetido.${s}`,
    });
    const porCorreo = await guardarFormulario(page, 'POST');
    expect(porCorreo.status()).toBe(409);
    expect((await porCorreo.json()).campo).toBe('correo');
    await expect(page.getByTestId('error-correo')).toBeVisible();

    // Nombre de usuario repetido.
    await page.getByTestId('campo-correo').fill(`repetido.${s}@amerseguros.com`);
    await page.getByTestId('campo-nombre_usuario').fill(existente.nombre_usuario);
    const porUsuario = await guardarFormulario(page, 'POST');
    expect(porUsuario.status()).toBe(409);
    expect((await porUsuario.json()).campo).toBe('nombre_usuario');
    await expect(page.getByTestId('error-nombre_usuario')).toBeVisible();
    await page.screenshot({ path: testInfo.outputPath('hu-019-ca4-repetido.png'), fullPage: true });
  });
});

test.describe('Requirement · Listado con búsqueda y filtro por perfil', () => {
  test('@regresion CA-3 · selección de "Asesor comercial"', async ({ page }, testInfo) => {
    await abrirUsuarios(page);
    const tunja = await idDeSede(page.request, 'Tunja');
    const asesor = await crearCuenta(page.request, { rol: 'Asesor comercial', sede_id: tunja });
    await page.reload();

    await elegirEnFiltro(page, 'usuario-filtro-perfil', ['Asesor comercial']);

    await expect(fila(page, CUENTAS.administradora.nombre)).toHaveCount(0);
    await expect(fila(page, asesor.nombre)).toHaveCount(1);
    await expect(fila(page, CUENTAS.asesor.nombre)).toHaveCount(1);
    for (const rol of await page.getByTestId('usuario-rol').allTextContents()) {
      // HU-041: la celda puede traer además la etiqueta «Sin vendedor».
      expect(rol).toMatch(/^Asesor comercial/);
    }
    await page.screenshot({ path: testInfo.outputPath('hu-019-ca3-filtro.png'), fullPage: true });

    // La búsqueda por nombre no distingue mayúsculas ni acentos.
    await limpiarFiltro(page, 'usuario-filtro-perfil');
    await page.getByTestId('usuario-buscador').fill('LAURA GOMEZ');
    await expect(page.getByTestId('usuario-fila')).toHaveCount(1);
    await expect(fila(page, CUENTAS.administradora.nombre)).toHaveCount(1);
  });
});

test.describe('Requirement · Edición de una cuenta', () => {
  test('@regresion CA · cambio de sede de una cuenta', async ({ page }, testInfo) => {
    await entrarComo(page);
    const origen = `Origen ${sufijo()}`;
    const destino = `Destino ${sufijo()}`;
    const origenId = await crearSede(page.request, origen);
    await crearSede(page.request, destino);
    const cuenta = await crearCuenta(page.request, { sede_id: origenId });

    await page.goto('/configuracion/usuarios');
    await fila(page, cuenta.nombre).getByTestId('usuario-editar').click();
    await expect(page.getByTestId('campo-nombre')).toHaveValue(cuenta.nombre);
    await expect(page.getByTestId('campo-sede_id').getByRole('option', { name: destino })).toHaveCount(1);
    await page.getByTestId('campo-sede_id').selectOption({ label: destino });
    const respuesta = await guardarFormulario(page, 'PUT');

    expect(respuesta.status()).toBe(200);
    expect((await respuesta.json()).sede).toBe(destino);
    await expect(fila(page, cuenta.nombre).getByTestId('usuario-sede')).toHaveText(destino);

    // El conteo de ambas sedes se actualiza.
    await page.goto('/configuracion/sedes');
    const filaSede = (nombre: string) =>
      page.getByTestId('sede-fila').filter({
        has: page.getByTestId('sede-fila-nombre').getByText(nombre, { exact: true }),
      });
    await expect(filaSede(origen).getByTestId('sede-usuarios')).toHaveText('0');
    await expect(filaSede(destino).getByTestId('sede-usuarios')).toHaveText('1');
    await page.screenshot({ path: testInfo.outputPath('hu-019-edicion-sede.png'), fullPage: true });
  });
});

test.describe('Requirement · Desactivación de cuenta', () => {
  test('@regresion CA-5 · cuenta desactivada intenta ingresar', async ({ page, browser }, testInfo) => {
    await abrirUsuarios(page);
    const cuenta = await crearCuenta(page.request, {
      sede_id: await idDeSede(page.request, 'Tunja'),
    });
    await page.reload();

    await fila(page, cuenta.nombre).getByTestId('usuario-editar').click();
    await expect(page.getByTestId('btn-estado-usuario')).toHaveText('Desactivar');
    const [cambio] = await Promise.all([
      page.waitForResponse((r) => new URL(r.url()).pathname.endsWith('/estado')),
      page.getByTestId('btn-estado-usuario').click(),
    ]);
    expect(cambio.status()).toBe(200);
    await expect(page.getByTestId('btn-estado-usuario')).toHaveText('Activar');

    const { contexto, pagina } = await otraPersona(browser);
    try {
      await pagina.goto('/login');
      const ingreso = await ingresar(pagina, cuenta.correo, CLAVE);
      expect(ingreso.status()).toBe(403);
      await expect(pagina.getByTestId('login-error')).toHaveText(
        /Tu cuenta está inactiva, contacta al administrador/,
      );
    } finally {
      await contexto.close();
    }

    await page.goto('/configuracion/usuarios');
    await expect(fila(page, cuenta.nombre).getByTestId('usuario-estado')).toHaveText('Inactivo');
    await page.screenshot({ path: testInfo.outputPath('hu-019-ca5-inactiva.png'), fullPage: true });
  });

  test('@regresion CA-3 (HU-001) · la cuenta se desactiva con la sesión abierta', async ({ page, browser }) => {
    await abrirUsuarios(page);
    const cuenta = await crearCuenta(page.request, {
      sede_id: await idDeSede(page.request, 'Tunja'),
    });

    const { contexto, pagina } = await otraPersona(browser);
    try {
      await pagina.goto('/login');
      await ingresar(pagina, cuenta.correo, CLAVE);
      await expect(pagina).toHaveURL(/\/dashboard$/);

      // La administradora la desactiva desde la gestión de usuarios.
      await page.reload();
      await fila(page, cuenta.nombre).getByTestId('usuario-editar').click();
      await expect(page.getByTestId('btn-estado-usuario')).toHaveText('Desactivar');
      await page.getByTestId('btn-estado-usuario').click();
      await expect(page.getByTestId('btn-estado-usuario')).toHaveText('Activar');

      const [revalidacion] = await Promise.all([
        pagina.waitForResponse(esRespuestaDeMe),
        pagina.getByRole('link', { name: 'Pólizas' }).click(),
      ]);
      expect(revalidacion.status()).toBe(401);
      await expect(pagina).toHaveURL(/\/login$/);
    } finally {
      await contexto.close();
    }
  });
});

test.describe('Requirement · Protección del último administrador', () => {
  test('@regresion CA-6 · intento de desactivar al único administrador activo', async ({ page }, testInfo) => {
    // Otras pruebas pueden haber creado administradores: se dejan inactivos para que la
    // administradora sembrada sea la única activa.
    enLaBaseDePruebas(
      'from apps.usuarios.models import Usuario;' +
        'Usuario.objects.filter(rol="Administrador")' +
        `.exclude(correo="${CUENTAS.administradora.correo}").update(estado="Inactivo")`,
    );
    await abrirUsuarios(page);

    await fila(page, CUENTAS.administradora.nombre).getByTestId('usuario-editar').click();
    await expect(page.getByTestId('btn-estado-usuario')).toHaveText('Desactivar');
    const [respuesta] = await Promise.all([
      page.waitForResponse((r) => new URL(r.url()).pathname.endsWith('/estado')),
      page.getByTestId('btn-estado-usuario').click(),
    ]);

    expect(respuesta.status()).toBe(409);
    expect((await respuesta.json()).codigo).toBe('ultimo_administrador');
    await expect(page.getByTestId('usuario-error')).toContainText('único administrador activo');
    await expect(page.getByTestId('btn-estado-usuario')).toHaveText('Desactivar');
    await page.screenshot({ path: testInfo.outputPath('hu-019-ca6-ultimo-admin.png'), fullPage: true });

    await page.goto('/configuracion/usuarios');
    await expect(fila(page, CUENTAS.administradora.nombre).getByTestId('usuario-estado')).toHaveText(
      'Activo',
    );
  });
});
