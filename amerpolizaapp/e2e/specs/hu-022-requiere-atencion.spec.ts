/**
 * HU-022 — Bandeja "Requiere tu atención".
 *
 * Un `test()` por cada `#### Scenario` de
 * `openspec/changes/hu-022-requiere-atencion/specs/bandeja-atencion/spec.md`.
 *
 * Cada prueba usa un asesor nuevo con una cartera controlada (HU-022 CA-5: el asesor sólo ve sus
 * pólizas), así el contenido de la bandeja es exacto aunque otras pruebas registren pólizas.
 */

import { expect, test } from '@playwright/test';
import { entrarComo } from '../apoyo/catalogos';
import { enLaBaseDePruebas } from '../apoyo/sesion';
import { crearAsesorEnBase, entrarCon, polizaDe } from '../apoyo/tablero';
import { numeroUnico } from '../apoyo/polizas';

/** Registra una póliza del asesor con un número legible y devuelve número e id. */
function pendiente(asesor: string, prefijo: string, fin: number, extra = {}) {
  const numero = numeroUnico(prefijo);
  const id = polizaDe(asesor, { numero, inicio: Math.min(fin, 0) - 300, fin, ...extra });
  return { numero, id };
}

test.describe('Requirement · Composición de la bandeja', () => {
  test('@regresion CA-1 · apertura del tablero con pendientes', async ({ page }, testInfo) => {
    const asesor = crearAsesorEnBase();
    const pv20 = pendiente(asesor, 'PV20', 20);
    const ven3 = pendiente(asesor, 'VEN3', -3);
    const pv0 = pendiente(asesor, 'PV0', 0);
    const ven40 = pendiente(asesor, 'VEN40', -40);
    pendiente(asesor, 'VIG', 120); // sin pendiente

    await entrarCon(page, asesor);
    const filas = page.getByTestId('atencion-fila');
    await expect(filas).toHaveCount(4);
    const esperados = [ven40, ven3, pv0, pv20];
    for (const [i, p] of esperados.entries()) {
      await expect(filas.nth(i)).toContainText(p.numero);
    }
    await expect(filas.nth(0)).toContainText('vencida hace 40 días');
    await expect(filas.nth(0).getByTestId('atencion-tipo')).toHaveText('Vencida');
    await expect(filas.nth(2)).toContainText('vence hoy');
    await expect(filas.nth(3).getByTestId('atencion-tipo')).toHaveText('Por vencer');
    await expect(filas.nth(3).getByTestId('atencion-accion')).toHaveText('Renovar');
    await page.screenshot({ path: testInfo.outputPath('hu-022-ca1-bandeja.png'), fullPage: true });
  });

  test('RN-2 · más de diez pendientes', async ({ page }) => {
    // Doce pólizas registradas una a una por el shell de Django: tarda más que una prueba normal.
    test.setTimeout(180_000);
    const asesor = crearAsesorEnBase();
    for (let i = 1; i <= 12; i++) pendiente(asesor, `PV${i}`, i);

    await entrarCon(page, asesor);
    await expect(page.getByTestId('atencion-fila')).toHaveCount(10);
    await expect(page.getByTestId('atencion-ver-todo')).toHaveAttribute('href', '/polizas?estado=por_vencer');
  });
});

test.describe('Requirement · Semáforo por urgencia', () => {
  test('CA-2 · elemento vencido, por vencer y de renovación', async ({ page }) => {
    const asesor = crearAsesorEnBase();
    pendiente(asesor, 'VEN', -2);
    pendiente(asesor, 'PV', 9);

    await entrarCon(page, asesor);
    const tipos = page.getByTestId('atencion-tipo');
    await expect(tipos.nth(0)).toHaveClass(/\bred\b/);
    await expect(tipos.nth(1)).toHaveClass(/\bamb\b/);
    // El tipo Renovación (verde azulado) llega con HU-016: su color lo cubre Vitest.
  });
});

test.describe('Requirement · Acción directa', () => {
  test('@regresion CA-3 · "Renovar" sobre un elemento', async ({ page }, testInfo) => {
    const asesor = crearAsesorEnBase();
    const poliza = pendiente(asesor, 'REN', 12);

    await entrarCon(page, asesor);
    const fila = page.getByTestId('atencion-fila').filter({ hasText: poliza.numero });
    await fila.getByRole('button', { name: 'Renovar' }).click();
    // HU-016: lleva al asistente de renovación precargado con la póliza de origen.
    await expect(page).toHaveURL(new RegExp(`/polizas/${poliza.id}/renovar$`));
    await expect(page.getByTestId('renovacion-origen')).toContainText(poliza.numero);
    await page.screenshot({ path: testInfo.outputPath('hu-022-ca3-renovar.png') });

    // RN-3: renovada, sale de la bandeja.
    enLaBaseDePruebas(
      `from apps.polizas.models import Poliza; Poliza.objects.filter(pk=${poliza.id}).update(estado="Renovada")`,
    );
    await page.goto('/dashboard');
    await expect(page.getByTestId('atencion-vacia')).toBeVisible();
  });
});

test.describe('Requirement · Bandeja vacía', () => {
  test('@regresion CA-4 · no hay pendientes', async ({ page }) => {
    const asesor = crearAsesorEnBase();
    pendiente(asesor, 'VIG', 200);

    await entrarCon(page, asesor);
    await expect(page.getByTestId('atencion-vacia')).toHaveText('No tienes pendientes por ahora');
    await expect(page.getByTestId('atencion-fila')).toHaveCount(0);
  });
});

test.describe('Requirement · Alcance por rol', () => {
  test('@regresion CA-5 · asesor frente a administrador', async ({ page }) => {
    const asesor = crearAsesorEnBase();
    const propia = pendiente(asesor, 'PROPIA', 5);
    const ajena = pendiente('laura.gomez@amerseguros.com', 'AJENA', 4);

    await entrarCon(page, asesor);
    await expect(page.getByTestId('atencion-fila')).toHaveCount(1);
    await expect(page.getByTestId('atencion')).toContainText(propia.numero);
    await expect(page.getByTestId('atencion')).not.toContainText(ajena.numero);

    // La administradora ve la agencia: el total del API incluye las pólizas de ambos.
    await page.context().clearCookies();
    await entrarComo(page, 'administradora');
    const respuesta = await page.request.get('/api/dashboard/atencion');
    const cuerpo = (await respuesta.json()) as { total: number };
    expect(cuerpo.total).toBeGreaterThanOrEqual(2);
    await expect(page.getByTestId('atencion-fila').first()).toBeVisible();
  });
});

test.describe('Requirement · Ver todo', () => {
  test('@regresion CA-6 · navegación al listado con el filtro aplicado', async ({ page }) => {
    const asesor = crearAsesorEnBase();
    pendiente(asesor, 'VEN', -6);
    pendiente(asesor, 'PV', 6);

    await entrarCon(page, asesor);
    // El enlace lleva el chip cuando la bandeja ya cargó.
    const verTodo = page.getByTestId('atencion-ver-todo');
    await expect(verTodo).toHaveAttribute('href', '/polizas?estado=vencida');
    await verTodo.click();
    await expect(page).toHaveURL(/\/polizas\?estado=vencida$/);
    await expect(page.getByTestId('chip-vencida')).toHaveClass(/\bon\b/);
    const estados = page.getByTestId('poliza-fila').getByTestId('poliza-estado');
    await expect(estados.first()).toHaveText('Vencida');
  });
});
