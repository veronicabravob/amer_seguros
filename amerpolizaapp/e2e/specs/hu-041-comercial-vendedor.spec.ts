/**
 * HU-041 — La cuenta del comercial queda enlazada a un vendedor.
 *
 * Un `test()` por cada `#### Scenario` visible de
 * `openspec/changes/archive/2026-11-30-hu-041-comercial-vendedor/specs/` (usuarios, vendedores y
 * emision-polizas). Los escenarios del comando `enlazar_vendedores` se verifican con pytest
 * (`apps/comisiones/tests/test_enlazar_vendedores.py`): no tienen pantalla.
 *
 * Cada prueba crea sus cuentas y vendedores con datos sintéticos y un sufijo único.
 */

import { expect, test, type Page } from '@playwright/test';
import { entrarComo, llamarApi } from '../apoyo/catalogos';
import { URL_BASE } from '../apoyo/entorno';
import { ingresar } from '../apoyo/sesion';

const CLAVE = 'Clave2026segura';
const CABECERAS = { 'X-AMER-Solicitud': '1' };

const sufijo = () => `${Date.now().toString(36)}${Math.floor(Math.random() * 1e4)}`;
const documentoFicticio = () => `8${Date.now().toString().slice(-7)}${Math.floor(Math.random() * 100)}`;

type CuentaApi = {
  id: number;
  nombre: string;
  correo: string;
  vendedor_id: number | null;
  vendedor: string | null;
  sin_vendedor: boolean;
};
type VendedorApi = {
  id: number;
  nombre: string;
  usuario_id: number | null;
  usuario: string | null;
  activo: boolean;
  pct_comision: string;
  sede_id: number;
  [campo: string]: unknown;
};

async function idDeSede(page: Page, nombre = 'Tunja'): Promise<number> {
  const { cuerpo } = await llamarApi<{ id: number; nombre: string }[]>(page, 'GET', `/sedes?q=${nombre}`);
  const sede = cuerpo.find((s) => s.nombre === nombre);
  if (!sede) throw new Error(`No existe la sede ${nombre}`);
  return sede.id;
}

async function crearCuentaPorApi(
  page: Page,
  datos: { rol: string; nombre?: string; documento?: string },
): Promise<CuentaApi> {
  const s = sufijo();
  const { estado, cuerpo } = await llamarApi<CuentaApi>(page, 'POST', '/usuarios', {
    nombre: datos.nombre ?? `Comercial Ficticio ${s}`,
    correo: `hu041.${s}@amerseguros.com`,
    nombre_usuario: `hu041.${s}`,
    telefono: '3001112233',
    rol: datos.rol,
    sede_id: await idDeSede(page),
    password: CLAVE,
    password_confirmacion: CLAVE,
    vendedor_tipo_documento: 'C.C.',
    vendedor_documento: datos.rol === 'Asesor comercial' ? (datos.documento ?? documentoFicticio()) : null,
  });
  expect(estado).toBe(201);
  return cuerpo;
}

async function vendedor(page: Page, id: number): Promise<VendedorApi> {
  const { cuerpo } = await llamarApi<VendedorApi>(page, 'GET', `/vendedores/${id}`);
  return cuerpo;
}

/** Deja la cuenta sin vendedor (como un comercial creado antes de HU-041). */
async function desenlazar(page: Page, vendedorId: number) {
  const v = await vendedor(page, vendedorId);
  const { estado } = await llamarApi(page, 'PUT', `/vendedores/${vendedorId}`, {
    ...v,
    usuario_id: null,
    comisiones_anuales: [],
  });
  expect(estado).toBe(200);
}

async function llenarAltaComercial(page: Page, nombre: string, documento: string) {
  const s = sufijo();
  await page.goto('/configuracion/usuarios/nuevo');
  await page.getByTestId('campo-nombre').fill(nombre);
  await page.getByTestId('campo-correo').fill(`alta.${s}@amerseguros.com`);
  await page.getByTestId('campo-rol').selectOption('Asesor comercial');
  await expect(page.getByTestId('campo-sede_id').getByRole('option', { name: 'Tunja' })).toHaveCount(1);
  await page.getByTestId('campo-sede_id').selectOption({ label: 'Tunja' });
  await page.getByTestId('campo-nombre_usuario').fill(`alta.${s}`);
  await page.getByTestId('campo-password').fill(CLAVE);
  await page.getByTestId('campo-password_confirmacion').fill(CLAVE);
  await page.getByTestId('campo-vendedor_tipo_documento').selectOption('C.C.');
  await page.getByTestId('campo-vendedor_documento').fill(documento);
}

async function cuentaPorNombre(page: Page, nombre: string): Promise<CuentaApi> {
  const { cuerpo } = await llamarApi<CuentaApi[]>(page, 'GET', `/usuarios?q=${encodeURIComponent(nombre)}`);
  const cuenta = cuerpo.find((c) => c.nombre === nombre);
  if (!cuenta) throw new Error(`No existe la cuenta ${nombre}`);
  return cuenta;
}

function filaUsuario(page: Page, nombre: string) {
  return page.getByTestId('usuario-fila').filter({
    has: page.getByTestId('usuario-nombre').getByText(nombre, { exact: true }),
  });
}

test.describe('Requirement · Vendedor automático del Asesor comercial', () => {
  test('@regresion CA-1 · crear la cuenta del comercial crea su vendedor', async ({ page, playwright }, testInfo) => {
    test.setTimeout(60_000);
    await entrarComo(page);
    const nombre = `Mateo Ficticio ${sufijo()}`;
    await llenarAltaComercial(page, nombre, documentoFicticio());
    await expect(page.getByTestId('usuario-vendedor-ayuda')).toContainText('Su comisión queda en 0 %');

    await page.getByTestId('btn-guardar-usuario').click();

    await expect(page).toHaveURL(/\/configuracion\/usuarios$/);
    const aviso = page.getByTestId('aviso-vendedor-creado');
    await expect(aviso).toContainText(`Se creó el vendedor ${nombre}; completa su comisión en`);
    await page.screenshot({ path: testInfo.outputPath('hu-041-ca1-aviso.png'), fullPage: true });
    const cuenta = await cuentaPorNombre(page, nombre);
    expect(cuenta.vendedor).toBe(nombre);
    const v = await vendedor(page, cuenta.vendedor_id!);
    expect([v.activo, v.pct_comision, v.usuario]).toEqual([true, '0.00', nombre]);
    await expect(page.getByTestId('aviso-vendedor-enlace')).toHaveAttribute(
      'href',
      `/configuracion/vendedores/nuevo?id=${v.id}`,
    );

    // La persona ya puede asignarse su vendedor al emitir (sesión propia, sólo por el API).
    const api = await playwright.request.newContext({ baseURL: URL_BASE, extraHTTPHeaders: CABECERAS });
    try {
      const login = await api.post('/api/auth/login', { data: { correo: cuenta.correo, password: CLAVE } });
      expect(login.status()).toBe(200);
      const asignables = (await (await api.get('/api/polizas/vendedores')).json()) as { nombre: string }[];
      expect(asignables.map((x) => x.nombre)).toEqual([nombre]);
    } finally {
      await api.dispose();
    }
  });

  test('@regresion CA-2 · documento de un vendedor sin cuenta', async ({ page }, testInfo) => {
    await entrarComo(page);
    const documento = documentoFicticio();
    const { estado, cuerpo: existente } = await llamarApi<VendedorApi>(page, 'POST', '/vendedores', {
      nombre: `Vendedor Previo ${sufijo()}`,
      tipo_persona: 'Natural',
      tipo_documento: 'C.C.',
      documento,
      sede_id: await idDeSede(page),
      pct_comision: '12.00',
    });
    expect(estado).toBe(201);
    const nombre = `Lucía Ficticia ${sufijo()}`;
    await llenarAltaComercial(page, nombre, documento);

    await page.getByTestId('btn-guardar-usuario').click();

    await expect(page).toHaveURL(/\/configuracion\/usuarios$/);
    await expect(page.getByTestId('aviso-vendedor-creado')).toHaveCount(0);
    const cuenta = await cuentaPorNombre(page, nombre);
    expect(cuenta.vendedor_id).toBe(existente.id);
    const v = await vendedor(page, existente.id);
    expect([v.usuario, v.pct_comision]).toEqual([nombre, '12.00']);
    await page.screenshot({ path: testInfo.outputPath('hu-041-ca2-enlazado.png'), fullPage: true });
  });

  test('@regresion CA-3 · documento de un vendedor con otra cuenta', async ({ page }, testInfo) => {
    await entrarComo(page);
    const documento = documentoFicticio();
    await crearCuentaPorApi(page, { rol: 'Asesor comercial', documento });
    const nombre = `Repetido Ficticio ${sufijo()}`;
    await llenarAltaComercial(page, nombre, documento);

    await page.getByTestId('btn-guardar-usuario').click();

    await expect(page.getByTestId('error-vendedor_documento')).toHaveText(
      'El vendedor con este documento ya está enlazado a otra cuenta',
    );
    await expect(page).toHaveURL(/\/configuracion\/usuarios\/nuevo$/);
    const { cuerpo } = await llamarApi<CuentaApi[]>(page, 'GET', `/usuarios?q=${encodeURIComponent(nombre)}`);
    expect(cuerpo).toHaveLength(0);
    await page.screenshot({ path: testInfo.outputPath('hu-041-ca3-otra-cuenta.png'), fullPage: true });
  });

  test('@regresion CA-4 · cambiar el perfil a Asesor comercial', async ({ page }, testInfo) => {
    await entrarComo(page);
    const cuenta = await crearCuentaPorApi(page, { rol: 'Cobros' });
    await page.goto(`/configuracion/usuarios/nuevo?id=${cuenta.id}`);
    await expect(page.getByTestId('campo-nombre')).toHaveValue(cuenta.nombre);
    await expect(page.getByTestId('usuario-seccion-vendedor')).toHaveCount(0);

    await page.getByTestId('campo-rol').selectOption('Asesor comercial');
    await page.getByTestId('btn-guardar-usuario').click();
    await expect(page.getByTestId('error-vendedor_documento')).toHaveText('Este campo es obligatorio');
    await page.getByTestId('campo-vendedor_documento').fill(documentoFicticio());
    await page.getByTestId('btn-guardar-usuario').click();

    await expect(page.getByTestId('aviso-vendedor-creado')).toContainText(`Se creó el vendedor ${cuenta.nombre}`);
    expect((await cuentaPorNombre(page, cuenta.nombre)).vendedor).toBe(cuenta.nombre);
    await page.screenshot({ path: testInfo.outputPath('hu-041-ca4-perfil.png'), fullPage: true });
  });
});

test.describe('Requirement · La cuenta y su vendedor se mantienen al día', () => {
  test('@regresion D4 · cambio de nombre de la cuenta', async ({ page }, testInfo) => {
    await entrarComo(page);
    const cuenta = await crearCuentaPorApi(page, { rol: 'Asesor comercial' });
    await page.goto(`/configuracion/usuarios/nuevo?id=${cuenta.id}`);
    const enlace = page.getByTestId('usuario-vendedor-enlazado');
    await expect(enlace).toHaveText(cuenta.nombre);
    await expect(enlace).toHaveAttribute('href', `/configuracion/vendedores/nuevo?id=${cuenta.vendedor_id}`);
    await expect(page.getByTestId('campo-vendedor_documento')).toHaveCount(0);
    const nuevo = `${cuenta.nombre} Mora`;

    await page.getByTestId('campo-nombre').fill(nuevo);
    await page.getByTestId('btn-guardar-usuario').click();

    await expect(page).toHaveURL(/\/configuracion\/usuarios$/);
    expect((await vendedor(page, cuenta.vendedor_id!)).nombre).toBe(nuevo);
    await page.screenshot({ path: testInfo.outputPath('hu-041-d4-sincroniza.png'), fullPage: true });
  });

  test('@regresion D5 · desactivar la cuenta del comercial', async ({ page }, testInfo) => {
    await entrarComo(page);
    const cuenta = await crearCuentaPorApi(page, { rol: 'Asesor comercial' });
    await page.goto(`/configuracion/usuarios/nuevo?id=${cuenta.id}`);
    await expect(page.getByTestId('btn-estado-usuario')).toHaveText('Desactivar');

    await page.getByTestId('btn-estado-usuario').click();

    await expect(page.getByTestId('btn-estado-usuario')).toHaveText('Activar');
    const v = await vendedor(page, cuenta.vendedor_id!);
    expect([v.activo, v.usuario_id]).toEqual([true, cuenta.id]);
    await page.screenshot({ path: testInfo.outputPath('hu-041-d5-desactivar.png'), fullPage: true });
  });
});

test.describe('Requirement · Comerciales sin vendedor', () => {
  test('@regresion CA-5 · completar el vendedor desde el listado', async ({ page }, testInfo) => {
    await entrarComo(page);
    const cuenta = await crearCuentaPorApi(page, { rol: 'Asesor comercial' });
    await desenlazar(page, cuenta.vendedor_id!);
    await page.goto('/configuracion/usuarios');
    await page.getByTestId('usuario-buscador').fill(cuenta.nombre);
    const fila = filaUsuario(page, cuenta.nombre);
    await expect(fila.getByTestId('usuario-sin-vendedor')).toHaveText('Sin vendedor');
    await page.screenshot({ path: testInfo.outputPath('hu-041-ca5-sin-vendedor.png'), fullPage: true });

    await fila.getByTestId('usuario-sin-vendedor').click();
    await expect(page.getByTestId('campo-nombre')).toHaveValue(cuenta.nombre);
    await page.getByTestId('campo-vendedor_documento').fill(documentoFicticio());
    await page.getByTestId('btn-guardar-usuario').click();

    await expect(page).toHaveURL(/\/configuracion\/usuarios$/);
    await page.getByTestId('usuario-buscador').fill(cuenta.nombre);
    await expect(filaUsuario(page, cuenta.nombre)).toHaveCount(1);
    await expect(filaUsuario(page, cuenta.nombre).getByTestId('usuario-sin-vendedor')).toHaveCount(0);
  });
});

test.describe('Requirement · Cuenta enlazada en el listado de vendedores', () => {
  test('@regresion CA-6 · vendedor con y sin cuenta', async ({ page }, testInfo) => {
    await entrarComo(page);
    const cuenta = await crearCuentaPorApi(page, { rol: 'Asesor comercial' });
    const sinCuenta = `Vendedor Suelto ${sufijo()}`;
    const { estado } = await llamarApi(page, 'POST', '/vendedores', {
      nombre: sinCuenta,
      tipo_documento: 'C.C.',
      documento: documentoFicticio(),
      sede_id: await idDeSede(page),
      pct_comision: '10.00',
    });
    expect(estado).toBe(201);
    await page.goto('/configuracion/vendedores');

    for (const [nombre, texto] of [
      [cuenta.nombre, cuenta.nombre],
      [sinCuenta, 'Sin cuenta'],
    ]) {
      await page.getByTestId('vendedor-buscador').fill(nombre);
      const fila = page.getByTestId('vendedor-fila').filter({ hasText: nombre });
      await expect(fila).toHaveCount(1);
      await expect(fila.getByTestId('vendedor-col-cuenta')).toHaveText(texto);
    }
    await page.screenshot({ path: testInfo.outputPath('hu-041-ca6-columna-cuenta.png'), fullPage: true });
  });
});

test.describe('Requirement · Cuenta sin vendedor en el asistente', () => {
  test('@regresion CA-7 · comercial sin vendedor enlazado', async ({ page }, testInfo) => {
    test.setTimeout(60_000);
    await entrarComo(page);
    const cuenta = await crearCuentaPorApi(page, { rol: 'Asesor comercial' });
    await desenlazar(page, cuenta.vendedor_id!);
    await page.context().clearCookies();

    await page.goto('/login');
    await ingresar(page, cuenta.correo, CLAVE);
    await expect(page).toHaveURL(/\/dashboard$/);
    await page.request.delete('/api/polizas/borrador', { headers: CABECERAS });
    await page.goto('/polizas/nueva');
    await expect(page.getByTestId('paso-actual')).toHaveText('Paso 1 de 4');
    await page.getByTestId('campo-numero').fill(`HU41-${sufijo()}`);
    await page.getByTestId('campo-cliente_id').fill('Andina');
    await page.getByTestId('cliente-opcion').filter({ hasText: 'Andina Construcciones SAS' }).first().click();
    await page.getByTestId('campo-aseguradora_id').selectOption({ label: 'Allianz Seguros' });
    await page.getByTestId('campo-ramo_id').selectOption({ label: 'Autos/Vehículos · Vehículos livianos' });
    await page.getByTestId('btn-siguiente').click();
    await expect(page.getByTestId('paso-actual')).toHaveText('Paso 2 de 4');
    const hoy = new Date();
    const iso = (d: Date) =>
      `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
    const fin = new Date(hoy);
    fin.setFullYear(fin.getFullYear() + 1);
    await page.getByTestId('campo-fecha_inicio').fill(iso(hoy));
    await page.getByTestId('campo-fecha_fin').fill(iso(fin));
    await page.getByTestId('campo-riesgo').fill('Placa HU-041');
    await page.getByTestId('btn-siguiente').click();
    await expect(page.getByTestId('paso-actual')).toHaveText('Paso 3 de 4');
    await page.getByTestId('campo-prima_neta').fill('1000000');
    await page.getByTestId('btn-siguiente').click();
    await expect(page.getByTestId('paso-actual')).toHaveText('Paso 4 de 4');

    await expect(page.getByTestId('vendedor-sin-enlace')).toHaveText(
      'Tu cuenta no está enlazada a un vendedor. Pide al Administrador que la enlace en Configuración › Usuarios.',
    );
    await expect(page.getByTestId('campo-vendedor_id')).toHaveCount(0);
    await page.screenshot({ path: testInfo.outputPath('hu-041-ca7-asistente.png'), fullPage: true });
  });
});
