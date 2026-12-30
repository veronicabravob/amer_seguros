/**
 * HU-060 — Cuotas por vencer (próximos 10 días) y recordatorio de pago por WhatsApp.
 *
 * Un `test()` por criterio de `docs/hu/HU-060-recordatorio-de-cobro.md`. Cada prueba crea su propio
 * cliente sintético (con autorización de avisos y celular ficticio) y sus pólizas. Una póliza
 * Mensual que empezó hace 25 días tiene la cuota 1 en 5 días (inicio + 30, HU-033).
 */

import { expect, test, type Page } from '@playwright/test';
import { entrarComo } from '../apoyo/catalogos';
import { polizaConPlan } from '../apoyo/cobros';
import { numeroUnico } from '../apoyo/polizas';
import { enLaBaseDePruebas } from '../apoyo/sesion';

const LINK = 'https://pagos.aseguradora-e2e.example/pse';

/** Un cliente sintético con autorización de avisos y celular; devuelve su id. */
function clienteConAvisos(nombre: string, autoriza = true): number {
  const documento = String(Date.now()).slice(-9);
  return Number(
    enLaBaseDePruebas(
      [
        'from apps.clientes.models import Cliente',
        'c = Cliente.objects.create(',
        `    tipo="Empresa", tipo_documento="NIT", documento="${documento}-1",`,
        `    razon_social="${nombre}", telefono="310 555 0000", estado="Cliente",`,
        `    autoriza_datos=${autoriza ? 'True' : 'False'},`,
        ')',
        'print(c.pk)',
      ].join('\n'),
    ),
  );
}

function linkDePago(link: string) {
  enLaBaseDePruebas(
    'from apps.catalogos.models import Aseguradora;' +
      `Aseguradora.objects.filter(nit="860.026.182-5").update(link_pago="${link}")`,
  );
}

const filaDe = (page: Page, numero: string) =>
  page.getByTestId('cobro-fila').filter({ hasText: numero });

async function abrirProximos(page: Page, numero: string) {
  await page.goto('/cobros');
  await page.getByTestId('atajo-proximos').click();
  await expect(page).toHaveURL(/proximos=10/);
  await page.getByTestId('por-cobrar-buscador').fill(numero);
  const fila = filaDe(page, numero);
  await expect(fila).toHaveCount(1);
  return fila;
}

test.describe('HU-060 · Cuotas por vencer', () => {
  test.beforeAll(() => linkDePago(LINK));

  test('@regresion CA-1 y CA-3 · Próximos 10 días y registrar el pago desde la fila', async ({ page }, testInfo) => {
    const cliente = clienteConAvisos('Cliente Próximos E2E SAS');
    const cerca = numeroUnico('PRX');
    const lejos = numeroUnico('LEJ');
    polizaConPlan({ numero: cerca, inicio: -25, clienteId: cliente });
    polizaConPlan({ numero: lejos, inicio: -5, clienteId: cliente });
    await entrarComo(page, 'cobros');

    const fila = await abrirProximos(page, cerca);
    await expect(fila).toContainText('1/12');
    await page.getByTestId('por-cobrar-buscador').fill(lejos);
    await expect(page.getByTestId('por-cobrar-vacio')).toBeVisible();
    await page.screenshot({ path: testInfo.outputPath('hu-060-proximos.png'), fullPage: true });

    await page.getByTestId('por-cobrar-buscador').fill(cerca);
    await expect(fila).toHaveCount(1);
    await fila.getByTestId('btn-pagar-cuota').click();
    await page.getByTestId('pago-valor').fill('100.000');
    await page.getByTestId('btn-guardar-pago').click();
    await page.getByTestId('pago-recibo-cerrar').click();
    await expect(page.getByTestId('por-cobrar-vacio')).toBeVisible();
  });

  test('CA-2 · «Para hoy» muestra las cuotas por vencer y lleva al listado', async ({ page }) => {
    const cliente = clienteConAvisos('Cliente Tablero E2E SAS');
    polizaConPlan({ numero: numeroUnico('TAB'), inicio: -25, clienteId: cliente });
    await entrarComo(page, 'cobros');
    await page.goto('/');
    const tarjeta = page.getByTestId('para-hoy-cuotas-por-vencer');
    await expect(tarjeta).toBeVisible();
    await tarjeta.click();
    await expect(page).toHaveURL(/\/cobros\?.*proximos=10/);
  });
});

test.describe('HU-060 · Recordatorio por WhatsApp', () => {
  test.beforeAll(() => linkDePago(LINK));

  test('@regresion CA-4, CA-4b y CA-6 · Mensaje con valor, recibo y link; queda registrado', async ({ page }, testInfo) => {
    const cliente = clienteConAvisos('Cliente Recordatorio E2E SAS');
    const numero = numeroUnico('REC');
    polizaConPlan({ numero, inicio: -25, clienteId: cliente });
    await entrarComo(page, 'cobros');
    const fila = await abrirProximos(page, numero);

    await fila.getByTestId('btn-recibo').click();
    await page.getByTestId('campo-recibo').fill('R-2027-01');
    await page.getByTestId('btn-guardar-recibo').click();
    await expect(fila).toContainText('R-2027-01');

    await fila.getByTestId('btn-recordatorio').click();
    const texto = page.getByTestId('recordatorio-texto');
    await expect(texto).toContainText('Cliente Recordatorio E2E SAS');
    await expect(texto).toContainText(`póliza ${numero}`);
    await expect(texto).toContainText('Valor a pagar: $ 100.000');
    await expect(texto).toContainText('N.º de recibo: R-2027-01');
    await expect(texto).toContainText(`Puedes pagar en este link: ${LINK}`);
    await page.screenshot({ path: testInfo.outputPath('hu-060-recordatorio.png'), fullPage: true });

    const ventana = page.context().waitForEvent('page');
    await page.getByTestId('btn-enviar-whatsapp').click();
    const whatsapp = await ventana;
    expect(whatsapp.url()).toContain('573105550000');
    await whatsapp.close();
    await expect(page.getByTestId('recordatorio-registrado')).toBeVisible();

    // RN-2: el segundo envío pide confirmación.
    await fila.getByTestId('btn-recordatorio').click();
    await expect(page.getByTestId('recordatorio-enviado')).toBeVisible();
  });

  test('CA-9 y RN-1 · Sin autorización no se envía', async ({ page }) => {
    const cliente = clienteConAvisos('Cliente Sin Avisos E2E SAS', false);
    const numero = numeroUnico('SAV');
    polizaConPlan({ numero, inicio: -25, clienteId: cliente });
    await entrarComo(page, 'cobros');
    const fila = await abrirProximos(page, numero);
    await fila.getByTestId('btn-recordatorio').click();
    await expect(page.getByTestId('recordatorio-bloqueo')).toHaveText(
      'El cliente no autorizó los avisos de cobro',
    );
    await expect(page.getByTestId('btn-enviar-whatsapp')).toBeDisabled();
  });

  test('CA-8 · Un mensaje con las pólizas del cliente', async ({ page }) => {
    const cliente = clienteConAvisos('Cliente Varias E2E SAS');
    const una = numeroUnico('VA1');
    const otra = numeroUnico('VA2');
    polizaConPlan({ numero: una, inicio: -25, clienteId: cliente });
    polizaConPlan({ numero: otra, inicio: -23, clienteId: cliente });
    await entrarComo(page, 'cobros');
    const fila = await abrirProximos(page, una);
    await fila.getByTestId('btn-recordatorio-cliente').click();
    const texto = page.getByTestId('recordatorio-texto');
    await expect(texto).toContainText(`• Póliza ${una}`);
    await expect(texto).toContainText(`• Póliza ${otra}`);
    await expect(texto).toContainText('Total a pagar: $ 200.000');
  });
});

test.describe('HU-060 · Plantillas en Configuración', () => {
  test('@regresion CA-5 · Editar, validar y restaurar una plantilla', async ({ page }) => {
    await entrarComo(page, 'cobros');
    await page.goto('/configuracion/plantillas-cobro');
    const texto = page.getByTestId('plantilla-texto-recordatorio');
    await expect(texto).toBeVisible();
    await texto.fill('Hola {cliente}, paga {nada}');
    await page.getByTestId('btn-guardar-plantilla-recordatorio').click();
    await expect(page.getByTestId('error-plantilla-recordatorio')).toContainText('No existe el campo {nada}');
    await texto.fill('Hola {cliente}, tu cuota de {valor} vence el {fecha}. {link}');
    await page.getByTestId('btn-guardar-plantilla-recordatorio').click();
    await expect(page.getByTestId('btn-restaurar-plantilla-recordatorio')).toBeVisible();
    await page.getByTestId('btn-restaurar-plantilla-recordatorio').click();
    await expect(texto).toHaveValue(/Te recordamos que la cuota/);
  });
});
