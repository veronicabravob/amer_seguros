/**
 * HU-010 — Ver detalle de cliente.
 *
 * Un `test()` por cada `#### Scenario` de
 * `openspec/changes/archive/2026-11-27-hu-010-detalle-cliente/specs/clientes/spec.md`
 * (sincronizado en `openspec/specs/clientes/spec.md`).
 *
 * Las pólizas del cliente (CA-2) se registran en la base E2E con `crearPolizaEnBase` (todavía no
 * hay pantalla de alta: HU-014).
 */

import { expect, test, type Page } from '@playwright/test';
import { llamarApi } from '../apoyo/catalogos';
import { abrirClientes, cedulaNueva, listarPorApi, sufijo } from '../apoyo/clientes';
import { crearPolizaEnBase, numeroUnico } from '../apoyo/polizas';

/** Crea un cliente propio por el API (la página debe tener sesión de un rol de edición). */
async function crearCliente(page: Page, extra: Record<string, unknown> = {}) {
  const { estado, cuerpo } = await llamarApi<{ id: number; nombre: string }>(page, 'POST', '/clientes', {
    tipo: 'Persona',
    documento: cedulaNueva(),
    nombres: 'Ficha',
    apellidos: `E2E ${sufijo()}`,
    telefono: '+57 311 000 0003',
    correo: 'ficha.e2e@correo.co',
    ciudad: 'Paipa',
    ...extra,
  });
  expect(estado).toBe(201);
  return cuerpo;
}

async function idDe(page: Page, nombre: string): Promise<number> {
  const pagina = await listarPorApi(page, `?q=${encodeURIComponent(nombre)}`);
  return pagina.resultados[0].id;
}

test.describe('Requirement · Ficha del cliente', () => {
  test('@regresion CA-1 · apertura de /clientes/{id}', async ({ page }, testInfo) => {
    await abrirClientes(page);
    const id = await idDe(page, 'Andina Construcciones');

    await page.getByTestId('cliente-fila').filter({ hasText: 'Andina Construcciones SAS' }).click();

    await expect(page).toHaveURL(new RegExp(`/clientes/${id}$`));
    await expect(page.getByTestId('ficha-nombre')).toHaveText('Andina Construcciones SAS');
    await expect(page.getByTestId('ficha-tipo')).toHaveText('EMPRESA');
    await expect(page.getByTestId('ficha-documento')).toHaveText('NIT 800.451.223-2');
    await expect(page.getByTestId('ficha-telefono')).toHaveText('+57 310 200 1101');
    await expect(page.getByTestId('ficha-correo')).toHaveText('contacto@andinaconstrucciones.co');
    await expect(page.getByTestId('ficha-ciudad')).toHaveText('Duitama');
    await expect(page.getByTestId('ficha-estado')).toHaveText('Cliente');
    await page.screenshot({ path: testInfo.outputPath('hu-010-ca1-ficha.png'), fullPage: true });
  });
});

test.describe('Requirement · Pólizas del cliente', () => {
  test('@regresion CA-2 · cliente con pólizas asociadas', async ({ page }, testInfo) => {
    await abrirClientes(page);
    const cliente = await crearCliente(page);
    // Sede Tunja y asesor Carlos Rincón: la sesión del asesor de Tunja puede abrir ambas.
    const comun = { clienteId: cliente.id, sede: 'Tunja', correoAsesor: 'carlos.rincon@amerseguros.com' };
    const vencida = numeroUnico('VDA');
    const vigente = numeroUnico('VIG');
    crearPolizaEnBase({ ...comun, numero: vencida, inicio: -400, fin: -20, expedicion: -408 });
    const idVigente = crearPolizaEnBase({ ...comun, numero: vigente, inicio: -10, fin: 300 });

    await page.goto(`/clientes/${cliente.id}`);

    const filas = page.getByTestId('poliza-fila');
    await expect(filas).toHaveCount(2);
    await expect(page.getByTestId('ficha-polizas')).toHaveText('2');
    await expect(filas.first()).toContainText(vigente);
    await expect(filas.first()).toContainText('Autos/Vehículos · Vehículos livianos');
    await expect(filas.first()).toContainText('Allianz Seguros');
    await expect(filas.first()).toContainText('$ 1.190.000');
    await expect(filas.first()).toContainText('Vigente');
    await expect(filas.last()).toContainText(vencida);
    await expect(filas.last()).toContainText('Vencida');
    // Un Prospecto pasa a Cliente con su primera póliza vigente (HU-009 RN-2).
    await expect(page.getByTestId('ficha-estado')).toHaveText('Cliente');
    await page.screenshot({ path: testInfo.outputPath('hu-010-ca2-polizas.png'), fullPage: true });

    await filas.first().click();
    await expect(page).toHaveURL(new RegExp(`/polizas/${idVigente}$`));
  });
});

test.describe('Requirement · Cliente sin pólizas', () => {
  test('@regresion CA-3 · estado vacío con acción de crear póliza', async ({ page }, testInfo) => {
    await abrirClientes(page);
    const cliente = await crearCliente(page);

    await page.goto(`/clientes/${cliente.id}`);

    await expect(page.getByTestId('polizas-vacio')).toContainText('Este cliente aún no tiene pólizas');
    await expect(page.getByTestId('ficha-polizas')).toHaveText('0');
    await page.screenshot({ path: testInfo.outputPath('hu-010-ca3-sin-polizas.png'), fullPage: true });
    await page.getByTestId('btn-crear-poliza').click();
    await expect(page).toHaveURL(new RegExp(`/polizas/nueva\\?cliente=${cliente.id}$`));
  });
});

test.describe('Requirement · Preferencias de notificación', () => {
  test('@regresion CA-4 · cambio de un interruptor y recarga', async ({ page }, testInfo) => {
    await abrirClientes(page);
    const cliente = await crearCliente(page, { notif_cumpleanos: false });
    await page.goto(`/clientes/${cliente.id}`);
    const interruptor = page.getByTestId('notif-notif_cumpleanos');
    await expect(interruptor).toHaveAttribute('aria-checked', 'false');

    const [respuesta] = await Promise.all([
      page.waitForResponse((r) => r.url().endsWith(`/api/clientes/${cliente.id}/notificaciones`)),
      interruptor.click(),
    ]);
    expect(respuesta.status()).toBe(200);
    await expect(page.getByTestId('actividad-item').first()).toContainText(
      'Tarjeta de cumpleaños: No → Sí',
    );

    await page.reload();
    await expect(page.getByTestId('notif-notif_cumpleanos')).toHaveAttribute('aria-checked', 'true');
    await page.screenshot({ path: testInfo.outputPath('hu-010-ca4-preferencias.png'), fullPage: true });
  });
});

test.describe('Requirement · Actividad reciente', () => {
  test('@regresion RN-2 · más de diez eventos', async ({ page }) => {
    await abrirClientes(page);
    const cliente = await crearCliente(page);
    // 1 alta + 12 cambios de preferencia = 13 eventos.
    for (let n = 0; n < 12; n++) {
      const { estado } = await llamarApi(page, 'PATCH', `/clientes/${cliente.id}/notificaciones`, {
        notif_soat_por_vencer: n % 2 === 0,
      });
      expect(estado).toBe(200);
    }

    await page.goto(`/clientes/${cliente.id}`);

    const items = page.getByTestId('actividad-item');
    await expect(items).toHaveCount(10);
    await expect(items.first()).toContainText('SOAT / Tecnomecánica por vencer: Sí → No');
    await expect(page.getByTestId('actividad')).not.toContainText('Creó el cliente');
  });
});

test.describe('Requirement · Cliente inexistente', () => {
  test('@regresion CA-5 · identificador que no existe', async ({ page }, testInfo) => {
    await abrirClientes(page);

    await page.goto('/clientes/987654321');

    await expect(page.getByTestId('cliente-no-encontrado')).toContainText('Cliente no encontrado');
    await page.screenshot({ path: testInfo.outputPath('hu-010-ca5-no-encontrado.png'), fullPage: true });
    await page.getByTestId('link-volver-clientes').click();
    await expect(page).toHaveURL(/\/clientes$/);
    await expect(page.getByTestId('cliente-fila').first()).toBeVisible();
  });
});
