/**
 * HU-006 — Catálogos simples de configuración.
 *
 * Un `test()` por cada `#### Scenario` de
 * `openspec/changes/archive/2026-11-10-hu-006-catalogos-simples/specs/catalogos-simples/spec.md`
 * (sincronizado en `openspec/specs/catalogos-simples/spec.md`). Los escenarios de alta y de
 * búsqueda corren en los cuatro catálogos, como pide la HU.
 *
 * Cada prueba crea sus propios elementos con un sufijo único.
 */

import { expect, test, type Page } from '@playwright/test';
import { CUENTAS, enLaBaseDePruebas, ingresar } from '../apoyo/sesion';

type Catalogo = {
  nombre: string;
  ruta: string;
  recurso: string;
  p: string;
  /** Un elemento sembrado por el seed, para comprobar que la búsqueda lo oculta. */
  sembrado: string;
  /** Lo que el modal necesita además del nombre (p. ej. una marca en los motivos). */
  completar?: (page: Page) => Promise<void>;
};

const CATALOGOS: Catalogo[] = [
  { nombre: 'coberturas', ruta: '/configuracion/coberturas', recurso: 'coberturas', p: 'cobertura', sembrado: 'Responsabilidad civil' },
  {
    nombre: 'motivos de estado de póliza',
    ruta: '/configuracion/motivos',
    recurso: 'motivos',
    p: 'motivo',
    sembrado: 'Prórroga',
    completar: (page) => page.getByTestId('motivo-switch-cancelacion').getByRole('switch').click(),
  },
  { nombre: 'estados de siniestro', ruta: '/configuracion/siniestros', recurso: 'estados-siniestro', p: 'estado-siniestro', sembrado: 'Pagado' },
  { nombre: 'tipos de afiliación', ruta: '/configuracion/afiliacion', recurso: 'tipos-afiliacion', p: 'tipo-afiliacion', sembrado: 'Titular' },
];
const [COBERTURAS, MOTIVOS, ESTADOS, AFILIACION] = CATALOGOS;

const MESES = ['Ene', 'Feb', 'Mar', 'Abr', 'May', 'Jun', 'Jul', 'Ago', 'Sep', 'Oct', 'Nov', 'Dic'];
function hoy(): string {
  const f = new Date();
  return `${String(f.getDate()).padStart(2, '0')} ${MESES[f.getMonth()]} ${f.getFullYear()}`;
}

const sufijo = () => `${Date.now().toString(36)}${Math.floor(Math.random() * 1e4)}`;

async function abrir(page: Page, catalogo: Catalogo, correo: string = CUENTAS.administradora.correo) {
  await page.goto('/login');
  await ingresar(page, correo);
  await expect(page).toHaveURL(/\/dashboard$/);
  await page.goto(catalogo.ruta);
  await expect(page.getByTestId(`${catalogo.p}-fila`).first()).toBeVisible();
}

function fila(page: Page, catalogo: Catalogo, nombre: string) {
  return page.getByTestId(`${catalogo.p}-fila`).filter({
    has: page.getByTestId(`${catalogo.p}-fila-nombre`).getByText(nombre, { exact: true }),
  });
}

/** Abre el modal, escribe el nombre, completa lo propio del catálogo y confirma. */
async function crear(page: Page, catalogo: Catalogo, nombre: string) {
  await page.getByTestId(`btn-crear-${catalogo.p}`).click();
  await page.getByTestId(`${catalogo.p}-nombre`).fill(nombre);
  await catalogo.completar?.(page);
  const [respuesta] = await Promise.all([
    page.waitForResponse(
      (r) =>
        new URL(r.url()).pathname === `/api/parametros/${catalogo.recurso}` &&
        r.request().method() === 'POST',
    ),
    page.getByTestId(`btn-guardar-${catalogo.p}`).click(),
  ]);
  return respuesta;
}

/** Petición al API con la sesión del navegador (para lo que la pantalla no expone). */
function api(page: Page, metodo: 'get' | 'post', ruta: string, data?: unknown) {
  return page.request[metodo](`/api/parametros/${ruta}`, {
    data,
    headers: { 'X-AMER-Solicitud': '1' },
  });
}

test.describe('Requirement · Creación de un elemento del catálogo', () => {
  for (const catalogo of CATALOGOS) {
    test(`@regresion CA-1 · alta desde el modal con nombre válido · ${catalogo.nombre}`, async ({ page }, testInfo) => {
      await abrir(page, catalogo);
      const nombre = `Nuevo ${sufijo()}`;

      const respuesta = await crear(page, catalogo, nombre);

      expect(respuesta.status()).toBe(201);
      await expect(page.getByTestId(`btn-guardar-${catalogo.p}`)).toHaveCount(0);
      await expect(fila(page, catalogo, nombre).getByTestId(`${catalogo.p}-fecha`)).toHaveText(hoy());
      await page.screenshot({ path: testInfo.outputPath(`hu-006-ca1-${catalogo.recurso}.png`), fullPage: true });
    });
  }

  test('@regresion RN · un rol distinto de Administrador no puede crear', async ({ page }) => {
    // Desde HU-002 la pantalla ya no se le muestra a un asesor; además, el API rechaza el alta
    // aunque se intente directamente con su sesión.
    await page.goto('/login');
    await ingresar(page, CUENTAS.asesor.correo);
    await expect(page).toHaveURL(/\/dashboard$/);
    await page.goto(COBERTURAS.ruta);
    await expect(page.getByTestId('sin-permiso')).toBeVisible();

    const respuesta = await page.request.post(`/api/parametros/${COBERTURAS.recurso}`, {
      headers: { 'X-AMER-Solicitud': '1' },
      data: { nombre: `Asesor ${sufijo()}` },
    });
    expect(respuesta.status()).toBe(403);
    expect((await respuesta.json()).codigo).toBe('sin_permiso');
  });
});

test.describe('Requirement · Nombre obligatorio y único', () => {
  test('@regresion CA-2 · nombre vacío', async ({ page }, testInfo) => {
    await abrir(page, AFILIACION);
    const filas = await page.getByTestId('tipo-afiliacion-fila').count();

    const respuesta = await crear(page, AFILIACION, '   ');

    expect(respuesta.status()).toBe(422);
    await expect(page.getByTestId('tipo-afiliacion-nombre')).toHaveAttribute('aria-invalid', 'true');
    await expect(page.getByTestId('tipo-afiliacion-nombre-error')).toBeVisible();
    await page.screenshot({ path: testInfo.outputPath('hu-006-ca2-vacio.png'), fullPage: true });
    await page.getByRole('button', { name: 'Cancelar' }).click();
    await expect(page.getByTestId('tipo-afiliacion-fila')).toHaveCount(filas);
  });

  test('@regresion CA-2 · nombre repetido en el mismo catálogo', async ({ page }) => {
    await abrir(page, COBERTURAS);

    const respuesta = await crear(page, COBERTURAS, '  RESPONSABILIDAD   civil ');

    expect(respuesta.status()).toBe(409);
    await expect(page.getByTestId('cobertura-nombre-error')).toHaveText(
      'Ya existe una cobertura con ese nombre',
    );
    await page.getByRole('button', { name: 'Cancelar' }).click();
    await expect(fila(page, COBERTURAS, 'Responsabilidad civil')).toHaveCount(1);
  });

  test('@regresion RN-1 · el mismo nombre en otro catálogo es válido', async ({ page }) => {
    await abrir(page, AFILIACION);
    const nombre = `Compartido ${sufijo()}`;
    expect((await crear(page, AFILIACION, nombre)).status()).toBe(201);

    await page.goto(COBERTURAS.ruta);
    await expect(page.getByTestId('cobertura-fila').first()).toBeVisible();
    const respuesta = await crear(page, COBERTURAS, nombre);

    expect(respuesta.status()).toBe(201);
    await expect(fila(page, COBERTURAS, nombre)).toHaveCount(1);
  });
});

test.describe('Requirement · Edición e inactivación', () => {
  test('@regresion RN · renombrar un elemento', async ({ page }) => {
    await abrir(page, AFILIACION);
    const nombre = `Sobrino ${sufijo()}`;
    await crear(page, AFILIACION, nombre);

    await fila(page, AFILIACION, nombre).getByTestId('tipo-afiliacion-editar').click();
    await page.getByTestId('tipo-afiliacion-nombre').fill(`${nombre} (a)`);
    await page.getByTestId('btn-guardar-tipo-afiliacion').click();

    await expect(fila(page, AFILIACION, `${nombre} (a)`)).toHaveCount(1);
    await expect(fila(page, AFILIACION, nombre)).toHaveCount(0);
  });

  test('@regresion RN-3 · inactivar un elemento', async ({ page }, testInfo) => {
    await abrir(page, COBERTURAS);
    const nombre = `Granizo ${sufijo()}`;
    await crear(page, COBERTURAS, nombre);

    await fila(page, COBERTURAS, nombre).getByTestId('cobertura-editar').click();
    await page.getByRole('switch').click();
    await page.getByTestId('btn-guardar-cobertura').click();

    await expect(fila(page, COBERTURAS, nombre).getByTestId('cobertura-inactivo')).toBeVisible();
    await page.screenshot({ path: testInfo.outputPath('hu-006-inactivo.png'), fullPage: true });
    const activos = (await (await api(page, 'get', 'coberturas?activo=true')).json()) as { nombre: string }[];
    expect(activos.map((c) => c.nombre)).not.toContain(nombre);
  });
});

test.describe('Requirement · Inactivación en lugar de borrado cuando ya se usa', () => {
  test('@regresion RN-3 · elemento en uso', async ({ page }) => {
    await abrir(page, COBERTURAS);
    const nombre = `Usada ${sufijo()}`;
    await crear(page, COBERTURAS, nombre);
    await expect(fila(page, COBERTURAS, nombre)).toHaveCount(1);

    // Todavía no hay pólizas que usen coberturas: se registra un contador de usos en el
    // proceso (el punto de extensión que usará HU-014) y se intenta borrar con el servicio real.
    const salida = enLaBaseDePruebas(
      [
        'from apps.core.excepciones import ReglaDeNegocio',
        'from apps.parametros import services, usos',
        'from apps.parametros.models import Cobertura',
        `c = Cobertura.objects.get(nombre="${nombre}")`,
        'usos.registrar_contador_de_uso(Cobertura, lambda e: 1)',
        'try:',
        '    services.eliminar(Cobertura, None, c.pk)',
        '    print("eliminada")',
        'except ReglaDeNegocio as e:',
        '    print(e.codigo)',
      ].join('\n'),
    );

    expect(salida).toBe('en_uso');
    await page.reload();
    await expect(fila(page, COBERTURAS, nombre)).toHaveCount(1);
  });

  test('@regresion RN-3 · elemento sin usos', async ({ page }) => {
    await abrir(page, ESTADOS);
    const nombre = `Temporal ${sufijo()}`;
    await crear(page, ESTADOS, nombre);
    await expect(fila(page, ESTADOS, nombre)).toHaveCount(1);

    await fila(page, ESTADOS, nombre).getByTestId('estado-siniestro-eliminar').click();
    const [respuesta] = await Promise.all([
      page.waitForResponse((r) => r.request().method() === 'DELETE'),
      page.getByTestId('btn-confirmar-eliminar-estado-siniestro').click(),
    ]);

    expect(respuesta.status()).toBe(204);
    await expect(fila(page, ESTADOS, nombre)).toHaveCount(0);
  });
});

test.describe('Requirement · Búsqueda', () => {
  for (const catalogo of CATALOGOS) {
    test(`@regresion CA-3 · texto sin distinguir mayúsculas ni acentos · ${catalogo.nombre}`, async ({ page }, testInfo) => {
      await abrir(page, catalogo);
      const s = sufijo();
      const nombre = `Ácido Ñame ${s}`;
      await crear(page, catalogo, nombre);
      await expect(fila(page, catalogo, nombre)).toHaveCount(1);

      await page.getByTestId(`${catalogo.p}-buscador`).fill(`ACIDO NAME ${s}`.toUpperCase());

      await expect(fila(page, catalogo, nombre)).toHaveCount(1);
      await expect(page.getByTestId(`${catalogo.p}-fila`)).toHaveCount(1);
      await expect(fila(page, catalogo, catalogo.sembrado)).toHaveCount(0);
      await page.screenshot({ path: testInfo.outputPath(`hu-006-ca3-${catalogo.recurso}.png`), fullPage: true });
    });
  }
});

test.describe('Requirement · Marcas del motivo de póliza', () => {
  test('@regresion CA-4 · motivo marcado como Cancelación', async ({ page }, testInfo) => {
    await abrir(page, MOTIVOS);
    const nombre = `Siniestro total ${sufijo()}`;

    await crear(page, MOTIVOS, nombre); // MOTIVOS.completar marca sólo "Cancelación"

    const f = fila(page, MOTIVOS, nombre);
    await expect(f.getByTestId('motivo-marca-cancelacion')).toHaveAttribute('data-activa', 'true');
    await expect(f.getByTestId('motivo-marca-no_renovacion')).toHaveAttribute('data-activa', 'false');
    await expect(f.getByTestId('motivo-marca-anexo')).toHaveAttribute('data-activa', 'false');
    await page.screenshot({ path: testInfo.outputPath('hu-006-ca4-motivo.png'), fullPage: true });

    const cancelar = (await (await api(page, 'get', 'motivos?accion=cancelacion')).json()) as { nombre: string }[];
    const anexo = (await (await api(page, 'get', 'motivos?accion=anexo')).json()) as { nombre: string }[];
    expect(cancelar.map((m) => m.nombre)).toContain(nombre);
    expect(anexo.map((m) => m.nombre)).not.toContain(nombre);
  });

  test('@regresion CA-4 · motivo sin ninguna marca', async ({ page }) => {
    await abrir(page, MOTIVOS);
    const nombre = `Sin marca ${sufijo()}`;

    const respuesta = await crear(page, { ...MOTIVOS, completar: undefined }, nombre);

    expect(respuesta.status()).toBe(422);
    await expect(page.getByTestId('motivo-marcas-error')).toBeVisible();
    await page.getByRole('button', { name: 'Cancelar' }).click();
    await expect(fila(page, MOTIVOS, nombre)).toHaveCount(0);
  });
});

test.describe('Requirement · Color del estado de siniestro', () => {
  test('@regresion CA-5 · estado creado con color', async ({ page }, testInfo) => {
    await abrir(page, ESTADOS);
    const nombre = `En peritaje ${sufijo()}`;

    await crear(page, { ...ESTADOS, completar: (pg) => pg.getByRole('radio', { name: '#6D4BD6' }).click() }, nombre);

    const f = fila(page, ESTADOS, nombre);
    await expect(f.getByTestId('estado-siniestro-color')).toHaveAttribute('data-color', '#6D4BD6');
    await expect(f.getByTestId('estado-siniestro-color')).toHaveCSS('background-color', 'rgb(109, 75, 214)');
    await expect(f.getByTestId('estado-siniestro-etiqueta')).toHaveCSS('color', 'rgb(109, 75, 214)');
    await page.screenshot({ path: testInfo.outputPath('hu-006-ca5-color.png'), fullPage: true });
  });

  test('@regresion RN-2 · color inválido', async ({ page }) => {
    await abrir(page, ESTADOS);
    const nombre = `Color malo ${sufijo()}`;

    const respuesta = await api(page, 'post', 'estados-siniestro', { nombre, color: 'morado' });

    expect(respuesta.status()).toBe(422);
    expect((await respuesta.json()).campo).toBe('color');
    await page.reload();
    await expect(fila(page, ESTADOS, nombre)).toHaveCount(0);
  });
});

test.describe('Requirement · Cancelación del modal', () => {
  test('@regresion CA-6 · cierre con "Cancelar"', async ({ page }) => {
    await abrir(page, COBERTURAS);
    const filas = await page.getByTestId('cobertura-fila').count();
    const nombre = `No guardar ${sufijo()}`;

    await page.getByTestId('btn-crear-cobertura').click();
    await page.getByTestId('cobertura-nombre').fill(nombre);
    await page.getByRole('button', { name: 'Cancelar' }).click();

    await expect(page.getByTestId('cobertura-nombre')).toHaveCount(0);
    await expect(page.getByTestId('cobertura-fila')).toHaveCount(filas);
    await expect(fila(page, COBERTURAS, nombre)).toHaveCount(0);
  });
});
