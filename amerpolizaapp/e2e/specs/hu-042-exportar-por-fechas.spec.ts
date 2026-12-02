/**
 * HU-042 — Exportar pólizas por rango de fechas con primas sin IVA y ramo principal.
 *
 * Un `test()` por cada `#### Scenario` de
 * `openspec/changes/hu-042-exportar-por-fechas/specs/exportaciones/spec.md`. Cada prueba crea su
 * propia aseguradora y sus pólizas (expedidas hace más de diez años, para no cruzarse con la
 * semilla; prima neta 1 000 000, gastos 20 000 e IVA de la prima 190 000) y filtra el listado por
 * esa aseguradora: así el archivo sólo trae sus datos.
 */

import { expect, test, type Page } from '@playwright/test';
import { crearAseguradoraPorApi, entrarComo } from '../apoyo/catalogos';
import { borrarClientesDeCiudad, sufijo } from '../apoyo/clientes';
import { descargarDesdeDialogo, hoyEnColombia, leerCsv } from '../apoyo/exportar';
import { elegirEnFiltro } from '../apoyo/filtros';
import { crearClientePorApi, numeroUnico } from '../apoyo/polizas';
import { enLaBaseDePruebas } from '../apoyo/sesion';

/** Días desde hoy (Colombia) como fecha ISO, igual que `hoy + timedelta(days=…)` en la base. */
function fechaDe(dias: number): string {
  const fecha = new Date(`${hoyEnColombia()}T00:00:00Z`);
  fecha.setUTCDate(fecha.getUTCDate() + dias);
  return fecha.toISOString().slice(0, 10);
}

/** "2015-03-01" → "01/03/2015", como lo muestra el diálogo. */
const dma = (iso: string) => iso.split('-').reverse().join('/');

// Expedidas en días consecutivos de un mes de hace más de diez años; inician dos días después.
const ANTES = -4001;
const PRIMERO = -4000;
const ULTIMO = -3990;
const DESPUES = -3989;

type Escenario = { aseguradoraId: number; numeros: Record<'antes' | 'primero' | 'ultimo' | 'despues', string> };

/**
 * Una aseguradora nueva con cuatro pólizas: una antes, dos en los bordes y una después del rango.
 * Las cuatro se registran en una sola llamada a la base (como `crearPolizaEnBase`, por
 * `registrar_alta`): cada llamada levanta Django y tarda varios segundos.
 */
async function sembrar(page: Page): Promise<Escenario> {
  const aseguradora = await crearAseguradoraPorApi(page);
  const clienteId = await crearClientePorApi(page);
  const plan = { antes: ANTES, primero: PRIMERO, ultimo: ULTIMO, despues: DESPUES };
  const numeros = Object.fromEntries(
    Object.keys(plan).map((clave) => [clave, numeroUnico(`HU042-${clave.slice(0, 3).toUpperCase()}`)]),
  ) as Escenario['numeros'];
  const altas = (Object.keys(plan) as (keyof typeof plan)[]).map((clave) => [
    'poliza = Poliza(',
    `    numero="${numeros[clave]}", aseguradora=aseguradora, ramo=ramo, cliente=cliente,`,
    '    sede=sede, asesor=asesor, riesgo="Riesgo E2E HU-042", estado="Vigente",',
    `    fecha_expedicion=hoy + timedelta(days=${plan[clave]}),`,
    `    fecha_inicio=hoy + timedelta(days=${plan[clave] + 2}),`,
    `    fecha_fin=hoy + timedelta(days=${plan[clave] + 367}),`,
    '    prima_neta=Decimal("1000000"), gastos_expedicion=Decimal("20000"),',
    '    valor_iva=Decimal("193800"), prima_total=Decimal("1190000"),',
    '    total_pagar=Decimal("1213800"), pct_iva=Decimal("19"),',
    '    pct_comision=Decimal("15"), valor_comision=Decimal("150000"),',
    ')',
    'registrar_alta(asesor, poliza)',
  ]);
  enLaBaseDePruebas(
    [
      'from datetime import timedelta',
      'from decimal import Decimal',
      'from django.utils import timezone',
      'from apps.catalogos.models import Aseguradora, Ramo',
      'from apps.clientes.models import Cliente',
      'from apps.polizas.models import Poliza',
      'from apps.polizas.services import registrar_alta',
      'from apps.sedes.models import Sede',
      'from apps.usuarios.models import Usuario',
      'hoy = timezone.localdate()',
      'asesor = Usuario.objects.get(correo="laura.gomez@amerseguros.com")',
      'sede = Sede.objects.get(nombre="Duitama")',
      `aseguradora = Aseguradora.objects.get(pk=${aseguradora.id})`,
      'ramo = Ramo.objects.get(subramo="Vehículos livianos")',
      `cliente = Cliente.objects.get(pk=${clienteId})`,
      ...altas.flat(),
      'print("ok")',
    ].join('\n'),
  );
  return { aseguradoraId: aseguradora.id, numeros };
}

async function abrirExportar(page: Page, aseguradoraId: number) {
  await page.goto(`/polizas?aseguradora=${aseguradoraId}`);
  await expect(page.getByTestId('poliza-fila')).toHaveCount(4);
  await page.getByTestId('btn-exportar').click();
  await expect(page.getByTestId('exportar-rango')).toBeVisible();
}

async function rango(page: Page, desde: string, hasta: string) {
  await page.getByTestId('exportar-desde').fill(desde);
  await page.getByTestId('exportar-hasta').fill(hasta);
}

// Crear la aseguradora, el cliente y las pólizas pasa por Django: más que el tiempo por omisión.
test.describe.configure({ timeout: 90_000 });

const columna = (encabezado: string[], filas: string[][], titulo: string) =>
  filas.map((f) => f[encabezado.indexOf(titulo)]);

test.describe('Requirement · Exportación de pólizas por rango de fechas', () => {
  test.beforeEach(async ({ page }) => {
    await entrarComo(page, 'administradora');
  });

  test('@regresion CA-1 · producción del mes', async ({ page }, testInfo) => {
    const { aseguradoraId, numeros } = await sembrar(page);
    await abrirExportar(page, aseguradoraId);
    await expect(page.getByTestId('exportar-fecha')).toHaveValue('expedicion');
    await rango(page, fechaDe(PRIMERO), fechaDe(ULTIMO));
    await expect(page.getByTestId('exportar-alcance')).toHaveText(
      `Se exportarán las pólizas del filtro actual expedidas entre el ${dma(fechaDe(PRIMERO))} y el ${dma(fechaDe(ULTIMO))}.`,
    );
    await page.screenshot({ path: testInfo.outputPath('hu-042-ca1-dialogo.png'), fullPage: true });

    const [encabezado, ...filas] = await leerCsv(await descargarDesdeDialogo(page, 'csv'));
    expect(filas.map((f) => f[0]).sort()).toEqual([numeros.primero, numeros.ultimo].sort());
    expect(columna(encabezado, filas, 'Fecha de expedición').sort()).toEqual([fechaDe(PRIMERO), fechaDe(ULTIMO)]);
  });

  test('CA-2 · rango combinado con los filtros del listado', async ({ page }) => {
    const { aseguradoraId, numeros } = await sembrar(page);
    await abrirExportar(page, aseguradoraId);
    await page.getByTestId('exportar-fecha').selectOption('inicio');
    // Por inicio (dos días después de expedidas): entran la de antes y la primera.
    await rango(page, fechaDe(ANTES + 2), fechaDe(PRIMERO + 2));
    await expect(page.getByTestId('exportar-alcance')).toContainText('con inicio de vigencia entre el');

    const [encabezado, ...filas] = await leerCsv(await descargarDesdeDialogo(page, 'csv'));
    expect(filas.map((f) => f[0]).sort()).toEqual([numeros.antes, numeros.primero].sort());
    expect(new Set(columna(encabezado, filas, 'Aseguradora')).size).toBe(1);
  });

  test('CA-3 · fecha inicial posterior a la final', async ({ page }, testInfo) => {
    const { aseguradoraId } = await sembrar(page);
    await abrirExportar(page, aseguradoraId);
    let descargas = 0;
    page.on('download', () => descargas++);

    await rango(page, fechaDe(ULTIMO), fechaDe(PRIMERO));

    await expect(page.getByTestId('exportar-desde-error')).toHaveText('La fecha inicial no puede ser posterior a la final');
    await expect(page.getByTestId('btn-descargar')).toBeDisabled();
    await page.screenshot({ path: testInfo.outputPath('hu-042-ca3-rango-invalido.png'), fullPage: true });
    expect(descargas).toBe(0);
  });

  test('CA-4 · ninguna póliza en el rango', async ({ page }) => {
    const { aseguradoraId } = await sembrar(page);
    await abrirExportar(page, aseguradoraId);
    let descargas = 0;
    page.on('download', () => descargas++);

    await rango(page, fechaDe(-30), fechaDe(0));
    await page.getByTestId('btn-descargar').click();

    await expect(page.getByTestId('exportar-aviso')).toHaveText('No hay registros para exportar');
    await expect(page.getByTestId('exportar-dialogo')).toBeVisible();
    expect(descargas).toBe(0);
  });
});

test.describe('Requirement · Cifras de la póliza en la exportación', () => {
  test('@regresion CA-6 · columnas de cifras', async ({ page }) => {
    await entrarComo(page, 'administradora');
    const { aseguradoraId } = await sembrar(page);
    await abrirExportar(page, aseguradoraId);

    const [encabezado, ...filas] = await leerCsv(await descargarDesdeDialogo(page, 'csv'));

    const cifras = [
      'Ramo principal',
      'Fecha de expedición',
      'Prima neta (antes de IVA)',
      'Gastos de expedición',
      'IVA',
      'Prima con IVA',
      'Total a pagar',
    ];
    for (const titulo of cifras) expect(encabezado).toContain(titulo);
    expect(encabezado.slice(-2)).toEqual(['% comisión', 'Comisión']);
    expect(filas).toHaveLength(4);
    for (const fila of filas) {
      const valor = (t: string) => Number(fila[encabezado.indexOf(t)]);
      expect(valor('Prima neta (antes de IVA)') + valor('IVA')).toBe(valor('Prima con IVA'));
      expect(fila[encabezado.indexOf('Ramo principal')]).toBe('Autos/Vehículos');
      // HU-055: el subramo va en su propia columna, sin el principal.
      expect(fila[encabezado.indexOf('Subramo')]).toBe('Vehículos livianos');
      expect(fila[encabezado.indexOf('Tipo de registro')]).toBe('Póliza');
    }
    expect(encabezado).not.toContain('Ramo');
  });
});

test.describe('Requirement · Nombre del archivo', () => {
  test('@regresion CA-5 · descarga con rango de fechas', async ({ page }) => {
    await entrarComo(page, 'administradora');
    const { aseguradoraId } = await sembrar(page);
    await abrirExportar(page, aseguradoraId);
    await rango(page, fechaDe(PRIMERO), fechaDe(ULTIMO));

    const descarga = await descargarDesdeDialogo(page, 'xlsx');

    expect(descarga.suggestedFilename()).toBe(`polizas-expedidas-${fechaDe(PRIMERO)}-a-${fechaDe(ULTIMO)}.xlsx`);
  });
});

test.describe('Requirement · Exportación de clientes por fecha de alta', () => {
  test('@regresion CA-8 · clientes dados de alta en un rango', async ({ page }, testInfo) => {
    await entrarComo(page, 'administradora');
    // Una ciudad inventada aísla los clientes de la prueba; se dan de alta hace más de diez años.
    const ciudad = `Ciudad HU042 ${sufijo()}`;
    const altas = { antes: ANTES, primero: PRIMERO, ultimo: ULTIMO };
    const base = String(Math.floor(Math.random() * 1e6)).padStart(6, '0');
    enLaBaseDePruebas(
      [
        'from datetime import datetime, time, timedelta',
        'from django.utils import timezone',
        'from apps.clientes.models import Cliente',
        'hoy = timezone.localdate()',
        ...Object.entries(altas).flatMap(([clave, dias], i) => [
          `c = Cliente.objects.create(tipo="Persona", tipo_documento="C.C.", documento="6${base}${i}",` +
            ` nombres="Alta ${clave}", apellidos="HU042", ciudad="${ciudad}", estado="Cliente")`,
          `Cliente.objects.filter(pk=c.pk).update(creado_en=timezone.make_aware(` +
            `datetime.combine(hoy + timedelta(days=${dias}), time(12))))`,
        ]),
        'print("ok")',
      ].join('\n'),
    );
    try {
      await page.goto('/clientes');
      await elegirEnFiltro(page, 'cliente-filtro-ciudad', [ciudad]);
      await expect(page.getByTestId('cliente-fila')).toHaveCount(3);
      await page.getByTestId('btn-exportar').click();
      await expect(page.getByTestId('exportar-fecha')).toHaveValue('alta');
      await rango(page, fechaDe(PRIMERO), fechaDe(ULTIMO));
      await expect(page.getByTestId('exportar-alcance')).toHaveText(
        `Se exportarán los clientes del filtro actual dados de alta entre el ${dma(fechaDe(PRIMERO))} y el ${dma(fechaDe(ULTIMO))}.`,
      );
      await page.screenshot({ path: testInfo.outputPath('hu-042-ca8-clientes.png'), fullPage: true });

      const descarga = await descargarDesdeDialogo(page, 'csv');

      expect(descarga.suggestedFilename()).toBe(`clientes-alta-${fechaDe(PRIMERO)}-a-${fechaDe(ULTIMO)}.csv`);
      const [encabezado, ...filas] = await leerCsv(descarga);
      expect(filas.map((f) => f[0]).sort()).toEqual(['Alta primero HU042', 'Alta ultimo HU042']);
      expect(columna(encabezado, filas, 'Fecha de alta').sort()).toEqual([fechaDe(PRIMERO), fechaDe(ULTIMO)]);
    } finally {
      borrarClientesDeCiudad(ciudad);
    }
  });
});
