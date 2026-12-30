/**
 * HU-033 — Cuotas y cartera de la póliza; Cobros → Por cobrar.
 *
 * Un `test()` por cada `#### Scenario` de
 * `openspec/changes/archive/2026-11-29-hu-033-cuotas-cartera/specs/{cartera-cuotas,cobros-por-cobrar}/spec.md` y de
 * los escenarios nuevos de `bitacora-cobro` y `notificaciones-cliente` (los modificados de
 * `bitacora-cobro`, `navegacion` y `control-acceso` siguen en las pruebas de HU-029, HU-002 y
 * HU-020). Cada prueba registra sus propias pólizas sintéticas.
 */

import { expect, test, type Page } from '@playwright/test';
import { crearAseguradoraPorApi, entrarComo, llamarApi } from '../apoyo/catalogos';
import { abrirCartera, comandoE2E, fechaCartera, polizaConPlan } from '../apoyo/cobros';
import { masDias } from '../apoyo/expediente';
import { clienteNotificable, estadoDeAvisos } from '../apoyo/notificaciones';
import { crearPolizaEnBase, numeroUnico } from '../apoyo/polizas';
import { enLaBaseDePruebas } from '../apoyo/sesion';
import { crearAsesorEnBase, entrarCon, resumenPorApi } from '../apoyo/tablero';
import { elegirEnFiltro } from '../apoyo/filtros';

type Cuota = { id: number; etiqueta: string; valor: string; pagado: string; saldo: string; estado: string };
type Cartera = { cuotas: Cuota[]; total_pagar: string; saldo: string; estado: string };

const filasCuota = (page: Page) => page.getByTestId('cuota-fila');

async function cartera(page: Page, id: number): Promise<Cartera> {
  const { estado, cuerpo } = await llamarApi<Cartera>(page, 'GET', `/polizas/${id}/cobros`);
  expect(estado).toBe(200);
  return cuerpo;
}

async function pagar(page: Page, id: number, datos: Record<string, unknown>) {
  const { estado, cuerpo } = await llamarApi(page, 'POST', `/polizas/${id}/pagos`, {
    recibido_por: 'amer',
    medio: 'transferencia',
    fecha: masDias(0),
    ...datos,
  });
  expect(estado, JSON.stringify(cuerpo)).toBe(201);
}

test.describe('Requirement · Periodicidad de pago', () => {
  test('@regresion Emisión con periodicidad mensual', async ({ page }, testInfo) => {
    await entrarComo(page, 'administradora');
    const origen = (await llamarApi<{ resultados: { id: number }[] }>(page, 'GET', '/polizas?q=994-0024-14')).cuerpo
      .resultados[0].id;
    const { cuerpo: config } = await llamarApi<{ ramo_id: number; aseguradora_id: number; cliente_id: number }>(
      page,
      'GET',
      `/polizas/${origen}`,
    );
    const { estado, cuerpo } = await llamarApi<{ id: number }>(page, 'POST', '/polizas', {
      numero: numeroUnico('MEN'),
      cliente_id: config.cliente_id,
      aseguradora_id: config.aseguradora_id,
      ramo_id: config.ramo_id,
      fecha_inicio: masDias(0),
      fecha_expedicion: masDias(0), // HU-051: obligatoria
      fecha_fin: masDias(365),
      riesgo: 'Contrato mensual',
      prima_neta: '1000000',
      periodicidad: 'Mensual',
    });
    expect(estado, JSON.stringify(cuerpo)).toBe(201);

    await page.goto(`/polizas/${cuerpo.id}`);
    await expect(page.getByTestId('poliza-dato-periodicidad')).toHaveText('Mensual');
    await expect(page.getByTestId('poliza-dato-forma-pago')).toHaveText('Fraccionado');
    await page.getByTestId('tab-cobros').click();
    await expect(filasCuota(page)).toHaveCount(12);
    await page.screenshot({ path: testInfo.outputPath('hu-033-emision-mensual.png'), fullPage: true });
  });
});

test.describe('Requirement · Generación del plan de cuotas', () => {
  test('@regresion Total que no se divide exacto', async ({ page }, testInfo) => {
    const id = polizaConPlan({ numero: numeroUnico('TRI'), periodicidad: 'Trimestral', total: 1_000_001 });
    await entrarComo(page, 'cobros');
    await abrirCartera(page, id);

    const filas = filasCuota(page);
    await expect(filas).toHaveCount(4);
    await expect(filas.getByTestId('cuota-numero')).toHaveText(['1/4', '2/4', '3/4', '4/4']);
    const { cuotas } = await cartera(page, id);
    expect(cuotas.map((c) => Number(c.valor))).toEqual([250_000, 250_000, 250_000, 250_001]);
    await expect(filas.first()).toContainText('$ 250.000');
    await expect(filas.last()).toContainText('$ 250.001');
    await expect(filas.first()).toContainText(fechaCartera(30));
    await expect(page.getByTestId('cartera-totales')).toContainText('$ 1.000.001');
    await page.screenshot({ path: testInfo.outputPath('hu-033-plan-trimestral.png'), fullPage: true });
  });
});

test.describe('Requirement · Regeneración sin tocar lo pagado', () => {
  test('@regresion Anexo que sube el total con una cuota pagada', async ({ page }, testInfo) => {
    const id = polizaConPlan({ numero: numeroUnico('ANX'), periodicidad: 'Mensual', total: 1_200_000, inicio: -5, fin: 360 });
    await entrarComo(page, 'cobros');
    await pagar(page, id, { valor: '100000' });
    const antes = (await cartera(page, id)).cuotas[0];
    await page.context().clearCookies();

    await entrarComo(page, 'administradora');
    const { cuerpo: motivos } = await llamarApi<{ id: number; anexo: boolean }[]>(page, 'GET', '/parametros/motivos?activo=true');
    const motivo = motivos.find((m) => m.anexo);
    expect(motivo).toBeTruthy();
    const anexo = await llamarApi(page, 'POST', `/polizas/${id}/anexos`, {
      motivo_id: motivo?.id,
      fecha: masDias(0),
      fecha_expedicion: masDias(0),
      descripcion: 'Aumento del valor asegurado',
      prima_neta: '2000000',
    });
    expect(anexo.estado, JSON.stringify(anexo.cuerpo)).toBe(201);

    const despues = await cartera(page, id);
    expect(despues.cuotas[0]).toMatchObject({ id: antes.id, valor: antes.valor, pagado: antes.valor, estado: 'Pagada' });
    const suma = despues.cuotas.reduce((t, c) => t + Number(c.valor), 0);
    expect(suma).toBeCloseTo(Number(despues.total_pagar), 2);
    await abrirCartera(page, id);
    await expect(filasCuota(page).first().getByTestId('cuota-estado')).toHaveText('Pagada');
    await expect(page.getByTestId('cartera-totales')).toContainText(`$ ${Math.round(Number(despues.total_pagar)).toLocaleString('es-CO')}`);
    await page.screenshot({ path: testInfo.outputPath('hu-033-anexo-regenera.png'), fullPage: true });
  });
});

test.describe('Requirement · Estado de la cuota', () => {
  test('@regresion Cuota vencida con abono', async ({ page }, testInfo) => {
    // Mensual que empezó hace 40 días: la cuota 1 venció hace 10.
    const id = polizaConPlan({ numero: numeroUnico('MORA'), periodicidad: 'Mensual', total: 1_200_000, inicio: -40, fin: 325 });
    await entrarComo(page, 'cobros');
    const primera = (await cartera(page, id)).cuotas[0];
    await pagar(page, id, { valor: '30000' });

    await abrirCartera(page, id);
    const fila = filasCuota(page).first();
    await expect(fila.getByTestId('cuota-estado')).toHaveText('Vencida · 10 días');
    await expect(fila.getByTestId('cuota-pagado')).toHaveText('$ 30.000');
    await expect(fila.getByTestId('cuota-saldo')).toHaveText(`$ ${(Number(primera.valor) - 30_000).toLocaleString('es-CO')}`);
    await page.screenshot({ path: testInfo.outputPath('hu-033-cuota-vencida.png'), fullPage: true });
  });
});

test.describe('Requirement · Pago aplicado a cuotas', () => {
  test('@regresion Pago que cubre una cuota y abona la siguiente', async ({ page }, testInfo) => {
    const id = polizaConPlan({ numero: numeroUnico('PAG'), periodicidad: 'Mensual', total: 1_200_000 });
    await entrarComo(page, 'cobros');
    await abrirCartera(page, id);

    await page.getByTestId('btn-registrar-pago').click();
    await expect(page.getByTestId('pago-recibido-por')).toHaveValue('amer');
    await expect(page.getByTestId('pago-medio')).toHaveValue('transferencia');
    await page.getByTestId('pago-valor').fill('150.000');
    await page.getByTestId('pago-referencia').fill('TRX-033');
    await page.screenshot({ path: testInfo.outputPath('hu-033-modal-pago.png'), fullPage: true });
    await page.getByTestId('btn-guardar-pago').click();
    await expect(page.getByTestId('btn-guardar-pago')).toHaveCount(0);
    // HU-034: el pago recibido por AMER emite su recibo; se cierra la confirmación.
    await page.getByTestId('pago-recibo-cerrar').click();

    const filas = filasCuota(page);
    await expect(filas.nth(0).getByTestId('cuota-estado')).toHaveText('Pagada');
    await expect(filas.nth(1).getByTestId('cuota-estado')).toHaveText('Parcial');
    await expect(filas.nth(1).getByTestId('cuota-pagado')).toHaveText('$ 50.000');
    const entrada = page.getByTestId('cobro-entrada').first();
    await expect(entrada).toContainText('Pago de $ 150.000');
    await expect(entrada).toContainText('Recibió AMER · Transferencia');
    await expect(entrada).toContainText('Cuotas 1 y 2');
    await page.screenshot({ path: testInfo.outputPath('hu-033-pago-aplicado.png'), fullPage: true });

    // Directo a la aseguradora y a una cuota elegida.
    await page.getByTestId('btn-registrar-pago').click();
    await page.getByTestId('pago-valor').fill('100.000');
    await page.getByTestId('pago-recibido-por').selectOption('aseguradora');
    await page.getByTestId('pago-medio').selectOption('link_aseguradora');
    const quinta = (await cartera(page, id)).cuotas[4];
    await expect(page.getByTestId('pago-cuota').locator('option', { hasText: 'Cuota 5/12' })).toHaveCount(1);
    await page.getByTestId('pago-cuota').selectOption(String(quinta.id));
    await page.getByTestId('btn-guardar-pago').click();
    await expect(filas.nth(4).getByTestId('cuota-estado')).toHaveText('Pagada');
    await expect(page.getByTestId('cobro-entrada').first()).toContainText('Recibió Aseguradora directo · Link de pago de la aseguradora');
  });
});

test.describe('Requirement · Cartera en el detalle de la póliza', () => {
  test('@regresion Consulta de la cartera', async ({ page }, testInfo) => {
    const id = polizaConPlan({ numero: numeroUnico('CAR'), periodicidad: 'Mensual', total: 1_200_000 });
    await entrarComo(page, 'asesor');
    await abrirCartera(page, id);

    const filas = filasCuota(page);
    await expect(filas).toHaveCount(12);
    await expect(filas.first().getByTestId('cuota-numero')).toHaveText('1/12');
    await expect(filas.last().getByTestId('cuota-numero')).toHaveText('12/12');
    await expect(filas.first()).toContainText('$ 100.000');
    await expect(filas.first().getByTestId('cuota-estado')).toHaveText('Pendiente');
    await expect(page.getByTestId('cartera-totales')).toContainText('$ 1.200.000');
    await expect(page.getByTestId('cartera-plan-texto')).toContainText('Mensual'); // HU-059: «Plan de pago: …»
    await expect(page.getByTestId('cobros-solo-lectura')).toBeVisible();
    await page.screenshot({ path: testInfo.outputPath('hu-033-cartera.png'), fullPage: true });
  });
});

test.describe('Requirement · Importación y completado de la cartera', () => {
  test('@regresion Base importada antes de HU-033', async ({ page }) => {
    // Corre varios comandos de Django (`uv run`, 5–7 s cada uno en Windows): con la máquina
    // cargada pasan de los 30 s por omisión.
    test.setTimeout(120_000);
    const numeroPoliza = numeroUnico('IMP');
    const id = polizaConPlan({ numero: numeroPoliza, periodicidad: '', conPlan: false, inicio: 0, fin: 365 });
    enLaBaseDePruebas(
      [
        'from apps.importacion.models import RegistroImportado',
        `RegistroImportado.objects.create(fuente="polizas", identificador="${numeroPoliza}",`,
        `    entidad="polizas.Poliza", objeto_id=${id}, archivo="polizas.xlsx", hoja="Polizas", fila=2,`,
        '    datos={"PERIODICIDAD DEL PAGO": "Trimestral", "ESTADO CARTERA": "Sin pagos Asignados"})',
        'print("ok")',
      ].join('\n'),
    );

    const simulacion = comandoE2E(['generar_cuotas']);
    expect(simulacion).toContain('SIMULACIÓN');
    expect(enLaBaseDePruebas(`from apps.polizas.models import Cuota; print(Cuota.objects.filter(poliza_id=${id}).count())`)).toBe('0');

    const aplicada = comandoE2E(['generar_cuotas', '--aplicar']);
    expect(aplicada).toContain('APLICADA');
    expect(aplicada).toMatch(/periodicidad tomada de origen: \d+/);

    await entrarComo(page, 'cobros');
    const despues = await cartera(page, id);
    expect(despues.cuotas.map((c) => [c.etiqueta, c.estado, c.pagado])).toEqual([
      ['1/4', 'Pendiente', '0.00'],
      ['2/4', 'Pendiente', '0.00'],
      ['3/4', 'Pendiente', '0.00'],
      ['4/4', 'Pendiente', '0.00'],
    ]);

    // Una segunda corrida no cambia nada.
    comandoE2E(['generar_cuotas', '--aplicar']);
    expect((await cartera(page, id)).cuotas.map((c) => c.id)).toEqual(despues.cuotas.map((c) => c.id));
  });
});

test.describe('Requirement · Listado de cuotas por cobrar', () => {
  test('@regresion Apertura de Por cobrar', async ({ page }, testInfo) => {
    await page.setViewportSize({ width: 1280, height: 800 });
    polizaConPlan({ numero: numeroUnico('LST'), periodicidad: 'Mensual', inicio: -70, fin: 295 });
    await entrarComo(page, 'cobros');

    await page.getByTestId('menu-cobros').click();
    await expect(page).toHaveURL(/\/cobros$/);
    await expect(page.getByRole('heading', { level: 1, name: 'Cobros' })).toBeVisible();
    const filas = page.getByTestId('cobro-fila');
    await expect(filas.first()).toBeVisible();
    await expect(page.getByTestId('por-cobrar-resumen')).toContainText('cuotas por cobrar');
    await expect(page.getByTestId('por-cobrar-saldo')).toBeVisible();
    // Ordenadas por vencimiento.
    const { cuerpo } = await llamarApi<{ resultados: { fecha_vencimiento: string }[] }>(page, 'GET', '/cobros/por-cobrar');
    const fechas = cuerpo.resultados.map((r) => r.fecha_vencimiento);
    expect(fechas).toEqual([...fechas].sort());
    // Sin desplazamiento horizontal a 1280 px.
    const desborda = await page.evaluate(() => {
      const contenedor = document.querySelector('table')?.parentElement;
      const raiz = document.documentElement;
      return raiz.scrollWidth > raiz.clientWidth || (contenedor ? contenedor.scrollWidth > contenedor.clientWidth : true);
    });
    expect(desborda).toBe(false);
    await page.screenshot({ path: testInfo.outputPath('hu-033-por-cobrar.png'), fullPage: true });

    const polizaNumero = await filas.first().getByTestId('cobro-poliza').textContent();
    await filas.first().getByTestId('cobro-cliente').click();
    await expect(page).toHaveURL(/\/polizas\/\d+\?tab=cobros$/);
    await expect(page.getByTestId('poliza-numero')).toHaveText(polizaNumero ?? '');
    await expect(page.getByTestId('cartera')).toBeVisible();
  });
});

test.describe('Requirement · Búsqueda y filtros', () => {
  test('@regresion Cuotas vencidas de una aseguradora', async ({ page }, testInfo) => {
    await entrarComo(page, 'administradora');
    const aseguradora = await crearAseguradoraPorApi(page);
    // Una con 2 cuotas vencidas (Mensual, empezó hace 70 días) y otra al día.
    const vencida = polizaConPlan({ numero: numeroUnico('VAS'), periodicidad: 'Mensual', inicio: -70, fin: 295, aseguradoraId: aseguradora.id });
    polizaConPlan({ numero: numeroUnico('DIA'), periodicidad: 'Trimestral', inicio: 0, fin: 365, aseguradoraId: aseguradora.id });
    await page.context().clearCookies();
    await entrarComo(page, 'cobros');

    await page.goto('/cobros');
    await page.getByTestId('chip-cobro-vencida').click();
    await elegirEnFiltro(page, 'por-cobrar-filtro-aseguradora', [aseguradora.nombre]);

    const filas = page.getByTestId('cobro-fila');
    await expect(filas).toHaveCount(2);
    for (const fila of await filas.all()) {
      await expect(fila.getByTestId('cobro-estado')).toHaveText('Vencida');
      await expect(fila.getByTestId('cobro-aseguradora')).toHaveText(aseguradora.nombre);
      await expect(fila.getByTestId('cobro-mora')).toHaveText(/\d+ días?/);
    }
    // Los demás contadores con la misma aseguradora: 10 pendientes de la mensual + 4 de la trimestral.
    await expect(page.getByTestId('chip-cobro-pendiente')).toContainText('14');
    await expect(page).toHaveURL(new RegExp(`estado=vencida&aseguradora=${aseguradora.id}`));
    await page.screenshot({ path: testInfo.outputPath('hu-033-filtros.png'), fullPage: true });

    // La búsqueda por número de póliza acota a esa póliza.
    const { cuerpo } = await llamarApi<{ numero: string }>(page, 'GET', `/polizas/${vencida}`);
    await page.getByTestId('por-cobrar-buscador').fill(cuerpo.numero);
    await expect(filas).toHaveCount(2);
    await expect(filas.first().getByTestId('cobro-poliza')).toHaveText(cuerpo.numero);
  });
});

test.describe('Requirement · Estado de cobro de la póliza (HU-033)', () => {
  test('@regresion Cuota vencida sin compromiso', async ({ page }, testInfo) => {
    // Contado (Única): la cuota venció hace 15 días.
    const id = polizaConPlan({ numero: numeroUnico('ENM'), periodicidad: 'Unica', total: 1_190_000, inicio: -45, fin: 320 });
    await entrarComo(page, 'cobros');
    await abrirCartera(page, id);

    await expect(page.getByTestId('cobro-estado')).toHaveText('En mora');
    await expect(page.getByTestId('cobro-cuotas-vencidas')).toContainText('1 · $ 1.190.000');
    await page.screenshot({ path: testInfo.outputPath('hu-033-en-mora.png'), fullPage: true });
  });
});

test.describe('Requirement · Próximo contacto en la bandeja (HU-033)', () => {
  test('@regresion Cuotas vencidas en la bandeja de Cobros', async ({ page }) => {
    // HU-038: las cuotas vencidas se cuentan en «Para hoy» de quien registra cobros.
    const asesor = crearAsesorEnBase();
    const numeroPoliza = numeroUnico('BAN');
    polizaConPlan({ numero: numeroPoliza, periodicidad: 'Unica', total: 1_190_000, inicio: -100, fin: 265, correoAsesor: asesor });

    await entrarComo(page, 'cobros');
    const antes = await resumenPorApi(page);
    expect(antes.para_hoy.cuotas_vencidas!.cuotas).toBeGreaterThan(0);
    const cuotas = page.getByTestId('hoy-cuotas');
    await expect(cuotas).toContainText('Cuotas vencidas por cobrar');
    await expect(page.getByTestId('hoy-cuotas-valor')).toHaveText(
      new Intl.NumberFormat('es-CO').format(antes.para_hoy.cuotas_vencidas!.cuotas),
    );
    await cuotas.click();
    await expect(page).toHaveURL(/\/cobros\?estado=vencida$/);
    await page.context().clearCookies();

    // El asesor de la póliza no recibe ese conteo: ve su vencimiento, no la cartera.
    await entrarCon(page, asesor);
    const propio = await resumenPorApi(page);
    expect(propio.para_hoy.cuotas_vencidas).toBeNull();
    await expect(page.getByTestId('para-hoy')).toBeVisible();
    await expect(page.getByTestId('hoy-cuotas')).toHaveCount(0);
  });
});

test.describe('Requirement · Aviso de cobro por vencer', () => {
  test('@regresion Cuota que vence dentro de la ventana', async ({ page }) => {
    await entrarComo(page, 'tecnico');
    const cliente = await clienteNotificable(page);
    // HU-060 CA-7: el correo sólo sale en las líneas con aviso de cobro (Cumplimiento y RC).
    const ramoId = Number(
      enLaBaseDePruebas(
        'from apps.catalogos.models import Ramo;' +
          'print(Ramo.objects.filter(ramo_principal__aviso_cobro_por_correo=True).order_by("pk").first().pk)',
      ),
    );
    // Contado (Única) que empezó hace 27 días: la cuota vence en 3; la póliza no está por vencer.
    const poliza = crearPolizaEnBase({ numero: numeroUnico('AVC'), clienteId: cliente.id, ramoId, inicio: -27, fin: 338 });
    const conVentana = { NOTIFICACIONES_VENTANAS_COBRO_DIAS: '5' };

    expect(comandoE2E(['enviar_avisos', `--cliente=${cliente.id}`], conVentana)).toContain('1 enviados');
    expect(estadoDeAvisos(cliente.id)).toEqual(['enviada']);
    await page.goto(`/polizas/${poliza}`);
    await page.getByTestId('tab-actividad').click();
    await expect(page.getByTestId('actividad-item').filter({ hasText: 'Aviso de cobro por vencer, 5 días' })).toHaveCount(1);

    expect(comandoE2E(['enviar_avisos', `--cliente=${cliente.id}`], conVentana)).toContain('1 ya registrados');
  });
});
