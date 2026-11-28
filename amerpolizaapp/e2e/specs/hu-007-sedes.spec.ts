/**
 * HU-007 — Gestionar sedes.
 *
 * Un `test()` por cada `#### Scenario` de
 * `openspec/changes/archive/2026-11-10-hu-007-sedes/specs/sedes/spec.md`
 * (sincronizado en `openspec/specs/sedes/spec.md`).
 *
 * La base E2E se siembra con Duitama (principal, 3 usuarios), Tunja (1) y Sogamoso (0). Cada
 * prueba crea sus propias sedes con un sufijo único para poder correr en cualquier orden.
 */

import { expect, test, type Page } from '@playwright/test';
import { CUENTAS, enLaBaseDePruebas, ingresar } from '../apoyo/sesion';

const sufijo = () => `${Date.now().toString(36)}${Math.floor(Math.random() * 1e4)}`;

async function abrirSedes(page: Page, correo: string = CUENTAS.administradora.correo) {
  await page.goto('/login');
  await ingresar(page, correo);
  await expect(page).toHaveURL(/\/dashboard$/);
  await page.goto('/configuracion/sedes');
  await expect(page.getByTestId('sede-fila').first()).toBeVisible();
}

function fila(page: Page, nombre: string) {
  return page.getByTestId('sede-fila').filter({
    has: page.getByTestId('sede-fila-nombre').getByText(nombre, { exact: true }),
  });
}

type DatosSede = { nombre: string; correo?: string; ciudad?: string; principal?: boolean };

async function llenarModal(page: Page, datos: DatosSede) {
  await page.getByTestId('sede-nombre').fill(datos.nombre);
  await page.getByTestId('sede-correo').fill(datos.correo ?? 'sede.e2e@amerseguros.com');
  await page.getByTestId('sede-telefono').fill('+57 (608) 700 1999');
  await page.getByTestId('sede-direccion').fill('Cll 1 # 2-3');
  await page.getByTestId('sede-ciudad').fill(datos.ciudad ?? 'Paipa');
  if (datos.principal) await page.getByRole('switch').click();
}

async function crearSedeDesdeLaPantalla(page: Page, datos: DatosSede) {
  await page.getByTestId('btn-crear-sede').click();
  await llenarModal(page, datos);
  const [respuesta] = await Promise.all([
    page.waitForResponse(
      (r) => new URL(r.url()).pathname === '/api/sedes' && r.request().method() === 'POST',
    ),
    page.getByTestId('btn-guardar-sede').click(),
  ]);
  return respuesta;
}

test.describe('Requirement · Registro de sede', () => {
  test('@regresion CA-1 · alta con nombre, correo y dirección válidos', async ({ page }, testInfo) => {
    await abrirSedes(page);
    const nombre = `Paipa ${sufijo()}`;

    const respuesta = await crearSedeDesdeLaPantalla(page, { nombre });

    expect(respuesta.status()).toBe(201);
    await expect(page.getByTestId('btn-guardar-sede')).toHaveCount(0);
    await expect(fila(page, nombre).getByTestId('sede-usuarios')).toHaveText('0');
    await page.screenshot({ path: testInfo.outputPath('hu-007-ca1-alta.png'), fullPage: true });
  });

  test('@regresion RN · un rol distinto de Administrador no puede crear sedes', async ({ page }) => {
    // Desde HU-002 la pantalla ya no se le muestra a un asesor; además, el API rechaza el alta
    // aunque se intente directamente con su sesión.
    await page.goto('/login');
    await ingresar(page, CUENTAS.asesor.correo);
    await expect(page).toHaveURL(/\/dashboard$/);
    await page.goto('/configuracion/sedes');
    await expect(page.getByTestId('sin-permiso')).toBeVisible();
    await expect(page.getByTestId('btn-crear-sede')).toHaveCount(0);

    const nombre = `Asesor ${sufijo()}`;
    const respuesta = await page.request.post('/api/sedes', {
      headers: { 'X-AMER-Solicitud': '1' },
      data: {
        nombre,
        correo: 'sede.e2e@amerseguros.com',
        telefono: '+57 (608) 700 1999',
        direccion: 'Cll 1 # 2-3',
        ciudad: 'Paipa',
        es_principal: false,
      },
    });
    expect(respuesta.status()).toBe(403);
    expect((await respuesta.json()).codigo).toBe('sin_permiso');
  });
});

test.describe('Requirement · Sede principal única', () => {
  test('@regresion CA-2 · marcar principal cuando ya existía otra', async ({ page }, testInfo) => {
    await abrirSedes(page);
    const nombre = `Nobsa ${sufijo()}`;

    await crearSedeDesdeLaPantalla(page, { nombre, principal: true });

    await expect(fila(page, nombre).getByTestId('sede-principal')).toBeVisible();
    await expect(page.getByTestId('sede-principal')).toHaveCount(1);
    await page.screenshot({ path: testInfo.outputPath('hu-007-ca2-principal.png'), fullPage: true });

    // Se devuelve la marca a Duitama para dejar la base como la sembró el seed.
    await fila(page, 'Duitama').getByTestId('sede-editar').click();
    await page.getByRole('switch').click();
    await page.getByTestId('btn-guardar-sede').click();
    await expect(fila(page, 'Duitama').getByTestId('sede-principal')).toBeVisible();
    await expect(page.getByTestId('sede-principal')).toHaveCount(1);
  });

  test('@regresion RN-1 · la primera sede queda principal', () => {
    // No se puede dejar la base E2E sin sedes desde la pantalla (Duitama tiene usuarios): se
    // comprueba con el servicio real dentro de una transacción que se revierte.
    const salida = enLaBaseDePruebas(
      [
        'from django.db import transaction',
        'from apps.sedes import services',
        'from apps.sedes.models import Sede',
        'from apps.polizas.models import Poliza',
        'from apps.comisiones.models import Vendedor',
        'from apps.usuarios.models import Usuario',
        'antes = Sede.objects.count()',
        'with transaction.atomic():',
        // Desde HU-019 la sede de un usuario es una FK protegida, y desde HU-012 también la de
        // una póliza; desde HU-017 un vendedor también exige sede: se borran (dentro de la
        // transacción revertida) tras soltarlos de sus pólizas.
        '    Usuario.objects.update(sede=None)',
        '    Poliza.objects.update(sede=None, vendedor=None)',
        '    Vendedor.objects.all().delete()',
        '    Sede.objects.all().delete()',
        '    s = services.crear_sede(None, {"nombre": "Única", "correo": "u@amerseguros.com",' +
          ' "telefono": "1", "direccion": "x", "ciudad": "Paipa", "es_principal": False})',
        '    resultado = s.es_principal',
        '    transaction.set_rollback(True)',
        'print(f"principal={resultado} intactas={Sede.objects.count() == antes}")',
      ].join('\n'),
    );

    expect(salida).toBe('principal=True intactas=True');
  });

  test('@regresion RN-1 · no se puede desmarcar la única principal', async ({ page }) => {
    await abrirSedes(page);

    await fila(page, 'Duitama').getByTestId('sede-editar').click();
    await page.getByRole('switch').click();
    await page.getByTestId('btn-guardar-sede').click();

    await expect(page.getByTestId('sede-es_principal-error')).toContainText(
      'Marca otra sede como principal',
    );
    await page.getByRole('button', { name: 'Cancelar' }).click();
    await expect(fila(page, 'Duitama').getByTestId('sede-principal')).toBeVisible();
  });
});

test.describe('Requirement · Nombre único y correo válido', () => {
  test('@regresion CA-3 · formato de correo inválido', async ({ page }, testInfo) => {
    await abrirSedes(page);
    const nombre = `Correo ${sufijo()}`;

    const respuesta = await crearSedeDesdeLaPantalla(page, { nombre, correo: 'sin-arroba' });

    expect(respuesta.status()).toBe(422);
    await expect(page.getByTestId('sede-correo')).toHaveAttribute('aria-invalid', 'true');
    await expect(page.getByTestId('sede-correo-error')).toBeVisible();
    await page.screenshot({ path: testInfo.outputPath('hu-007-ca3-correo.png'), fullPage: true });
    await page.getByRole('button', { name: 'Cancelar' }).click();
    await expect(fila(page, nombre)).toHaveCount(0);
  });

  test('@regresion RN-2 · nombre repetido', async ({ page }) => {
    await abrirSedes(page);

    const respuesta = await crearSedeDesdeLaPantalla(page, { nombre: 'TUNJA' });

    expect(respuesta.status()).toBe(409);
    await expect(page.getByTestId('sede-nombre-error')).toHaveText(
      'Ya existe una sede con ese nombre',
    );
  });
});

test.describe('Requirement · Borrado protegido', () => {
  test('@regresion CA-4 · sede con usuarios asignados', async ({ page }, testInfo) => {
    await abrirSedes(page);
    const nombre = `Moniquirá ${sufijo()}`;
    await crearSedeDesdeLaPantalla(page, { nombre });
    await expect(fila(page, nombre)).toHaveCount(1);
    enLaBaseDePruebas(
      'from apps.sedes.models import Sede;' +
        'from apps.usuarios.models import Usuario;' +
        `Usuario.objects.create_user(correo="ca4.${sufijo()}@amerseguros.com", password=None,` +
        ` nombre="Persona Ficticia", sede=Sede.objects.get(nombre="${nombre}"))`,
    );
    await page.reload();

    await fila(page, nombre).getByTestId('sede-eliminar').click();
    await page.getByTestId('btn-confirmar-eliminar-sede').click();

    await expect(page.getByTestId('sede-eliminar-error')).toContainText('1 usuario asignado');
    await page.screenshot({ path: testInfo.outputPath('hu-007-ca4-borrado.png'), fullPage: true });
    await page.getByRole('button', { name: 'Cancelar' }).click();
    await expect(fila(page, nombre)).toHaveCount(1);
  });

  test('@regresion CA-4 · sede sin usuarios', async ({ page }) => {
    await abrirSedes(page);
    const nombre = `Tibasosa ${sufijo()}`;
    await crearSedeDesdeLaPantalla(page, { nombre });
    await expect(fila(page, nombre)).toHaveCount(1);

    await fila(page, nombre).getByTestId('sede-eliminar').click();
    const [respuesta] = await Promise.all([
      page.waitForResponse((r) => r.request().method() === 'DELETE'),
      page.getByTestId('btn-confirmar-eliminar-sede').click(),
    ]);

    expect(respuesta.status()).toBe(204);
    await expect(fila(page, nombre)).toHaveCount(0);
  });
});

test.describe('Requirement · Conteo de usuarios calculado', () => {
  test('@regresion RN-3 · el conteo refleja los usuarios asignados', async ({ page }) => {
    await abrirSedes(page);
    const nombre = `Santa Rosa ${sufijo()}`;
    await crearSedeDesdeLaPantalla(page, { nombre });
    await expect(fila(page, nombre).getByTestId('sede-usuarios')).toHaveText('0');

    const id = sufijo();
    // Desde HU-019 la sede del usuario es una llave foránea, no su nombre.
    enLaBaseDePruebas(
      'from apps.sedes.models import Sede;' +
        'from apps.usuarios.models import Usuario;' +
        `sede = Sede.objects.get(nombre="${nombre}");` +
        `[Usuario.objects.create_user(correo=f"rn3.${id}.{i}@amerseguros.com", password=None,` +
        ' nombre="Persona Ficticia", sede=sede) for i in range(2)]',
    );
    await page.reload();

    await expect(fila(page, nombre).getByTestId('sede-usuarios')).toHaveText('2');
  });
});

test.describe('Requirement · Búsqueda de sedes', () => {
  test('@regresion CA-5 · texto de nombre o ciudad', async ({ page }, testInfo) => {
    await abrirSedes(page);
    const nombre = `Oficina ${sufijo()}`;
    await crearSedeDesdeLaPantalla(page, { nombre, ciudad: 'Chiquinquirá' });
    await expect(fila(page, nombre)).toHaveCount(1);

    // Por ciudad, sin acento ni mayúsculas.
    await page.getByTestId('sede-buscador').fill('CHIQUINQUIRA');
    await expect(fila(page, nombre)).toHaveCount(1);
    await expect(fila(page, 'Duitama')).toHaveCount(0);

    // Por nombre.
    await page.getByTestId('sede-buscador').fill('sogam');
    await expect(page.getByTestId('sede-fila')).toHaveCount(1);
    await expect(fila(page, 'Sogamoso')).toHaveCount(1);
    await page.screenshot({ path: testInfo.outputPath('hu-007-ca5-busqueda.png'), fullPage: true });
  });
});
