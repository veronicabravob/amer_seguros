/**
 * HU-054 — La prima del anexo es un valor adicional y cuenta en la producción del mes.
 * HU-055 — Ramo principal y subramo en columnas separadas en la exportación.
 *
 * Un `test()` por cada `#### Scenario` nuevo o cambiado de
 * `openspec/changes/archive/2026-12-02-hu-054-anexo-prima-adicional/specs/` y de
 * `…-hu-055-ramo-subramo-exportacion/specs/`. Cada prueba crea sus propias pólizas (datos
 * sintéticos), así no depende del orden ni de las sembradas.
 */

import { expect, test, type Page } from '@playwright/test';
import { crearAseguradoraPorApi, entrarComo, llamarApi } from '../apoyo/catalogos';
import { abrirCartera, fechaCartera, polizaConPlan } from '../apoyo/cobros';
import { abrirPestana, detallePorApi, emitirPolizaPropia, masDias, valor } from '../apoyo/expediente';
import { descargarDesdeDialogo, hoyEnColombia, leerCsv } from '../apoyo/exportar';
import { crearPolizaEnBase, numeroUnico } from '../apoyo/polizas';
import { enLaBaseDePruebas } from '../apoyo/sesion';
import { clienteDeLaSemilla, crearAsesorEnBase, entrarCon, resumenPorApi } from '../apoyo/tablero';

type MotivoApi = { id: number; nombre: string };
type AnexoApi = {
  numero: number;
  tipo_movimiento: string | null;
  prima_neta: string | null;
  valor_iva: string;
  prima_total: string;
  anterior: Record<string, string> | null;
};

// Las pólizas y los anexos se crean pasando por Django: más que el tiempo por omisión.
test.describe.configure({ timeout: 90_000 });

async function motivoDeAnexo(page: Page): Promise<MotivoApi> {
  const { cuerpo } = await llamarApi<MotivoApi[]>(page, 'GET', '/parametros/motivos?accion=anexo&activo=true');
  return cuerpo.find((m) => m.nombre === 'Cambio valor asegurado') ?? cuerpo[0];
}

async function anexoPorApi(page: Page, polizaId: number, datos: Record<string, unknown>) {
  const motivo = await motivoDeAnexo(page);
  return llamarApi<AnexoApi & { campo?: string; mensaje?: string }>(page, 'POST', `/polizas/${polizaId}/anexos`, {
    motivo_id: motivo.id,
    fecha_expedicion: masDias(0),
    fecha_inicio: masDias(0),
    descripcion: 'Anexo E2E HU-054',
    ...datos,
  });
}

async function abrirAnexos(page: Page, id: number) {
  await page.goto(`/polizas/${id}`);
  await expect(page.getByTestId('poliza-numero')).toBeVisible();
  await abrirPestana(page, 'anexos');
}

async function abrirDialogoAnexo(page: Page, descripcion: string) {
  await page.getByTestId('btn-crear-anexo').click();
  await expect(page.getByTestId('anexo-motivo').locator('option', { hasText: 'Cambio valor asegurado' })).toHaveCount(1);
  await page.getByTestId('anexo-motivo').selectOption({ label: 'Cambio valor asegurado' });
  await page.getByTestId('anexo-descripcion').fill(descripcion);
}

/** Primer día del mes en curso (Colombia), en ISO. */
const primeroDelMes = () => `${hoyEnColombia().slice(0, 8)}01`;

/** Días desde hoy (Colombia) en ISO. */
function fechaDe(dias: number): string {
  const fecha = new Date(`${hoyEnColombia()}T00:00:00Z`);
  fecha.setUTCDate(fecha.getUTCDate() + dias);
  return fecha.toISOString().slice(0, 10);
}

test.describe('Requirement · Anexo que modifica valores', () => {
  test('@regresion Cambio de prima o valor asegurado', async ({ page }, testInfo) => {
    await entrarComo(page, 'tecnico');
    // El ejemplo de AMER: la póliza inicial vale 50.000 y el anexo 380.000.
    const poliza = await emitirPolizaPropia(page, { prima_neta: '50000' });
    await abrirAnexos(page, poliza.id);

    await abrirDialogoAnexo(page, 'Inclusión de un vehículo');
    await page.getByTestId('anexo-prima').fill('380.000');
    await expect(page.getByTestId('anexo-vista-previa')).toContainText('Total +$');
    await page.getByTestId('anexo-valor-asegurado').fill('80.000.000');
    await page.screenshot({ path: testInfo.outputPath('hu-054-dialogo.png'), fullPage: true });
    await page.getByTestId('btn-guardar-anexo').click();

    const fila = page.getByTestId('anexo-fila');
    await expect(fila).toHaveCount(1);
    await expect(fila.getByTestId('anexo-prima-fila')).toContainText('Cobro adicional+$ 380.000');
    await expect(fila.getByTestId('anexo-expedicion')).not.toHaveText('—');
    await expect(fila.getByTestId('anexo-valores')).toContainText('Valor asegurado: $ 50.000.000 → $ 80.000.000');

    await abrirPestana(page, 'resumen');
    await expect(page.getByTestId('poliza-prima-inicial')).toContainText('$ 50.000');
    await expect(page.getByTestId('poliza-prima-anexos')).toContainText('+$ 380.000');
    await expect(page.getByTestId('poliza-prima-neta')).toContainText('Prima total$ 430.000');
    await expect(page.getByTestId('poliza-valor-asegurado')).toContainText('$ 80.000.000');
    await page.screenshot({ path: testInfo.outputPath('hu-054-resumen.png'), fullPage: true });

    await abrirPestana(page, 'actividad');
    await expect(page.getByTestId('actividad-item').first()).toContainText('Registró el anexo N.º 1');
  });
});

test.describe('Requirement · Fecha fuera de la vigencia', () => {
  test('@regresion Fecha anterior al inicio o posterior al fin', async ({ page }, testInfo) => {
    await entrarComo(page, 'tecnico');
    const poliza = await emitirPolizaPropia(page); // vigencia de hoy − 30 a hoy + 300
    await abrirAnexos(page, poliza.id);
    await abrirDialogoAnexo(page, 'Fechas no válidas');

    await page.getByTestId('anexo-fecha-expedicion').fill(masDias(-31));
    await page.getByTestId('anexo-fecha-inicio').fill(masDias(-31));
    await page.getByTestId('btn-guardar-anexo').click();
    await expect(page.getByTestId('anexo-fecha-inicio-error')).toContainText('debe estar dentro de la vigencia');

    await page.screenshot({ path: testInfo.outputPath('hu-054-fechas.png'), fullPage: true });
    expect((await detallePorApi(page, poliza.id)).contadores.anexos).toBe(0);

    // HU-051 (ajuste 06-dic): la expedición puede ser posterior al inicio del anexo.
    await page.getByTestId('anexo-fecha-inicio').fill(masDias(0));
    await page.getByTestId('anexo-fecha-expedicion').fill(masDias(1));
    await page.getByTestId('btn-guardar-anexo').click();
    await expect(page.getByTestId('anexo-fila')).toHaveCount(1);
    expect((await detallePorApi(page, poliza.id)).contadores.anexos).toBe(1);
  });
});

test.describe('Requirement · Devolución en el anexo', () => {
  test('@regresion Retiro con devolución de prima', async ({ page }, testInfo) => {
    await entrarComo(page, 'tecnico');
    const poliza = await emitirPolizaPropia(page); // prima neta 1.000.000
    await abrirAnexos(page, poliza.id);

    await abrirDialogoAnexo(page, 'Retiro de un asegurado');
    await page.getByTestId('anexo-tipo').selectOption('devolucion');
    await page.getByTestId('anexo-prima').fill('100.000');
    await expect(page.getByTestId('anexo-vista-previa')).toContainText('Total −$');
    await page.getByTestId('btn-guardar-anexo').click();

    const fila = page.getByTestId('anexo-fila');
    await expect(fila.getByTestId('anexo-prima-fila')).toContainText('Devolución−$ 100.000');
    await abrirPestana(page, 'resumen');
    await expect(page.getByTestId('poliza-prima-anexos')).toContainText('−$ 100.000');
    await expect(page.getByTestId('poliza-prima-neta')).toContainText('Prima total$ 900.000');
    await page.screenshot({ path: testInfo.outputPath('hu-054-devolucion.png'), fullPage: true });

    const excesiva = await anexoPorApi(page, poliza.id, { tipo_movimiento: 'devolucion', prima_neta: '900000' });
    expect(excesiva.estado).toBe(422);
    expect(excesiva.cuerpo.campo).toBe('prima_neta');
  });
});

test.describe('Requirement · Nueva liquidación por anexo', () => {
  test('@regresion Anexo que sube la prima neta', async ({ page }) => {
    await entrarComo(page, 'tecnico');
    const poliza = await emitirPolizaPropia(page, { pct_iva: '19', gastos_expedicion: '0' });

    const { estado, cuerpo } = await anexoPorApi(page, poliza.id, { prima_neta: '200000' });

    expect(estado, JSON.stringify(cuerpo)).toBe(201);
    expect([valor(cuerpo.prima_neta), valor(cuerpo.valor_iva), valor(cuerpo.prima_total)]).toEqual([
      200_000, 38_000, 238_000,
    ]);
    expect(valor(cuerpo.anterior?.prima_neta)).toBe(1_000_000);
    const nuevo = await detallePorApi(page, poliza.id);
    expect(valor(nuevo.liquidacion.prima_neta)).toBe(1_200_000);
    expect(valor(nuevo.liquidacion.valor_iva)).toBe(228_000);
    expect(valor(nuevo.liquidacion.prima_total)).toBe(1_428_000);
  });
});

test.describe('Requirement · Regeneración sin tocar lo pagado', () => {
  test('@regresion Anexo sobre una póliza ya pagada', async ({ page }, testInfo) => {
    const id = polizaConPlan({ numero: numeroUnico('PAG'), periodicidad: 'Unica', total: 1_000_000, inicio: -5, fin: 360 });
    await entrarComo(page, 'administradora');
    const pago = await llamarApi(page, 'POST', `/polizas/${id}/pagos`, {
      recibido_por: 'amer',
      medio: 'transferencia',
      fecha: masDias(0),
      valor: '1000000',
    });
    expect(pago.estado, JSON.stringify(pago.cuerpo)).toBe(201);

    const anexo = await anexoPorApi(page, id, { prima_neta: '380000' });
    expect(anexo.estado, JSON.stringify(anexo.cuerpo)).toBe(201);

    await abrirCartera(page, id);
    const filas = page.getByTestId('cuota-fila');
    await expect(filas).toHaveCount(2);
    await expect(filas.first().getByTestId('cuota-estado')).toHaveText('Pagada');
    await expect(filas.last()).toContainText(fechaCartera(30));
    await expect(filas.last()).toContainText(`$ ${Math.round(Number(anexo.cuerpo.prima_total)).toLocaleString('es-CO')}`);
    await expect(filas.last().getByTestId('cuota-estado')).toHaveText('Pendiente');
    await page.screenshot({ path: testInfo.outputPath('hu-054-cartera.png'), fullPage: true });
  });
});

test.describe('Requirement · Indicadores calculados', () => {
  test('@regresion Anexo expedido este mes sobre una póliza de otro mes', async ({ browser, page }, testInfo) => {
    // Un asesor nuevo: su cartera sólo tiene esta póliza, expedida hace unos cinco meses.
    const correo = crearAsesorEnBase();
    const id = crearPolizaEnBase({
      numero: numeroUnico('MES'),
      clienteId: clienteDeLaSemilla(),
      correoAsesor: correo,
      inicio: -150,
      fin: 215,
      expedicion: -150,
    });
    await entrarCon(page, correo);
    const antes = await resumenPorApi(page);
    expect(valor(antes.indicadores.primas_mes.valor)).toBe(0);

    // HU-049: el asesor comercial sólo consulta; el anexo lo registra la administradora.
    const contexto = await browser.newContext();
    const admin = await contexto.newPage();
    await entrarComo(admin, 'administradora');
    const anexo = await anexoPorApi(admin, id, { prima_neta: '380000' });
    expect(anexo.estado, JSON.stringify(anexo.cuerpo)).toBe(201);
    await contexto.close();

    const despues = await resumenPorApi(page);
    expect(valor(despues.indicadores.primas_mes.valor)).toBe(valor(anexo.cuerpo.prima_total));
    expect(despues.indicadores.primas_mes.polizas).toBe(0);
    const mesPoliza = fechaDe(-150).slice(0, 7);
    const serie = despues.produccion.serie;
    expect(valor(serie.find((m) => m.mes === mesPoliza)?.prima)).toBe(1_190_000);
    expect(valor(serie.find((m) => m.actual)?.prima)).toBe(valor(anexo.cuerpo.prima_total));
    await page.goto('/dashboard');
    await page.screenshot({ path: testInfo.outputPath('hu-054-tablero.png'), fullPage: true });
  });
});

test.describe('Requirement · Anexos en la exportación de pólizas', () => {
  test('@regresion Producción del mes con un anexo', async ({ page }, testInfo) => {
    await entrarComo(page, 'administradora');
    const aseguradora = await crearAseguradoraPorApi(page);
    const id = crearPolizaEnBase({
      numero: numeroUnico('EXP54'),
      clienteId: clienteDeLaSemilla(),
      aseguradoraId: aseguradora.id,
      inicio: -60,
      fin: 300,
      expedicion: -60,
    });
    const anexo = await anexoPorApi(page, id, { prima_neta: '380000' });
    expect(anexo.estado, JSON.stringify(anexo.cuerpo)).toBe(201);

    async function exportar(desde: string, hasta: string) {
      await page.goto(`/polizas?aseguradora=${aseguradora.id}`);
      await expect(page.getByTestId('poliza-fila')).toHaveCount(1);
      await page.getByTestId('btn-exportar').click();
      await expect(page.getByTestId('exportar-rango')).toBeVisible();
      await page.getByTestId('exportar-desde').fill(desde);
      await page.getByTestId('exportar-hasta').fill(hasta);
      const [encabezado, ...filas] = await leerCsv(await descargarDesdeDialogo(page, 'csv'));
      return filas.map((f) => Object.fromEntries(encabezado.map((t, i) => [t, f[i]])));
    }

    const delMes = await exportar(primeroDelMes(), hoyEnColombia());
    expect(delMes).toHaveLength(1);
    expect(delMes[0]['Tipo de registro']).toBe('Anexo 1');
    expect(delMes[0]['Motivo del anexo']).toBe('Cambio valor asegurado');
    expect(delMes[0]['Fecha de expedición']).toBe(hoyEnColombia());
    expect(Number(delMes[0]['Prima neta (antes de IVA)'])).toBe(380_000);
    expect(Number(delMes[0]['Prima con IVA'])).toBe(Number(anexo.cuerpo.prima_total));
    await page.screenshot({ path: testInfo.outputPath('hu-054-exportar.png'), fullPage: true });

    const deLaPoliza = await exportar(fechaDe(-60), fechaDe(-60));
    expect(deLaPoliza).toHaveLength(1);
    expect(deLaPoliza[0]['Tipo de registro']).toBe('Póliza');
    expect(Number(deLaPoliza[0]['Prima neta (antes de IVA)'])).toBe(1_000_000);
    expect(Number(deLaPoliza[0]['Prima con IVA'])).toBe(1_190_000);
  });
});

test.describe('Requirement · Devolución de prima a prorrata', () => {
  test('@regresion Póliza con un anexo', async ({ page }, testInfo) => {
    await entrarComo(page);
    // Vigencia de 330 días que empezó hace 30; el anexo empezó hace 10 (310 días hasta el fin).
    const poliza = await emitirPolizaPropia(page);
    const anexo = await anexoPorApi(page, poliza.id, {
      prima_neta: '310000',
      fecha_inicio: masDias(-10),
      fecha_expedicion: masDias(-10),
    });
    expect(anexo.estado, JSON.stringify(anexo.cuerpo)).toBe(201);

    const { cuerpo: propuesta } = await llamarApi<{ prima_neta_no_causada: string; total_devolver: string }>(
      page,
      'GET',
      `/polizas/${poliza.id}/cancelacion/propuesta?fecha=${masDias(0)}`,
    );
    // Inicial: 1.000.000 × 300/330; anexo: 310.000 × 300/310 = 300.000.
    const esperada = Math.round((1_000_000 * 300) / 330 + 300_000);
    expect(Math.round(Number(propuesta.prima_neta_no_causada))).toBe(esperada);

    await page.goto(`/polizas/${poliza.id}`);
    await page.getByTestId('btn-cancelar-poliza').click();
    await expect(page.getByTestId('devolucion-total')).toHaveText(
      `$ ${Math.round(Number(propuesta.total_devolver)).toLocaleString('es-CO')}`,
    );
    await page.screenshot({ path: testInfo.outputPath('hu-054-cancelacion.png'), fullPage: true });
  });
});

test.describe('HU-055 · Requirement · Cifras de la póliza en la exportación', () => {
  test('@regresion Ramo principal y subramo separados', async ({ page }) => {
    await entrarComo(page, 'administradora');
    const aseguradora = await crearAseguradoraPorApi(page);
    const clienteId = clienteDeLaSemilla();
    const livianos = numeroUnico('LIV');
    const cumplimiento = numeroUnico('CUM');
    enLaBaseDePruebas(
      [
        'from decimal import Decimal',
        'from datetime import timedelta',
        'from django.utils import timezone',
        'from apps.catalogos.models import Aseguradora, Ramo',
        'from apps.clientes.models import Cliente',
        'from apps.polizas.models import Poliza',
        'from apps.polizas.services import registrar_alta',
        'from apps.sedes.models import Sede',
        'from apps.usuarios.models import Usuario',
        'hoy = timezone.localdate()',
        'asesor = Usuario.objects.get(correo="laura.gomez@amerseguros.com")',
        ...[
          [livianos, 'Ramo.objects.get(subramo="Vehículos livianos")'],
          [cumplimiento, 'Ramo.objects.get(subramo="Cumplimiento", ramo_principal__nombre="Cumplimiento")'],
        ].flatMap(([numero, ramo]) => [
          'registrar_alta(asesor, Poliza(',
          `    numero="${numero}", aseguradora=Aseguradora.objects.get(pk=${aseguradora.id}), ramo=${ramo},`,
          `    cliente=Cliente.objects.get(pk=${clienteId}), sede=Sede.objects.get(nombre="Duitama"), asesor=asesor,`,
          '    fecha_inicio=hoy, fecha_fin=hoy + timedelta(days=365), estado="Vigente", riesgo="Riesgo E2E",',
          '    prima_neta=Decimal("1000000"), prima_total=Decimal("1000000"), total_pagar=Decimal("1000000"),',
          '))',
        ]),
        'print("ok")',
      ].join('\n'),
    );

    await page.goto(`/polizas?aseguradora=${aseguradora.id}`);
    await expect(page.getByTestId('poliza-fila')).toHaveCount(2);
    await page.getByTestId('btn-exportar').click();
    const [encabezado, ...filas] = await leerCsv(await descargarDesdeDialogo(page, 'csv'));

    expect(encabezado).toContain('Subramo');
    expect(encabezado).not.toContain('Ramo');
    const porNumero = Object.fromEntries(filas.map((f) => [f[encabezado.indexOf('Nº de póliza')], f]));
    const ramos = (numero: string) => [
      porNumero[numero][encabezado.indexOf('Ramo principal')],
      porNumero[numero][encabezado.indexOf('Subramo')],
    ];
    expect(ramos(livianos)).toEqual(['Autos/Vehículos', 'Vehículos livianos']);
    expect(ramos(cumplimiento)).toEqual(['Cumplimiento', 'Cumplimiento']);
  });
});
