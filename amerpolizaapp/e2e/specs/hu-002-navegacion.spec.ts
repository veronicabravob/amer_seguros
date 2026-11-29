/**
 * HU-002 — Estructura de navegación.
 *
 * Un `test()` por cada `#### Scenario` de
 * `openspec/changes/archive/2026-11-10-hu-002-navegacion/specs/navegacion/spec.md`
 * (sincronizado en `openspec/specs/navegacion/spec.md`).
 *
 * La matriz de permisos es la de `api/apps/usuarios/permisos.py` (HU-020): el Administrador ve
 * todo y el Asesor comercial todo menos Configuración. HU-033 agrega Cobros al grupo Operación.
 */

import { expect, test, type Page } from '@playwright/test';
import { idDePoliza } from '../apoyo/polizas';
import { CUENTAS, ingresar } from '../apoyo/sesion';

const AGENCIA = 'AMER Seguros';

const ITEMS = [
  { testid: 'menu-dashboard', etiqueta: 'Inicio', ruta: '/dashboard' },
  { testid: 'menu-clientes', etiqueta: 'Clientes', ruta: '/clientes' },
  { testid: 'menu-polizas', etiqueta: 'Pólizas', ruta: '/polizas' },
  { testid: 'menu-cobros', etiqueta: 'Cobros', ruta: '/cobros' },
  { testid: 'menu-configuracion', etiqueta: 'Configuración', ruta: '/configuracion' },
] as const;

/** Ingresa con la cuenta dada y espera a estar en el tablero. */
async function entrarComo(page: Page, correo: string) {
  await page.goto('/login');
  const respuesta = await ingresar(page, correo);
  expect(respuesta.status()).toBe(200);
  await expect(page).toHaveURL(/\/dashboard$/);
}

function menu(page: Page) {
  return page.getByRole('navigation', { name: 'Menú principal' });
}

/** Comprueba que el ítem dado es el único activo del menú (NavLink pone `aria-current`). */
async function esElUnicoActivo(page: Page, testid: string) {
  for (const item of ITEMS) {
    const enlace = page.getByTestId(item.testid);
    if (item.testid === testid) {
      await expect(enlace).toHaveAttribute('aria-current', 'page');
    } else if ((await enlace.count()) > 0) {
      await expect(enlace).not.toHaveAttribute('aria-current', 'page');
    }
  }
}

test.describe('Requirement · Marcado de la sección activa', () => {
  test('@regresion CA-1 · ruta hija de /polizas resalta el ítem del menú', async ({ page }, testInfo) => {
    await entrarComo(page, CUENTAS.administradora.correo);

    const id = await idDePoliza(page, '994-0024-14');
    await page.goto(`/polizas/${id}`);

    await expect(page).toHaveURL(new RegExp(`/polizas/${id}$`));
    await esElUnicoActivo(page, 'menu-polizas');
    await page.screenshot({ path: testInfo.outputPath('hu-002-ca1-ruta-hija.png'), fullPage: true });
  });

  test('@regresion CA-1 · recorrido por las secciones sin recargar la página (RN-1)', async ({ page }) => {
    await entrarComo(page, CUENTAS.administradora.correo);
    // Una marca en `window` sobrevive a la navegación del cliente pero no a una recarga.
    await page.evaluate(() => {
      (window as unknown as { __sinRecarga?: boolean }).__sinRecarga = true;
    });

    for (const item of ITEMS) {
      await page.getByTestId(item.testid).click();

      await expect(page).toHaveURL(new RegExp(`${item.ruta}$`));
      await esElUnicoActivo(page, item.testid);
    }

    const sinRecarga = await page.evaluate(
      () => (window as unknown as { __sinRecarga?: boolean }).__sinRecarga === true,
    );
    expect(sinRecarga).toBe(true);
  });
});

test.describe('Requirement · Redirección por defecto', () => {
  test('@regresion CA-2 · apertura de /', async ({ page }) => {
    await entrarComo(page, CUENTAS.asesor.correo);

    await page.goto('/');

    await expect(page).toHaveURL(/\/dashboard$/);
    await esElUnicoActivo(page, 'menu-dashboard');
  });
});

test.describe('Requirement · Ruta inexistente', () => {
  test('@regresion CA-3 · ruta desconocida sin pantalla en blanco', async ({ page }, testInfo) => {
    await entrarComo(page, CUENTAS.asesor.correo);

    await page.goto('/una-ruta-que-no-existe');

    await expect(page).toHaveURL(/\/dashboard$/);
    await expect(page.getByTestId('side-usuario')).toBeVisible();
    await expect(page.getByTestId('topbar-agencia')).toBeVisible();
    await expect(page.getByRole('heading', { level: 1, name: 'Resumen de tu cartera' })).toBeVisible();
    await page.screenshot({ path: testInfo.outputPath('hu-002-ca3-ruta-desconocida.png'), fullPage: true });
  });
});

test.describe('Requirement · Identidad del usuario y de la agencia', () => {
  test('@regresion CA-4 · sesión activa muestra nombre, rol y agencia', async ({ page }, testInfo) => {
    await entrarComo(page, CUENTAS.asesor.correo);

    const pie = page.getByTestId('side-usuario');
    await expect(pie).toContainText(CUENTAS.asesor.nombre);
    await expect(pie).toContainText(CUENTAS.asesor.rol);
    await expect(page.getByTestId('topbar-agencia')).toHaveText(AGENCIA);
    await page.screenshot({ path: testInfo.outputPath('hu-002-ca4-identidad.png'), fullPage: true });
  });

  test('@regresion CA-4 · los datos de la sesión incluyen agencia y permisos', async ({ page }) => {
    await entrarComo(page, CUENTAS.asesor.correo);

    // `page.request` comparte las cookies del navegador: es la misma sesión.
    const respuesta = await page.request.get('/api/auth/me');
    const cuerpo = await respuesta.json();

    expect(respuesta.status()).toBe(200);
    expect(Object.keys(cuerpo).sort()).toEqual(
      // HU-020 añade `acciones` (escenario modificado de navegacion).
      ['acciones', 'agencia', 'correo', 'estado', 'iniciales', 'nombre', 'permisos', 'rol', 'sede'].sort(),
    );
    expect(cuerpo.agencia).toBe(AGENCIA);
    expect(cuerpo.permisos).toEqual(['dashboard', 'clientes', 'polizas', 'cobros']);
  });
});

test.describe('Requirement · Menú según permisos', () => {
  test('@regresion CA-5 · rol sin acceso a Configuración', async ({ page }, testInfo) => {
    await entrarComo(page, CUENTAS.asesor.correo);

    await expect(menu(page).getByRole('link')).toHaveText(['Inicio', 'Clientes', 'Pólizas', 'Cobros']);
    await expect(page.getByTestId('menu-configuracion')).toHaveCount(0);
    await expect(menu(page).getByText('Sistema', { exact: true })).toHaveCount(0);
    await page.screenshot({ path: testInfo.outputPath('hu-002-ca5-menu-recortado.png'), fullPage: true });
  });

  test('@regresion CA-5 · ruta directa sin permiso', async ({ page }, testInfo) => {
    await entrarComo(page, CUENTAS.asesor.correo);

    for (const ruta of ['/configuracion', '/configuracion/usuarios']) {
      await page.goto(ruta);

      await expect(page.getByTestId('sin-permiso')).toContainText('No tienes permiso');
      await expect(page).toHaveURL(new RegExp(`${ruta}$`));
      // Dentro del marco de la aplicación.
      await expect(page.getByTestId('side-usuario')).toBeVisible();
      // Sin el contenido de Configuración: el único título es el de la pantalla de acceso.
      await expect(page.getByRole('heading', { level: 1 })).toHaveText('Acceso restringido');
    }
    await page.screenshot({ path: testInfo.outputPath('hu-002-ca5-sin-permiso.png'), fullPage: true });
  });

  test('@regresion CA-5 · administrador ve todas las secciones', async ({ page }) => {
    await entrarComo(page, CUENTAS.administradora.correo);

    await expect(menu(page).getByRole('link')).toHaveText(ITEMS.map((i) => i.etiqueta));
    for (const grupo of ['Principal', 'Operación', 'Sistema']) {
      await expect(menu(page).getByText(grupo, { exact: true })).toBeVisible();
    }

    await page.getByTestId('menu-configuracion').click();

    await expect(page).toHaveURL(/\/configuracion$/);
    await expect(page.getByTestId('sin-permiso')).toHaveCount(0);
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
  });
});
